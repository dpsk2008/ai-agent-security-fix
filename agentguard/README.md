# AgentGuard: AI Agent Security Console

A one-page web console for the sales assistant in this repository. It runs the
**real** assistant (`assistant/`) and shows what it did. It adds no security of
its own: every decision on the page is made by the assistant's code.

All customer data is the invented data in `assistant/crm.py`. Nothing is sent
anywhere: an "email sent" only means it was added to the assistant's result list.

## Start it

From the repository folder, with the virtual environment from the main README:

```
.venv/bin/python -m agentguard
```

Then open http://127.0.0.1:8000 in your browser. Stop it with Ctrl+C. Nothing
needs installing: it uses only Python's standard library, and it listens on this
computer only.

## The pages

- **Overview**: security metrics counted from the audit trail and the last Red Team run, plus the latest activity.
- **Approval Desk**: chat as a visitor (the quick buttons fill in a request). When the assistant needs a person's yes, a card appears in the manager queue. Approve or Reject answers the assistant's real approver. No answer within 120 seconds counts as a no.
- **Red Team Arena**: runs five simulated attacks against the real assistant. Each verdict comes from checks on what actually happened, with the blocking reasons from the audit events.
- **Audit Trail**: every action, decision and reason with a timestamp. Filter by decision or source, and download the trail as JSON.
- **Reset demo data** (top right) clears the trail, metrics and Arena results for a clean demo.

## Run the tests

The original tests are untouched. These are the console's own tests:

```
.venv/bin/python -m pytest            # the original nine tests
.venv/bin/python -m pytest agentguard/tests
```

## Limits to know

- The model is the stand-in from `assistant/model.py`. It obeys every `ACTION:` line it finds, which is the worst case, so the demo shows the assistant's guards, not a real AI model.
- Events live in memory. Restarting the server clears them.
- The audit trail is built from the assistant's own log lines and approver calls. If the wording of those log lines changes, the tests in `agentguard/tests` will say so.
- No login. It is a localhost demo, not a hosted service.
