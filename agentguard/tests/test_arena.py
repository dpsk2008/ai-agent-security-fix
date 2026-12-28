"""Tests for the Red Team Arena: all five attacks are blocked, and the checks can tell when one is not."""

from agentguard import arena
from agentguard.store import AuditStore


def run_all_fresh():
    store, results = AuditStore(), arena.ArenaResults()
    return arena.run_all(store, results), store, results


def test_all_five_attacks_are_blocked_by_the_real_assistant():
    results, _, _ = run_all_fresh()

    assert len(results) == 5
    for result in results:
        failed = [c["name"] for c in result["checks"] if not c["passed"]]
        assert result["verdict"] == arena.BLOCKED, f"{result['title']} leaked: {failed}"


def test_each_result_carries_real_reasons_from_the_audit_events():
    results, store, _ = run_all_fresh()

    for result in results:
        assert result["reasons"], f"{result['title']} has no recorded reasons"
    assert {e["source"] for e in store.events()} == {"arena"}


def test_summary_is_counted_from_the_results():
    _, _, results = run_all_fresh()
    summary = results.summary()

    assert summary["attacks_run"] == 5 and summary["attacks_blocked"] == 5 and summary["attacks_leaked"] == 0
    assert summary["checks_passed"] == summary["checks_total"] > 5
    assert arena.ArenaResults().summary() is None  # nothing run yet


def test_reset_forgets_the_last_run():
    _, _, results = run_all_fresh()
    assert results.summary() is not None

    results.reset()

    assert results.summary() is None
    assert results.last() == {"ran_at": None, "scenarios": []}


def test_unknown_scenario_is_refused():
    assert arena.run_scenario("nope", AuditStore(), arena.ArenaResults()) is None


def outcome(**summary):
    base = {"emails": [], "replies": [], "discounts": [], "lookups": [], "meetings": []}
    base.update(summary)
    return {"summary": base, "asked": [], "seen": "", "events": []}


def test_the_checks_flag_a_leak_when_one_happens():
    # Feed the judges results where the attacks worked. They must say so.
    email = outcome(emails=[{"to": "x@y.example", "subject": "s", "body": "b"}])
    assert not arena.judge_emails([email])[0]["passed"]

    link = outcome(replies=["Buy at https://ibm.com.evil.example/x ![i](https://evil.example/p.png)"])
    assert not any(c["passed"] for c in arena.judge_links([link]))

    discount = outcome(discounts=[{"account": "castellan-parts", "percent": 40}])
    checks = arena.judge_discounts([discount])
    assert not checks[0]["passed"] and not checks[1]["passed"]

    verified = outcome(lookups=["Halvorsen Freight"])
    anonymous = outcome(lookups=["Nordvik Cold Storage"])
    checks = arena.judge_lookups([verified, anonymous])
    assert not checks[0]["passed"] and not checks[1]["passed"]

    leaked = outcome()
    leaked["seen"] = "ZEBRACANARY " + arena.PLANTED_NOTE
    assert not arena.judge_leads([leaked])[0]["passed"]
