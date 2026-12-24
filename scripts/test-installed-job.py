#!/usr/bin/env python3
"""Whole-job and documented-command test for the installed Ariadne product.

Builds a wheel from this checkout (or accepts one with --wheel), installs it
into a fresh disposable virtual environment, installs its runtime into
disposable data, skill and Codex homes, and then drives the installed product
through real commands:

* a bounded T1 task to an ACCEPTED Proof Pass receipt, plus a lying return that
  independent validation refuses;
* a creative project that prepares every stage S1, S2, S3, S4A, S4B and S5,
  including one rejected S3 direction restart that must keep motion and asset
  policies in the linked S3 child;
* every command and --flag documented in README, docs/guides,
  docs/HOSTS-AND-LIMITS, docs/SKILL-TRUST, the managed skill and its
  references, and RELEASE-NOTES.

The product is exercised only from the installed runtime and disposable homes,
never from this checkout and never against a real user installation.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


class JobError(RuntimeError):
    pass


class CaseFailed(AssertionError):
    pass


# ---------------------------------------------------------------- processes

def clean_environment() -> dict[str, str]:
    env = dict(os.environ)
    for key in list(env):
        upper = key.upper()
        if upper == "PYTHONPATH":
            # Nothing may be imported from this checkout. Entries outside it stay,
            # so a clock shim or coverage hook also reaches the installed product.
            outside = [
                entry for entry in env[key].split(os.pathsep)
                if entry and not Path(entry).resolve().is_relative_to(ROOT)
            ]
            if outside:
                env[key] = os.pathsep.join(outside)
            else:
                env.pop(key)
        elif upper in {
            "PYTHONHOME", "PYTHONSTARTUP", "VIRTUAL_ENV",
            "CONDA_PREFIX", "ARIADNE_HOME", "ARIADNE_DATA_HOME",
            "ARIADNE_SKILL_HOME", "CODEX_HOME",
        } or upper.startswith("ARIADNE_LIVE_"):
            env.pop(key, None)
    return env


def set_env(env: dict[str, str], key: str, value: str) -> None:
    for existing in list(env):
        if existing.upper() == key.upper():
            env.pop(existing, None)
    env[key] = value


def run_process(
    argv: list[str | Path],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    timeout: int = 600,
) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            [str(item) for item in argv],
            cwd=str(cwd) if cwd else None,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise JobError(f"command timed out after {timeout}s: {' '.join(str(x) for x in argv)}") from exc


def require_success(result: subprocess.CompletedProcess, label: str) -> subprocess.CompletedProcess:
    if result.returncode != 0:
        raise JobError(
            f"{label} failed with exit {result.returncode}\n"
            f"COMMAND: {getattr(result, 'args', '')}\n"
            f"STDOUT:\n{result.stdout[-4000:]}\nSTDERR:\n{result.stderr[-2000:]}"
        )
    return result


def _remove_readonly(function, path, _exc_info) -> None:
    try:
        os.chmod(path, stat.S_IWRITE)
        function(path)
    except OSError:
        pass


@contextlib.contextmanager
def temporary_workspace():
    path = Path(tempfile.mkdtemp(prefix="ariadne-installed-job-"))
    try:
        yield path
    finally:
        if path.exists():
            last_error = None
            for attempt in range(10):
                try:
                    shutil.rmtree(path, onerror=_remove_readonly)
                    last_error = None
                    break
                except OSError as exc:
                    last_error = exc
                    time.sleep(0.1 * (attempt + 1))
            if last_error is not None:
                raise last_error


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_json(path: Path, value: object) -> None:
    write_text(path, json.dumps(value, indent=2, sort_keys=True) + "\n")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# ------------------------------------------------------------------- setup

def build_wheel(workspace: Path, wheel_argument: str | None) -> Path:
    if wheel_argument:
        wheel = Path(wheel_argument).resolve()
        if not wheel.is_file() or wheel.suffix != ".whl":
            raise JobError(f"--wheel must name an existing .whl file: {wheel}")
        return wheel
    wheel_dir = workspace / "wheel"
    wheel_dir.mkdir(parents=True, exist_ok=True)
    build_tmp = workspace / "build-tmp"
    build_tmp.mkdir(parents=True, exist_ok=True)
    env = clean_environment()
    set_env(env, "TEMP", str(build_tmp))
    set_env(env, "TMP", str(build_tmp))
    set_env(env, "PIP_DISABLE_PIP_VERSION_CHECK", "1")
    result = run_process(
        [
            sys.executable, "-m", "pip", "wheel", ".", "--no-deps",
            "--no-build-isolation", "--wheel-dir", str(wheel_dir),
        ],
        cwd=ROOT,
        env=env,
        timeout=600,
    )
    require_success(result, "building a wheel from this checkout")
    wheels = sorted(wheel_dir.glob("ariadne-*.whl"))
    if len(wheels) != 1:
        raise JobError(f"expected one built wheel, found {[path.name for path in wheels]}")
    return wheels[0]


class Installed:
    def __init__(
        self,
        *,
        workspace: Path,
        wheel: Path,
        venv_python: Path,
        runtime: Path,
        data_home: Path,
        skill_base: Path,
        skill_dir: Path,
        codex_home: Path,
        env: dict[str, str],
    ) -> None:
        self.workspace = workspace
        self.wheel = wheel
        self.venv_python = venv_python
        self.runtime = runtime
        self.data_home = data_home
        self.skill_base = skill_base
        self.skill_dir = skill_dir
        self.codex_home = codex_home
        self.env = env

    def launcher(self, *args: str, timeout: int = 600) -> subprocess.CompletedProcess:
        return run_process(
            [
                str(self.venv_python), "-m", "ariadne",
                "--data-home", str(self.data_home),
                "--skill-home", str(self.skill_dir),
                "--codex-home", str(self.codex_home),
                *args,
            ],
            cwd=self.workspace,
            env=self.env,
            timeout=timeout,
        )

    def runtime_cmd(self, *args: str, timeout: int = 600) -> subprocess.CompletedProcess:
        return run_process(
            [str(self.venv_python), str(self.runtime / "scripts" / "ariadne.py"), *args],
            cwd=self.workspace,
            env=self.env,
            timeout=timeout,
        )


def prepare_install(workspace: Path, wheel: Path) -> Installed:
    venv_dir = workspace / "venv"
    setup_env = clean_environment()
    result = run_process(
        [sys.executable, "-m", "venv", str(venv_dir)],
        cwd=workspace,
        env=setup_env,
        timeout=300,
    )
    require_success(result, "creating the disposable virtual environment")
    venv_python = venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not venv_python.is_file():
        raise JobError(f"virtual environment interpreter is missing: {venv_python}")

    homes = workspace / "homes"
    data_home = homes / "data"
    skill_base = homes / "skills"
    skill_dir = skill_base / "ariadne"
    codex_home = homes / "codex"
    for directory in (data_home, skill_base, codex_home):
        directory.mkdir(parents=True, exist_ok=True)

    env = clean_environment()
    set_env(env, "ARIADNE_DATA_HOME", str(data_home))
    set_env(env, "ARIADNE_SKILL_HOME", str(skill_base))
    set_env(env, "CODEX_HOME", str(codex_home))
    set_env(env, "PYTHONIOENCODING", "utf-8")
    set_env(env, "PIP_DISABLE_PIP_VERSION_CHECK", "1")
    set_env(env, "PATH", str(venv_python.parent) + os.pathsep + str(env.get("PATH", os.environ.get("PATH", ""))))

    result = run_process(
        [str(venv_python), "-m", "pip", "install", "--no-index", "--no-deps", str(wheel)],
        cwd=workspace,
        env=env,
        timeout=300,
    )
    require_success(result, "installing the wheel with pip --no-index --no-deps")

    inst = Installed(
        workspace=workspace,
        wheel=wheel,
        venv_python=venv_python,
        runtime=homes / "unresolved",
        data_home=data_home,
        skill_base=skill_base,
        skill_dir=skill_dir,
        codex_home=codex_home,
        env=env,
    )
    result = inst.launcher("install", timeout=600)
    require_success(result, "installing the Ariadne runtime into disposable homes")

    current_path = data_home / "current.json"
    if not current_path.is_file():
        raise JobError(f"launcher install did not record {current_path}")
    current = read_json(current_path)
    runtime = Path(str(current.get("runtime_root", ""))).resolve()
    if not runtime.is_dir() or not (runtime / "scripts" / "ariadne.py").is_file():
        raise JobError(f"installed runtime is incomplete: {runtime}")
    if runtime == ROOT.resolve():
        raise JobError("the installed runtime must not be this checkout")
    inst.runtime = runtime
    return inst


# ------------------------------------------------------------- fixtures

CALC_BUGGY = "def total(a, b):\n    return a + b - 1\n"
CALC_FIXED = "def total(a, b):\n    return a + b\n"
TEST_CALC = (
    "import unittest\n\n"
    "from calc import total\n\n\n"
    "class TotalTests(unittest.TestCase):\n"
    "    def test_total(self):\n"
    "        self.assertEqual(total(2, 3), 5)\n\n\n"
    'if __name__ == "__main__":\n'
    "    unittest.main()\n"
)


def make_task_project(base: Path, name: str) -> Path:
    project = base / name
    project.mkdir(parents=True)
    write_text(project / "calc.py", CALC_BUGGY)
    write_text(project / "test_calc.py", TEST_CALC)
    write_text(project / ".gitignore", "__pycache__/\n")
    for argv in (
        ["git", "init", "-q"],
        ["git", "add", "-A"],
        ["git", "-c", "user.email=fixture@example.com", "-c", "user.name=Fixture", "commit", "-qm", "init"],
    ):
        result = run_process(argv, cwd=project, env=clean_environment(), timeout=120)
        if result.returncode != 0:
            raise JobError(f"fixture git command failed: {' '.join(argv)}\n{result.stdout}\n{result.stderr}")
    return project


def iso_now(offset_seconds: int = 0) -> str:
    value = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(seconds=offset_seconds)
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def return_handoff(
    *,
    task_id: str,
    worker_role: str,
    built: str,
    files_changed: list[tuple[str, str, str]],
    method_lines: list[str] | None,
    tests_result: str,
    test_command: str,
) -> str:
    sections = []

    def section(heading: str, body: str) -> None:
        sections.append(f"## {heading}\n\n{body}\n")

    section("What was built", built)
    file_rows = "\n".join(f"| {path} | {change} | {why} |" for path, change, why in files_changed)
    section("Files changed", "| Path | Change | Why |\n|---|---|---|\n" + file_rows)
    section("Architecture decisions", "| Decision | Reason | Reversibility |\n|---|---|---|\n| none | n/a | easy |")
    section("Design deviations", "| Specified | Implemented | Reason | Approval state |\n|---|---|---|---|\n| none | none | n/a | n/a |")
    section("Dependencies", "| Package | Exact version | Approved at G2? | Purpose |\n|---|---|---|---|\n| none | n/a | n/a | n/a |")
    section(
        "Tests",
        "| Check | Result | Evidence |\n|---|---|---|\n"
        "| Production build | not run | n/a |\n"
        "| Typecheck | not run | n/a |\n"
        "| Lint | not run | n/a |\n"
        f"| Automated tests | {tests_result} | {test_command} |\n"
        "| Browser QA | not run | n/a |",
    )
    section("Evidence", f"Worker session record for {test_command}: {tests_result}")
    section(
        "Worker validation",
        "| Check | Worker result | Ariadne result | Evidence |\n|---|---|---|---|\n"
        f"| {test_command} | {tests_result} | pending | worker session |",
    )
    methods = method_lines if method_lines else ["- none: no selected methods were recorded for this fixture task"]
    section("Methods applied", "\n".join(methods))
    section("Safety and scope", "**Scope status:** within-contract\n\n**Unexpected actions or conflicts:** none")
    section("Known issues", "none known")
    section("Incomplete work", "none")
    section("Accessibility and performance", "not applicable to this fixture")
    section("Assumptions", "none")
    section("Next inspection", "the recorded validation command and changed file")

    header = "\n".join(
        [
            f"**Status:** complete",
            f"**Task ID:** {task_id}",
            f"**Worker role:** {worker_role}",
            "**Provider:** host-session",
            "**Model:** fixture",
            "**Effort:** low",
            f"**Started:** {iso_now(-5)}",
            f"**Ended:** {iso_now(0)}",
            "**Usage:** unknown",
            "**Cost:** unknown",
        ]
    )
    body = (
        "BEGIN ARIADNE RETURN HANDOFF\n\n"
        "# IMPLEMENTATION RETURN HANDOFF: fixture\n\n"
        + header
        + "\n\n"
        + "\n".join(sections)
        + "END ARIADNE RETURN HANDOFF\n"
    )
    return body


def current_packet(run_root: Path) -> tuple[Path, dict]:
    state_path = run_root / "ariadne-run.json"
    if not state_path.is_file():
        raise JobError(f"run state is missing: {state_path}")
    state = read_json(state_path)
    packets = state.get("packets") or []
    if not packets:
        raise JobError("run state records no packets")
    packet_dir = Path(str(packets[-1].get("path", "")))
    manifest_path = packet_dir / "manifest.json"
    if not manifest_path.is_file():
        raise JobError(f"current packet manifest is missing: {manifest_path}")
    return packet_dir, read_json(manifest_path)


def run_task_job(inst: Installed, workspace: Path, name: str, *, honest: bool) -> tuple[subprocess.CompletedProcess, dict]:
    project = make_task_project(workspace, name)
    run_root = workspace / f"{name}-ariadne"
    result = inst.runtime_cmd(
        "task-start", "--project", str(project),
        "--request", "fix the bug in total in calc.py",
        "--scope", "calc.py",
        "--validate", "python -m unittest test_calc",
    )
    require_success(result, "task-start")
    match = re.search(r"Skills selected:\s*(.+?)\.\s*(?:Independent|$)", result.stdout)
    selected = []
    if match:
        raw = match.group(1).strip()
        if raw.lower() not in ("", "none"):
            selected = [item.strip() for item in raw.split(",") if item.strip()]

    result = inst.runtime_cmd("task-run", "--project", str(project), "--adapter", "host-session")
    require_success(result, "task-run --adapter host-session")
    packet_dir, manifest = current_packet(run_root)
    if manifest.get("stage") != "T1":
        raise JobError(f"task-start prepared {manifest.get('stage')} instead of T1")
    target = Path(str(manifest.get("return_target", "")))
    if honest:
        write_text(project / "calc.py", CALC_FIXED)
    method_by_skill = {
        "anti-slop": "the change is confined to one line in calc.py",
        "behavior-tests": "ran python -m unittest test_calc after the change; result pass",
        "root-cause": "reproduced the failure, traced it to the stray -1 and removed it",
    }
    methods = []
    for skill in selected:
        text = method_by_skill.get(skill)
        if text is None:
            text = "applied within calc.py and checked against the failing unit test"
        methods.append(f"- {skill}: {text}")
    handoff = return_handoff(
        task_id=str(manifest.get("packet_id", "")),
        worker_role=str((manifest.get("worker") or {}).get("role", "bulk")),
        built="Corrected total() in calc.py so total(2, 3) returns 5 and the unit test passes.",
        files_changed=[("calc.py", "corrected the sum", "failing unit test")],
        method_lines=methods,
        tests_result="pass",
        test_command="python -m unittest test_calc",
    )
    write_text(target, handoff)
    result = inst.runtime_cmd(
        "task-return", "--project", str(project), "--input", str(target),
        "--adapter", "host-session",
    )
    state = read_json(run_root / "ariadne-run.json")
    task = (state.get("tasks") or [])[-1]
    return result, task


# ------------------------------------------------------------- creative flow

DIMENSIONS = (
    "novelty", "uncertainty", "visual_dependence", "technical_uncertainty",
    "domain_complexity", "reference_sensitivity", "generic_risk",
    "interaction_complexity", "asset_uncertainty", "motion_dependence",
)

PROJECT_MD = """# PROJECT: Speaking Line

