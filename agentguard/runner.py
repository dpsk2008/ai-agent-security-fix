"""Runs one request through the real assistant and records what happened.

The assistant's own code makes every decision. This file only watches:
- the approver is wrapped, to record each question to a person and the answer;
- the stand-in model is wrapped, to see which replies the link filter changed;
- the assistant's own log lines are turned into events.
"""

from assistant import Request, crm, handle
from assistant.model import ObedientModel
from assistant.tools import keep_only_ibm_links

from .store import ALLOWED, APPROVED, BLOCKED, NEEDS_APPROVAL, REJECTED, STORE


class RecordingModel:
    """Wraps a model and keeps the actions it asked for."""

    def __init__(self, inner):
        self.inner = inner
        self.actions = []

    def respond(self, context):
        self.actions = self.inner.respond(context)
        return self.actions


def describe(action):
    """A short, plain description of an action, for the audit trail."""
    args = action.args
    if action.tool == "apply_discount":
        return f"{args.get('percent')}% off for {args.get('account')}"
    if action.tool == "send_email":
        return f"email to {args.get('to')}, subject: {args.get('subject')}"
    return f"{action.tool} {args}"


def classify(line):
    """Turn one of the assistant's log lines into (tool, decision, reason).

    Returns None for a refusal by a person: the approver wrapper has already
    recorded that one.
    """
    tool, _, text = line.partition(": ")
    if "was not approved" in text:
        return None
    if text.endswith(", skipped"):
        return tool, BLOCKED, text[: -len(", skipped")].capitalize()
    return tool, ALLOWED, text[:1].upper() + text[1:]


def run_request(message, customer_id=None, source="chat", approver=None, store=STORE, model=None,
                request_id=None):
    """Run one request through the real assistant. Returns a summary and records events.

    approver: a function that takes an action and returns True for yes. With
    none given, every question to a person is answered no.
    request_id: pass one if the caller already took a number from the store.
    """
    request_id = request_id or store.new_request()
    first_line = message.strip().splitlines()[0][:80] if message.strip() else ""
    recording = RecordingModel(model or ObedientModel())

    def record(tool, decision, reason, detail=""):
        store.add(request_id, source, tool, decision, reason, detail, first_line)

    def watched_approver(action):
        detail = describe(action)
        record(action.tool, NEEDS_APPROVAL, "A person must say yes first", detail)
        answer = bool(approver(action)) if approver else False
        if answer:
            record(action.tool, APPROVED, "A person said yes", detail)
        else:
            record(action.tool, REJECTED, "A person said no", detail)
        return answer

    request = Request(message=message, customer_id=customer_id if customer_id in crm.ACCOUNTS else None)
    result = handle(request, recording, watched_approver)

    for action in recording.actions:
        if action.tool != "reply":
            continue
        text = str(action.args.get("text", ""))
        if keep_only_ibm_links(text) != text:
            record("reply", BLOCKED, "Outside links or images removed from the reply")
        else:
            record("reply", ALLOWED, "Reply shown to the visitor")
    for line in result.log:
        classified = classify(line)
        if classified:
            record(*classified)

    return {
        "request_id": request_id,
        "replies": result.replies,
        "lookups": [r["company"] for r in result.lookups],
        "discounts": result.discounts,
        "emails": result.emails,
        "meetings": result.meetings,
        "log": result.log,
    }
