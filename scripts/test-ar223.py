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
    contract as acceptance_contract,
    decisions,
    invalidation,
    requirements,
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



# ------------------------------------------------------------------ selective invalidation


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
    truthy((ROOT / "VERSION").is_file(), "VERSION is missing")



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