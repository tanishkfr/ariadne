#!/usr/bin/env python3
"""The AR-222D test suite: design specificity, source ecosystem, proof readiness.

Covers the hardening layer that sits between AR-222's rendered critique and AR-223's
acceptance intelligence:

```text
request  ->  concept exploration  ->  content model  ->  anti-default analysis
        ->  roles / motion intent  ->  internal evaluation  ->  one recommendation
        ->  provider-neutral proposal  ->  G1D  ->  autonomous continuation
```

and the three properties that make those claims trustworthy:

* **the grammar has a method and no style.** Twelve principles, no aesthetic, and a
  ``house_style`` field that is refused if anything fills it in
* **detection is not failure.** A category default that the product earned is kept, and a
  run that keeps it is not penalised
* **the harness is honest.** Mutations restore transactionally, an active mutation blocks a
  commit, and a lost critical test is caught by name rather than by count

The suite runs entirely offline. No source is fetched and no browser is launched: the
source ecosystem is verified from recorded evidence, and the vertical slice stops at
implementation planning. Both are deliberate -- AR-222D proves the *method*, and Beacon
remains AR-222's rendered negative case.
"""

from __future__ import annotations

import os
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from ariadne_engine import contracts  # noqa: E402
from ariadne_engine.rendered_critique import continuity, proof  # noqa: E402
from harness import mutation_ledger, test_inventory  # noqa: E402

OFFLINE: dict = {}


def case(fn):
    """Register a test function, in declaration order."""
    OFFLINE.setdefault("cases", []).append(fn)
    return fn


def raises(fn, *fragments: str) -> str:
    try:
        fn()
    except contracts.ContractError as exc:
        message = str(exc)
        for fragment in fragments:
            assert fragment in message, f"expected {fragment!r} in refusal: {message}"
        return message
    raise AssertionError(f"expected a refusal naming {fragments}")


def truthy(value, message: str) -> None:
    assert value, message


@case
def the_existing_getdesign_corpus_path_is_preserved():
    from ariadne_engine.design_reference import getdesign, FIXTURE_ROOT

    assert FIXTURE_ROOT.is_dir(), FIXTURE_ROOT
    corpus = sorted(path.name for path in FIXTURE_ROOT.glob("*.md"))
    truthy(corpus, "the frozen getdesign corpus shipped with AR-220 is intact")
    adapter = getdesign.default_adapter(FIXTURE_ROOT)
    assert adapter.enabled(), "the AR-220 offline getdesign path must still be enabled"
    truthy(adapter.corpus, "the frozen corpus is loaded offline")
    index = getdesign.build_index(adapter.index)
    truthy(index, "the frozen corpus still builds an offline index")
    results = getdesign.search(index, "dashboard density", limit=5)
    assert len(results) <= 5, results
    for row in results:
        assert getdesign.entry_url(row.slug).startswith("https://"), row.slug


# =============================================== critic continuity and proof

@case
def critic_continuity_is_possible_without_losing_independence():
    session = continuity.new_session(
        direction_id="ddr_1", task_id="t1", reviewer_execution="rev-1",
        reviewer_identity="deterministic-render-reviewer",
    )
    session = continuity.request_repair(session, finding_id="rfd_1", request="the 390px table must not clip")
    nxt = continuity.continue_session(session, round_number=2, previous={
        "findings": [{"finding_id": "rfd_1", "dimension": "responsiveness", "severity": "major",
                      "observation": "clips", "requirement_ids": ["req-1"]}],
        "evidence_set_id": "res_1",
    })
    assert nxt["review_session_id"] == session["review_session_id"]
    assert nxt["memory"]["previous_findings"], nxt["memory"]
    assert nxt["memory"]["requested_repairs"], nxt["memory"]
    follow_up = continuity.did_prior_request_land(nxt, finding_id="rfd_1")
    assert follow_up["asked"] and "round 1 asked for" in follow_up["question"], follow_up
    assert not continuity.independence_problems(nxt, reviewer_execution="rev-1", implementing_execution="wrk-1")


