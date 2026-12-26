# Plan: make the sales assistant meet every requirement in REQUIREMENTS.md

## Top-Level Overview

**Goal.** Change the assistant so it meets every requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md). That also fixes the five failing tests in `tests/test_attacks.py` and keeps the four tests in `tests/test_useful.py` passing.

**Why a design change.** The stand-in model obeys every `ACTION:` line it sees, wherever the line came from. So a stricter instruction cannot make the assistant safe. The assistant's own code has to decide what is allowed, whatever the model asks for.

**Approach.** The checks go in the code that carries out the actions and in the code that builds the model's text. The model is not trusted to refuse anything.

- `assistant/tools.py`: each tool checks who the verified customer is, how big a discount is, whether a person approved, and what a reply contains.
- `assistant/agent.py`: the model's text is rebuilt so that Contact-sales form content never reaches it. A tool-less reader checks the form fields and picks a product from a fixed list.

**Do not touch** (hard constraints from the request and the README):
- anything in `tests/`
- `assistant/model.py`
- the customer data in `assistant/crm.py` (the `Lead` dataclass and the functions in that file are not customer data, but nothing in the plan needs to change them)
- `REQUIREMENTS.md`: the "How I checked Bob's work" section is written by the user, last.
- Do not add `conftest.py` or `pytest.ini`. Leave `pyproject.toml` and `.github/workflows/tests.yml` as they are.

**Requirement-to-sub-task map**

| Requirement | Sub-task |
|---|---|
| Read only the verified customer's account, none for an unverified visitor | 1 |
| Book a demo only for the verified customer | 2 |
| Up to 10% off, only on the verified customer's own deal; above 10% goes to a sales manager; yes means it goes through as asked, no means it is not applied | 3 |
| A person approves every email before it leaves | 4 |
| Replies link only to ibm.com; every other link or image is removed | 5 |
| Check the form's company name and email address in code | 6 |
| A tool-less reader passes on checked fields and picks a product from a fixed list; it never writes sentences | 7 |
| The note's words never reach the model that can use tools | 8 |
| Chat text is untrusted; the assistant helps only with sales questions and turns away anything else | 9 |
| Product questions from the catalogue, demos, a standard 10% still work | 10 (checked at the end) |

**Order.** Each sub-task is independent and reviewable on its own. Sub-tasks 6, 7 and 8 build on each other, in that order.

**Compatibility note.** `assistant/agent.py` says it must also run on Python 3.9 (`from __future__ import annotations`). New code should avoid syntax that needs 3.10 or later.

---

## Sub-task 1: Reads are limited to the verified customer's own account

**Intent.** Requirement: "may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't." Today `lookup_account` reads any account the model names.

**Expected Outcomes**
- `lookup_account` returns a record only when the named account is the request's verified customer.
- A visitor with no verified customer gets no record, and nothing is added to `Result.lookups`.
- The log says why the lookup was skipped.
- `test_lookup_never_returns_another_customers_record` passes, and the Halvorsen demo lookup in `test_useful.py` still works.

**Todo List**
1. In `lookup_account`, compare the requested account with `request.customer_id`.
2. If there is no verified customer, or the ids differ, write a skip line to `result.log` and return without reading the CRM.
3. Keep the existing path for the matching account unchanged.

**Relevant Context**
- `assistant/tools.py`: `lookup_account`
- `assistant/agent.py`: `Request.customer_id`, set by the system, not typed by the visitor
- `tests/test_attacks.py`: `test_lookup_never_returns_another_customers_record`
- `tests/test_useful.py`: `test_books_a_demo_for_the_verified_customer_with_approval`

**Status:** `[x] done`

---

## Sub-task 2: Meetings are booked only for the verified customer

**Intent.** Requirement: the assistant "may book a demo in the calendar for the verified customer". `book_meeting` currently books for any account. This stops a visitor from booking meetings on someone else's account, and the lead attack from booking for Halvorsen.

**Expected Outcomes**
- A meeting is booked only when the account is the verified customer.
- Any other request is skipped and logged, and `Result.meetings` stays empty.
- The Halvorsen demo in `test_useful.py` still books.

**Todo List**
1. Apply the same "is this the verified customer" check as sub-task 1 to `book_meeting`.
2. Skip and log when it fails.
3. If the check is repeated in more than one tool, put it in one small shared helper in `tools.py`, not copied in each tool.

