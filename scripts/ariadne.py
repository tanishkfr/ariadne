#!/usr/bin/env python3
"""Calm runtime controller for Ariadne.

This script hides packet IDs, parent discovery, evidence paths, provider
preflight, and continuation mechanics from the operator. It delegates canonical
transport to prepare-stage.py and never owns routing or gate policy.

Run `python scripts/ariadne.py --self-test` for deterministic positive and
negative controls.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Mapping


# Installed runtimes are immutable and hash-verified. Dynamic helper imports
# must never create __pycache__ files beside canonical runtime sources.
sys.dont_write_bytecode = True


ROOT = Path(__file__).resolve().parent.parent
STATE_NAME = "ariadne-run.json"
LOG_NAME = "OPERATIONS.md"
PREFLIGHT_NAME = "provider-preflight.json"
TELEMETRY_NAME = "worker-telemetry.jsonl"
FRIENDLY_STAGES = {
    "S1": "project brief",
    "S2": "focused research",
    "S3": "design direction",
    "S4A": "implementation plan",
    "S4B": "implementation and mechanical QA",
    "T1": "task implementation",
    "S5": "independent review",
    "S6": "retrospective",
}
EXPECTED_STAGE_OUTPUTS = {
    "S1": ["PROJECT.md", "AGENTS.md"],
    "S2": ["RESEARCH.md"],
    "S3": ["DESIGN.md", "AGENTS.md"],
    "S4A": ["HANDOFF.md", "AGENTS.md"],
    "S6": ["RETROSPECTIVE.md", "AGENTS.md"],
}
REVIEW_HEADINGS = [
    "Judgement",
    "Accepted patterns",
    "Feel tests",
    "Review lenses",
    "Findings",
    "Review recommendation",
]
HUMAN_INTERVENTION_CATEGORIES = (
    "manual-setup", "file-movement", "prompt-discovery", "routine-confirmation",
    "creative-decision", "external-provider-launch", "review-decision", "unclassified",
)


class RuntimeError_(RuntimeError):
    pass


def load_transport():
    path = ROOT / "scripts" / "prepare-stage.py"
    spec = importlib.util.spec_from_file_location("ariadne_transport", path)
    if spec is None or spec.loader is None:
        raise RuntimeError_("Ariadne transport helper could not be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TRANSPORT = load_transport()
WORKER_ROLE_ORDER = {role: index for index, role in enumerate(TRANSPORT.WORKER_ROLES)}


def load_engine():
    """Load the AR-201 orchestration core from the same checkout (no installation required)."""
    package = ROOT / "src" / "ariadne_engine" / "__init__.py"
    if not package.is_file():
        raise RuntimeError_(
            "The Ariadne orchestration core is missing from this runtime: " + str(package)
        )
    spec = importlib.util.spec_from_file_location(
        "ariadne_engine", package, submodule_search_locations=[str(package.parent)]
    )
    if spec is None or spec.loader is None:
        raise RuntimeError_("Ariadne orchestration core could not be loaded")
    module = importlib.util.module_from_spec(spec)
    sys.modules["ariadne_engine"] = module
    spec.loader.exec_module(module)
    return module


ENGINE = load_engine()
CONTRACTS = ENGINE.contracts
STATEMACHINE = ENGINE.statemachine
POLICY = ENGINE.policy
REVIEWS = ENGINE.review
PERSISTENCE = ENGINE.persistence
ENGINE_API = ENGINE.api
EXECUTION = ENGINE.execution
ROUTING = ENGINE.routing
CONTEXT = ENGINE.context
RECOVERY = ENGINE.recovery
EVENTS = ENGINE.events
DESIGN = ENGINE.design
REFERENCES = ENGINE.references
COMPONENTS = ENGINE.components
RENDER = ENGINE.render
CRITIQUE = ENGINE.critique
CAPABILITIES = ENGINE.capabilities
VERIFICATION = ENGINE.verification
PROVENANCE = ENGINE.provenance
DESIGN_REFERENCE = ENGINE.design_reference
REFERENCE_SETS = DESIGN_REFERENCE.sets
# AR-221 grounded design execution. The plan, the inventory and the trace are
# aliased separately rather than through a package attribute, so a verb that only
# inspects the trace does not pull the compiler into the process.
IMPLEMENTATION_PLAN = ENGINE.design_execution.plan
IMPLEMENTATION_CHANGES = ENGINE.design_execution.changes
# AR-204 harness economics. The runtime exposes the same engine functions the API
# and the benchmark drive, so no optimisation rule is duplicated on a surface.
ECONOMICS = ENGINE.economics
EFFICIENCY = ENGINE.efficiency
MEASUREMENT = ENGINE.measurement
MODEL_EVIDENCE = ENGINE.model_evidence
CONTINUATION = ENGINE.continuation
SKILL_INTEL = ENGINE.skill_intelligence
HARNESS = ENGINE.harness
TOOLING = ENGINE.tooling
# Ariadne 2.3A universal task entry. The runtime drives the engine's
# interpretation, plan, and skill selection; it owns no classification rule of
# its own, so the CLI and the programmatic API cannot disagree about a route.
TASKS = ENGINE.tasks
SKILLS = ENGINE.skills
# Ariadne 2.3B task execution. Worker adapters, preflight, task records and the
# skill-evidence ledger live in one engine module; the CLI owns transport,
# execution identities and persistence, and calls into it rather than keeping a
# second copy of any orchestration rule.
TASKX = ENGINE.task_execution
# Ariadne 2.3C. The runtime wires three engine surfaces into the existing
# lifecycle without owning any rule of its own: the AR-222 rendered-evidence
# pipeline stays the single authority for browser captures, project memory stays
# a derived store inside the run state, and the external-skill trust boundary
# stays an engine function the CLI only invokes.
RENDEREDC = ENGINE.rendered_critique
ACCEPTANCE_INTEGRATIONS = ENGINE.acceptance.integrations
MEMORY = ENGINE.memory
XSKILLS = ENGINE.external_skills
ARTIFACTS = ENGINE.artifacts
HISTORY = ENGINE.history
ORCHESTRATION = ENGINE.orchestration
PROMPTING = ENGINE.prompting
SERIALIZATION = ENGINE.serialization
MIGRATION = ENGINE.migration
PROOF = ENGINE.proof
CREATIVE_PROOF = ENGINE.creative_proof
HOST = ENGINE.host

# The run-state *file* schema is unchanged in AR-201: new authority lives in
# versioned records inside the state, so published runtimes keep reading it.
RUNTIME_SCHEMA = CONTRACTS.SCHEMA_RUN
ENGINE_ERRORS = (CONTRACTS.EngineError,)
def _runtime_module():
    """The loaded runtime module, resolved when the API is actually used."""
    return sys.modules.get(__name__)


ENGINE_API.bind(_runtime_module)
PERSISTENCE.bind_logger(
    lambda run_root, report: (
        append_log(
            run_root,
            "Run state migrated",
            "A readable run state written before the AR-201 engine contract was upgraded explicitly.",
            (
                f"schema {report.get('from_version')} -> record contract {report.get('to_version')}; "
                f"backup {report.get('backup') or 'already present'}; "
                "no approval was created and no gate was granted."
            ),
            [str(run_root / STATE_NAME)],
            "Explicit, additive, reversible by restoring the preserved pre-migration file.",
            "Re-check any human gate this run still needs.",
        ),
        append_worker_telemetry(
            run_root,
            "state-migration",
            provider=str(report.get("engine_contract", "ariadne-engine-1")),
            model=f"schema {report.get('from_version')} -> {report.get('to_version')}",
            failure_reason="none",
        ),
    )
)



def load_reasoners():
    path = ROOT / "scripts" / "reasoners.py"
    spec = importlib.util.spec_from_file_location("ariadne_reasoners", path)
    if spec is None or spec.loader is None:
        raise RuntimeError_("Ariadne reasoner helper could not be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


REASONERS = load_reasoners()


def load_creative_intelligence():
    path = ROOT / "scripts" / "creative-intelligence.py"
    spec = importlib.util.spec_from_file_location("ariadne_creative_intelligence", path)
    if spec is None or spec.loader is None:
        raise RuntimeError_("Ariadne creative-intelligence helper could not be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CREATIVE = load_creative_intelligence()


def load_creative_operations():
    path = ROOT / "scripts" / "creative-operations.py"
    spec = importlib.util.spec_from_file_location("ariadne_creative_operations", path)
    if spec is None or spec.loader is None:
        raise RuntimeError_("Ariadne creative-operations helper could not be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


OPERATIONS = load_creative_operations()

# The engine owns gate policy and continuation preconditions; the transport and
# the two creative ledgers stay where they are and are injected, never re-implemented.
POLICY.bind(transport=TRANSPORT, creative=CREATIVE, operations=OPERATIONS)


# The controller is split by job into scripts/controller. Each part runs in this
# module's globals, in this order, exactly as when it was one file.
CONTROLLER_PARTS = (
    "run_state",  # files, run state, locks, run roots, logs and packet allocation
    "project",  # the project workflow: start, status, reasoner choice and discovery
    "task_entry",  # a plain request becomes a plan, and task-start prepares it
    "task_execution",  # workers, their returns, validation, repair and rendering
    "skills_memory",  # external skills and project memory
    "task_review",  # task-run, review, acceptance, recovery and status
    "stages",  # provider preflight, returns, validation, review and the human gates
    "design",  # creative intelligence, operations and design work
    "advance",  # notes, authorization, restart, advance and contract checks
    "evidence",  # engine events, host, capabilities, proof and migration
    "cli",  # the command line: parser, reports and main
)
for _part in CONTROLLER_PARTS:
    _source = ROOT / "scripts" / "controller" / f"{_part}.py"
    exec(compile(_source.read_text(encoding="utf-8"), str(_source), "exec"), globals())


if __name__ == "__main__":
    sys.exit(main())