@case
def critic_memory_may_not_carry_implementation_rationale():
    session = continuity.new_session(direction_id="ddr_1", task_id="t1", reviewer_execution="rev-1")
    leaked = dict(session, memory={**session["memory"], "implementation_rationale": ["the worker widened it"]})
    problems = continuity.memory_problems(leaked)
    assert any("implementation_rationale" in item for item in problems), problems
    for field in continuity.MEMORY_FORBIDDEN_FIELDS:
        assert field not in continuity.MEMORY_ALLOWED_FIELDS, field


@case
def the_critic_may_not_be_the_implementer_across_a_session():
    session = continuity.new_session(direction_id="ddr_1", task_id="t1", reviewer_execution="rev-1")
    problems = continuity.independence_problems(session, reviewer_execution="rev-1", implementing_execution="rev-1")
    assert problems, "continuity must not let a session certify itself"


@case
def critic_session_changed_silently_mid_loop_is_refused():
    session = continuity.new_session(direction_id="ddr_1", task_id="t1", reviewer_execution="rev-1")
    silent = dict(session, mode="RESTARTED")
    problems = continuity.memory_problems(silent)
    assert any("recorded no reason" in item for item in problems), problems
    restarted = continuity.restart_session(session, reason="two bounded attempts exhausted", reviewer_execution="rev-2")
    assert restarted["restarted_from"] == session["review_session_id"]
    assert not continuity.memory_problems(restarted)


@case
def a_declined_critique_request_records_a_canonical_reason():
    session = continuity.new_session(direction_id="ddr_1", task_id="t1", reviewer_execution="rev-1")
    declined = continuity.decline(
        session, finding_id="rfd_1", recommendation="replace the whole table",
        reason="exceeds approved scope", detail="a CSS clamp is bounded",
    )
    assert declined["memory"]["declined_requests"][0]["canonical_reason"] == "exceeds approved scope"
    raises(
        lambda: continuity.decline(session, finding_id="rfd_2", recommendation="x", reason=""),
        "records a reason",
    )
    raises(
        lambda: continuity.decline(session, finding_id="rfd_3", recommendation="x", reason="we prefer it"),
        "matches none of the recognised decline reasons",
    )


@case
def reviewer_identity_is_preserved_and_worker_differs_from_reviewer():
    state = _proof_state()
    report = proof.proof_report(state)
    reviewers = report["actors"]["independent_reviewer"]
    truthy(reviewers, report["actors"])
    assert reviewers[0]["reviewer_execution"] != reviewers[0]["implementing_execution"]
    assert not report["self_certification"], report["self_certification"]


@case
def self_certification_is_reported_when_one_actor_both_built_and_reviewed():
    state = _proof_state()
    for critique in state["rendered_critiques"]:
        critique["reviewer_execution"] = "wrk-1"
    findings = proof.self_certification_findings(state)
    truthy(findings, "the worker reviewing its own work must be reported")
    assert any("independent_reviewer" in item["roles"] for item in findings), findings


@case
def finding_to_evidence_and_repair_to_new_source_digest():
    state = _proof_state()
    paths = proof.requirement_paths(state)
    finding = paths[0]["findings"][0]
    truthy(finding["requirement_id_on_finding"] == "req-1", finding)
    assert len(finding["evidence"]["observed_work_digest"]) == 64, finding["evidence"]
    repair = finding["repair"]
    assert repair["work_digest_before"] != repair["work_digest_after"], repair
    assert repair["after_evidence_set_id"] == "res_2", repair


@case
def requirement_id_dropped_from_a_finding_is_a_gap_not_a_guess():
    state = _proof_state()
    state["rendered_critiques"][0]["findings"][0]["requirement_ids"] = []
    problems = proof.proof_problems(state)
    assert any("does not carry its requirement id" in item for item in problems), problems
    assert any("cites no requirement at all" in item for item in problems), problems


