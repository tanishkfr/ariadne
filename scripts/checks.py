#!/usr/bin/env python3
"""Run Ariadne's checks.

    python scripts/checks.py           everyday: every suite except the mutation suites
    python scripts/checks.py --full    everything, including every deliberate break

Suites are found by name, so a new one is never silently left out. Independent
suites run side by side, at most three at once, each lane in its own copy of the
repository: a mutation suite rewrites source files while it runs, and nothing
else may read them then. Nothing is sampled or skipped to save time.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import ctypes
import json
import os
import queue
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "dist" / "checks"
TOOLCHAIN = Path("src/ariadne_engine/design_execution/fixtures/desktop-tool/node_modules")

NOT_RUN_ALONE = {
    "test-installed-job.py": "runs inside test-wheel-install.py, on the wheel that suite builds",
    "test-reasoner-rollback.py": "a release tool: it needs two built bundles as arguments",
}
# Rough seconds, only used to start the long ones first.
EXPECTED = {
    "test-rendered-critique-mutations.py": 500,
    "test-ar222d-mutations.py": 300,
    "test-design-execution-mutations.py": 200,
    "test-ar24a-mutations.py": 160,
    "test-wheel-install.py": 130,
    "test-ar24a.py": 95,
    "test-ar23b.py": 80,
    "test-ar24c-mutations.py": 70,
    "check.py --self-test": 60,
}


def suites(full: bool) -> list[list[str]]:
    rows = [["scripts/check.py"], ["scripts/check.py", "--self-test"]]
    for path in sorted((ROOT / "scripts").glob("test-*.py")):
        if path.name in NOT_RUN_ALONE or (not full and path.name.endswith("mutations.py")):
            continue
        rows.append([f"scripts/{path.name}"])
    return sorted(rows, key=lambda row: -EXPECTED.get(name_of(row), 1))


def name_of(row: list[str]) -> str:
    return " ".join([Path(row[0]).name, *row[1:]])


def free_bytes() -> int:
    """Free physical memory, or 0 when this system does not say."""
    if os.name == "nt":
        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (name, ctypes.c_ulonglong)
                for name in ("total", "available", "total_page", "free_page",
                             "total_virtual", "free_virtual", "extended")
            ]

        status = Status()
        status.length = ctypes.sizeof(Status)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return int(status.available)
    try:
        return os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (ValueError, OSError, AttributeError):
        return 0


def default_jobs() -> int:
    free = free_bytes()
    if free and free < 700 * 1024 * 1024:
        return 1
    if free and free < 1024 * 1024 * 1024:
        return 2
    return 3


def git(cwd: Path, *arguments: str) -> str:
    result = subprocess.run(["git", *arguments], cwd=cwd, capture_output=True, check=True)
    return result.stdout.decode("utf-8", errors="replace")


def make_copy(base: Path) -> Path:
    """A clone of this checkout with its uncommitted work, committed so it is clean."""
    git(ROOT, "clone", "--quiet", "--no-checkout", str(ROOT), str(base))
    git(base, "checkout", "--quiet", "--detach", git(ROOT, "rev-parse", "HEAD").strip())
    changed = git(ROOT, "diff", "--name-only", "--no-renames", "-z", "HEAD").split("\0")
    changed += git(ROOT, "ls-files", "--others", "--exclude-standard", "-z").split("\0")
    changed = sorted(set(filter(None, changed)))
    for relative in changed:
        source, target = ROOT / relative, base / relative
        if source.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        else:
            target.unlink(missing_ok=True)
    if git(base, "status", "--porcelain").strip():
        for start in range(0, len(changed), 100):
            git(base, "add", "--all", "--", *changed[start:start + 100])
        git(base, "-c", "user.name=checks", "-c", "user.email=checks@example.invalid",
            "commit", "--quiet", "-m", "working tree under check")
    if (ROOT / TOOLCHAIN).is_dir():
        shutil.copytree(ROOT / TOOLCHAIN, base / TOOLCHAIN, symlinks=True)
    return base


def remove(path: Path) -> None:
    def writable(function, target, _):
        os.chmod(target, stat.S_IWRITE)
        function(target)

    shutil.rmtree(path, onerror=writable)


def run(row: list[str], lanes: "queue.Queue[Path]") -> dict:
    lane = lanes.get()
    name = name_of(row)
    log = LOGS / (name.replace(" ", "_") + ".log")
    homes = lane.parent / (lane.name + "-home")
    environment = dict(
        os.environ,
        ARIADNE_DATA_HOME=str(homes / "data"),
        ARIADNE_SKILL_HOME=str(homes / "skill"),
        CODEX_HOME=str(homes / "codex"),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONIOENCODING="utf-8",
    )
    started = time.monotonic()
    try:
        with log.open("w", encoding="utf-8", errors="replace") as handle:
            code = subprocess.run(
                [sys.executable, *row], cwd=lane, env=environment, stdout=handle,
                stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=5400,
            ).returncode
    except subprocess.TimeoutExpired:
        code = "timed out"
    finally:
        lanes.put(lane)
    seconds = round(time.monotonic() - started, 1)
    print(f"{'ok  ' if code == 0 else 'FAIL'}  {name}  {seconds}s", flush=True)
    return {"suite": name, "seconds": seconds, "exit": code, "log": str(log)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Ariadne's checks.")
    parser.add_argument("--full", action="store_true", help="also run every mutation suite")
    parser.add_argument("--jobs", type=int, choices=(1, 2, 3), help="suites at once (default: by free memory)")
    parser.add_argument("--list", action="store_true", help="print what would run")
    args = parser.parse_args(argv)
    rows = suites(args.full)
    if args.list:
        for row in rows:
            print(name_of(row))
        for name, reason in NOT_RUN_ALONE.items():
            print(f"(not run alone) {name}: {reason}")
        return 0

    jobs = args.jobs or default_jobs()
    LOGS.mkdir(parents=True, exist_ok=True)
    workspace = Path(tempfile.mkdtemp(prefix="arc-"))
    started = time.monotonic()
    try:
        lanes: "queue.Queue[Path]" = queue.Queue()
        for index in range(jobs):
            lanes.put(make_copy(workspace / f"l{index}"))
        print(f"{'full' if args.full else 'everyday'} check: {len(rows)} suites, {jobs} at once", flush=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            results = list(pool.map(lambda row: run(row, lanes), rows))
    finally:
        remove(workspace)
    minutes = (time.monotonic() - started) / 60
    (LOGS / "times.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    failed = [item for item in results if item["exit"] != 0]
    for item in failed:
        print(f"\n--- {item['suite']} (exit {item['exit']}); full log: {item['log']}")
        print("\n".join(Path(item["log"]).read_text(encoding="utf-8", errors="replace").splitlines()[-15:]))
    verdict = f"FAILED {len(failed)} of {len(results)}" if failed else f"PASS {len(results)}/{len(results)}"
    print(f"\n{verdict} in {minutes:.1f} minutes")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