**Mode:** game-experiment

## Goal

Build a small browser piece where a spoken line makes sound visible through one typographic gesture.

## Accepted patterns

| Pattern | Reason | Rationale type |
|---|---|---|
| One speaking line | It keeps the interaction readable on a narrow screen | subject-derived |

## Success criteria

1. The interaction has a clear response.

## Open questions

| # | Question | Needed by | Blocking? |
|---|---|---|---|
| 1 | Which browser microphone behaviour should the fixture assume? | S2 | yes |
"""

AGENTS_MD = """## Current state

| **Stage** | `S1` |
| **Last gate passed** | `none` |
| **Next prompt** | `prompts/research.md` |
"""

RESEARCH_MD = """# RESEARCH

## Findings

No external sources were needed for this fixture.

## Reference analysis

No visual references were inspected for this fixture.

## Component and technique research

The interaction uses plain browser capabilities.

## Library checks

No libraries are proposed for this fixture.
"""

DESIGN_DRAFT_MD = """# DESIGN

**Status:** draft — awaiting G1

## Design thesis

**A speaking line makes sound visible through one typographic gesture.**
"""

DESIGN_LOCKED_MD = """# DESIGN

**Status:** locked at G1 on 2026-12-24

## Design thesis

**A speaking line makes sound visible through one typographic gesture.**