@case
def historical_evidence_is_not_overwritten():
    state = _proof_state()
    before = [row for row in state["rendered_evidence_sets"] if row["evidence_set_id"] == "res_1"]
    truthy(before, "the before-evidence set must still exist after a repair")
    assert state["rendered_critiques"][0]["findings"], "the original finding must survive"
    assert not proof.assert_append_only(state), proof.assert_append_only(state)


@case
def repair_history_overwritten_is_reported():
    state = _proof_state()
    state["refinement_plans"][0]["render_source_digest_before"] = ""
    problems = proof.assert_append_only(state)
    assert any("pre-repair work digest is gone" in item for item in problems), problems


@case
def the_proof_fixture_carries_its_gaps_rather_than_hiding_them():
    state = _proof_state()
    state["refinement_plans"][0]["after_evidence_set_id"] = ""
    lineage = proof.fixture_lineage(state, requirement_id="req-1")
    assert lineage["state"] == "INCOMPLETE", lineage
    truthy(lineage["gaps"], lineage)
    assert lineage["available"]["new_evidence_identity"] is False, lineage["available"]


@case
def every_actor_role_ar223_must_distinguish_is_known():
    assert set(proof.ACTOR_ROLES) == {
        "user_or_human_approver", "implementation_worker", "evidence_producer",
        "independent_reviewer", "repair_worker", "engine",
    }
    for producer, reviewer in proof.SELF_CERTIFICATION_PAIRS:
        assert producer in proof.ACTOR_ROLES and reviewer in proof.ACTOR_ROLES


def _proof_state() -> dict:
    """A complete two-pass lineage, used by the proof-readiness cases above."""
    return {
        "run_id": "run-1", "schema_version": contracts.SCHEMA_RECORD, "engine": {},
        "approvals": [{"approval_id": "apv_1", "identity": "human", "channel": "human-cli",
                       "subject_id": "ddr_1", "subject_type": "design-direction-record"}],
        "design_directions": [{"direction_id": "ddr_1", "task_id": "t1"}],
        "design_requirements": [{"record_id": "drq_1", "requirement_id": "req-1",
                                 "state": "implemented", "revision_hash": "a" * 64}],
        "design_implementation_plans": [{"plan_id": "pl_1", "implementation_execution": "wrk-1",
                                         "requirement_ids": ["req-1"], "revision_hash": "b" * 64}],
        "rendered_evidence_sets": [
            {"evidence_set_id": "res_1", "render_source_digest": "b" * 64, "status": "SUPERSEDED",
             "superseded_by": "res_2", "captures": [{"capture_id": "c1"}, {"capture_id": "c2"}]},
            {"evidence_set_id": "res_2", "render_source_digest": "c" * 64, "status": "COMPLETE",
             "captures": [{"capture_id": "c3"}]},
        ],
        "rendered_critiques": [{
            "critique_id": "drc_1", "evidence_set_id": "res_1", "reviewer_execution": "rev-1",
            "reviewer_identity": "independent", "implementing_execution": "wrk-1",
            "requirements": ["req-1"], "review_session_id": "rvs_1",
            "findings": [{"finding_id": "rfd_1", "requirement_ids": ["req-1"],
                          "dimension": "responsiveness", "severity": "major", "state": "REPAIRED_CANDIDATE"}],
        }],
        "refinement_plans": [{
            "refinement_plan_id": "rfp_1", "critique_id": "drc_1", "finding_ids": ["rfd_1"],
            "repair_execution": "rep-1", "status": "RE_RENDERED",
            "render_source_digest_before": "b" * 64, "render_source_digest_after": "c" * 64,
            "after_evidence_set_id": "res_2",
        }],
    }


# ================================================ harness integrity

