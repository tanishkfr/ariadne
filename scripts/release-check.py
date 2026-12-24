#!/usr/bin/env python3
"""AR-205 release gate: one local command that decides whether the candidate ships.

Usage:
    python scripts/release-check.py                    # full gate against the working tree
    python scripts/release-check.py --allow-dirty      # development run (clean-tree check becomes OBSERVED)
    python scripts/release-check.py --dist dist        # also verify locally built artifacts
    python scripts/release-check.py --skip-benchmarks  # skip the release benchmark subset
    python scripts/release-check.py --json             # machine-readable result

Statuses are the AR-205 readiness vocabulary and are never silently upgraded:

    PASS             the check ran and satisfied its expectation
    FAIL             the check ran and found a problem (the gate exits 1)
    OBSERVED         the check ran but this run does not judge it (for example a dirty development tree)
    DECLARED_SKIP    this repository explicitly declares the check not executable here
    NOT_EXECUTED     the check could not run in this environment (for example no pip/venv)
    BLOCKED          the check could not run because an earlier dependency failed

Nothing is published, installed globally, or sent anywhere.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from ariadne_engine import release  # noqa: E402

STATUSES = ("PASS", "FAIL", "OBSERVED", "DECLARED_SKIP", "NOT_EXECUTED", "BLOCKED")


def run(argv: list[str], *, timeout: int = 1800) -> subprocess.CompletedProcess:
    return subprocess.run(argv, cwd=str(ROOT), capture_output=True, text=True, timeout=timeout)


def tail(text: str, lines: int = 4) -> str:
    rows = [row for row in (text or "").splitlines() if row.strip()]
    return " | ".join(rows[-lines:]) if rows else "(no output)"


def python_script(name: str) -> list[str]:
    return [sys.executable, str(ROOT / "scripts" / name)]


def check_tree(*, allow_dirty: bool) -> dict:
    result = run(["git", "status", "--porcelain"])
    entries = [row for row in result.stdout.splitlines() if row.strip()]
    if result.returncode != 0:
        return {"status": "FAIL", "detail": tail(result.stderr) or "git status failed"}
    if entries:
        if allow_dirty:
            return {"status": "OBSERVED", "detail": f"{len(entries)} uncommitted entries (development run)"}
        return {"status": "FAIL", "detail": f"{len(entries)} uncommitted entries"}
    return {"status": "PASS", "detail": "clean worktree"}


def check_versions() -> dict:
    problems = release.version_problems(ROOT)
    return {
        "status": "FAIL" if problems else "PASS",
        "detail": "; ".join(problems) if problems else f"all surfaces name {release.version(ROOT)}",
    }


def check_public_api() -> dict:
    problems = release.public_surface_problems()
    if problems:
        return {"status": "FAIL", "detail": "; ".join(problems)}
    module = __import__("ariadne_engine.public", fromlist=["describe_public_api"])
    description = module.describe_public_api()
    return {
        "status": "PASS",
        "detail": f"{len(description['stable_v2'])} stable, {len(description['provisional'])} provisional",
    }


def check_private_material() -> dict:
    result = run(python_script("build-release.py") + ["--self-test"])
    if result.returncode == 0 and "PASS" in result.stdout:
        return {"status": "PASS", "detail": tail(result.stdout, 2)}
    return {"status": "FAIL", "detail": tail(result.stdout + result.stderr, 4)}


def check_repository_contract() -> dict:
    result = run(python_script("check.py"))
    return {
        "status": "PASS" if result.returncode == 0 else "FAIL",
        "detail": tail(result.stdout, 2),
    }


def check_release_suite() -> dict:
    result = run(python_script("test-release.py"))
    return {
        "status": "PASS" if result.returncode == 0 else "FAIL",
        "detail": tail(result.stdout, 2),
    }


def check_distribution_lifecycle() -> dict:
    result = run(python_script("test-distribution.py"))
    return {
        "status": "PASS" if result.returncode == 0 else "FAIL",
        "detail": tail(result.stdout, 2),
    }


def check_engine_suites() -> dict:
    """The engine's own functional suites, run in full.

    These were maintainer-run only through 2.0, which meant a 2.0 release could be
    declared green on a tree whose engine core had never been executed. A gate that
    does not run the engine cannot honestly say the engine works. Both suites restore
    the source tree to its committed bytes afterwards, so running them leaves no trace.
    """
    detail = []
    for name, script, timeout in (
        ("engine core", "test-engine-core.py", 1800),
        ("decision runtime", "test-decision-runtime.py", 1800),
        ("decision mutations", "test-decision-mutations.py", 1800),
        ("runtime mutations", "test-decision-runtime-mutations.py", 1800),
        # AR-2.3A/2.3B/2.3C: universal entry, task execution, and the external
        # skill / project memory / T1 rendered-acceptance capabilities. The live
        # cases inside them record honest skips when a browser or harness is
        # absent, so the suites themselves always execute here.
        ("universal entry (2.3A)", "test-ar225.py", 1800),
        ("task execution (2.3B)", "test-ar23b.py", 3600),
        ("2.3C capabilities", "test-ar23c.py", 3600),
        ("revision binding (2.3D)", "test-ar23d.py", 1800),
        # 2.4 is the release this gate is deciding. Its own suites and mutation
        # harnesses have to run here, or a green gate would say nothing about
        # the safeguards the release adds. The mutation harnesses restore the
        # tree transactionally and verify restoration by digest; they run after
        # the functional suite that owns each boundary.
        ("2.4A execution reliability", "test-ar24a.py", 3600),
        ("2.4A adapter conformance", "test-ar24a-adapters.py", 1800),
        ("2.4A lifecycle mutations", "test-ar24a-mutations.py", 7200),
        ("2.4B intelligence and efficiency", "test-ar24b.py", 1800),
        ("2.4B intelligence mutations", "test-ar24b-mutations.py", 3600),
        ("2.4C design, proof and host", "test-ar24c.py", 1800),
        ("2.4C design/proof/host mutations", "test-ar24c-mutations.py", 3600),
        # AR-221 grounded design execution. The suite runs the real vertical slice -
        # a real tsc, a real build, a real test suite on a real fixture - so it is
        # slower than the others and gets a longer allowance rather than being
        # excluded from the gate. The mutation suite re-runs it 25 times.
        ("design reference", "test-design-reference.py", 1800),
        ("design reference mutations", "test-design-reference-mutations.py", 1800),
        ("grounded design execution", "test-design-execution.py", 3600),
        ("grounded design execution mutations", "test-design-execution-mutations.py", 7200),
        ("grounded design execution adversarial", "test-design-execution-adversarial.py", 3600),
        # AR-222 rendered design critique. These launch a real browser, so they are by
        # far the slowest suites in the gate and get the longest allowances. The mutation
        # suite re-runs the whole suite once per mutation -- 40 times -- which is why its
        # budget is the largest here. Excluding them would leave the rendered-evidence
        # chain untested in the one place that runs on every release.
        ("rendered design critique", "test-rendered-critique.py", 3600),
        ("rendered design critique mutations", "test-rendered-critique-mutations.py", 21600),
        ("rendered design critique adversarial", "test-rendered-critique-adversarial.py", 3600),
    ):
        result = run(python_script(script), timeout=timeout)
        if result.returncode != 0:
            return {
                "status": "FAIL",
                "detail": f"{name} failed: {tail(result.stdout + result.stderr, 4)}",
            }
        # Prefer a suite's own `PASS ` line. Fall back to its last non-empty line,
        # because several suites end with a sentence rather than that prefix - and a
        # gate that reports "engine suites PASS" without naming the suites it ran is
        # not much of a record. Four of nine were silently unnamed before this.
        summary = ""
        for line in reversed(result.stdout.splitlines()):
            stripped = line.strip()
            if not stripped:
                continue
            summary = stripped[5:].strip() if stripped.startswith("PASS ") else stripped
            break
        detail.append(f"{name} {summary}" if summary else name)
    return {"status": "PASS", "detail": "; ".join(detail)}


def check_experiments() -> dict:
    problems = release.experimental_defaults_problems()
    return {
        "status": "FAIL" if problems else "PASS",
        "detail": "; ".join(problems) if problems else "all AR-204 experiments keep their conservative defaults",
    }


def check_benchmarks(*, skip: bool) -> dict:
    if skip:
        return {"status": "DECLARED_SKIP", "detail": "release benchmark subset skipped by --skip-benchmarks"}
    import shutil
    import tempfile

    results_dir = Path(tempfile.mkdtemp(prefix="ariadne-release-gate-"))
    try:
        result = run(
            [
                sys.executable, str(ROOT / "benchmarks" / "run_benchmarks.py"),
                "--release", "--label", "release-check", "--results-dir", str(results_dir),
            ],
            timeout=3600,
        )
        summary_line = ""
        failing_cases: list[str] = []
        for row in result.stdout.splitlines():
            if row.startswith("summary:"):
                summary_line = row
                continue
            tokens = row.split()
            # A failing case must be nameable from the gate's own record: the
            # results directory is temporary, so "fail: 1" without the case name
            # leaves nothing to investigate after the fact. The status column is
            # the second token of a case row.
            if len(tokens) >= 2 and tokens[1] == "fail":
                failing_cases.append(tokens[0])
        if result.returncode == 0 and "'fail': 0" in summary_line:
            return {"status": "PASS", "detail": summary_line or tail(result.stdout, 2)}
        detail = summary_line or tail(result.stdout + result.stderr, 4)
        if failing_cases:
            detail = f"{detail}; failed: {', '.join(failing_cases[:6])}"
        return {"status": "FAIL", "detail": detail}
    finally:
        shutil.rmtree(results_dir, ignore_errors=True)


def check_wheel_install() -> dict:
    probe = run([sys.executable, "-m", "pip", "--version"])
    if probe.returncode != 0:
        return {"status": "NOT_EXECUTED", "detail": "pip is not available in this interpreter"}
    details = []
    for script in ("test-wheel-install.py", "test-installed-job.py"):
        result = run(python_script(script), timeout=1800)
        text = result.stdout + result.stderr
        if result.returncode != 0:
            return {"status": "FAIL", "detail": f"{script}: {tail(text, 4)}"}
        if "SKIP" in result.stdout or "not available" in text.lower():
            return {"status": "NOT_EXECUTED", "detail": f"{script}: {tail(result.stdout, 2)}"}
        details.append(f"{script}: {tail(result.stdout, 2)}")
    return {"status": "PASS", "detail": "; ".join(details)}


def check_artifacts(dist: Path) -> dict:
    if not dist.is_dir() or not (dist / "ariadne-release.json").is_file():
        return {"status": "NOT_EXECUTED", "detail": f"no built artifacts under {dist}"}
    problems = release.artifact_problems(dist)
    if problems:
        return {"status": "FAIL", "detail": "; ".join(problems)}
    files = sorted(path.name for path in dist.iterdir() if path.is_file())
    return {"status": "PASS", "detail": f"{len(files)} artifacts verified against the manifest: {', '.join(files[:3])}"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-dirty", action="store_true", help="development run on an uncommitted tree")
    parser.add_argument("--dist", default=str(ROOT / "dist"), help="release artifact directory to verify")
    parser.add_argument("--skip-benchmarks", action="store_true", help="skip the release benchmark subset")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)

    checks: list[tuple[str, dict]] = []

    def add(name: str, value: dict) -> None:
        checks.append((name, value))

    add("clean worktree", check_tree(allow_dirty=args.allow_dirty))
    add("version consistency", check_versions())
    add("public API surface", check_public_api())
    add("experimental defaults", check_experiments())
    add("repository contract", check_repository_contract())
    add("engine suites", check_engine_suites())
    add("release tests", check_release_suite())
    add("distribution lifecycle", check_distribution_lifecycle())
    add("runtime bundle and private material", check_private_material())
    add("release benchmark subset", check_benchmarks(skip=args.skip_benchmarks))
    add("wheel install", check_wheel_install())
    add("release artifacts", check_artifacts(Path(args.dist)))

    failures = [name for name, value in checks if value["status"] == "FAIL"]
    document = {
        "schema_version": 1,
        "kind": "ariadne-release-check",
        "version": release.version(ROOT),
        "checks": {name: value for name, value in checks},
        "failed": failures,
    }
    if args.json:
        print(json.dumps(document, indent=2, sort_keys=True))
    else:
        print(f"ARIADNE RELEASE CHECK - version {release.version(ROOT)}\n")
        width = max(len(name) for name, _ in checks)
        for name, value in checks:
            print(f"{value['status'].ljust(13)} {name.ljust(width)}  {value['detail']}")
        print()
        if failures:
            print(f"FAILED: {len(failures)} check(s): {', '.join(failures)}")
        else:
            skipped = [name for name, value in checks if value["status"] in ("DECLARED_SKIP", "NOT_EXECUTED", "BLOCKED")]
            print(
                "PASS: the release gate is green"
                + (f" ({len(skipped)} check(s) not executed: {', '.join(skipped)})" if skipped else "")
            )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
