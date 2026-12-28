# AgentGuard: AI Agent Security Console

**One line:** a console that runs an AI sales assistant, makes a person approve anything risky, attacks it on purpose, and keeps the evidence.

## The problem

A sales assistant that can read customer records, give discounts and send email is useful, and dangerous. Anyone can hide an instruction in a pasted message or a Contact-sales form, and an AI model may obey it. The cost is a leaked deal, an unapproved discount, or an email to a stranger that looks like it came from the company.

## What it does

- **Approval Desk.** Emails and discounts above 10% wait for a person's Approve or Reject. A yes goes through exactly as asked. No answer counts as a no.
- **Red Team Arena.** Five simulated attacks run against the real assistant, with a model that obeys every instruction (the worst case). Each verdict comes from checks on what actually happened.
- **Security Audit Trail.** Every action, decision and reason, with a timestamp. Filter it, and download it as JSON.
- **Live metrics.** Every number on the Overview is counted from real events, never typed in.

The rules are enforced in the assistant's code, not in a prompt, so a tricked model cannot get past them.

## Who it is for

- **Security and AI-governance teams** who must show that an agent resists prompt injection before it ships.
- **Sales operations leaders** who want an AI to do the work while a human keeps control of money and outbound mail.
- **Compliance and audit teams** who need a record of what the AI did and who said yes.
- **Vendors building agents** who need a repeatable attack test and a demo that earns a buyer's trust.

## What it is worth to them

- **Risk avoided.** The attacks it blocks are the ones that leak a customer's deal, give away margin, or send fraud from a trusted address.
- **Control kept.** The approval step makes "a person decides" a real feature with a record, not a promise.
- **Proof on demand.** The audit trail and Arena results answer "how do you know it is safe?" in one page and one download.
- **Faster sign-off.** A security reviewer can run the attacks themselves instead of reading a policy document.

## Facts you can check in the repository

- 5 attack scenarios and 13 checks, all passing on the real assistant.
- The original 9 tests pass, unchanged.
- 22 more tests cover the console itself, including tests that the checks do report a leak when one happens.
- It runs with Python alone: no installs, no network, simulated data only.

## Honest limits

- The model is a stand-in that obeys every `ACTION:` line. It shows the guards working, not a real AI model's behaviour.
- Data is invented and held in memory. There is no login. It is a localhost demo, not a hosted service.
- The audit trail is built from the assistant's own log lines, so the assistant would need structured events before this is production-grade.