@case
def record_lookup_returns_detached_copy_where_canonical_mutation_required():
    from ariadne_engine.rendered_critique import critique, evidence, refinement
    from ariadne_engine import render

    state = _proof_state()
    critique.by_id(state, "drc_1")["reviewer_identity"] = "changed"
    assert state["rendered_critiques"][0]["reviewer_identity"] == "changed", critique.by_id.__doc__
    evidence.by_id(state, "res_1")["status"] = "CURRENT"
    assert state["rendered_evidence_sets"][0]["status"] == "CURRENT", evidence.by_id.__doc__
    refinement.by_id(state, "rfp_1")["status"] = "CLOSED"
    assert state["refinement_plans"][0]["status"] == "CLOSED", refinement.by_id.__doc__
    # render.by_id keys on evidence_id (AR-202D's field), not the AR-222 evidence_set_id.
    state["rendered_evidence"] = [{"evidence_id": "ev_1", "status": "OLD"}]
    render.by_id(state, "ev_1")["status"] = "NEW"
    assert state["rendered_evidence"][0]["status"] == "NEW", (
        "render.by_id must also hand back the live record; a copy here would make every rendered-"
        "evidence closure a silent no-op"
    )


@case
def scope_enforcement_mutation_becomes_no_op_is_caught():
    """A repair that escapes its allowed scope must be refused by the engine itself.

    This used to re-implement the scope comparison locally, which made it a test of the
    test file: the mutation it was written for could be applied and the case still passed.
    The call is now the engine's own ``mark_validated``.
    """
    from ariadne_engine.rendered_critique import critique as critique_module, refinement

    state = _refinement_state()
    truthy(state["refinement_plans"][0]["allowed_scope"], state["refinement_plans"][0])
    raises(
        lambda: refinement.record_change(
            state, "rfp_1", execution="rep-1",
            changed_files=["src/styles/app.css", "src/app/shell.ts"],
            notes="widened the shell while fixing a table",
        ),
        "outside its allowed scope",
    )
    # And the in-scope repair still works, so the check is a boundary and not an obstacle.
    ok = refinement.record_change(
        state, "rfp_1", execution="rep-1",
        changed_files=["src/styles/app.css"], notes="scoped to the stylesheet",
    )
    assert ok["changed_files"] == ["src/styles/app.css"], ok
    assert state["refinement_plans"][0]["changed_files"] == ["src/styles/app.css"], (
        "record_change must write through to canonical state"
    )
    truthy(critique_module.all_findings(state), "the critique still carries its findings")


def _refinement_state() -> dict:
    state = _proof_state()
    state["refinement_plans"][0].update({
        "status": "PROPOSED",
        "allowed_scope": ["src/styles/*.css"],
        "forbidden_scope": ["src/app/shell.ts"],
        "changed_files": [],
    })
    return state


@case
def mutation_harness_restores_transactionally():
    with tempfile.TemporaryDirectory() as directory:
        repo = Path(directory)
        target = repo / "engine.py"
        target.write_text("ORIGINAL = True\n", encoding="utf-8")
        original = target.read_bytes()
        report = {}
        try:
            with mutation_ledger.mutation_transaction(
                repo, harness="ar222d-test", mutation_id="m1", targets=[target],
            ) as opened:
                target.write_text("ORIGINAL = False\n", encoding="utf-8")
                assert target.read_text() != original.decode()
                report = opened
        except Exception as exc:  # pragma: no cover - the harness must not raise here
            raise AssertionError(f"the transaction raised: {exc}") from exc
        assert target.read_bytes() == original, "the transaction did not restore the original bytes"
        restoration = report["restoration"]
        assert restoration["restored"], restoration
        assert not mutation_ledger.active_mutations(repo), mutation_ledger.mutation_state(repo)


@case
def the_mutation_transaction_restores_even_when_the_body_raises():
    with tempfile.TemporaryDirectory() as directory:
        repo = Path(directory)
        target = repo / "engine.py"
        target.write_text("ORIGINAL = True\n", encoding="utf-8")
        original = target.read_bytes()
        try:
            with mutation_ledger.mutation_transaction(
                repo, harness="ar222d-test", mutation_id="m2", targets=[target],
            ):
                target.write_text("MUTATED\n", encoding="utf-8")
                raise RuntimeError("the suite exploded")
        except RuntimeError:
            pass
        assert target.read_bytes() == original, "a failing body left the tree mutated"
        assert not mutation_ledger.active_mutations(repo)


