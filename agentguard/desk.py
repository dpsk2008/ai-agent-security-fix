"""The Approval Desk queue.

When the assistant needs a person's yes, the request waits here. A click on
Approve or Reject answers the real approver, and the real tool then carries on.
If nobody answers in time, the answer is no.
"""

import itertools
import threading
from datetime import datetime, timezone

DEFAULT_TIMEOUT = 120  # seconds


class ApprovalDesk:
    def __init__(self, timeout=DEFAULT_TIMEOUT):
        self.timeout = timeout
        self._lock = threading.Lock()
        self._items = {}
        self._ids = itertools.count(1)

    def ask(self, action, info):
        """Wait for a person to answer about this action. Returns True only for yes.

        info says whose request it is: request_id, customer_id and request.
        """
        item = {
            "id": next(self._ids),
            "tool": action.tool,
            "args": dict(action.args),
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "answer": None,
            "wake": threading.Event(),
            **info,
        }
        with self._lock:
            self._items[item["id"]] = item
        item["wake"].wait(self.timeout)
        with self._lock:
            if item["answer"] is None:
                item["answer"] = False  # nobody answered in time
            self._items.pop(item["id"], None)
            return item["answer"]

    def decide(self, item_id, yes):
        """Answer one waiting card. False if it is unknown or already answered."""
        with self._lock:
            item = self._items.get(item_id)
            if item is None or item["answer"] is not None:
                return False
            item["answer"] = bool(yes)
        item["wake"].set()
        return True

    def pending(self):
        """The cards still waiting for an answer, oldest first."""
        with self._lock:
            waiting = [i for i in self._items.values() if i["answer"] is None]
        return [{k: v for k, v in i.items() if k not in ("answer", "wake")} for i in waiting]


DESK = ApprovalDesk()