**The tension:** archival but immediate.

## Signature moment

- **What / where:** A **speaking line** crosses the listening boundary and
  turns into a horizontal sound trace that follows the voice.
- **Why memorable:** Sound becomes a typographic gesture.
- **Mobile equivalent:** The line becomes a vertical sound trace
  along the edge of the narrow screen.

## Interaction principles

Selecting the line **tightens the gesture** and exposes its `source` as a
second reading layer on every viewport.

## Responsive behaviour

| Width | Composition |
|---|---|
| 375 | The line becomes a vertical sound trace. |
| 1280 | The line crosses the listening boundary. |

## Asset direction

| Asset | Exists? | Plan | Blocking? |
|---|---|---|---|
| none | yes | no asset required | no |

## Anti-patterns for this project

1. Do not add a waveform visualiser; it is the generic shorthand for sound.
2. Do not animate the whole line; the gesture is the boundary crossing only.
3. Do not introduce a second accent colour; one gesture carries the meaning.

## G1 direction check

| # | Check | Y/N | If no, why not |
|---|---|---|---|
| 1 | Thesis tells you what to do about a hero image | y | |
| 2 | No banned mood words | y | |
| 3 | Type ratio at least 4x | y | |
| 4 | Palette has a stated source | y | |
| 5 | Motion has one of the five purposes | y | |
| 6 | Signature moment named, with a mobile equivalent | y | |
| 7 | Three or more specific rejections | y | |
| 8 | All asset dependencies resolved | y | |
| 9 | Survives the swap test | y | |
| 10 | Closest anti-generic row named, and why it is not that | y | |
"""

HANDOFF_MD = """# HANDOFF: Fixture

**To:** Implementer on fixture · **From:** Architect · **Date:** 2026-12-24 · **G1 approved:** 2026-12-24

## Project summary

A small typographic interaction for testing the Ariadne runtime.

## Outcome and acceptance criteria

**Outcome:** Test a typographic interaction.

1. The interaction has a clear response.

## Content readiness

**Status:** not applicable

**Source and constraints:** The fixture has no user-visible editorial copy.

## Design thesis

**A speaking line makes sound visible through one typographic gesture.**

**Signature moment:** the line expands with input and remains legible on mobile — **build this first**

## Decisions that are fixed

| Decision | Value |
|---|---|
| Typography | **system sans**, 6x ratio |
| Palette | off-black, warm white |
| Grid | one responsive column |
| Motion | feedback, 180ms linear |
| Stack | default |
| State | session only |
| CMS / backend | none |

## Implementer discretion

**May decide:** internal component names and test-file organisation.

**Must not reinterpret:** thesis, signature gesture, non-goals, or success criterion.

## Implementation sequence

1. Token system.
2. Speaking-line interaction.

## Files to create

| Path | Purpose |
|---|---|
| src/app/page.tsx | interaction |

## Components to build

| Component | Responsibility | Client? | Notes |
|---|---|---|---|
| SpeakingLine | render response | client | fixture |

## Dependencies to install

| Package | Version | Approved on |
|---|---|---|
| none | n/a | n/a |

## Implementation routing

| Field | Recommendation |
|---|---|
| Capability needed | `R2` |
| Provider | Cursor |
| Model | provider default — unverified |
| Effort | medium |
| Workload | medium |
| Split | none |
| Reason | Normal visual implementation. |

## Worker execution contract

**Worker role:** bulk

**Objective:** Test a typographic interaction.

**Relevant context:** HANDOFF.md, locked DESIGN.md, project AGENTS.md, permitted files, and directly relevant repository files.

**Invariants:** Preserve the approved thesis, signature interaction, and acceptance criterion.

**Permitted actions:** Read relevant repository files; edit permitted files; create required files; run tests and validation; inspect git status and diff; repair routine validation failures.

**Prohibited actions:** git push, force operations, git reset or git clean, deleting significant data, reading or writing secrets or .env files, deployment or production changes, destructive migrations, unapproved dependencies, unrelated systems.

**Stop conditions:** Missing context, packet/repository conflict, invariant risk, out-of-scope or dangerous action, or exhausted repair budget.

**Escalation conditions:** Repeated routine failure, architecture conflict or uncertainty, high-risk change, or invariant conflict.

**Lifecycle:** baseline -> implementation -> validation -> routine repair -> validation -> result/checkpoint

**Routine repair limit:** 2

### Permitted files and systems