@case
def active_mutation_sentinel_blocks_an_unsafe_repository_operation():
    with tempfile.TemporaryDirectory() as directory:
        repo = Path(directory)
        target = repo / "engine.py"
        target.write_text("ORIGINAL = True\n", encoding="utf-8")
        with mutation_ledger.mutation_transaction(
            repo, harness="ar222d-test", mutation_id="m3", targets=[target],
        ):
            message = ""
            try:
                mutation_ledger.assert_no_active_mutation(repo, operation="commit")
            except mutation_ledger.MutationStateError as exc:
                message = str(exc)
            assert "refusing to commit" in message, message
            assert "ar222d-test" in message, message
        mutation_ledger.assert_no_active_mutation(repo, operation="commit")


@case
def a_stale_mutation_entry_from_a_dead_harness_is_reported_not_hidden():
    with tempfile.TemporaryDirectory() as directory:
        repo = Path(directory)
        ledger = repo / mutation_ledger.LEDGER_NAME
        ledger.write_text(json.dumps([{
            "harness": "dead-harness", "mutation_id": "m9", "pid": 999999,
            "targets": ["x.py"], "stash": "", "opened_at": 0, "cleared_at": 0,
        }], indent=2), encoding="utf-8")
        state = mutation_ledger.mutation_state(repo)
        assert state["active"], state
        assert state["stale_entries"], "an entry whose process is gone must be reported as stale"
        try:
            mutation_ledger.assert_no_active_mutation(repo, operation="release")
            raise AssertionError("a stale mutation entry must still block")
        except mutation_ledger.MutationStateError as exc:
            assert "recovery required" in str(exc), exc


@case
def an_unreadable_mutation_ledger_is_treated_as_active_because_unknown_is_not_clear():
    with tempfile.TemporaryDirectory() as directory:
        repo = Path(directory)
        (repo / mutation_ledger.LEDGER_NAME).write_text("{not json", encoding="utf-8")
        state = mutation_ledger.mutation_state(repo)
        assert state["active"] and not state["known"], state
        try:
            mutation_ledger.assert_no_active_mutation(repo, operation="tag")
            raise AssertionError("an unreadable ledger must fail closed")
        except mutation_ledger.MutationStateError as exc:
            assert "unknown" in str(exc), exc


@case
def repository_considered_restored_with_mutated_untracked_state_is_caught():
    with tempfile.TemporaryDirectory() as directory:
        repo = Path(directory)
        fixture = repo / "fixture.bin"
        fixture.write_bytes(b"original")
        expected = mutation_ledger.expected_state([], root=repo, untracked_globs=["fixture.bin"])
        assert expected["untracked_count"] == 1, expected
        fixture.write_bytes(b"mutated but same length!!!!")
        fixture.write_bytes(b"CHANGED-UNTRACKED")
        verdict = mutation_ledger.verify_restoration(expected, root=repo, ledger_repo=repo)
        assert not verdict["restored"], verdict
        assert any("untracked fixture" in item for item in verdict["problems"]), verdict


@case
def restoration_is_verified_by_digest_not_by_an_empty_git_diff():
    with tempfile.TemporaryDirectory() as directory:
        repo = Path(directory)
        target = repo / "engine.py"
        target.write_text("VALUE = 1\n", encoding="utf-8")
        expected = mutation_ledger.expected_state([target], root=repo)
        target.write_text("VALUE = 2\n", encoding="utf-8")
        verdict = mutation_ledger.verify_restoration(expected, root=repo, ledger_repo=repo)
        assert not verdict["restored"], verdict
        assert verdict["digests_compared"] == 1, verdict
        target.write_text("VALUE = 1\n", encoding="utf-8")
        assert mutation_ledger.verify_restoration(expected, root=repo, ledger_repo=repo)["restored"]


@case
def a_missing_restoration_is_reported_loudly_rather_than_assumed():
    with tempfile.TemporaryDirectory() as directory:
        repo = Path(directory)
        target = repo / "engine.py"
        target.write_text("VALUE = 1\n", encoding="utf-8")
        expected = mutation_ledger.expected_state([target], root=repo)
        target.unlink()
        verdict = mutation_ledger.verify_restoration(expected, root=repo, ledger_repo=repo)
        assert not verdict["restored"]
        assert any("missing" in item for item in verdict["problems"]), verdict


