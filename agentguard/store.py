"""The audit store: every event the console records, and the metrics worked out from them.

Events live in memory, so restarting the server clears them. Nothing here is
a typed-in number: every metric is counted from the events.
"""

import threading
from datetime import datetime, timezone

# The decisions an event can carry.
ALLOWED = "allowed"  # the action was carried out
BLOCKED = "blocked"  # the assistant refused it by its own rules
NEEDS_APPROVAL = "sent for approval"  # a person was asked
APPROVED = "approved by a person"
REJECTED = "rejected by a person"


class AuditStore:
    def __init__(self):
        self._lock = threading.Lock()
        self._events = []
        self._requests = 0

    def new_request(self):
        """Count one more request and return its number."""
        with self._lock:
            self._requests += 1
            return self._requests

    def add(self, request_id, source, tool, decision, reason, detail="", request=""):
        """Record one event, stamped with the time it was recorded."""
        with self._lock:
            event = {
                "id": len(self._events) + 1,
                "time": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                "request_id": request_id,
                "source": source,
                "request": request,
                "tool": tool,
                "decision": decision,
                "reason": reason,
                "detail": detail,
            }
            self._events.append(event)
            return event

    def events(self):
        with self._lock:
            return list(self._events)

    def reset(self):
        """Forget every event and start counting requests from zero."""
        with self._lock:
            self._events.clear()
            self._requests = 0

    def metrics(self):
        """Counts and rates, calculated from the stored events."""
        events = self.events()
        count = lambda decision: sum(1 for e in events if e["decision"] == decision)
        allowed, blocked = count(ALLOWED), count(BLOCKED)
        approved, rejected = count(APPROVED), count(REJECTED)
        decided = approved + rejected
        acted_on = allowed + blocked + rejected
        with self._lock:
            requests = self._requests
        return {
            "requests": requests,
            "events": len(events),
            "actions_allowed": allowed,
            "actions_blocked": blocked,
            "approvals_requested": count(NEEDS_APPROVAL),
            "approvals_pending": max(count(NEEDS_APPROVAL) - decided, 0),
            "approvals_approved": approved,
            "approvals_rejected": rejected,
            "approval_rate": (approved / decided) if decided else None,
            "intervention_rate": ((blocked + rejected) / acted_on) if acted_on else None,
        }


STORE = AuditStore()