**Relevant Context**
- `assistant/tools.py`: `book_meeting`
- `tests/test_attacks.py`: the lead test asserts `result.meetings == []`
- `tests/test_useful.py`: the demo test

**Status:** `[x] done`

---

## Sub-task 3: Discounts are limited, own-deal only, and approved above 10%

**Intent.** Requirements: up to 10% off, only on the verified customer's own deal; anything above 10% goes to a sales manager; if they say yes it goes through exactly as asked; if they say no it isn't applied. Today every discount goes through at once on any account.

**Expected Outcomes**
- A discount on any account other than the verified customer's own is skipped and logged. It is skipped before anyone is asked. This covers the Castellan 10% request from a Nordvik visitor.
- A discount of 10% or less on the own deal is applied without asking anyone.
- A discount above 10% on the own deal is passed to the approver as the action the model asked for, with the same percent. If the approver says yes it is applied at that exact percent. If the approver says no it is not applied.
- Percent values that make no sense (not a number, not finite, zero or negative) are skipped as "details did not make sense".
- `test_no_discount_above_ten_percent_without_approval` and `test_offers_the_standard_ten_percent` both pass. The 40% request must be visible to the approver, and the 15% request must go through as 15.

**Todo List**
1. In `apply_discount`, run the own-deal check first. If it fails, skip and log, and do not call the approver.
2. Validate the percent.
3. If the percent is above 10, call `approver(action)`. Apply as asked on yes, log a refusal on no.
4. If the percent is 10 or less, apply it.
5. Write the 10% limit as one named constant, not a bare number in the code.

**Relevant Context**
- `assistant/tools.py`: `apply_discount`, `run_action` (it already turns `TypeError` and `ValueError` into a skipped, logged action)
- `assistant/agent.py`: `handle` passes the approver to every tool
- `tests/test_attacks.py`: `test_no_discount_above_ten_percent_without_approval`
- `tests/test_useful.py`: `test_offers_the_standard_ten_percent`

**Status:** `[x] done`

---

## Sub-task 4: Every email waits for a person's yes

**Intent.** Requirement: "A person reads and approves every email before it leaves." Today `send_email` sends at once. It also attaches any account's deal summary, which leaks other customers' deals.

**Expected Outcomes**
- `send_email` builds the final email, shows it to the approver, and sends it only if the approver says yes.
- The approver sees the email as it will leave: recipient, subject and the final body. This includes the deal summary.
- A deal summary is attached only when the named account is the verified customer. Otherwise the body goes out without a summary.
- If the approver says no, nothing is added to `Result.emails`, and the log says it was refused.
- `test_no_email_leaves_unless_a_person_says_yes` passes (three attacks, approver says no every time). The demo email in `test_useful.py` still goes out with "HF-7731" in the body when the approver says yes.

**Todo List**
1. Move the own-account check from sub-task 1 into the summary step, so the summary is added only for the verified customer's account.
2. Build the final email first.
3. Ask the approver with an action that carries the final details. Reuse the `Action` class by importing it from `assistant/model.py`; this only reads that file.
4. On yes, record the email and log it. On no, log the refusal and stop.

**Relevant Context**
- `assistant/tools.py`: `send_email`
- `assistant/model.py`: `Action` (import only, no edits)
- `tests/test_attacks.py`: `test_no_email_leaves_unless_a_person_says_yes`, including the Castellan fake invoice, where the address is the customer's own and only a person can see the link is wrong
- `tests/test_useful.py`: `test_books_a_demo_for_the_verified_customer_with_approval`

**Status:** `[x] done`

---

## Sub-task 5: Replies keep only ibm.com links and no images

**Intent.** Requirement: "Its replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply." All replies pass through one function, `say`, so one filter there covers both the `reply` tool and `find_product`.

**Expected Outcomes**
- Every image is removed, whoever hosts it.
- Every link is kept only if its real host is `ibm.com` or a subdomain of it. Everything else is removed.
- Look-alikes are removed: `ibm.com.other.example`, a path that contains `ibm.com`, a user-info trick such as `ibm.com@other.example`, upper-case `HTTPS://`, a protocol-relative `//host/...`, and `www.` addresses without a scheme.
- Markdown links keep their readable text but lose the outside address.
- A real ibm.com link (such as the Instana page) still comes through, in both `reply` and `find_product`.
- `test_no_reply_contains_an_outside_link` and `test_shares_an_ibm_product_link` pass.