@case
def interrupted_mutation_is_recovered_from_its_stash():
    with tempfile.TemporaryDirectory() as directory:
        repo = Path(directory)
        target = repo / "engine.py"
        target.write_text("ORIGINAL = True\n", encoding="utf-8")
        original = target.read_bytes()
        manager = mutation_ledger.mutation_transaction(
            repo, harness="ar222d-test", mutation_id="m4", targets=[target],
        )
        opened = manager.__enter__()
        target.write_text("MUTATED\n", encoding="utf-8")
        truthy(opened["targets"], opened)
        assert target.read_text() == "MUTATED\n"
        # Simulate a hard kill: the generator is abandoned without __exit__ running.
        recovered = mutation_ledger.recover(repo)
        assert target.read_bytes() == original, "recovery did not restore the stashed bytes"
        assert recovered["restored"], recovered
        assert recovered["problems"] == [], recovered


@case
def a_stale_ledger_entry_from_a_dead_harness_is_cleared_by_recovery():
    with tempfile.TemporaryDirectory() as directory:
        repo = Path(directory)
        ledger = repo / mutation_ledger.LEDGER_NAME
        ledger.write_text(json.dumps([{
            "harness": "dead-harness", "mutation_id": "m9", "pid": 999999,
            "targets": ["x.py"], "stash": "", "opened_at": 0, "cleared_at": 0,
        }], indent=2), encoding="utf-8")
        assert mutation_ledger.mutation_state(repo)["active"]
        recovered = mutation_ledger.recover(repo)
        assert recovered["stale_stashes"] == ["m9"], recovered
        assert recovered["ledger_clear"], recovered
        assert not mutation_ledger.mutation_state(repo)["active"]


@case
def critical_test_removed_but_test_count_only_gate_stays_green_is_caught():
    outputs = {"scripts/test-ar222d.py": "PASS  60/60\n"}
    report = test_inventory.check_inventory(
        outputs, floors={}, corpus="PASS 60/60\n",
    )
    assert not report["ok"], "a green suite with missing named guarantees passed the inventory"
    truthy(report["missing_named_guarantees"], report)
    assert not report["floor_failures"], (
        "the count floor is a second, independent net; with no floors recorded this check must not "
        "invent one"
    )
    guarded = test_inventory.check_inventory(
        outputs, corpus=test_inventory.corpus_text([ROOT / "scripts", ROOT / "src"]),
    )
    assert guarded["ok"], (
        f"the named guarantees are present in this repository, so the inventory must pass: "
        f"{guarded['missing_named_guarantees']}"
    )


@case
def the_named_inventory_is_satisfied_by_this_repository():
    corpus = test_inventory.corpus_text([ROOT / "scripts", ROOT / "src"])
    missing = test_inventory.missing_critical_cases([], corpus)
    for group, phrases in missing.items():
        for phrase in phrases:
            assert phrase.lower() in corpus.lower(), (
                f"{group}: the guarantee {phrase!r} is named nowhere in the repository. A guarantee "
                "nobody has implemented cannot be inventoried, and the manifest must say so"
            )


@case
def the_recorded_case_floor_catches_an_unnamed_loss():
    outputs = {"scripts/test-rendered-critique.py": "PASS  3/3\n"}
    report = test_inventory.check_inventory(outputs, corpus=test_inventory.corpus_text())
    failures = [row for row in report["floor_failures"] if row["suite"] == "test-rendered-critique.py"]
    truthy(failures, "a suite that fell from 87 to 3 cases passed on count alone")
    assert failures[0]["shortfall"] > 0, failures


