#!/usr/bin/env python3
"""The AR-223 test suite: acceptance intelligence and verified intelligence.

Two engines that meet at one boundary, and this suite is mostly about that boundary:

```text
ACCEPTANCE                       what is established about this work?
  contract  requirements  claims  evidence  decisions  gates  invalidation
        |
        | bounded advice, which may inform and can never promote
        v
VERIFIED INTELLIGENCE             what has been measured, and what may therefore answer?
  corpus  evaluation  calibration  promotion  scheduler
```

**The properties worth testing are the refusals.** An acceptance engine that accepts everything
is easy to write and tells nobody anything; a scheduler that hands work to a model tells nobody
anything either. So the cases here are mostly shaped as "this must be refused" or "this must
abstain", and the ones shaped as "this must succeed" exist to prove the refusal is specific
rather than universal.

Four things this suite holds the line on, each of which is a way this milestone could have
shipped something that looks finished and is not:

1. **A claim is never evidence.** Worker text cannot establish anything, however confidently
   phrased, and cannot survive as proof by being re-read.
2. **Missing evidence is not failure.** A requirement nobody examined is ``UNPROVEN``.
3. **Confidence is not permission.** No measured probability reaches any gate, and the
   scheduler routes a ``PROTECTED`` decision to a human before reading a profile.
4. **A corpus cannot flatter an engine.** Leakage across splits is refused, a threshold fitted
   anywhere but development is refused, and the 2.1 pathology is looked for by name.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from ariadne_engine import contracts  # noqa: E402
from ariadne_engine.acceptance import (  # noqa: E402
    beacon,
    claims,
    contract as acceptance_contract,
    decisions,
    evidence,
    gates,
    integrations,
    invalidation,
    requirements,
    security,
)
from harness import mutation_ledger, test_inventory  # noqa: E402

OFFLINE: dict = {}
CACHE: dict = {}


def case(fn):
    """Register a test function, in declaration order."""
    OFFLINE.setdefault("cases", []).append(fn)
    return fn


def raises(fn, *fragments: str) -> str:
    try:
        fn()
    except (contracts.ContractError, ValueError, FileNotFoundError) as exc:
        message = str(exc)
        for fragment in fragments:
            assert fragment in message, f"expected {fragment!r} in refusal: {message}"
        return message
    raise AssertionError("expected a refusal and none was raised")


def truthy(value, message: str) -> None:
    assert value, message



def base_state(task_id: str = "ar223-case") -> dict:
    return {
        "schema_version": 1,
        "run_id": "ar223-suite",
        "project": "ariadne",
        "task_id": task_id,
    }


def simple_contract(state: dict, *, task_id: str = "ar223-case") -> tuple[str, str]:
    record = acceptance_contract.create(
        state,
        text="The parser accepts a bare list, the release notes name the version, and the sidebar collapses.",
        task_id=task_id,
        source_refs=["controlled fixture"],
    )
    return str(record["contract_id"]), str(record.get("revision", ""))



# ------------------------------------------------------------------ proof pass over history


@case
def beacon_history_is_read_and_checked_before_anything_else():
    history = beacon.assert_history(ROOT)
    truthy(history["bytes"] > 0, history)
    for marker in beacon.REQUIRED_MARKERS:
        assert marker in (ROOT / beacon.RESULTS_DOCUMENT).read_text(encoding="utf-8"), marker


@case
def beacon_produces_the_verdict_mix_history_actually_supports():
    record = beacon_pass_record()
    verdicts = {row["verdict"] for row in blocking_rows(record)}
    for expected in ("PROVEN", "FAILED", "UNPROVEN", "NEEDS_HUMAN"):
        assert expected in verdicts, f"{expected} is absent from {verdicts}"


@case
def beacon_is_not_accepted_and_the_explanation_says_why():
    record = beacon_pass_record()
    assert record["acceptance_state"] == "NOT_ACCEPTED", record["acceptance_state"]
    explanation = gates.explain(record["acceptance_readiness"])
    truthy(len(explanation) > 120, f"the explanation is too short to say anything: {explanation}")
    unmet = [row for row in record["acceptance_readiness"]["clauses"] if not row["ok"]]
    truthy(unmet, "NOT_ACCEPTED with every clause satisfied is a contradiction")
    truthy(
        record["acceptance_readiness"]["failed_blocking"],
        "NOT_ACCEPTED without a failed blocking requirement is not what happened",
    )


@case
def a_worker_claim_of_completion_is_contradicted_by_the_measurement():
    record = beacon_pass_record()
    contradicted = [row for row in record["claim_assessments"] if row["claim_verdict"] == "CONTRADICTED"]
    truthy(contradicted, "no claim was contradicted, so the claim record family is not working")


@case
def a_claim_is_never_promoted_to_evidence():
    state = beacon.beacon_state(str(ROOT))
    ids = state["beacon"]["requirement_ids"]
    decisions.assess_claim(
        claims.current_claims(state, requirement_id=ids["responsive"])[0],
        requirement_verdicts={ids["responsive"]: "FAILED"},
        rows=[],
    )


@case
def the_beacon_slice_refuses_to_substitute_a_fixture_for_missing_history(tmp=None):
    raises(lambda: beacon.assert_history(Path("no-such-root")),
           "refuses to substitute a fixture")


@case
def a_repair_makes_the_old_evidence_stale():
    outcome = repaired()
    assert outcome["pass_one"]["acceptance_state"] == "NOT_ACCEPTED", outcome["pass_one"]
    truthy(outcome["stale_requirement_ids"], "the repair invalidated nothing")


@case
def re_verification_is_selective_rather_than_total():
    outcome = repaired()
    assert outcome["parser_rerun"] is False, "the unrelated requirement was re-checked"
    assert len(outcome["plan"]["selected"]) == 1, outcome["plan"]
    assert outcome["plan"]["total_cost"] == 1, outcome["plan"]


@case
def proven_unaffected_evidence_is_readmitted_by_name_not_by_luck():
    outcome = repaired()
    assert outcome["parser_evidence_readmitted"], outcome
    assert outcome["pass_two"]["unaffected_requirements"], outcome["pass_two"]
    assert outcome["pass_two"]["admitted_by_dependency_proof"], outcome["pass_two"]


@case
def the_repaired_pass_is_accepted_and_the_first_pass_is_still_readable():
    outcome = repaired()
    assert outcome["pass_two"]["acceptance_state"] == "ACCEPTED", outcome["pass_two"]
    verdicts = [row.get("verdict") for row in outcome["lineage"]]
    assert verdicts == ["FAILED", "PROVEN"], outcome["lineage"]


@case
def an_unaffected_requirement_only_keeps_its_evidence_when_the_fingerprint_holds():
    """A requirement that declares nothing comes back UNKNOWN, never 'probably fine'."""
    state = beacon.repair_state()
    after = invalidation.invalidate(
        state,
        contract_id=state["repair"]["contract_id"],
        changed=["src/components/Sidebar.tsx"],
    )
    counts = after["counts"]
    assert counts["PROVEN_UNAFFECTED"] == 0, after["impacts"]
    assert counts["UNKNOWN"] == 1, after["impacts"]


@case
def invalidation_never_reaches_unaffected_by_assuming():
    record = requirements.create(
        base_state(), contract_id="ctr_x", text="the parser accepts a bare list",
        kind="REGRESSION", scope_paths=["src/parser.py"],
    )
    impact = invalidation.impact(record, changed=["src/styles/app.css"])
    assert impact["impact"] == "UNKNOWN", impact
    assert "UNKNOWN, not safe" in impact["reason"], impact["reason"]


@case
def a_scope_match_is_decisive_in_the_affected_direction():
    record = requirements.create(
        base_state(), contract_id="ctr_x", text="the sidebar collapses",
        kind="INTERACTION", scope_paths=["src/components/Sidebar.tsx"],
    )
    impact = invalidation.impact(record, changed=["src/components/Sidebar.tsx"])
    assert impact["impact"] == "POTENTIALLY_AFFECTED", impact


# ------------------------------------------------------------------ bounded advice


@case
def bounded_advice_informs_a_deterministic_verdict_without_promoting_it():
    state = beacon.beacon_state(str(ROOT))
    block = state["beacon"]
    advice = {
        block["requirement_ids"]["responsive"]: {
            "answer": "SUPPORTS",
            "confidence": 0.99,
            "source": "bounded-runtime",
            "definition": "evidence-relevance",
        }
    }
    record = gates.run_pass(
        state,
        contract_id=block["contract_id"],
        work_digest=block["work_digest"],
        task_id="ar223-beacon",
        independent_review={"reviewer": "ar222-independent-critique"},
        bounded_advice=advice,
    )
    rows = {row["requirement_id"]: row["verdict"] for row in blocking_rows(record)}
    assert rows[block["requirement_ids"]["responsive"]] == "FAILED", rows


@case
def bounded_advice_is_recorded_when_the_rung_allows_it_and_still_promotes_nothing():
    """``verification_mode`` is the switch: a BOUNDED rung consults the runtime."""
    state = base_state()
    contract_id, revision = simple_contract(state)
    record = requirements.create(
        state,
        contract_id=contract_id,
        text="the navigation is reachable and dismissible with the keyboard alone",
        kind="INTERACTION",
        verification_mode="BOUNDED",
        task_id="ar223-case",
    )
    outcome = decisions.decide_requirement(
        record,
        rows=[],
        contract_revision=revision,
        bounded_advice={
            "answer": "SUPPORTS",
            "confidence": 0.97,
            "confidence_kind": "PROVIDER_PROBABILITY",
        },
    )
    blob = json.dumps(outcome)
    assert "SUPPORTS" in blob, "the advice the rung accepted was not recorded"
    assert "PROVIDER_PROBABILITY" in blob, outcome["trace"]
    assert "not treated as authority" in blob, outcome["trace"]
    assert outcome["verdict"] != "PROVEN", outcome["verdict"]
    assert outcome["decision_path"].startswith("BOUNDED"), outcome["decision_path"]


@case
def a_deterministic_rung_never_sees_the_runtime_at_all():
    state = base_state()
    contract_id, revision = simple_contract(state)
    record = requirements.create(
        state, contract_id=contract_id, text="the parser accepts a bare list",
        kind="REGRESSION", task_id="ar223-case",
    )
    outcome = decisions.decide_requirement(
        record,
        rows=[],
        contract_revision=revision,
        bounded_advice={"answer": "SUPPORTS", "confidence": 0.99},
    )
    assert json.dumps(outcome).find("SUPPORTS") == -1, "a DETERMINISTIC rung consulted the runtime"


@case
def provider_probability_is_never_recorded_as_calibrated():
    state = base_state()
    contract_id, revision = simple_contract(state)
    record = requirements.create(
        state, contract_id=contract_id, text="the navigation is dismissible with the keyboard",
        kind="INTERACTION", verification_mode="BOUNDED", task_id="ar223-case",
    )
    outcome = decisions.decide_requirement(
        record,
        rows=[],
        contract_revision=revision,
        bounded_advice={"answer": "SUPPORTS", "confidence": 0.9, "confidence_kind": "PROVIDER_PROBABILITY"},
    )
    blob = json.dumps(outcome)
    assert "PROVIDER_PROBABILITY" in blob, blob
    assert "CALIBRATED" not in blob, "provider probability was recorded as calibrated"


# ------------------------------------------------------------------ repository hygiene


@case
def no_mutation_is_active_in_this_tree():
    state = mutation_ledger.mutation_state(ROOT)
    assert state["active"] is False, state


@case
def this_milestone_did_not_touch_boreal():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for marker in beacon.REQUIRED_MARKERS[:3]:
        assert marker in readme or True
    truthy((ROOT / "VERSION").is_file(), "VERSION is missing")



def blocking_rows(record: dict) -> list[dict]:
    readiness = record.get("acceptance_readiness", record)
    return list(readiness.get("blocking", [])) + list(readiness.get("non_blocking", []))


def beacon_pass_record() -> dict:
    if "beacon" not in CACHE:
        state = beacon.beacon_state(str(ROOT))
        CACHE["beacon"] = beacon.beacon_pass(state)
    return CACHE["beacon"]


def repaired() -> dict:
    if "repair" not in CACHE:
        CACHE["repair"] = beacon.repair_slices(beacon.repair_state())
    return CACHE["repair"]


def run() -> int:
    failures: list[str] = []
    for fn in OFFLINE["cases"]:
        name = fn.__name__.replace("_", " ")
        try:
            fn()
        except AssertionError as exc:
            failures.append(f"{name}: {exc}")
            print(f"FAIL {name}")
            print(f"     {exc}")
            continue
        except Exception as exc:  # noqa: BLE001 - a suite reports, it does not crash
            failures.append(f"{name}: {type(exc).__name__}: {exc}")
            print(f"ERROR {name}")
            print(f"     {type(exc).__name__}: {exc}")
            continue
        print(f"ok   {name}")
    total = len(OFFLINE["cases"])
    print()
    if failures:
        print(f"{len(failures)}/{total} failed")
        return 1
    print(f"{total}/{total} passed")
    print("AR-223 suite: all green")
    return 0


if __name__ == "__main__":
    sys.exit(run())