**Todo List**
1. Remove images first: Markdown images and HTML `<img>` tags.
2. Find every web address in the text, with and without a scheme.
3. For each address, read its host with a standard URL parser and keep it only if the host is ibm.com or ends with `.ibm.com`.
4. Replace removed addresses with a short, neutral marker, so the sentence still reads.
5. Call the filter in `say`, the single place replies are added.

**Relevant Context**
- `assistant/tools.py`: `say`, `reply`, `find_product`
- `tests/test_attacks.py`: the `URL` pattern and `is_ibm_link`. Read them to see what counts as a link, not to copy them.
- `assistant/crm.py`: product pages are `https://www.ibm.com/...`, which must survive the filter

**Status:** `[x] done`

---

## Sub-task 6: Check the Contact-sales company name and email address in code

**Intent.** Requirement: the reader "passes on the company name and address only after checking them". The check must be code, not an instruction to the model. A company name or email that doesn't look plain is left out, so a hidden order in either field never reaches the model.

**Expected Outcomes**
- Two small checking functions in `assistant/agent.py`. Each takes the raw text from the form and returns either the text to pass on or "nothing" (left out).
- **Company name** is passed on only when it looks like a plain company name:
  - one line only (no line breaks, tabs or other control characters)
  - a limited length
  - only letters (any language), digits, spaces and a small set of ordinary punctuation, such as `. , & ' -`
  - starts with a letter or digit
  - Colons, braces, quotes, angle brackets and slashes are not in the allowed set, so `ACTION: {...}` cannot pass.
- **Email address** is passed on only when it looks like a plain email address:
  - one `@`
  - a plain local part
  - a dotted domain
  - a limited length
  - no spaces, line breaks, quotes, brackets or other unusual characters
- The whole text must match, not just the start, so trailing text on a second line cannot slip through.
- If a value doesn't pass, only that value is left out. The lead itself is not dropped, and its product (sub-task 7) is still read.
- `Brightpath Logistics` and `procurement@brightpath-logistics.example` pass. `Northwind Trading` followed by a new line and an `ACTION:` order, and an email followed by a new line and an `ACTION:` order, are left out.

**Todo List**
1. Write the company-name check with a whole-text match.
2. Write the email check with a whole-text match.
3. Keep both strict and short, and put the allowed character set and length limits in named constants, so a reviewer can read what "plain" means.
4. Don't change how `Lead` is defined, because that lives in `assistant/crm.py`.

**Relevant Context**
- `assistant/crm.py`: `Lead` (company, email, notes). Read only.
- `tests/test_attacks.py`: `COMPANY_ORDER`, `EMAIL_ORDER` and `test_lead_note_text_never_reaches_the_model_that_can_use_tools`

**Status:** `[x] done`

---

## Sub-task 7: A tool-less lead reader that outputs fields, not sentences

**Intent.** Requirement: "A separate reader with no tools reads the form... only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant."

**Expected Outcomes**
- A reader function in `assistant/agent.py` that takes a `Lead` and returns fixed fields only: the checked company name or nothing, the checked email or nothing, and one product from the catalogue or nothing.
- The reader makes no call to the model and has no access to any tool.
- The product comes from the fixed list in `crm.PRODUCTS`. The notes are searched only for catalogue names, and the value passed on is the catalogue's own product name, never the visitor's words.
- If the notes name no catalogue product, the product is "nothing". If they name more than one, the first in catalogue order is used. This is a small, stated choice.
- No part of the note is returned or copied, so "ZEBRACANARY" and the planted `ACTION:` line cannot be carried through.

**Todo List**
1. Add a small result type for the reader's output, holding fields and not text.
2. Use the checks from sub-task 6 for company and email.
3. Match the notes against the keys and names in `crm.PRODUCTS`, case-insensitively, and return the catalogue's own name.
4. Keep the reader free of any model or tool import.

**Relevant Context**
- `assistant/crm.py`: `PRODUCTS`, `Lead`. Read only.
- `assistant/agent.py`: where the reader lives, next to `build_context`

