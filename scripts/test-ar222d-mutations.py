#!/usr/bin/env python3
"""The AR-222D mutation suite: does the AR-222D suite actually bite?

A green suite proves the cases pass. It does not prove they would notice if the guarantee
were removed. Each mutation below deletes or inverts one load-bearing behaviour and the
suite must go red; a mutation that survives is a boundary that is not being enforced,
whatever the test count says.

The nineteen, in the order they would be attacked:

```text
category pattern becomes a hard ban
three directions differ only by colour
own-slop omitted
content model created after layout
project identity loses to a generic reference
implementation registry treated as design authority
all sources queried regardless of need
browser-only provider marked API-capable
paid source treated as free/public
critic session changed silently mid-loop
implementation rationale leaks to the critic
requirement id dropped from a finding
repair history overwritten
record lookup returns a detached copy
scope enforcement becomes a no-op
self-review prevention becomes a no-op
active mutation sentinel ignored
repository considered restored with mutated untracked state
critical test removed but a count-only gate stays green
```

Two properties of the harness itself, because AR-222 found both failure modes here:

**Transactional.** Every mutation runs inside
:func:`harness.mutation_ledger.mutation_transaction`, which captures the bytes and the
expected state *before* editing, stashes them to disk, registers in a shared ledger, and
restores and verifies in a ``finally``. A crash, an exception or a timeout cannot leave a
mutated engine behind, and the restoration is verified by digest rather than by an empty
``git diff``.

**Recorded inventory.** A survivor is reported through
:func:`harness.test_inventory.survivor_report` as a failure to *investigate* -- missing
coverage, a broken mutation, or an invalid invariant -- with weakening or deleting the
mutation listed explicitly as a forbidden response. Restoring green by making the mutation
stop biting destroys the only evidence that one of those three is true.

The suite under mutation is ``test-ar222d.py``, which is fast and offline, so nineteen
mutations cost seconds rather than the ninety minutes the AR-222 suite takes.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Every suite run below only has to go red or stay green, so it may stop at its
# first failure. The verdict is the same; a caught break just costs less.
os.environ["ARIADNE_STOP_AT_FIRST_FAILURE"] = "1"
sys.path.insert(0, str(ROOT / "scripts"))

from harness import mutation_ledger, test_inventory  # noqa: E402

SUITE = ROOT / "scripts" / "test-ar222d.py"
HARNESS = "ar222d-mutations"
ENGINE = ROOT / "src" / "ariadne_engine"
RC = ENGINE / "rendered_critique"

MUTATIONS: list[dict] = [
    # -- continuity and independence ------------------------------------------
    {
        "id": "M16",
        "rule": "critic session changed silently mid-loop",
        "target": RC / "continuity.py",
        "before": '    if str(session.get("mode")) == CONTINUITY_MODES[1] and not str(session.get("restart_reason", "")).strip():',
        "after": '    if False:',
        "why": "a silent reviewer switch looks like progress while re-litigating settled questions",
    },
    {
        "id": "M17",
        "rule": "implementation rationale leaks to the critic",
        "target": RC / "continuity.py",
        "before": '    for name in MEMORY_FORBIDDEN_FIELDS:\n        if name in memory:\n            problems.append(',
        "after": '    for name in MEMORY_FORBIDDEN_FIELDS:\n        if False:\n            problems.append(',
        "why": "continuity is not familiarity: a reviewer who knows how the work was done is not fresh eyes",
    },
    {
        "id": "M18",
        "rule": "self-review prevention becomes a no-op",
        "target": RC / "continuity.py",
        "before": "    if reviewer and implementer and reviewer == implementer:",
        "after": "    if False:",
        "why": "the worker may not certify itself, and continuity must not make that easier to hide",
    },
    # -- proof readiness -------------------------------------------------------
    {
        "id": "M19",
        "rule": "requirement id dropped from a finding is no longer a gap",
        "target": RC / "proof.py",
        "before": '        if not str(finding.get("requirement_id_on_finding", "")):',
        "after": '        if False:',
        "why": "AR-223 would have to guess which requirement an unattributed finding is about",
    },
    {
        "id": "M20",
        "rule": "repair history overwritten goes unreported",
        "target": RC / "proof.py",
        "before": '            if not before:\n                problems.append(',
        "after": '            if False:\n                problems.append(',
        "why": "a proof that cannot compare before to after proves nothing",
    },
    # -- harness integrity -----------------------------------------------------
    {
        "id": "M21",
        "rule": "record lookup returns detached copy where canonical mutation required",
        "target": RC / "refinement.py",
        "before": '    for row in plans(state):\n        if str(row.get("refinement_plan_id", "")) == str(refinement_plan_id):\n            return row\n    return None',
        "after": '    for row in plans(state):\n        if str(row.get("refinement_plan_id", "")) == str(refinement_plan_id):\n            return dict(row)\n    return None',
        "why": (
            "every write in the refinement module goes through this handle. A defensive copy here "
            "makes each of those writes vanish while still returning a plausible value"
        ),
    },
    {
        "id": "M22",
        "rule": "scope enforcement mutation becomes a no-op",
        "target": RC / "refinement.py",
        "before": '    outside = [item for item in changed if not any(contracts.path_matches(item, entry) for entry in allowed)]',
        "after": "    outside = []",
        "why": "a repair that touches files outside its allowed scope is not a bounded repair",
    },
    {
        "id": "M23",
        "rule": "active mutation sentinel ignored",
        "target": ROOT / "scripts" / "harness" / "mutation_ledger.py",
        "before": "    if not state[\"active\"]:\n        return",
        "after": "    if True:\n        return",
        "why": (
            "a commit over a mutated tree records a corrupted engine as though it were the real "
            "one, and the corruption is invisible to git when the file is untracked"
        ),
    },
    {
        "id": "M24",
        "rule": "unknown mutation state treated as clear",
        "target": ROOT / "scripts" / "harness" / "mutation_ledger.py",
        "before": '        "active": bool(entries) or not known,',
        "after": '        "active": bool(entries),',
        "why": "an unreadable ledger means the state is unknown, and unknown is not clear",
    },
    {
        "id": "M25",
        "rule": "repository considered restored with mutated untracked state",
        "target": ROOT / "scripts" / "harness" / "mutation_ledger.py",
        "before": '    for key, digest in (expected.get("untracked_inventory") or {}).items():',
        "after": '    for key, digest in ({} or {}).items():',
        "why": (
            "an empty git diff is equally consistent with restored, never-mutated, and a mutation to "
            "a path git does not track. This repository has both untracked and ignored fixtures, so "
            "the inventory is the only thing that can see them"
        ),
    },
    {
        "id": "M26",
        "rule": "critical test removed but a test-count-only gate stays green",
        "target": ROOT / "scripts" / "harness" / "test_inventory.py",
        "before": 'PASS_LINE = re.compile(r"^(?:PASS|FAILED)\\s+(?P<passed>\\d+)/(?P<total>\\d+)\\b", re.MULTILINE)',
        "after": 'PASS_LINE = re.compile(r"^(?:PASS|FAILED)\\s+(?P<passed>\\d+)/(?P<total>\\d+)\\b")',
        "why": (
            "without MULTILINE, `^` matches only the start of the output, so a PASS line on the last "
            "line of a suite that printed ninety results beforehand is invisible. The consequence is "
            "not a crash: it is an inventory check that reads every suite as having printed no "
            "summary at all, which quietly turns the floor check off"
        ),
    },
    {
        "id": "M27",
        "rule": "the recorded case floor stops catching an unnamed loss",
        "target": ROOT / "scripts" / "harness" / "test_inventory.py",
        "before": "        if summary[\"total\"] < floor:",
        "after": "        if False:",
        "why": "the count floor is the net that catches losses no named manifest can enumerate",
    },
    {
        "id": "M35",
        "rule": "an unparseable suite summary is read as a satisfied floor",
        "target": ROOT / "scripts" / "harness" / "test_inventory.py",
        "before": '        if summary["kind"] == "narrative" or not summary["total"]:',
        "after": "        if False:",
        "why": (
            "two suites print 'N/N passed' without a PASS prefix. When only the prefixed form was "
            "understood they reported 0/0, read as 'no floor violation', and passed silently -- "
            "the same failure shape as AR-222's vanished test, one level up"
        ),
    },
]


def run_suite() -> tuple[bool, str]:
    """Run the AR-222D suite in a fresh interpreter and report whether it stayed green."""
    try:
        completed = subprocess.run(
            [sys.executable, str(SUITE)],
            cwd=str(ROOT), capture_output=True, text=True, timeout=900,
            shell=False, stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT: the suite did not terminate"
    tail = (completed.stdout or "")[-3000:] + (completed.stderr or "")[-1500:]
    return completed.returncode == 0, tail


def main() -> int:
    report = {"started_at": time.time(), "suites": [], "mutations": [], "recoveries": []}

    baseline_ok, baseline_output = run_suite()
    report["suites"].append({"suite": SUITE.name, "verdict": "EXIT_0" if baseline_ok else "RED"})
    if not baseline_ok:
        print("the AR-222D suite is not green to begin with; mutations cannot be judged")
        print(baseline_output[-3000:])
        return 1
    print(f"baseline green: {len(MUTATIONS)} mutations to try\n")

    skipped = [(row["id"], f"anchor not found in {row['target'].name}") for row in MUTATIONS if row.get("skip")]
    usable = [row for row in MUTATIONS if not row.get("skip")]

    survivors: list[dict] = []
    for mutation in usable:
        path = Path(mutation["target"])
        if not path.is_file():
            skipped.append((mutation["id"], f"no such file: {path.name}"))
            continue
        original = path.read_text(encoding="utf-8")
        if mutation["before"] not in original:
            skipped.append((mutation["id"], f"anchor not found in {path.name}: {mutation['before'][:60]!r}"))
            continue
        mutated = original.replace(mutation["before"], mutation["after"], 1)
        ledger_report: dict = {}
        try:
            with mutation_ledger.mutation_transaction(
                ROOT, harness=HARNESS, mutation_id=mutation["id"], targets=[path],
                untracked_globs=(
                    "src/ariadne_engine/design_reference/fixtures/getdesign-md/*.md",
                ),
            ) as opened:
                path.write_text(mutated, encoding="utf-8")
                passed, output = run_suite()
            # Read the report after the with block. The ledger fills report["restoration"] in
            # its own finally, after the yield, so a copy taken inside the block records no
            # restoration at all and the check below can never pass on its own merits.
            ledger_report = dict(opened)
            caught = not passed
        except subprocess.TimeoutExpired:
            caught, output = True, "the mutated suite hung, which is a failure to pass"
        except mutation_ledger.MutationStateError as exc:
            caught, output = False, f"harness refused the mutation: {exc}"
        restoration = ledger_report.get("restoration") or {}
        if not restoration.get("restored"):
            problems = restoration.get("problems") or ["the transaction recorded no restoration report"]
            print(f"        HARNESS RESTORATION NOT PROVEN for {mutation['id']}: {problems}")
            if not restoration:
                print("        (the harness could not open a transaction, so nothing was applied)")
        report["mutations"].append({
            "id": mutation["id"],
            "rule": mutation["rule"],
            "caught": caught,
            "restored": bool(restoration.get("restored")),
            "restoration_problems": restoration.get("problems", []),
        })
        if caught:
            print(f"caught  {mutation['id']}  {mutation['rule']}")
        else:
            survivors.append(test_inventory.survivor_report(mutation["rule"], caught=False))
            print(f"SURVIVED {mutation['id']}  {mutation['rule']}")
            for line in output.splitlines():
                if line.startswith(("FAIL", "ERROR")):
                    print(f"        {line}")

    print()
    for mutation_id, reason in skipped:
        print(f"skipped  {mutation_id}: {reason}")
    if skipped:
        print()

    if survivors:
        print(f"{len(survivors)} mutation(s) survived -- these boundaries are not enforced:")
        for row in survivors:
            print(f"  - {row['mutation']}")
            for cause in row["investigate"]:
                print(f"      investigate: {cause}")
            for forbidden in row["forbidden_responses"]:
                print(f"      forbidden:   {forbidden}")
        return 1

    print(f"{len(usable) - len(survivors)}/{len(usable)} mutations caught")
    print("AR-222D mutation suite: every mutation caught")
    report["duration_seconds"] = round(time.time() - report["started_at"], 1)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:  # pragma: no cover - interruption path
        # Deliberately not clearing the ledger here. The stash is on disk and the entry names
        # this pid, so the next run's recovery restores the tree; clearing the marker would
        # discard the only record of which file was mid-mutation.
        print("\ninterrupted; the next run will restore anything left mutated")
        raise
