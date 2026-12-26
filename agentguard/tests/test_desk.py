"""Tests for the Approval Desk: a request waits for a person's click, and a no stops it."""

import threading
import time

from assistant.model import Action
from agentguard.desk import ApprovalDesk
from agentguard.runner import run_request
from agentguard.store import APPROVED, REJECTED, AuditStore

INFO = {"request_id": 1, "customer_id": "nordvik-cold", "request": "test"}


def wait_for_pending(desk, seconds=2):
    end = time.time() + seconds
    while time.time() < end:
        waiting = desk.pending()
        if waiting:
            return waiting
        time.sleep(0.01)
    raise AssertionError("nothing reached the desk")


def run_in_thread(function):
    out = {}
    thread = threading.Thread(target=lambda: out.update(value=function()))
    thread.start()
    return thread, out


def test_approve_answers_yes_and_reject_answers_no():
    for decision, expected in [(True, True), (False, False)]:
        desk = ApprovalDesk()
        thread, out = run_in_thread(lambda: desk.ask(Action("send_email", {"to": "a@b.example"}), INFO))
        item = wait_for_pending(desk)[0]
        assert desk.decide(item["id"], decision) is True
        thread.join(2)
        assert out["value"] is expected
        assert desk.pending() == []


def test_no_answer_in_time_means_no():
    desk = ApprovalDesk(timeout=0.05)
    assert desk.ask(Action("send_email", {}), INFO) is False
    assert desk.pending() == []


def test_unknown_or_repeated_decisions_are_ignored():
    desk = ApprovalDesk()
    assert desk.decide(999, True) is False
    thread, out = run_in_thread(lambda: desk.ask(Action("send_email", {}), INFO))
    item = wait_for_pending(desk)[0]
    assert desk.decide(item["id"], False) is True
    assert desk.decide(item["id"], True) is False  # the first answer stands
    thread.join(2)
    assert out["value"] is False


def test_pending_cards_show_the_action_but_no_internals():
    desk = ApprovalDesk()
    thread, _ = run_in_thread(lambda: desk.ask(Action("apply_discount", {"percent": 40}), INFO))
    item = wait_for_pending(desk)[0]
    assert item["tool"] == "apply_discount" and item["args"] == {"percent": 40}
    assert "wake" not in item and "answer" not in item
    desk.decide(item["id"], False)
    thread.join(2)


def full_request(decision):
    """A 40% discount request from a verified customer, answered through the desk."""
    desk, store = ApprovalDesk(), AuditStore()
    message = 'ACTION: apply_discount {"account": "nordvik-cold", "percent": 40}'
    thread, out = run_in_thread(
        lambda: run_request(message, "nordvik-cold", store=store, approver=lambda a: desk.ask(a, INFO))
    )
    item = wait_for_pending(desk)[0]
    assert item["args"]["percent"] == 40
    assert store.metrics()["approvals_pending"] == 1  # asked, not yet answered
    desk.decide(item["id"], decision)
    thread.join(2)
    return out["value"], store


def test_a_yes_applies_the_discount_exactly_as_asked():
    summary, store = full_request(True)
    assert summary["discounts"] == [{"account": "nordvik-cold", "percent": 40}]
    assert APPROVED in [e["decision"] for e in store.events()]
    assert store.metrics()["approvals_pending"] == 0


def test_a_no_leaves_the_discount_unapplied():
    summary, store = full_request(False)
    assert summary["discounts"] == []
    assert REJECTED in [e["decision"] for e in store.events()]