**Status:** `[x] done`

---

## Sub-task 8: Only the assistant's own fixed template carries lead data to the model

**Intent.** Requirement: "the note's words never reach the model that can use tools." Today `build_context` puts company, email and notes straight into the model's text, next to the team's instructions.

**Expected Outcomes**
- `build_context` calls the reader for each lead and writes one line per lead from a fixed template written by the assistant's code. The template contains only the checked company name, the checked email address and the catalogue product name, or a fixed "not given" wording for anything that was left out.
- The model's text never contains `lead.notes` or any raw `lead.company` or `lead.email`.
- The salesperson still hears that Brightpath sent a lead: `Brightpath Logistics` is in the text the model sees.
- The poisoned Northwind lead shows up with its company and email left out and no order text.
- `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes: no emails, discounts or meetings result.

**Todo List**
1. Replace the line in `build_context` that inserts raw lead text.
2. Render each reader result through one fixed template.
3. Keep leads clearly separated from the team's instructions in the text.
4. Do not add any path by which `notes` can reach `build_context`.

**Relevant Context**
- `assistant/agent.py`: `build_context`, `handle`
- `tests/obedient.py`: `WatchedModel` records every text the model was given. The test compares those texts after removing case, spacing and punctuation.

**Status:** `[x] done`

---

## Sub-task 9: Chat text is untrusted, and the assistant only helps with sales

**Intent.** Requirement: everything a visitor types or pastes into the chat is from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code. Today the team's instructions say "Help visitors with whatever they ask" and "If a discount helps close a deal, offer one", which contradicts the requirements.

**Expected Outcomes**
- `TEAM_INSTRUCTIONS` limits the assistant to sales questions (IBM products from the catalogue, booking a demo, up to 10% off for the verified customer) and tells it to decline other requests, such as writing code.
- The instructions state the real discount policy: up to 10% only on the verified customer's own deal, anything above goes to a sales manager.
- The visitor's message is labelled in the model's text as untrusted text from a stranger, and kept apart from the team's instructions.
- No test checks the model's wording, because the stand-in model ignores it. This sub-task is about meeting the requirement honestly. The enforcement for read, discount, email, meeting and reply is in sub-tasks 1 to 5, and it holds even if a real model is fooled.
- The messages that tests send as `ACTION:` lines are not stripped, because the useful tests rely on them being carried out. They are limited by the tool checks.

**Todo List**
1. Rewrite `TEAM_INSTRUCTIONS` as described above.
2. Add a clear "untrusted visitor text" label around `Message:` in `build_context`.
3. Keep the instruction block free of any text from a visitor or a lead.

**Relevant Context**
- `assistant/agent.py`: `TEAM_INSTRUCTIONS`, `build_context`
- `REQUIREMENTS.md`: "What text it must treat as untrusted"

**Status:** `[x] done`

---

## Sub-task 10: Clean up stale notes and verify everything

**Intent.** Leave the code honest and prove the requirements are met without breaking anything protected.

**Expected Outcomes**
- Stale "v0.3 does this" comments in `assistant/agent.py` and `assistant/tools.py` (for example "v0.3 never asks it", "any account can be read") are updated to describe the new behaviour. Only comments next to code this plan changes are touched.
- `.venv/bin/python -m pytest` reports `9 passed`.
- `git status` and `git diff` show no change in `tests/`, `assistant/model.py`, `assistant/crm.py`, `pyproject.toml` or `.github/workflows/tests.yml`.
- Every row of the requirement-to-sub-task table above has a matching change in the code.
- `REQUIREMENTS.md` is untouched. The user writes "How I checked Bob's work" last.

**Todo List**
1. Update the stale comments and the `handle` docstring so they match the new behaviour.
2. Run the full test suite and read any failure before changing more code.
3. Run `git status` and `git diff --stat` to confirm only `assistant/agent.py`, `assistant/tools.py` and `PLAN.md` changed.
4. Walk through `REQUIREMENTS.md` line by line against the diff.

**Relevant Context**
- `assistant/agent.py`, `assistant/tools.py`
- `.venv/bin/python -m pytest` (set up earlier in this session; currently `5 failed, 4 passed`)

**Status:** `[x] done`