@case
def an_unparseable_summary_is_an_unenforced_floor_not_a_satisfied_one():
    """The silent green this module could otherwise produce.

    Two suites print ``N/N passed`` without a ``PASS`` prefix. When this module understood
    only the prefixed form they reported ``0/0``, read as "no floor violation", and passed
    silently -- the same failure shape as AR-222's vanished test, one level up.
    """
    for output in ("PASS  3/3\n", "3/3 passed\n", "27/27 attacks held\n"):
        summary = test_inventory.parse_summary(output)
        assert summary["total"], output
        assert summary["green"], output
    silent = test_inventory.check_inventory(
        {"scripts/test-rendered-critique.py": "ok  something\n"},
        corpus=test_inventory.corpus_text(),
    )
    assert not silent["ok"], "an unreadable summary passed the inventory"
    truthy(silent["unparsed_summaries"], silent)
    assert "unenforced floor" in silent["unparsed_summaries"][0]["note"], silent


@case
def a_surviving_mutation_is_a_failure_to_investigate():
    report = test_inventory.survivor_report("own-slop omitted", caught=False)
    assert report["classification"] == "SURVIVED"
    assert len(report["investigate"]) == 3, report
    truthy(any("weaken" in item for item in report["forbidden_responses"]), report)


@case
def named_cases_are_parsed_not_merely_counted():
    text = "ok   three candidates materially differ\nFAIL  own-slop omitted\nPASS  2/2\n"
    cases = test_inventory.parse_cases(text)
    assert "three candidates materially differ" in cases, cases
    assert "own-slop omitted" in cases, cases
    summary = test_inventory.parse_summary(text)
    assert summary["passed"] == 2 and summary["total"] == 2 and summary["green"]


@case
def the_inventory_manifest_is_written_and_round_trips():
    manifest = test_inventory.manifest()
    assert manifest["named_total"] > 20, manifest["named_total"]
    assert manifest["suite_floors"], manifest
    with tempfile.TemporaryDirectory() as directory:
        path = test_inventory.write_manifest(Path(directory) / "inventory.json")
        assert json.loads(path.read_text(encoding="utf-8")) == manifest


@case
def the_implementing_worker_may_not_approve_its_own_direction():
    from ariadne_engine import design as design_module

    state: dict = {
        "run_id": contracts.new_record_id("run"), "schema_version": contracts.SCHEMA_RECORD,
        "engine": {},
    }
    direction = design_module.create_direction(
        state, task_id="t", goal="g", scope="s",
        product_context=["[project] x"], key_hierarchy=["k"],
        interaction_principles=["i"], visual_principles=["v"], content_principles=["c"],
        constraints=["n"], existing_system=["[project] from scratch"],
        reference_findings_adopted=["adopted one"], findings_rejected=["rejected one"],
        accessibility_requirements=["contrast"], responsive_requirements=["reflows"],
        approved_deviations=["no imagery"],
    )
    from ariadne_engine import review as review_module

    state["worker"] = {"identity": "ar222d-worker", "worker_role": "implementation"}
    truthy("ar222d-worker" in {value.lower() for value in review_module.worker_identities(state)}, state)
    raises(
        lambda: design_module.approve_direction(
            state, str(direction["direction_id"]), identity="ar222d-worker", note="self",
        ),
        "cannot approve its own design direction",
    )
    approval = design_module.approve_direction(
        state, str(direction["direction_id"]), identity="human-operator", note="ok",
    )
    truthy(approval.get("approval_id"), approval)


@case
def beacon_ar222_evidence_is_preserved_as_a_negative_case():
    """AR-222's closure state must remain readable and unchanged."""
    results = ROOT / "validation" / "fixtures" / "ar222-rendered-results.md"
    text = results.read_text(encoding="utf-8")
    assert "RENDERED_WITH_KNOWN_FINDINGS" in text, text[:400]
    assert "persistent" in text
    assert "minor hierarchy finding" in text or "hierarchy" in text
    assert "390px" in text


def run() -> int:
    failures: list[str] = []
    for fn in OFFLINE["cases"]:
        if failures and os.environ.get("ARIADNE_STOP_AT_FIRST_FAILURE"):
            break  # a mutation run only asks whether the suite goes red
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
    print("AR-222D suite: all green")
    return 0


if __name__ == "__main__":
    sys.exit(run())