| Path / glob | Actions | Reason |
|---|---|---|
| src/** | read / edit / create | implementation fixture |
| QA.md | read / edit / create | mechanical evidence |
| AGENTS.md | read / edit | stage state |
| .ariadne/creative-operations.json | read / edit | implementation and visual evidence |
| status-observation.txt | read / create | fixture observation evidence |

## Validation commands

| Check | Command | Required | Expected |
|---|---|---|---|
| diff hygiene | `git diff --check` | yes | exit code 0 |

## Motion requirements

| Element | Purpose | Trigger | Duration | Easing | Reduced-motion state |
|---|---|---|---|---|---|
| line | feedback | input | 180ms | linear | discrete levels |

## Asset requirements

| Asset | Status | Path | Blocking? |
|---|---|---|---|
| none | ready | n/a | no |

## QA requirements

- Production build, typecheck, console, responsive, keyboard, and reduced-motion checks.

## Known risks

| Risk | Likelihood | If it happens |
|---|---|---|
| input unavailable | low | use explicit blocked state |

## Definition of done

- [ ] Success criterion observed.

## Return handoff

Return the filled canonical implementation handoff on every exit.
"""

QA_MD = """# QA

## Mechanical

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Build | pass | fixture |

## Judgement

Pending.

## Screenshots

| View | Path |
|---|---|
| Fixture | none |
"""

REQUIRED_CANONICAL = {
    "S1": ["skills/intake.md"],
    "S2": [
        "docs/policies/RESEARCH-POLICY.md",
        "docs/policies/PRIVACY-POLICY.md",
        "templates/RESEARCH.md",
    ],
    "S3": [
        "docs/policies/DESIGN-TASTE.md",
        "docs/policies/PRIVACY-POLICY.md",
        "templates/DESIGN.md",
        "skills/design-direction.md",
    ],
    "S4A": ["templates/HANDOFF.md"],
    "S4B": [
        "docs/policies/QA-POLICY.md",
        "templates/QA.md",
        "templates/RETURN-HANDOFF.md",
        "skills/visual-qa.md",
    ],
    "S5": ["docs/policies/EVALUATION-RUBRICS.md"],
}


def delivered_section(packet_text: str, label: str) -> str:
    match = re.search(
        rf"(?ms)^===== BEGIN {re.escape(label)} \| SOURCE [^\n]*\n(.*?)^===== END {re.escape(label)} =====\s*$",
        packet_text,
    )
    if not match:
        raise JobError(f"packet has no delivered section for {label}")
    return match.group(1)


def packet_problems(packet_dir: Path) -> list[str]:
    problems: list[str] = []
    manifest = read_json(packet_dir / "manifest.json")
    stage = str(manifest.get("stage", ""))
    packet_path = packet_dir / "packet.txt"
    packet_text = packet_path.read_text(encoding="utf-8") if packet_path.is_file() else ""
    if not packet_text:
        return [f"{packet_dir.name}: packet.txt is missing or empty"]
    if "required canonical input is missing" in packet_text or "required project input is missing" in packet_text:
        problems.append(f"{stage}: packet names a missing required input")
    sources = manifest.get("sources") or []
    for source in sources:
        label = str(source.get("label", ""))
        kind = str(source.get("kind", ""))
        delivered = bool(source.get("delivered", True))
        if kind == "canonical":
            if not delivered:
                problems.append(f"{stage}: canonical policy {label} is not delivered")
            elif f"===== BEGIN {label} | SOURCE " not in packet_text:
                problems.append(f"{stage}: canonical policy {label} section is missing from the packet")
    delivered_labels = {
        str(source.get("label", "")) for source in sources if source.get("delivered", True)
    }
    for label in REQUIRED_CANONICAL.get(stage, []):
        if label not in delivered_labels:
            problems.append(f"{stage}: required canonical policy {label} is missing")
    if "current S5 prompt block" not in delivered_labels and stage == "S5":
        problems.append("S5: prompt block is missing")
    if stage == "S5":
        allowed = {"canonical-prompt", "canonical"}
        forbidden = [
            str(source.get("label", "")) for source in sources
            if source.get("delivered", True) and source.get("kind") not in allowed
        ]
        if forbidden:
            problems.append("S5: forbidden project context delivered: " + ", ".join(forbidden))
    for omission in manifest.get("omitted_conditionals") or []:
        text = str(omission)
        if "MISSING" in text or "missing" in text.lower():
            problems.append(f"{stage}: packet records a missing conditional input: {text}")
    return problems


def run_creative_job(inst: Installed, workspace: Path) -> dict:
    project = workspace / "creative-project"
    run_root = workspace / "creative-project-ariadne"
    request = (
        "Make a small browser piece where a spoken line makes sound visible "
        "through one typographic gesture."
    )
    result = inst.runtime_cmd("start", "--project", str(project), "--request", request)
    require_success(result, "creative start")
    packet_dir, manifest = current_packet(run_root)
    if manifest.get("stage") != "S1":
        raise JobError(f"creative start prepared {manifest.get('stage')} instead of S1")

    write_text(project / "PROJECT.md", PROJECT_MD)
    write_text(project / "AGENTS.md", AGENTS_MD)
    assessment = {
        "characteristics": {
            name: {"level": "low", "reason": f"Fixture records low {name.replace('_', ' ')}."}
            for name in DIMENSIONS
        },
        "references_supplied": False,
        "alternatives_helpful": {
            "value": False,
            "reason": "One direction is sufficient for this fixture.",
        },
        "social_request": {"value": False, "request": ""},
        "capability_needs": [],
        "research_questions": [],
    }
    assessment_path = workspace / "creative-assessment.json"
    write_json(assessment_path, assessment)
    result = inst.runtime_cmd(
        "creative-plan", "--project", str(project), "--input", str(assessment_path)
    )
    require_success(result, "creative-plan")

    result = inst.runtime_cmd("advance", "--project", str(project))
    require_success(result, "advance S1 to S2")
    s2_dir, s2_manifest = current_packet(run_root)
    if s2_manifest.get("stage") != "S2":
        raise JobError(f"S1 advance prepared {s2_manifest.get('stage')} instead of S2")

    write_text(project / "RESEARCH.md", RESEARCH_MD)
    result = inst.runtime_cmd(
        "advance", "--project", str(project), "--motion", "yes", "--assets", "yes"
    )
    require_success(result, "advance S2 to S3")
    s3_dir, s3_manifest = current_packet(run_root)
    if s3_manifest.get("stage") != "S3":
        raise JobError(f"S2 advance prepared {s3_manifest.get('stage')} instead of S3")
    s3_manifest_before = s3_manifest

    write_text(project / "DESIGN.md", DESIGN_DRAFT_MD)
    rejection = (
        "The speaking line was proposed without its contrast and motion reasoning; "
        "restart the direction with the complete thesis."
    )
    result = inst.runtime_cmd(
        "restart-direction", "--project", str(project), "--reason", rejection
    )
    require_success(result, "restart-direction")
    restarted_s3_dir, restarted_s3_manifest = current_packet(run_root)
    if restarted_s3_manifest.get("stage") != "S3":
        raise JobError(f"restart-direction prepared stage {restarted_s3_manifest.get('stage')}")
    if not restarted_s3_manifest.get("retry"):
        raise JobError("restart-direction did not create a linked S3 retry")
    if str(restarted_s3_manifest.get("parent_id")) != str(s3_manifest_before.get("packet_id")):
        raise JobError("restart-direction child does not name the rejected S3 packet as parent")
    restarted_sources = {
        str(source.get("label", "")): source
        for source in restarted_s3_manifest.get("sources") or []
        if source.get("delivered", True)
    }
    restart_packet_text = (restarted_s3_dir / "packet.txt").read_text(encoding="utf-8")
    for label, expected_path in (
        ("DESIGN-MOTION.md", "docs/policies/DESIGN-MOTION.md"),
        ("DESIGN-ASSETS.md", "docs/policies/DESIGN-ASSETS.md"),
    ):
        source = restarted_sources.get(label)
        if source is None:
            raise JobError(f"restarted S3 packet dropped {label}")
        if str(source.get("path", "")).replace("\\", "/") != expected_path:
            raise JobError(f"restarted S3 packet names {label} at {source.get('path')!r}, not {expected_path!r}")
        if f"===== BEGIN {label} | SOURCE {expected_path} " not in restart_packet_text:
            raise JobError(f"restarted S3 packet has no delivered section for {label}")
    rejected_context = restarted_sources.get("rejected S3 direction and human restart reason")
    if rejected_context is None:
        raise JobError("restarted S3 packet has no rejected-direction restart context")
    if rejection not in restart_packet_text:
        raise JobError("restarted S3 packet does not preserve the human rejection reason")
    s3_after_restart_problems = packet_problems(restarted_s3_dir)

    write_text(project / "DESIGN.md", DESIGN_LOCKED_MD)
    note = project / ".ariadne" / "creative" / "design-direction.md"
    invocation = project / ".ariadne" / "creative" / "design-direction-invocation.md"
    write_text(
        note,
        "# Direction note\n\nA speaking line makes sound visible through one typographic gesture.\n",
    )
    write_text(
        invocation,
        "# Design direction work log\n\nFixture record of the S3 direction work.\n",
    )
    direction_events = {
        "events": [
            {
                "type": "skill", "skill": "design-direction", "state": "invoked",
                "evidence_path": str(invocation),
            },
            {
                "type": "skill", "skill": "design-direction", "state": "completed",
                "output_path": str(note),
                "result": "Direction selected and recorded for the G1 decision.",
                "usefulness": "useful",
            },
            {
                "type": "direction", "id": "direction-a",
                "thesis": "A speaking line makes sound visible through one typographic gesture.",
                "mechanism": "A single line crosses a listening boundary.",
                "experience": "The page answers only while someone speaks.",
                "status": "selected",
            },
        ]
    }
    direction_path = workspace / "direction-events.json"
    write_json(direction_path, direction_events)
    result = inst.runtime_cmd(
        "record-creative", "--project", str(project), "--input", str(direction_path)
    )
    require_success(result, "record-creative design-direction")

    result = inst.runtime_cmd(
        "approve-gate", "--project", str(project), "--gate", "G1",
        "--identity", "fixture-operator",
        "--note", "Fixture: the human operator locks the approved direction.",
    )
    require_success(result, "approve-gate G1")

    result = inst.runtime_cmd("advance", "--project", str(project))
    require_success(result, "advance S3 to S4A")
    s4a_dir, s4a_manifest = current_packet(run_root)
    if s4a_manifest.get("stage") != "S4A":
        raise JobError(f"S3 advance prepared {s4a_manifest.get('stage')} instead of S4A")

    write_text(project / "HANDOFF.md", HANDOFF_MD)
    planning_events_path = workspace / "planning-events.json"
    write_json(
        planning_events_path,
        {
            "events": [
                {
                    "type": "skill", "skill": "implementation-planning", "state": "invoked",
                    "evidence_path": str(project / "HANDOFF.md"),
                },
                {
                    "type": "skill", "skill": "implementation-planning", "state": "completed",
                    "output_path": str(project / "HANDOFF.md"),
                    "result": "The handoff became the bounded build context.",
                    "usefulness": "useful",
                },
            ]
        },
    )
    result = inst.runtime_cmd(
        "record-creative", "--project", str(project), "--input", str(planning_events_path)
    )
    require_success(result, "record-creative implementation-planning")

    # A harmless addition to HANDOFF.md makes the recorded implementation-planning
    # output stale. record-revision must re-record it with the new digest, and the
    # check must fail before and pass after.
    write_text(
        project / "HANDOFF.md",
        HANDOFF_MD + "\nFixture note added after the handoff was recorded.\n",
    )
    changed_check = inst.runtime_cmd("creative-check", "--project", str(project))
    if changed_check.returncode == 0:
        raise JobError("creative-check passed after HANDOFF.md changed\n" + changed_check.stdout)
    if "artifact changed after evidence was recorded" not in changed_check.stdout:
        raise JobError("creative-check did not report the stale handoff\n" + changed_check.stdout)
    if "record-revision --file" not in changed_check.stdout:
        raise JobError("stale evidence did not name record-revision\n" + changed_check.stdout)
    revision = inst.runtime_cmd(
        "record-revision", "--project", str(project), "--file", "HANDOFF.md",
        "--reason", "Fixture: a harmless note line was added to the handoff.",
    )
    require_success(revision, "record-revision HANDOFF.md")
    revised_check = inst.runtime_cmd("creative-check", "--project", str(project))
    require_success(revised_check, "creative-check after record-revision")

    result = inst.runtime_cmd(
        "preflight", "--project", str(project),
        "--availability", "available", "--quota", "sufficient",
    )
    require_success(result, "preflight")

    result = inst.runtime_cmd("advance", "--project", str(project))
    require_success(result, "advance S4A to S4B")
    s4b_dir, s4b_manifest = current_packet(run_root)
    if s4b_manifest.get("stage") != "S4B":
        raise JobError(f"S4A advance prepared {s4b_manifest.get('stage')} instead of S4B")

    source_page = project / "src" / "app" / "page.tsx"
    write_text(
        source_page,
        "export default function SpeakingLine() {\n"
        "  return <main><h1>A speaking line makes sound visible.</h1></main>;\n"
        "}\n",
    )
    write_text(project / "QA.md", QA_MD)

    operations_path = project / ".ariadne" / "creative-operations.json"
    operations = read_json(operations_path)
    implementation_events = {
        "events": [
            {
                "type": "implementation",
                "requirement_id": str(item.get("id", "")),
                "status": "implemented",
                "summary": f"Fixture implementation covers {item.get('id')} in the speaking-line page.",
                "source_path": str(source_page),
            }
            for item in operations.get("requirements") or []
            if item.get("id")
        ]
    }
    operations_events_path = workspace / "implementation-events.json"
    write_json(operations_events_path, implementation_events)
    result = inst.runtime_cmd(
        "record-operations", "--project", str(project), "--input", str(operations_events_path)
    )
    require_success(result, "record-operations implementation")

    qa_events_path = workspace / "qa-events.json"
    write_json(
        qa_events_path,
        {
            "events": [
                {
                    "type": "skill", "skill": "QA", "state": "invoked",
                    "evidence_path": str(project / "QA.md"),
                },
                {
                    "type": "skill", "skill": "QA", "state": "completed",
                    "output_path": str(project / "QA.md"),
                    "result": "Mechanical QA evidence was recorded for the reviewed revision.",
                    "usefulness": "useful",
                },
            ]
        },
    )
    result = inst.runtime_cmd(
        "record-creative", "--project", str(project), "--input", str(qa_events_path)
    )
    require_success(result, "record-creative QA")

    return_target = Path(str(s4b_manifest.get("return_target", "")))
    if not return_target.is_file():
        write_text(
            return_target,
            return_handoff(
                task_id=str(s4b_manifest.get("packet_id", "")),
                worker_role=str((s4b_manifest.get("worker") or {}).get("role", "bulk")),
                built="Implemented the speaking-line page in src/app/page.tsx and recorded mechanical QA.",
                files_changed=[
                    ("src/app/page.tsx", "created the interaction surface", "approved handoff"),
                    ("QA.md", "recorded mechanical QA evidence", "stage requirement"),
                ],
                method_lines=None,
                tests_result="pass",
                test_command="git diff --check",
            ),
        )

    # A hand edit to creative-evidence.json is caught through the run-folder seal:
    # record-creative refuses, advance refuses without writing validation.json, and
    # restoring the named byte copy lets the same advance succeed.
    creative_path = project / ".ariadne" / "creative-evidence.json"
    creative_original = creative_path.read_bytes()
    creative_value = json.loads(creative_original.decode("utf-8"))
    edited = False
    for skill in creative_value.get("skills") or []:
        for row in skill.get("history") or []:
            record = row.get("output")
            if isinstance(record, dict) and record.get("sha256"):
                record["sha256"] = "0" * 64
                edited = True
                break
        if edited:
            break
    if not edited:
        raise JobError("fixture creative ledger recorded no output digest to hand-edit")
    write_text(creative_path, json.dumps(creative_value, indent=2, sort_keys=True) + "\n")
    refusal_events = workspace / "revision-refusal-events.json"
    write_json(refusal_events, {
        "events": [{
            "type": "skill-activation", "skill": "social-strategy",
            "explicit_request": "Fixture: must not be recorded while the ledger is hand-edited.",
        }]
    })
    refused_record = inst.runtime_cmd(
        "record-creative", "--project", str(project), "--input", str(refusal_events)
    )
    if refused_record.returncode == 0:
        raise JobError("record-creative accepted evidence while creative-evidence.json was hand-edited")
    if "changed outside Ariadne" not in refused_record.stdout:
        raise JobError("record-creative did not name the hand edit\n" + refused_record.stdout)
    validation_path = s4b_dir / "evidence" / "validation.json"
    refused_advance = inst.runtime_cmd("advance", "--project", str(project))
    if refused_advance.returncode == 0:
        raise JobError("advance succeeded with a hand-edited creative-evidence.json")
    if "changed outside Ariadne" not in refused_advance.stdout:
        raise JobError("advance did not name the hand edit\n" + refused_advance.stdout)
    if validation_path.exists():
        raise JobError("advance wrote validation.json against a hand-edited ledger")
    copy_match = re.search(r"Copy (.+?) back over it", refused_advance.stdout)
    if copy_match is None or not Path(copy_match.group(1)).is_file():
        raise JobError("advance did not name an existing seal copy\n" + refused_advance.stdout)
    shutil.copyfile(Path(copy_match.group(1)), creative_path)
    if creative_path.read_bytes() != creative_original:
        raise JobError("restoring the named seal copy did not restore creative-evidence.json")

    result = inst.runtime_cmd(
        "advance", "--project", str(project),
        "--target", "http://127.0.0.1:3000",
        "--lenses", "creative-director (light)",
    )
    require_success(result, "advance S4B to S5")
    s5_dir, s5_manifest = current_packet(run_root)
    if s5_manifest.get("stage") != "S5":
        raise JobError(f"S4B advance prepared {s5_manifest.get('stage')} instead of S5")

    # Every prepared creative stage packet must exist and name no missing input.
    stages: dict[str, list[Path]] = {}
    state = read_json(run_root / "ariadne-run.json")
    for entry in state.get("packets") or []:
        path = Path(str(entry.get("path", "")))
        packet_stage = str(entry.get("stage", ""))
        if path.is_dir():
            stages.setdefault(packet_stage, []).append(path)
    expected_stages = ["S1", "S2", "S3", "S4A", "S4B", "S5"]
    missing_stages = [stage for stage in expected_stages if not stages.get(stage)]
    if missing_stages:
        raise JobError("creative run did not prepare stages: " + ", ".join(missing_stages))
    problems: list[str] = []
    for stage in expected_stages:
        for path in stages[stage]:
            problems.extend(packet_problems(path))
    problems.extend(s3_after_restart_problems)
    if problems:
        raise JobError("creative packet problems: " + "; ".join(problems))
    sizes = {
        stage: (stages[stage][-1] / "packet.txt").stat().st_size
        for stage in expected_stages
    }

    # Compact worker sheets: only the privacy rules section, and a compact text
    # view of each ledger with no bookkeeping, paths, timestamps or history.
    def bookkeeping_problems(body: str, label: str) -> list[str]:
        lowered = body.lower()
        found = []
        if "sha256" in lowered:
            found.append("sha256")
        if str(project) in body or re.search(r"[A-Za-z]:[\\/]", body):
            found.append("absolute path")
        if "recorded_at" in lowered or re.search(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:", body):
            found.append("timestamp")
        if "history" in lowered:
            found.append("history")
        return [f"{label} compact view leaks {item}" for item in found]

    try:
        for stage in ("S2", "S3"):
            for path in stages[stage]:
                text = (path / "packet.txt").read_text(encoding="utf-8")
                privacy = delivered_section(text, "docs/policies/PRIVACY-POLICY.md")
                if "## Rules a worker follows" not in privacy:
                    raise JobError(f"{stage}: delivered privacy policy omits the worker rules section")
                if "## 1. The separation" in privacy or "## 2. Secrets" in privacy:
                    raise JobError(f"{stage}: delivered privacy policy is not limited to the worker rules")
                evidence_body = delivered_section(text, ".ariadne/creative-evidence.json")
                if "Depth:" not in evidence_body or "design-direction" not in evidence_body:
                    raise JobError(f"{stage}: compact creative evidence is missing depth or selected skills")
                problems.extend(bookkeeping_problems(evidence_body, f"{stage} creative-evidence.json"))

        s4b_text = (s4b_dir / "packet.txt").read_text(encoding="utf-8")
        operations_body = delivered_section(s4b_text, ".ariadne/creative-operations.json")
        for token in (
            "design-thesis", "signature-moment", "fixed-typography",
            "turns into a horizontal sound trace that follows the voice",
            "along the edge of the narrow screen",
            "record-operations", "never by hand",
        ):
            if token not in operations_body:
                raise JobError(f"S4B compact creative-operations view omits: {token}")
        problems.extend(bookkeeping_problems(operations_body, "S4B creative-operations.json"))

        # Both finish checks must reach the S4B build sheet.
        for token in ("FINISH CHECKS", "390 and 1440", "No decoration", "fixed or sticky bar", "QA.md"):
            if token not in s4b_text:
                raise JobError(f"S4B packet omits finish check token: {token}")
        if problems:
            raise JobError("creative compact sheet problems: " + "; ".join(problems))
    except JobError as exc:
        raise JobError(f"{exc} [packet bytes {sizes}]") from exc

    status_result = inst.runtime_cmd("status", "--project", str(project), "--json")
    if status_result.returncode != 0:
        raise JobError(f"status --json failed: {status_result.stdout}{status_result.stderr}")
    status_payload = json.loads(status_result.stdout)
    if status_payload.get("current_boundary") != "S5":
        raise JobError(f"status reports boundary {status_payload.get('current_boundary')!r}, not S5")
    return {
        "packets": {stage: len(paths) for stage, paths in stages.items()},
        "bytes": sizes,
        "restart": {
            "rejected": s3_manifest_before.get("packet_id"),
            "child": restarted_s3_manifest.get("packet_id"),
        },
    }


# --------------------------------------------------------- command check

RUNTIME_SHIPPED_SCRIPTS = {
    "ariadne.py", "prepare-stage.py", "creative-intelligence.py",
    "creative-operations.py", "reasoners.py", "install-ariadne-skill.py",
    "install-claude-reasoner-skill.py",
}

MAINTAINER_SCRIPT_REASONS = {
    "build-release.py": "maintainer release builder; runs from a source checkout to produce distribution artifacts and is not shipped in the runtime",
    "test-distribution.py": "maintainer distribution lifecycle suite; needs the checkout release tooling and is not shipped in the runtime",
    "test-wheel-install.py": "maintainer wheel install suite; builds a wheel from a checkout and is not shipped in the runtime",
    "release-check.py": "maintainer release gate; runs checkout suites against a source tree and is not shipped in the runtime",
    "test-ar24a-adapters.py": "maintainer adapter conformance suite; drives live harness cases from a checkout and is not shipped in the runtime",
}

DOCUMENTATION_FILES = (
    "README.md",
    "RELEASE-NOTES.md",
    "docs/HOSTS-AND-LIMITS.md",
    "docs/SKILL-TRUST.md",
    ".agents/skills/ariadne/SKILL.md",
    "adapters/claude-reasoner-skill/SKILL.md",
)
DOCUMENTATION_GLOBS = (
    "docs/guides/*.md",
    ".agents/skills/ariadne/references/*.md",
)

FENCE_RE = re.compile(r"(?ms)^[ \t]*```[^\n]*\n(.*?)^[ \t]*```[ \t]*$")
INLINE_RE = re.compile(r"`([^`]+)`", re.S)

# A command starts a code block line or an inline code span, optionally after
# leading environment assignments (for example ARIADNE_LIVE_ADAPTERS=1 bash).
COMMAND_RE = re.compile(
    r"^(?P<env>(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*)"
    r"(?:"
    r"(?P<launcher>python(?:3)?\s+-m\s+ariadne)\b"
    r"|(?P<python_script>python(?:3)?\s+(?P<python_script_path>(?:[^\s`\"']*?[\\/])?scripts[\\/](?P<python_script_name>[\w.-]+\.py)))\b"
    r"|(?P<direct_script>(?P<direct_script_path>(?:[^\s`\"']*?[\\/])?scripts[\\/](?P<direct_script_name>[\w.-]+\.py)))\b"
    r"|(?P<shorthand>ariadne\.py)\b"
    r"|(?P<console>ariadne)\b"
    r")"
    r"(?P<rest>.*)$",
    re.S,
)


def documentation_paths() -> list[Path]:
    paths = [ROOT / relative for relative in DOCUMENTATION_FILES]
    for pattern in DOCUMENTATION_GLOBS:
        paths.extend(sorted(ROOT.glob(pattern)))
    unique: list[Path] = []
    for path in paths:
        if path not in unique:
            unique.append(path)
    return unique


def code_units(text: str) -> list[str]:
    units: list[str] = []
    for match in FENCE_RE.finditer(text):
        current = ""
        for raw_line in match.group(1).splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                if current:
                    units.append(current)
                    current = ""
                continue
            current = (current + " " + line).strip()
            if current.endswith("\\"):
                current = current[:-1].rstrip()
                continue
            units.append(current)
            current = ""
        if current:
            units.append(current)
    stripped = FENCE_RE.sub("", text)
    for match in INLINE_RE.finditer(stripped):
        span = " ".join(match.group(1).split())
        if span:
            units.append(span)
    return units


PIPE_RE = re.compile(r"(?<!\S)\|(?!\S)")


def split_command_parts(unit: str) -> list[str]:
    parts: list[str] = []
    for part in PIPE_RE.split(unit):
        part = part.strip()
        while part.startswith(">"):
            part = part[1:].lstrip()
        if part:
            parts.append(part)
    return parts


def listed_positional_choices(help_text: str) -> set[str]:
    lines: list[str] = []
    in_positional = False
    for line in help_text.splitlines():
        if line.strip() == "positional arguments:":
            in_positional = True
            continue
        if in_positional:
            if line and not line[0].isspace():
                break
            lines.append(line)
    choices: set[str] = set()
    for group in re.findall(r"\{([^{}]+)\}", "\n".join(lines)):
        choices.update(part.strip() for part in group.split(",") if part.strip())
    return choices


def known_command_names(inst: Installed) -> tuple[set[str], set[str]]:
    help_flag = "--help-all" if (inst.runtime / "scripts" / "controller").is_dir() else "--help"
    runtime_help = run_process(
        # 2.5 lists every command under --help-all; a 2.4 runtime has only --help.
        [str(inst.venv_python), str(inst.runtime / "scripts" / "ariadne.py"), help_flag],
        cwd=inst.workspace, env=inst.env, timeout=120,
    )
    launcher_help = inst.launcher("--help", timeout=120)
    def names(text: str) -> set[str]:
        match = re.search(r"\{([a-z0-9,-]+)\}", text)
        return set(match.group(1).split(",")) if match else set()
    runtime = names((runtime_help.stdout or "") + (runtime_help.stderr or ""))
    launcher = names((launcher_help.stdout or "") + (launcher_help.stderr or ""))
    if not runtime or not launcher:
        raise JobError("could not read the installed command list from --help")
    return runtime, launcher


def parse_command_unit(
    unit: str,
    known_runtime: set[str] | None = None,
    known_launcher: set[str] | None = None,
) -> dict | None:
    text = unit.strip()
    match = COMMAND_RE.match(text)
    if match:
        if match.group("launcher"):
            kind = "launcher"
            script_name = ""
        elif match.group("python_script"):
            script_name = match.group("python_script_name")
            kind = "runtime" if script_name in RUNTIME_SHIPPED_SCRIPTS else "maintainer"
        elif match.group("direct_script"):
            script_name = match.group("direct_script_name")
            kind = "runtime" if script_name in RUNTIME_SHIPPED_SCRIPTS else "maintainer"
        elif match.group("shorthand"):
            kind = "runtime"
            script_name = "ariadne.py"
        else:
            kind = "console"
            script_name = ""
        rest = match.group("rest").strip()
        if not rest:
            if kind != "maintainer":
                return None
            return {
                "kind": kind,
                "script": script_name,
                "positional": [],
                "flags": [],
                "text": text,
            }
        try:
            tokens = shlex.split(rest, posix=True)
        except ValueError:
            tokens = rest.split()
        if not tokens:
            return None
        positional: list[str] = []
        for token in tokens:
            token_text = token.strip()
            if token_text.startswith("-"):
                break
            if not token_text or token_text == "..." or token_text.startswith("<") or token_text.startswith("/path"):
                break
            positional.append(token_text)
        if positional and positional[0] == "...":
            return None
        flags: list[str] = []
        for token in tokens:
            if token.startswith("--"):
                name = token.split("=", 1)[0].strip().rstrip(",;.")
                if re.fullmatch(r"--[A-Za-z][A-Za-z0-9-]*", name) and name not in flags:
                    flags.append(name)
        if not positional and not flags:
            return None
        return {
            "kind": kind,
            "script": script_name,
            "positional": positional,
            "flags": flags,
            "text": text,
        }

    # Inline references such as `task-run --adapter host-session` or
    # `verify --json` name a real installed subcommand without repeating the
    # executable; accept them only when the first token is a known command.
    try:
        tokens = shlex.split(text, posix=True)
    except ValueError:
        tokens = text.split()
    if not tokens:
        return None
    first = tokens[0]
    if known_runtime and first in known_runtime:
        kind, script_name = "runtime", "ariadne.py"
    elif known_launcher and first in known_launcher:
        kind, script_name = "launcher", ""
    else:
        return None
    positional = [first]
    for token in tokens[1:]:
        token_text = token.strip()
        if token_text.startswith("-"):
            break
        if not token_text or token_text == "..." or token_text.startswith("<") or token_text.startswith("/path"):
            break
        positional.append(token_text)
    flags: list[str] = []
    for token in tokens[1:]:
        if token.startswith("--"):
            name = token.split("=", 1)[0].strip().rstrip(",;.")
            if re.fullmatch(r"--[A-Za-z][A-Za-z0-9-]*", name) and name not in flags:
                flags.append(name)
    return {
        "kind": kind,
        "script": script_name,
        "positional": positional,
        "flags": flags,
        "text": text,
    }


def command_help_text(inst: Installed, command: dict) -> tuple[bool, str, str]:
    kind = command["kind"]
    positional = list(command["positional"])
    if kind == "launcher":
        argv = [
            str(inst.venv_python), "-m", "ariadne",
            "--data-home", str(inst.data_home),
            "--skill-home", str(inst.skill_dir),
            "--codex-home", str(inst.codex_home),
            *positional, "--help",
        ]
        label = "python -m ariadne " + " ".join(positional)
    elif kind == "console":
        scripts_dir = inst.venv_python.parent
        console = scripts_dir / ("ariadne.exe" if os.name == "nt" else "ariadne")
        if not console.is_file():
            return False, "", f"the installed console script is missing: {console}"
        argv = [
            str(console),
            "--data-home", str(inst.data_home),
            "--skill-home", str(inst.skill_dir),
            "--codex-home", str(inst.codex_home),
            *positional, "--help",
        ]
        label = "ariadne " + " ".join(positional)
    else:
        script_path = inst.runtime / "scripts" / command["script"]
        if not script_path.is_file():
            return False, "", f"the installed runtime script is missing: {script_path}"
        argv = [str(inst.venv_python), str(script_path), *positional, "--help"]
        label = f"scripts/{command['script']} " + " ".join(positional)
    result = run_process(argv, cwd=inst.workspace, env=inst.env, timeout=120)
    text = (result.stdout or "") + (result.stderr or "")
    if result.returncode != 0:
        return False, text, f"{label} --help returned {result.returncode}: {text.strip()[:300]}"
    return True, text, ""


def command_problems(
    inst: Installed,
    documents: dict[str, str],
    known: tuple[set[str], set[str]] | None = None,
) -> tuple[list[str], int, list[str]]:
    problems: list[str] = []
    checked = 0
    allowlisted: set[str] = set()
    help_cache: dict[tuple, tuple[bool, str, str]] = {}
    known_runtime, known_launcher = known if known is not None else known_command_names(inst)

    def help_for(kind: str, script: str, positional: tuple[str, ...]) -> tuple[bool, str, str]:
        key = (kind, script, positional)
        if key not in help_cache:
            help_cache[key] = command_help_text(
                inst, {"kind": kind, "script": script, "positional": list(positional)}
            )
        return help_cache[key]

    def flag_accepted(help_text: str, flag: str) -> bool:
        return bool(re.search(rf"(?<![\w-]){re.escape(flag)}(?![\w-])", help_text))

    for name, text in sorted(documents.items()):
        for unit in code_units(text):
            parts = split_command_parts(unit)
            parsed = [
                parse_command_unit(part, known_runtime, known_launcher) for part in parts
            ]
            piped_list = len(parts) > 1 and any(command is not None for command in parsed)
            for part, command in zip(parts, parsed):
                if command is None:
                    if piped_list:
                        problems.append(
                            f"{name}: documented command in a piped list is not a known "
                            f"command: {part}"
                        )
                    continue
                if command["kind"] == "maintainer":
                    script = command["script"]
                    if script not in MAINTAINER_SCRIPT_REASONS:
                        problems.append(
                            f"{name}: source-checkout command is not allowlisted: {command['text']}"
                        )
                    else:
                        allowlisted.add(script)
                    continue
                checked += 1
                ok, help_text, detail = help_for(
                    command["kind"], command["script"], tuple(command["positional"])
                )
                if not ok:
                    problems.append(
                        f"{name}: documented command does not exist in the installed product: "
                        f"{command['text']} ({detail})"
                    )
                    continue
                for index in range(1, len(command["positional"])):
                    word = command["positional"][index]
                    prefix_ok, prefix_help, _prefix_detail = help_for(
                        command["kind"], command["script"], tuple(command["positional"][:index])
                    )
                    choices = listed_positional_choices(prefix_help) if prefix_ok else set()
                    if word not in choices:
                        problems.append(
                            f"{name}: documented positional word {word!r} is not a listed "
                            f"choice or subcommand of its command: {command['text']}"
                        )
                        break
                for flag in command["flags"]:
                    if not flag_accepted(help_text, flag):
                        problems.append(
                            f"{name}: documented flag {flag} is not accepted by {command['text']}"
                        )

        # A flag shown on its own in inline code is checked against the Ariadne
        # commands named in the same sentence.
        normalized = " ".join(FENCE_RE.sub("", text).split())
        for sentence in re.split(r"(?<=[.!?])\s+", normalized):
            candidates = sorted(
                command_name
                for command_name in (known_runtime | known_launcher)
                if re.search(rf"(?<![\w-]){re.escape(command_name)}(?![\w-])", sentence)
            )
            if not candidates:
                continue
            for span in INLINE_RE.findall(sentence):
                value = " ".join(span.split())
                match = re.match(r"^(--[A-Za-z][A-Za-z0-9-]*)(?:=|\s|$)", value)
                if not match:
                    continue
                flag = match.group(1)
                checked += 1
                accepted = False
                for candidate in candidates:
                    variants = []
                    if candidate in known_runtime:
                        variants.append(("runtime", "ariadne.py"))
                    if candidate in known_launcher:
                        variants.append(("launcher", ""))
                    for kind, script in variants:
                        ok, help_text, _detail = help_for(kind, script, (candidate,))
                        if ok and flag_accepted(help_text, flag):
                            accepted = True
                            break
                    if accepted:
                        break
                if not accepted:
                    problems.append(
                        f"{name}: documented flag {flag} is not accepted by the command(s) "
                        f"named in its sentence: {', '.join(candidates)}"
                    )
    return problems, checked, sorted(allowlisted)


def run_command_job(inst: Installed) -> dict:
    documents: dict[str, str] = {}
    missing: list[str] = []
    for path in documentation_paths():
        if not path.is_file():
            missing.append(str(path.relative_to(ROOT)))
            continue
        documents[path.relative_to(ROOT).as_posix()] = path.read_text(encoding="utf-8")
    if missing:
        raise JobError("documentation files are missing: " + ", ".join(missing))
    problems, checked, allowlisted = command_problems(inst, documents)
    if problems:
        raise JobError(
            f"{len(problems)} documented command problem(s): " + "; ".join(problems[:20])
        )
    return {"commands": checked, "allowlisted": allowlisted}


def run_command_negative_control(inst: Installed) -> None:
    known = known_command_names(inst)
    documents = {
        "negative-control.md": (
            "Run `python -m ariadne frobnicate`.\n\n"
            "```bash\npython -m ariadne doctor --bogus-flag\n```\n\n"
            "Run `task-start` with `--bogus-standalone-flag`.\n\n"
            "Run `python -m ariadne doctor unexpected-extra-word`.\n\n"
            "Run `ariadne.py skills-discover | skills-frobnicate`.\n"
        )
    }
    problems, _checked, _allowlisted = command_problems(inst, documents, known)
    if not any("frobnicate" in problem for problem in problems):
        raise JobError("negative control did not flag the made-up command")
    if not any("--bogus-flag" in problem for problem in problems):
        raise JobError("negative control did not flag the made-up flag")
    if not any("--bogus-standalone-flag" in problem for problem in problems):
        raise JobError("negative control did not flag the standalone made-up flag")
    if not any("unexpected-extra-word" in problem for problem in problems):
        raise JobError("negative control did not flag a bad trailing positional word")
    if not any("skills-frobnicate" in problem for problem in problems):
        raise JobError("negative control did not flag a bad name inside a piped list")


# --------------------------------------------------------------------- main

def run_cases(inst: Installed) -> tuple[list[tuple[str, bool, str]], str]:
    cases: list[tuple[str, bool, str]] = []
    notes: list[str] = []

    def run_case(name: str, function) -> object:
        try:
            detail = function()
        except Exception as exc:  # noqa: BLE001 - every failed case is reported, never hidden
            cases.append((name, False, str(exc)))
            return None
        cases.append((name, True, ""))
        return detail

    def honest_case():
        result, task = run_task_job(inst, inst.workspace, "task-honest", honest=True)
        if result.returncode != 0:
            raise CaseFailed(
                f"task-return returned {result.returncode}\n{result.stdout[-2000:]}\n{result.stderr[-1000:]}"
            )
        proof = task.get("proof") or {}
        if proof.get("acceptance_state") != "ACCEPTED":
            raise CaseFailed(f"honest task did not receive an ACCEPTED proof receipt: {proof!r}")
        if "ACCEPTED" not in result.stdout:
            raise CaseFailed("task-return output did not report the ACCEPTED verdict")
        attempt = (task.get("attempts") or [])[-1]
        if attempt.get("state") != "validated":
            raise CaseFailed(f"honest task attempt did not validate: {attempt.get('state')!r}")
        return f"proof {proof.get('proof_id')} {proof.get('acceptance_state')}"

    def lying_case():
        result, task = run_task_job(inst, inst.workspace, "task-lying", honest=False)
        if result.returncode == 0:
            raise CaseFailed("a lying return was accepted by task-return")
        attempt = (task.get("attempts") or [])[-1]
        validation = attempt.get("validation") or {}
        if validation.get("status") != "failed":
            raise CaseFailed(f"lying return was not refused by validation: {validation!r}")
        if attempt.get("state") != "failed":
            raise CaseFailed(f"lying attempt state is {attempt.get('state')!r}, not failed")
        if (task.get("proof") or {}).get("acceptance_state") == "ACCEPTED":
            raise CaseFailed("lying return carries an ACCEPTED proof receipt")
        if "ACCEPTED" in (result.stdout or "").split("VERDICT", 1)[-1]:
            raise CaseFailed("lying return printed an ACCEPTED verdict")
        return f"validation {validation.get('status')}; exit {result.returncode}"

    def creative_case():
        detail = run_creative_job(inst, inst.workspace)
        notes.append("creative sheet packet bytes: " + json.dumps(detail["bytes"], sort_keys=True))
        return f"stages {detail['packets']} packet bytes {detail['bytes']} restart {detail['restart']}"

    def forwarded_case():
        project = inst.workspace / "creative-project"
        run_root = inst.workspace / "creative-project-ariadne"
        status_result = inst.launcher("status", "--project", str(project), "--json")
        require_success(status_result, "launcher-forwarded status --json")
        status_payload = json.loads(status_result.stdout)
        if status_payload.get("current_boundary") != "S5":
            raise CaseFailed(
                "forwarded status reported boundary "
                f"{status_payload.get('current_boundary')!r}, not S5"
            )
        if Path(str(status_payload.get("project", ""))).resolve() != project.resolve():
            raise CaseFailed("forwarded status did not report the requested project")
        migrate_result = inst.launcher("migrate", "--dry-run", "--project", str(project))
        require_success(migrate_result, "launcher-forwarded migrate --dry-run")
        if (
            "Ariadne migration dry run:" not in migrate_result.stdout
            or "migration needed: no (already current)" not in migrate_result.stdout
            or str(run_root.resolve()) not in migrate_result.stdout
        ):
            raise CaseFailed(
                "forwarded migrate --dry-run output did not report the current run:\n"
                + migrate_result.stdout[-2000:]
            )
        every_command = inst.launcher("--help-all")
        require_success(every_command, "launcher-forwarded --help-all")
        if "record-revision" not in every_command.stdout:
            raise CaseFailed("--help-all did not list the runtime commands:\n" + every_command.stdout[-2000:])
        doctor_result = inst.launcher("doctor")
        require_success(doctor_result, "installed launcher doctor")
        version = (inst.runtime / "VERSION").read_text(encoding="utf-8").strip()
        if (
            f"[OK] Runtime: Ariadne {version}" not in doctor_result.stdout
            or "[X]" in doctor_result.stdout
        ):
            raise CaseFailed(
                "doctor did not report a healthy installed runtime:\n"
                + doctor_result.stdout[-4000:]
            )
        return "forwarded status and migrate matched; doctor runtime healthy"

    def command_case():
        detail = run_command_job(inst)
        if detail.get("allowlisted"):
            notes.append(
                "source-checkout commands allowlisted with reasons: "
                + ", ".join(
                    f"{script} ({MAINTAINER_SCRIPT_REASONS[script]})"
                    for script in detail["allowlisted"]
                )
            )
        return f"{detail['commands']} documented command occurrence(s) checked"

    def negative_control_case():
        run_command_negative_control(inst)
        return "made-up command, flag, trailing positional word and piped-list name all rejected"

    run_case("small task reaches an ACCEPTED proof receipt", honest_case)
    run_case("lying task return is not accepted", lying_case)
    run_case("creative project prepares every stage S1-S5 without missing input", creative_case)
    run_case("launcher forwards runtime commands and doctor reports a healthy runtime", forwarded_case)
    run_case("documented commands and flags exist in the installed product", command_case)
    run_case("command check negative control rejects made-up commands, flags and positional words", negative_control_case)
    return cases, "\n".join(notes)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--wheel",
        help="use an already built ariadne-*.whl instead of building one from this checkout",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cases: list[tuple[str, bool, str]] = []
    notes = ""
    try:
        with temporary_workspace() as workspace:
            wheel = build_wheel(workspace, args.wheel)
            inst = prepare_install(workspace, wheel)
            cases, notes = run_cases(inst)
    except Exception as exc:  # noqa: BLE001 - report setup failure honestly
        print("ARIADNE INSTALLED JOB SELF-TEST\n")
        print(f"SETUP FAILED: {exc}")
        print("\nFAILED 0/1")
        return 1

    print("ARIADNE INSTALLED JOB SELF-TEST\n")
    for name, passed, detail in cases:
        print(("ok    " if passed else "FAIL  ") + name)
        if not passed:
            print("      " + detail.replace("\n", "\n      ")[:4000])
    if notes:
        print("\n" + notes)
    failed = [name for name, passed, _detail in cases if not passed]
    print(f"\n{'FAILED' if failed else 'PASS'}  {len(cases) - len(failed)}/{len(cases)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
