#!/usr/bin/env python3
"""Project-local creative planning, provenance, and anti-assertion checks.

This module owns a small evidence schema, not creative policy. Canonical Ariadne
skills and policies still decide what good research and design mean. The
ledger records what was selected, what actually ran, which source artifact
supports an inspection claim, and where a result was used downstream.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import re
import shutil
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
SCHEMA_VERSION = 2
SUPPORTED_SCHEMA_VERSIONS = (1, 2)
LEDGER_RELATIVE = Path(".ariadne") / "creative-evidence.json"
CAPABILITY_REGISTRY = ROOT / "references" / "capabilities.json"
LEVELS = ("low", "medium", "high")
DIMENSIONS = (
    "novelty",
    "uncertainty",
    "visual_dependence",
    "technical_uncertainty",
    "domain_complexity",
    "reference_sensitivity",
    "generic_risk",
    "interaction_complexity",
    "asset_uncertainty",
    "motion_dependence",
)
SKILL_STATES = ("recommended", "invoked", "completed", "used", "skipped", "failed")
SKILL_TRANSITIONS = {
    "recommended": {"invoked", "skipped"},
    "invoked": {"completed", "failed"},
    "completed": {"used", "invoked", "completed"},
    "used": {"used"},
    "skipped": set(),
    "failed": set(),
}
REFERENCE_STATES = ("found", "inspected", "inaccessible")
INSPECTION_KINDS = ("content", "visual", "interaction")
RESOURCE_CATEGORIES = (
    "library", "framework", "browser-api", "font", "icon-set", "asset-source",
    "image-source", "technique", "design-tool", "component-primitive",
)
RESOURCE_DECISIONS = ("use", "do-not-use", "defer")
CLAIM_STATUSES = ("OBSERVED", "SUPPORTED", "INFERRED", "HYPOTHESIS", "ASSUMPTION")
STAGE_ORDER = {"S1": 1, "S2": 2, "S3": 3, "S4A": 4, "S4B": 5, "S5": 6}


class CreativeError(RuntimeError):
    pass


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replace_with_retry(
    source: Path,
    target: Path,
    *,
    attempts: int = 10,
    replace=None,
    sleep=None,
) -> None:
    """Complete one atomic replace despite short Windows sharing violations."""
    replace = replace or (lambda old, new: old.replace(new))
    sleep = sleep or time.sleep
    last_error = None
    for attempt in range(attempts):
        try:
            replace(source, target)
            return
        except (PermissionError, OSError) as exc:
            last_error = exc
            if attempt + 1 < attempts:
                sleep(0.05 * (attempt + 1))
    if last_error is not None:
        raise last_error


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        replace_with_retry(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CreativeError(f"creative evidence is malformed: {exc}") from exc
    if not isinstance(value, dict):
        raise CreativeError("creative evidence must be a JSON object")
    return value


def ledger_path(project: Path) -> Path:
    return project.resolve() / LEDGER_RELATIVE


def evidence_record(path: Path, project: Path) -> dict:
    path = path.resolve()
    project = project.resolve()
    try:
        path.relative_to(project)
        project_local = True
    except ValueError:
        project_local = False
    if not project_local:
        try:
            transport = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            transport = {}
        if not (
            path.name == "manifest.json"
            and Path(str(transport.get("project", ""))).resolve() == project
            and str(transport.get("packet_id", "")).strip()
            and str(transport.get("packet_sha256", "")).strip()
        ):
            raise CreativeError(
                "creative evidence must stay inside the project repository or be its verified packet manifest"
            )
    if not path.is_file() or path.stat().st_size == 0:
        raise CreativeError(f"evidence artifact is missing or empty: {path}")
    lowered = path.name.lower()
    if (
        lowered == ".env"
        or lowered.startswith(".env.")
        or lowered in {"id_rsa", "id_ed25519"}
        or lowered.endswith((".key", ".pem", ".p12", ".pfx"))
        or any(token in lowered for token in ("credential", "secret", "token"))
    ):
        raise CreativeError("credential files cannot be creative evidence")
    return {"path": str(path), "sha256": digest(path)}


def ledger_project(ledger: dict) -> Path:
    value = str(ledger.get("project", "")).strip()
    if not value:
        raise CreativeError("creative evidence has no project root")
    return Path(value).resolve()


def _assessment_item(assessment: dict, name: str) -> dict:
    value = assessment.get("characteristics", {}).get(name)
    if not isinstance(value, dict):
        raise CreativeError(f"creative assessment is missing characteristic: {name}")
    level = value.get("level")
    reason = str(value.get("reason", "")).strip()
    if level not in LEVELS or not reason:
        raise CreativeError(f"creative assessment characteristic {name} needs level and reason")
    return {"level": level, "reason": reason}


def validate_assessment(assessment: dict) -> dict:
    if not isinstance(assessment, dict):
        raise CreativeError("creative assessment must be a JSON object")
    normalised = {"characteristics": {}}
    for name in DIMENSIONS:
        normalised["characteristics"][name] = _assessment_item(assessment, name)
    normalised["references_supplied"] = bool(assessment.get("references_supplied", False))
    alternative = assessment.get("alternatives_helpful")
    if not isinstance(alternative, dict) or not isinstance(alternative.get("value"), bool):
        raise CreativeError("alternatives_helpful needs a boolean value and reason")
    alternative_reason = str(alternative.get("reason", "")).strip()
    if not alternative_reason:
        raise CreativeError("alternatives_helpful needs a reason")
    normalised["alternatives_helpful"] = {
        "value": alternative["value"], "reason": alternative_reason
    }
    social = assessment.get("social_request", {"value": False, "request": ""})
    if not isinstance(social, dict) or not isinstance(social.get("value"), bool):
        raise CreativeError("social_request needs a boolean value")
    social_request = str(social.get("request", "")).strip()
    if social["value"] and not social_request:
        raise CreativeError("an activated social strategy needs the user's explicit request")
    normalised["social_request"] = {"value": social["value"], "request": social_request}
    capability_needs = assessment.get("capability_needs", [])
    if not isinstance(capability_needs, list):
        raise CreativeError("capability_needs must be a list")
    normalised["capability_needs"] = []
    for index, need in enumerate(capability_needs, 1):
        if not isinstance(need, dict):
            raise CreativeError(f"capability need {index} must be an object")
        row = {
            "id": str(need.get("id") or f"capability-{index}").strip(),
            "capability": str(need.get("capability", "")).strip(),
            "reason": str(need.get("reason", "")).strip(),
            "necessary": bool(need.get("necessary", True)),
            "existing_solution": need.get("existing_solution"),
            "native_solution": need.get("native_solution"),
            "project_local_solution": need.get("project_local_solution"),
            "approved_dependency": need.get("approved_dependency"),
            "excluded_candidates": need.get("excluded_candidates", []),
        }
        if not row["id"] or not row["capability"] or not row["reason"]:
            raise CreativeError(f"capability need {index} needs id, capability, and reason")
        for label in (
            "existing_solution", "native_solution", "project_local_solution",
            "approved_dependency",
        ):
            candidate = row[label]
            if candidate is not None and (
                not isinstance(candidate, dict)
                or not isinstance(candidate.get("suitable"), bool)
                or not str(candidate.get("name", "")).strip()
                or not str(candidate.get("reason", "")).strip()
            ):
                raise CreativeError(f"capability need {row['id']} has malformed {label}")
        if not isinstance(row["excluded_candidates"], list) or any(
            not isinstance(item, dict)
            or not str(item.get("id", "")).strip()
            or not str(item.get("reason", "")).strip()
            for item in row["excluded_candidates"]
        ):
            raise CreativeError(f"capability need {row['id']} has malformed exclusions")
        normalised["capability_needs"].append(row)
    capability_ids = [item["id"] for item in normalised["capability_needs"]]
    if len(capability_ids) != len(set(capability_ids)):
        raise CreativeError("capability need IDs must be unique")
    questions = assessment.get("research_questions", [])
    if not isinstance(questions, list):
        raise CreativeError("research_questions must be a list")
    normalised["research_questions"] = []
    for index, question in enumerate(questions, 1):
        if not isinstance(question, dict):
            raise CreativeError(f"research question {index} must be an object")
        row = {
            "id": str(question.get("id") or f"rq-{index}"),
            "question": str(question.get("question", "")).strip(),
            "reason": str(question.get("reason", "")).strip(),
            "strategy": str(question.get("strategy", "")).strip(),
            "kind": str(question.get("kind", "")).strip(),
            "blocking": bool(question.get("blocking", False)),
            "status": "planned",
        }
        if not all(row[key] for key in ("question", "reason", "strategy")):
            raise CreativeError(f"research question {row['id']} needs question, reason, and strategy")
        if row["kind"] not in ("reference", "technical", "domain", "resource", "asset"):
            raise CreativeError(f"research question {row['id']} has unsupported kind")
        normalised["research_questions"].append(row)
    ids = [item["id"] for item in normalised["research_questions"]]
    if len(ids) != len(set(ids)):
        raise CreativeError("research question IDs must be unique")
    return normalised


def load_capability_registry(path: Path | None = None) -> dict:
    path = CAPABILITY_REGISTRY if path is None else Path(path)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CreativeError(f"capability registry is unavailable or malformed: {exc}") from exc
    if not isinstance(value, dict) or value.get("schema_version") != 1:
        raise CreativeError("capability registry has an unsupported schema")
    checked_on = str(value.get("checked_on", ""))
    try:
        checked_date = datetime.strptime(checked_on, "%Y-%m-%d").date()
    except ValueError as exc:
        raise CreativeError("capability registry checked_on must be a real YYYY-MM-DD date") from exc
    reverify = value.get("reverify_after_days")
    if not isinstance(reverify, int) or reverify <= 0:
        raise CreativeError("capability registry needs a positive freshness window")
    entries = value.get("entries")
    if not isinstance(entries, list) or not entries:
        raise CreativeError("capability registry needs entries")
    ids = []
    required = (
        "id", "name", "capabilities", "status", "resolved_revision",
        "official_url", "licence", "licence_url", "acquisition",
        "design_authority", "notes",
    )
    for entry in entries:
        if not isinstance(entry, dict) or any(not entry.get(field) for field in required):
            raise CreativeError("capability registry entry is incomplete")
        if not isinstance(entry.get("capabilities"), list) or not entry["capabilities"]:
            raise CreativeError(f"capability registry entry has no capabilities: {entry.get('id')}")
        for flag in ("writes_project", "runtime_code", "agent_instructions", "hooks_or_mcp"):
            if not isinstance(entry.get(flag), bool):
                raise CreativeError(f"capability registry entry lacks boolean {flag}: {entry.get('id')}")
        ids.append(entry["id"])
    if len(ids) != len(set(ids)):
        raise CreativeError("capability registry IDs must be unique")
    result = dict(value)
    result["stale"] = (
        datetime.now().astimezone().date() - checked_date
    ).days > reverify
    return result


def capability_plan(assessment: dict, registry: dict) -> list[dict]:
    """Choose the first sufficient rung; this never selects or installs a package."""
    entries = registry.get("entries", [])
    stale = bool(registry.get("stale"))
    plan = []
    for need in assessment.get("capability_needs", []):
        rejected = [dict(item) for item in need.get("excluded_candidates", [])]
        excluded = {item["id"] for item in rejected}
        if not need.get("necessary", True):
            action, candidates = "skip-unnecessary", []
        elif (need.get("existing_solution") or {}).get("suitable"):
            action, candidates = "existing-project", [need["existing_solution"]["name"]]
        elif (need.get("native_solution") or {}).get("suitable"):
            action, candidates = "native-platform", [need["native_solution"]["name"]]
        elif (need.get("project_local_solution") or {}).get("suitable"):
            action, candidates = "project-local", [need["project_local_solution"]["name"]]
        elif (need.get("approved_dependency") or {}).get("suitable"):
            action, candidates = "approved-dependency", [need["approved_dependency"]["name"]]
        else:
            matching = [
                entry for entry in entries
                if need["capability"] in entry.get("capabilities", [])
                and entry.get("id") not in excluded
                and entry.get("status") not in ("research-only-unpinned",)
            ]
            if stale or not matching:
                action, candidates = "bounded-external-discovery", []
            elif len(matching) == 1:
                action, candidates = "registered-candidate", [matching[0]["id"]]
            else:
                action, candidates = "compare-registered", [item["id"] for item in matching]
        plan.append({
            "id": need["id"],
            "capability": need["capability"],
            "action": action,
            "candidates": candidates,
            "rejected": rejected,
            "install_authority": "none — human G2 required",
        })
    return plan


def research_depth(assessment: dict) -> str:
    values = assessment["characteristics"]
    scored = [values[name]["level"] for name in DIMENSIONS[:7]]
    score = sum({"low": 0, "medium": 1, "high": 2}[level] for level in scored)
    highs = scored.count("high")
    if highs >= 3 or score >= 9:
        return "deep"
    if highs or score >= 3 or assessment["research_questions"]:
        return "standard"
    return "minimal"


def _skill(
    name: str,
    stage: str,
    mandatory: bool,
    reason: str,
    question: str,
    inputs: list[str],
    output: str,
    selected: bool = True,
) -> dict:
    recorded = now()
    return {
        "name": name,
        "stage": stage,
        "mandatory": mandatory,
        "selected": selected,
        "reason": reason,
        "question": question,
        "inputs": inputs,
        "expected_output": output,
        "state": "recommended" if selected else "skipped",
        "history": [{
            "state": "recommended" if selected else "skipped",
            "recorded_at": recorded,
            "reason": reason,
        }],
    }


def create_ledger(project: Path, assessment_value: dict) -> dict:
    project = project.resolve()
    assessment = validate_assessment(assessment_value)
    c = assessment["characteristics"]
    supplied = assessment["references_supplied"]
    reference_level = max(
        (c["visual_dependence"]["level"], c["reference_sensitivity"]["level"], c["generic_risk"]["level"]),
        key=LEVELS.index,
    )
    reference_selected = supplied or reference_level != "low"
    reference_mandatory = supplied or reference_level == "high"
    component_level = max(
        (c["technical_uncertainty"]["level"], c["interaction_complexity"]["level"]),
        key=LEVELS.index,
    )
    registry = load_capability_registry() if assessment["capability_needs"] else None
    capability_choices = capability_plan(assessment, registry) if registry else []
    capability_research = any(
        item["action"] in (
            "registered-candidate", "compare-registered", "bounded-external-discovery"
        )
        for item in capability_choices
    )
    component_selected = component_level != "low" or capability_research
    technical_questions = [
        item for item in assessment["research_questions"]
        if item["kind"] in ("technical", "resource", "domain")
    ]
    technical_selected = bool(technical_questions) or c["technical_uncertainty"]["level"] != "low"
    asset_selected = c["asset_uncertainty"]["level"] != "low" or any(
        item["kind"] == "asset" for item in assessment["research_questions"]
    )
    motion_selected = c["motion_dependence"]["level"] != "low"
    visual_qa_selected = any(
        c[name]["level"] != "low"
        for name in ("visual_dependence", "interaction_complexity", "motion_dependence", "generic_risk")
    )
    creative_review_selected = visual_qa_selected or c["novelty"]["level"] == "high"
    social_selected = assessment["social_request"]["value"]

    skills = [
        _skill("intake", "S1", True, "Every project needs a falsifiable brief before creative work.",
               "What problem, audience, outcome, constraints, and non-goals define the work?",
               ["ordinary-language request"], "PROJECT.md"),
        _skill("technical-research", "S2", any(item["blocking"] for item in technical_questions),
               "A current fact or implementation uncertainty needs evidence." if technical_selected else
               "No current fact or technical uncertainty needs a separate research pass.",
               "Which external facts or techniques must be verified before direction?",
               ["PROJECT.md open questions", "research plan"], "RESEARCH.md", technical_selected),
        _skill("reference-analysis", "S3", reference_mandatory,
               "The visual language is reference-sensitive or at risk of becoming generic." if reference_selected else
               "The project can derive its direction from its subject without external visual references.",
               "Which inspected mechanisms can inform a project-specific direction without copying a surface?",
               ["PROJECT.md", "retrieval or visual evidence"], "reference mechanisms and trace records",
               reference_selected),
        _skill("component-research", "S3", component_level == "high",
               "A non-trivial interaction or technical mechanism needs comparison." if component_selected else
               "No non-trivial interaction currently justifies component research.",
               "What technique meets the interaction requirement with the least dependency cost?",
               ["interaction requirement", "source evidence"], "technique and build-or-install decision",
               component_selected),
        _skill("motion", "S3", c["motion_dependence"]["level"] == "high",
               "Motion carries project meaning." if motion_selected else "Motion is not required by the current brief.",
               "What structural purpose would motion serve?", ["PROJECT.md"], "motion rationale", motion_selected),
        _skill("asset-research", "S3", c["asset_uncertainty"]["level"] == "high",
               "The direction may depend on unresolved assets or licences." if asset_selected else
               "No unresolved asset need currently warrants research.",
               "Which assets are necessary, obtainable, and licensable?", ["PROJECT.md"], "asset decision", asset_selected),
        _skill("design-direction", "S3", True, "Every build mode needs a testable direction before G1.",
               "What thesis, tension, signature, and rejection set make this project specific?",
               ["PROJECT.md", "completed selected research"], "DESIGN.md"),
        _skill("implementation-planning", "S4A", True, "Approved direction must become bounded build context.",
               "What exactly should the implementer build and preserve?", ["PROJECT.md", "DESIGN.md"], "HANDOFF.md"),
        _skill("QA", "S4B", True, "Implementation claims need mechanical evidence.",
               "Does the implementation meet the approved requirements?", ["HANDOFF.md", "built project"], "QA.md"),
        _skill("visual-qa", "S4B", c["visual_dependence"]["level"] == "high",
               "Rendered project-specific behaviour needs evidence." if visual_qa_selected else
               "No visual, interaction, motion, or genericness risk currently justifies a visual pass.",
               "Which thesis-critical behaviours and responsive transformations need rendered evidence?",
               ["locked DESIGN.md", "rendered target", ".ariadne/creative-operations.json"],
               "visual evidence and drift findings", visual_qa_selected),
        _skill("creative-review", "S4B", c["generic_risk"]["level"] == "high",
               "The rendered result needs an actionable creative-quality judgement." if creative_review_selected else
               "The current project does not justify a separate internal creative review.",
               "Is the implemented result actually strong, and what single change matters most?",
               ["rendered visual evidence", "approved requirement trace"],
               "creative review event", creative_review_selected),
        _skill("independent-review", "S5", True, "Creative quality needs judgement isolated from build context.",
               "Is the finished work strong enough for the intended audience?", ["isolated live target"], "QA judgement"),
        _skill("social-strategy", "optional", social_selected,
               "The user explicitly requested a project-aware social strategy." if social_selected else
               "No explicit social strategy request exists; this optional capability stays off.",
               "Which audience, platforms, content sequence, and evidence fit this specific project?",
               ["project context", "current inspected platform evidence", "voice examples if supplied"],
               "SOCIAL-STRATEGY.md", social_selected),
    ]
    created = now()
    return {
        "schema_version": SCHEMA_VERSION,
        "project": str(project),
        "created_at": created,
        "updated_at": created,
        "research_depth": research_depth(assessment),
        "assessment": assessment,
        "capability_registry": (
            {
                "path": str(CAPABILITY_REGISTRY),
                "sha256": digest(CAPABILITY_REGISTRY),
                "checked_on": registry["checked_on"],
                "stale": registry["stale"],
            }
            if registry else None
        ),
        "capability_plan": capability_choices,
        "skills": skills,
        "references": [],
        "resources": [],
        "decisions": [],
        "conflicts": [],
        "directions": [],
    }


def load_ledger(project: Path) -> dict | None:
    path = ledger_path(project)
    return read_json(path) if path.is_file() else None


def save_ledger(project: Path, ledger: dict) -> Path:
    ledger["updated_at"] = now()
    path = ledger_path(project)
    write_json(path, ledger)
    return path


def _skill_by_name(ledger: dict, name: str) -> dict:
    matches = [item for item in ledger.get("skills", []) if item.get("name") == name]
    if len(matches) != 1:
        raise CreativeError(f"creative plan does not contain one skill named {name}")
    return matches[0]


def activate_optional_skill(ledger: dict, event: dict) -> None:
    name = str(event.get("skill", "")).strip()
    request = str(event.get("explicit_request", "")).strip()
    skill = _skill_by_name(ledger, name)
    if skill.get("mandatory"):
        raise CreativeError("mandatory creative work cannot use optional late activation")
    if skill.get("state") != "skipped":
        raise CreativeError(f"optional late activation requires a skipped skill: {name}")
    if not request:
        raise CreativeError("optional late activation needs the user's explicit request")
    skill["selected"] = True
    skill["state"] = "recommended"
    skill["reason"] = "The user explicitly activated this optional capability after intake."
    skill.setdefault("history", []).append({
        "state": "recommended",
        "activated_by": request,
        "recorded_at": now(),
    })


def record_skill_event(ledger: dict, event: dict) -> None:
    name = str(event.get("skill", "")).strip()
    state = str(event.get("state", "")).strip()
    skill = _skill_by_name(ledger, name)
    if state not in SKILL_STATES[1:]:
        raise CreativeError(f"unsupported skill evidence state: {state}")
    current = skill.get("state")
    packet_id = str(event.get("packet_id", "") or "").strip()
    previous_packet = str((skill.get("history") or [{}])[-1].get("packet_id", "") or "")
    # A review-directed correction runs the same skill again for a new packet.
    # The second execution is a new evidence cycle, not a rewind: it must name
    # the new packet, and a completed -> completed duplicate is idempotent only
    # when it is the same packet.
    if state == "invoked" and current == "completed":
        if not packet_id or packet_id == previous_packet:
            raise CreativeError(
                f"skill {name} is already completed; re-invoking it requires the new packet id "
                "that the correction is producing evidence for"
            )
    if state == "completed" and current == "completed":
        if packet_id and packet_id == previous_packet:
            return
        if not packet_id:
            raise CreativeError(
                f"skill {name} is already completed; a second completion requires the new packet id"
            )
    if state not in SKILL_TRANSITIONS.get(current, set()):
        raise CreativeError(f"invalid skill transition for {name}: {current} -> {state}")
    if state == "skipped" and skill.get("mandatory"):
        raise CreativeError(f"mandatory skill cannot be skipped: {name}")
    row = {"state": state, "recorded_at": now()}
    if packet_id:
        row["packet_id"] = packet_id
    reason = str(event.get("reason", "")).strip()
    if state in ("skipped", "failed"):
        if not reason:
            raise CreativeError(f"{state} skill evidence needs a reason")
        row["reason"] = reason
    if state == "invoked":
        row["evidence"] = evidence_record(
            Path(str(event.get("evidence_path", ""))), ledger_project(ledger)
        )
    if state == "completed":
        row["output"] = evidence_record(
            Path(str(event.get("output_path", ""))), ledger_project(ledger)
        )
        usefulness = str(event.get("usefulness", "useful"))
        if usefulness not in ("useful", "not-useful"):
            raise CreativeError("completed skill usefulness must be useful or not-useful")
        row["usefulness"] = usefulness
        row["result"] = str(event.get("result", "")).strip() or "output recorded"
    if state == "used":
        if skill.get("history", [])[-1].get("usefulness") == "not-useful":
            raise CreativeError(f"skill output recorded as not useful cannot be marked used: {name}")
        row["downstream"] = evidence_record(
            Path(str(event.get("downstream_path", ""))), ledger_project(ledger)
        )
        decisions = event.get("decision_ids", [])
        known = {item.get("id") for item in ledger.get("decisions", [])}
        if not isinstance(decisions, list) or not decisions or any(item not in known for item in decisions):
            raise CreativeError("used skill evidence needs existing downstream decision IDs")
        row["decision_ids"] = decisions
    skill["state"] = state
    skill.setdefault("history", []).append(row)


def record_reference(ledger: dict, event: dict) -> None:
    reference_id = str(event.get("id", "")).strip()
    source = str(event.get("source", "")).strip()
    state = str(event.get("state", "")).strip()
    if not reference_id or not source or state not in REFERENCE_STATES:
        raise CreativeError("reference evidence needs id, source, and a valid state")
    existing = next((item for item in ledger.get("references", []) if item.get("id") == reference_id), None)
    if existing and existing.get("source") != source:
        raise CreativeError(f"reference ID {reference_id} already records a different source")
    if existing and existing.get("state") != "found":
        raise CreativeError(f"reference evidence is already terminal: {reference_id}")
    row = existing or {"id": reference_id, "source": source, "found_at": now(), "used_by": []}
    row["state"] = state
    if state == "inspected":
        kind = str(event.get("inspection", "")).strip()
        observations = event.get("observations", [])
        mechanisms = event.get("mechanisms", [])
        if kind not in INSPECTION_KINDS:
            raise CreativeError("inspected reference needs content, visual, or interaction inspection")
        if not isinstance(observations, list) or not observations or not all(str(item).strip() for item in observations):
            raise CreativeError("inspected reference needs concrete observations")
        if not isinstance(mechanisms, list) or len(mechanisms) > 2:
            raise CreativeError("a reference may contribute at most two mechanisms")
        row.update({
            "inspected_at": str(event.get("inspected_at") or now()),
            "inspection": kind,
            "evidence": evidence_record(
                Path(str(event.get("evidence_path", ""))), ledger_project(ledger)
            ),
            "observations": [str(item).strip() for item in observations],
            "mechanisms": [str(item).strip() for item in mechanisms if str(item).strip()],
            "why_it_matters": str(event.get("why_it_matters", "")).strip(),
            "borrow": str(event.get("borrow", "")).strip(),
            "reject": str(event.get("reject", "")).strip(),
        })
        if not all(row[key] for key in ("why_it_matters", "borrow", "reject")):
            raise CreativeError("inspected reference needs why, borrow, and reject decisions")
    elif state == "inaccessible":
        blocker = str(event.get("blocker", "")).strip()
        if not blocker:
            raise CreativeError("inaccessible reference needs the observed blocker")
        if event.get("observations") or event.get("mechanisms"):
            raise CreativeError("an inaccessible reference cannot carry observations or mechanisms")
        row.update({"attempted_at": str(event.get("attempted_at") or now()), "blocker": blocker})
        if event.get("evidence_path"):
            row["attempt_evidence"] = evidence_record(
                Path(str(event["evidence_path"])), ledger_project(ledger)
            )
    if not existing:
        ledger.setdefault("references", []).append(row)


def record_resource(ledger: dict, event: dict) -> None:
    resource_id = str(event.get("id", "")).strip()
    name = str(event.get("name", "")).strip()
    category = str(event.get("category", "")).strip()
    decision = str(event.get("decision", "")).strip()
    claim_status = str(event.get("claim_status", "")).strip().upper()
    if not resource_id or not name or category not in RESOURCE_CATEGORIES:
        raise CreativeError("resource evidence needs id, name, and a valid category")
    if decision not in RESOURCE_DECISIONS:
        raise CreativeError("resource evidence needs use, do-not-use, or defer decision")
    if claim_status not in CLAIM_STATUSES:
        raise CreativeError("resource evidence needs a supported claim_status")
    if any(item.get("id") == resource_id for item in ledger.get("resources", [])):
        raise CreativeError(f"resource ID is already recorded: {resource_id}")
    alternatives = event.get("alternatives", [])
    if (
        not isinstance(alternatives, list)
        or not alternatives
        or not all(
            isinstance(item, dict)
            and str(item.get("name", "")).strip()
            and str(item.get("reason", "")).strip()
            for item in alternatives
        )
    ):
        raise CreativeError("resource evidence needs at least one named alternative and reason")
    reference_ids = event.get("source_reference_ids", [])
    references = {item.get("id"): item for item in ledger.get("references", [])}
    if not isinstance(reference_ids, list) or not reference_ids:
        raise CreativeError("resource evidence needs at least one inspected source reference")
    for reference_id in reference_ids:
        reference = references.get(reference_id)
        if not reference or reference.get("state") != "inspected":
            raise CreativeError(f"resource cites an uninspected source: {reference_id}")
    artifact = evidence_record(
        Path(str(event.get("artifact_path", ""))), ledger_project(ledger)
    )
    anchor = str(event.get("artifact_anchor", "")).strip()
    if not anchor or anchor not in Path(artifact["path"]).read_text(encoding="utf-8"):
        raise CreativeError("resource decision anchor is not present in the downstream artifact")
    row = {
        "id": resource_id,
        "name": name,
        "category": category,
        "provides": str(event.get("provides", "")).strip(),
        "appropriate_because": str(event.get("appropriate_because", "")).strip(),
        "compatibility": str(event.get("compatibility", "")).strip(),
        "license": str(event.get("license", "")).strip(),
        "implementation_cost": str(event.get("implementation_cost", "")).strip(),
        "alternatives": [
            {"name": str(item["name"]).strip(), "reason": str(item["reason"]).strip()}
            for item in alternatives
        ],
        "necessary": bool(event.get("necessary", False)),
        "decision": decision,
        "claim_status": claim_status,
        "source_reference_ids": reference_ids,
        "artifact": artifact,
        "artifact_anchor": anchor,
        "recorded_at": now(),
    }
    if not all(
        row[key]
        for key in ("provides", "appropriate_because", "compatibility", "license", "implementation_cost")
    ):
        raise CreativeError(
            "resource evidence needs provides, why, compatibility, licence, and implementation cost"
        )
    if decision == "use" and not row["necessary"]:
        raise CreativeError("a resource selected for use must be marked necessary")
    if decision == "use" and claim_status in ("HYPOTHESIS", "ASSUMPTION"):
        raise CreativeError("a hypothesis or assumption cannot justify selecting a resource")
    if decision == "do-not-use" and row["necessary"]:
        raise CreativeError("a rejected resource cannot be marked necessary")
    ledger.setdefault("resources", []).append(row)


def record_decision(ledger: dict, event: dict) -> None:
    decision_id = str(event.get("id", "")).strip()
    decision = str(event.get("decision", "")).strip()
    principle = str(event.get("principle", "")).strip()
    basis = str(event.get("basis", "")).strip()
    claim_status = str(event.get("claim_status", "")).strip().upper()
    if not decision_id or not decision or not principle or basis not in ("reference", "research", "thesis", "constraint"):
        raise CreativeError("decision evidence needs id, decision, principle, and a valid basis")
    if claim_status not in CLAIM_STATUSES:
        raise CreativeError("decision evidence needs a supported claim_status")
    if any(item.get("id") == decision_id for item in ledger.get("decisions", [])):
        raise CreativeError(f"decision ID is already recorded: {decision_id}")
    artifact = evidence_record(
        Path(str(event.get("artifact_path", ""))), ledger_project(ledger)
    )
    anchor = str(event.get("artifact_anchor", "")).strip()
    if not anchor or anchor not in Path(artifact["path"]).read_text(encoding="utf-8"):
        raise CreativeError("decision anchor is not present in the downstream artifact")
    reference_ids = event.get("reference_ids", [])
    if not isinstance(reference_ids, list):
        raise CreativeError("decision reference_ids must be a list")
    references = {item.get("id"): item for item in ledger.get("references", [])}
    if basis == "reference" and not reference_ids:
        raise CreativeError("reference-based decision needs at least one reference ID")
    for reference_id in reference_ids:
        reference = references.get(reference_id)
        if not reference or reference.get("state") != "inspected":
            raise CreativeError(f"decision cites an uninspected reference: {reference_id}")
    row = {
        "id": decision_id,
        "decision": decision,
        "principle": principle,
        "basis": basis,
        "claim_status": claim_status,
        "reference_ids": reference_ids,
        "artifact": artifact,
        "artifact_anchor": anchor,
        "status": str(event.get("status", "proposed")),
        "gate": str(event.get("gate", "pending")),
        "recorded_at": now(),
    }
    ledger.setdefault("decisions", []).append(row)
    for reference_id in reference_ids:
        references[reference_id].setdefault("used_by", []).append(decision_id)


def record_conflict(ledger: dict, event: dict) -> None:
    references = event.get("reference_ids", [])
    implication = str(event.get("implication", "")).strip()
    known = {item.get("id") for item in ledger.get("references", [])}
    if not isinstance(references, list) or len(references) < 2 or len(set(references)) != len(references):
        raise CreativeError("reference conflict needs at least two distinct reference IDs")
    if any(item not in known for item in references) or not implication:
        raise CreativeError("reference conflict needs known references and a design implication")
    ledger.setdefault("conflicts", []).append({
        "reference_ids": references, "implication": implication, "recorded_at": now()
    })


def _generic_thesis(thesis: str) -> bool:
    return bool(re.search(r"\b(clean|modern|minimal|premium|sleek|elegant|sophisticated|immersive)\b", thesis, re.I))


def record_direction(ledger: dict, event: dict) -> None:
    row = {
        "id": str(event.get("id", "")).strip(),
        "thesis": str(event.get("thesis", "")).strip(),
        "mechanism": str(event.get("mechanism", "")).strip(),
        "experience": str(event.get("experience", "")).strip(),
        "status": str(event.get("status", "candidate")).strip(),
        "recorded_at": now(),
    }
    if not all(row[key] for key in ("id", "thesis", "mechanism", "experience")):
        raise CreativeError("direction candidate needs id, thesis, mechanism, and experience")
    if _generic_thesis(row["thesis"]):
        raise CreativeError("direction thesis uses generic mood language")
    if any(item.get("id") == row["id"] for item in ledger.get("directions", [])):
        raise CreativeError(f"direction ID is already recorded: {row['id']}")
    ledger.setdefault("directions", []).append(row)


def apply_event(ledger: dict, event: dict) -> None:
    if not isinstance(event, dict):
        raise CreativeError("creative evidence event must be an object")
    kind = event.get("type")
    if kind == "skill-activation":
        activate_optional_skill(ledger, event)
    elif kind == "skill":
        record_skill_event(ledger, event)
    elif kind == "reference":
        record_reference(ledger, event)
    elif kind == "resource":
        record_resource(ledger, event)
    elif kind == "decision":
        record_decision(ledger, event)
    elif kind == "conflict":
        record_conflict(ledger, event)
    elif kind == "direction":
        record_direction(ledger, event)
    else:
        raise CreativeError(f"unsupported creative evidence event type: {kind}")


def apply_events(ledger: dict, value: dict | list) -> None:
    events = value.get("events") if isinstance(value, dict) and "events" in value else value
    if isinstance(events, dict):
        events = [events]
    if not isinstance(events, list) or not events:
        raise CreativeError("creative evidence input needs one or more events")
    for event in events:
        apply_event(ledger, event)
    ledger["updated_at"] = now()


def _section(text: str, heading: str) -> str:
    match = re.search(
        rf"(?ms)^##\s+{re.escape(heading)}\s*$\r?\n(.*?)(?=^##\s+|\Z)", text
    )
    return match.group(1) if match else ""


def _table_rows(section: str) -> list[list[str]]:
    rows = []
    for line in section.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [re.sub(r"[`*_]", "", cell.strip()) for cell in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r"[-: ]*", cell) for cell in cells):
            continue
        rows.append(cells)
    return rows[1:] if len(rows) > 1 else []


def _url(value: str) -> str:
    match = re.search(r"https?://[^\s|)>]+", value)
    return match.group(0).rstrip(".,;") if match else ""


def _artifact_problems(record: dict, label: str) -> list[str]:
    path = Path(str(record.get("path", "")))
    if not path.is_file():
        return [f"{label} artifact is missing: {path}"]
    if digest(path) != record.get("sha256"):
        return [
            f"{label} artifact changed after evidence was recorded: {path}; "
            f"if the change is intended, run record-revision --file {path.name}"
        ]
    return []


def ledger_problems(project: Path, ledger: dict) -> list[str]:
    project = project.resolve()
    problems = []
    schema_version = ledger.get("schema_version")
    if schema_version not in SUPPORTED_SCHEMA_VERSIONS:
        problems.append("creative evidence has unsupported schema version")
    try:
        if Path(str(ledger.get("project", ""))).resolve() != project:
            problems.append("creative evidence records a different project")
    except OSError:
        problems.append("creative evidence project path is invalid")
    if ledger.get("research_depth") not in ("minimal", "standard", "deep"):
        problems.append("creative evidence has invalid research depth")
    capability_needs = ledger.get("assessment", {}).get("capability_needs", [])
    capability_rows = ledger.get("capability_plan", [])
    if schema_version == SCHEMA_VERSION and capability_needs:
        registry = ledger.get("capability_registry") or {}
        if (
            Path(str(registry.get("path", ""))).resolve() != CAPABILITY_REGISTRY.resolve()
            or not CAPABILITY_REGISTRY.is_file()
            or registry.get("sha256") != digest(CAPABILITY_REGISTRY)
        ):
            problems.append("capability registry changed after planning")
        if len(capability_rows) != len(capability_needs):
            problems.append("capability plan does not cover every declared need")
    allowed_actions = {
        "skip-unnecessary", "existing-project", "native-platform", "project-local",
        "approved-dependency",
        "registered-candidate", "compare-registered", "bounded-external-discovery",
    }
    for item in capability_rows:
        if item.get("action") not in allowed_actions:
            problems.append(f"capability plan has invalid action: {item.get('id')}")
        if item.get("install_authority") != "none — human G2 required":
            problems.append(f"capability plan claims installation authority: {item.get('id')}")
    skills = ledger.get("skills", [])
    names = [item.get("name") for item in skills if isinstance(item, dict)]
    if len(names) != len(set(names)):
        problems.append("creative evidence duplicates a skill")
    for skill in skills:
        if skill.get("state") not in SKILL_STATES:
            problems.append(f"skill has invalid state: {skill.get('name')}")
        history = skill.get("history", [])
        if not history or history[-1].get("state") != skill.get("state"):
            problems.append(f"skill history does not match current state: {skill.get('name')}")
        expected_initial = "recommended" if skill.get("selected") else "skipped"
        if history and history[0].get("state") != expected_initial:
            problems.append(f"skill history has invalid initial state: {skill.get('name')}")
        previous = None
        for index, event in enumerate(history):
            state = event.get("state")
            if state not in SKILL_STATES:
                problems.append(f"skill history has invalid state: {skill.get('name')} event {index + 1}")
            elif previous is not None and state not in SKILL_TRANSITIONS.get(previous, set()):
                problems.append(
                    f"skill history has invalid transition: {skill.get('name')} {previous} -> {state}"
                )
            previous = state
        # Artifact digests are checked as the latest record per path, never by
        # rewriting history: a refinement recorded by a later event (a re-`used`
        # after the direction stage's own validation demanded a fuller DESIGN.md,
        # for instance) supersedes the earlier digest, while the full history
        # stays in the ledger as the audit trail. An artifact changed after the
        # *latest* recorded event still fails, and an artifact with no later
        # record still fails -- the rule that an unrecorded edit is unproven
        # evidence is untouched.
        latest_artifacts: dict[str, tuple[dict, str]] = {}
        for event in history:
            for key, label in (
                ("evidence", f"{skill.get('name')} invocation"),
                ("output", f"{skill.get('name')} output"),
                ("downstream", f"{skill.get('name')} downstream"),
            ):
                record = event.get(key)
                if record:
                    latest_artifacts[str(record.get("path", ""))] = (record, label)
        for record, label in latest_artifacts.values():
            problems.extend(_artifact_problems(record, label))
    references = ledger.get("references", [])
    reference_ids = [item.get("id") for item in references]
    if len(reference_ids) != len(set(reference_ids)):
        problems.append("creative evidence duplicates a reference ID")
    for reference in references:
        state = reference.get("state")
        if state not in REFERENCE_STATES:
            problems.append(f"reference has invalid state: {reference.get('id')}")
        if state == "inspected":
            problems.extend(_artifact_problems(reference.get("evidence", {}), f"reference {reference.get('id')}"))
            if not reference.get("observations"):
                problems.append(f"inspected reference has no observations: {reference.get('id')}")
            if len(reference.get("mechanisms", [])) > 2:
                problems.append(f"reference contributes more than two mechanisms: {reference.get('id')}")
        if state == "inaccessible" and (reference.get("observations") or reference.get("mechanisms")):
            problems.append(f"inaccessible reference carries invented observations: {reference.get('id')}")
    resources = ledger.get("resources", [])
    resource_ids = [item.get("id") for item in resources]
    if len(resource_ids) != len(set(resource_ids)):
        problems.append("creative evidence duplicates a resource ID")
    references_by_id = {item.get("id"): item for item in references}
    for resource in resources:
        if resource.get("category") not in RESOURCE_CATEGORIES:
            problems.append(f"resource has invalid category: {resource.get('id')}")
        if resource.get("decision") not in RESOURCE_DECISIONS:
            problems.append(f"resource has invalid decision: {resource.get('id')}")
        if schema_version == SCHEMA_VERSION and resource.get("claim_status") not in CLAIM_STATUSES:
            problems.append(f"resource has invalid claim status: {resource.get('id')}")
        if resource.get("decision") == "use" and resource.get("claim_status") in ("HYPOTHESIS", "ASSUMPTION"):
            problems.append(f"selected resource lacks sufficient evidence: {resource.get('id')}")
        if not resource.get("alternatives"):
            problems.append(f"resource has no considered alternative: {resource.get('id')}")
        if resource.get("decision") == "use" and not resource.get("necessary"):
            problems.append(f"selected resource is not marked necessary: {resource.get('id')}")
        if resource.get("decision") == "do-not-use" and resource.get("necessary"):
            problems.append(f"rejected resource is marked necessary: {resource.get('id')}")
        source_ids = resource.get("source_reference_ids", [])
        if not source_ids:
            problems.append(f"resource has no inspected source: {resource.get('id')}")
        for reference_id in source_ids:
            reference = references_by_id.get(reference_id)
            if not reference or reference.get("state") != "inspected":
                problems.append(f"resource cites uninspected source: {resource.get('id')} -> {reference_id}")
        problems.extend(_artifact_problems(resource.get("artifact", {}), f"resource {resource.get('id')}"))
        artifact_path = Path(str(resource.get("artifact", {}).get("path", "")))
        if artifact_path.is_file() and resource.get("artifact_anchor") not in artifact_path.read_text(encoding="utf-8"):
            problems.append(f"resource decision anchor disappeared: {resource.get('id')}")
    decisions = ledger.get("decisions", [])
    decision_ids = {item.get("id") for item in decisions}
    for decision in decisions:
        if schema_version == SCHEMA_VERSION and decision.get("claim_status") not in CLAIM_STATUSES:
            problems.append(f"decision has invalid claim status: {decision.get('id')}")
        # A decision is a fact about a *decision*, anchored in an artifact, not a
        # claim that the artifact can never move again. Its standing check is
        # therefore that the artifact still exists and still contains the anchor
        # text the decision was recorded against -- the same check performed at
        # record time -- while the digest captured at record time stays in the
        # ledger as the audit trail. A decision whose anchor disappeared, or whose
        # artifact vanished, still fails; a living stage document (the direction
        # that the direction stage's own validation keeps demanding more of) no
        # longer dead-ends the run.
        artifact_path = Path(str(decision.get("artifact", {}).get("path", "")))
        if not artifact_path.is_file():
            problems.append(f"decision artifact is missing: {decision.get('id')}")
        elif decision.get("artifact_anchor") not in artifact_path.read_text(encoding="utf-8"):
            problems.append(f"decision anchor disappeared from downstream artifact: {decision.get('id')}")
        for reference_id in decision.get("reference_ids", []):
            reference = next((item for item in references if item.get("id") == reference_id), None)
            if not reference or reference.get("state") != "inspected":
                problems.append(f"decision cites uninspected reference: {decision.get('id')} -> {reference_id}")
    for reference in references:
        for decision_id in reference.get("used_by", []):
            if decision_id not in decision_ids:
                problems.append(f"reference points to missing decision: {reference.get('id')} -> {decision_id}")
    return problems


def revise_artifact(project: Path, ledger: dict, file_path: Path, reason: str) -> int:
    """Re-record this ledger's stale records that point at one changed document.

    Previous records stay in history; only records that name this exact file are
    refreshed, and other stale files are left for their own revision.
    """
    project = project.resolve()
    target = Path(file_path).resolve()
    reason = str(reason or "").strip()
    if not reason:
        raise CreativeError("record-revision needs a reason: why the document changed")
    if not target.is_file() or target.stat().st_size == 0:
        raise CreativeError(f"evidence artifact is missing or empty: {target}")
    current_digest = digest(target)
    current_text = target.read_text(encoding="utf-8")

    def points_at_target(record: object) -> bool:
        if not isinstance(record, dict) or not str(record.get("path", "")).strip():
            return False
        try:
            return Path(str(record["path"])).resolve() == target
        except OSError:
            return False

    def stale(record: object) -> bool:
        return points_at_target(record) and record.get("sha256") != current_digest

    updates = 0
    for skill in ledger.get("skills", []):
        if not isinstance(skill, dict) or skill.get("state") not in ("completed", "used"):
            continue
        history = skill.get("history") or []
        latest: dict[str, tuple[int, dict]] = {}
        for index in range(len(history) - 1, -1, -1):
            row = history[index]
            if not isinstance(row, dict):
                continue
            for key in ("output", "downstream", "evidence"):
                record = row.get(key)
                if isinstance(record, dict) and key not in latest:
                    latest[key] = (index, record)
        stale_keys = [
            (key, index) for key, (index, record) in latest.items() if stale(record)
        ]
        if not stale_keys:
            continue
        primary_index = max(index for _key, index in stale_keys)
        primary = history[primary_index]
        revision = {
            "state": skill["state"],
            "recorded_at": now(),
            "reason": reason,
            "revision": True,
        }
        for field in ("packet_id", "usefulness"):
            if field in primary:
                revision[field] = primary[field]
            else:
                for row in reversed(history):
                    if isinstance(row, dict) and field in row:
                        revision[field] = row[field]
                        break
        for key, _index in stale_keys:
            revision[key] = evidence_record(target, project)
        history.append(revision)
        skill["history"] = history
        updates += len(stale_keys)

    for reference in ledger.get("references", []):
        if not isinstance(reference, dict):
            continue
        for key, history_key in (
            ("evidence", "evidence_history"),
            ("attempt_evidence", "attempt_evidence_history"),
        ):
            record = reference.get(key)
            if stale(record):
                reference.setdefault(history_key, []).append(dict(record))
                reference[key] = evidence_record(target, project)
                updates += 1

    for resource in ledger.get("resources", []):
        if not isinstance(resource, dict):
            continue
        record = resource.get("artifact")
        if stale(record):
            anchor = resource.get("artifact_anchor")
            if anchor and anchor not in current_text:
                raise CreativeError(
                    f"resource {resource.get('id')} anchor is no longer present; "
                    "a changed decision needs a new record"
                )
            resource.setdefault("artifact_history", []).append(dict(record))
            resource["artifact"] = evidence_record(target, project)
            updates += 1

    for decision in ledger.get("decisions", []):
        if not isinstance(decision, dict):
            continue
        record = decision.get("artifact")
        if stale(record):
            anchor = decision.get("artifact_anchor")
            if anchor and anchor not in current_text:
                raise CreativeError(
                    f"decision {decision.get('id')} anchor is no longer present; "
                    "a changed decision needs a new direction approval"
                )
            decision.setdefault("artifact_history", []).append(dict(record))
            decision["artifact"] = evidence_record(target, project)
            updates += 1
    return updates


def stage_problems(ledger: dict, stage: str) -> list[str]:
    problems = []
    for skill in ledger.get("skills", []):
        if skill.get("stage") != stage or not skill.get("selected"):
            continue
        if skill.get("state") in ("recommended", "invoked"):
            requirement = "mandatory" if skill.get("mandatory") else "optional"
            problems.append(
                f"{requirement} {skill.get('name')} is unresolved; complete, fail, or explicitly skip it"
            )
        if skill.get("mandatory") and skill.get("state") in ("failed", "skipped"):
            problems.append(f"mandatory {skill.get('name')} did not complete")
    return problems


def _recorded_reference_by_source(ledger: dict, source: str) -> dict | None:
    normal = source.rstrip("/")
    return next(
        (item for item in ledger.get("references", []) if str(item.get("source", "")).rstrip("/") == normal),
        None,
    )


def claim_problems(project: Path, ledger: dict) -> list[str]:
    problems = []
    research_path = project / "RESEARCH.md"
    if research_path.is_file():
        research = research_path.read_text(encoding="utf-8")
        for heading, column in (
            ("Findings", 4), ("Reference analysis", 0), ("Component and technique research", 2)
        ):
            for row in _table_rows(_section(research, heading)):
                if len(row) <= column:
                    continue
                source = _url(row[column])
                if not source:
                    continue
                reference = _recorded_reference_by_source(ledger, source)
                if not reference or reference.get("state") != "inspected":
                    problems.append(f"RESEARCH.md claims an uninspected source: {source}")
        resource_names = {
            str(item.get("name", "")).strip().lower() for item in ledger.get("resources", [])
        }
        for row in _table_rows(_section(research, "Library checks")):
            if row and row[0].strip() and not row[0].startswith("<") and row[0].strip().lower() not in resource_names:
                problems.append(f"RESEARCH.md claims an unevaluated resource: {row[0].strip()}")
    design_path = project / "DESIGN.md"
    if design_path.is_file():
        design = design_path.read_text(encoding="utf-8")
        for row in _table_rows(_section(design, "Visual references")):
            if not row:
                continue
            source = _url(row[0])
            if not source:
                continue
            reference = _recorded_reference_by_source(ledger, source)
            if not reference or reference.get("state") != "inspected":
                problems.append(f"DESIGN.md claims an uninspected reference: {source}")
            elif not reference.get("used_by"):
                problems.append(f"DESIGN.md reference has no downstream decision trace: {source}")
    return problems


def design_quality_problems(project: Path, ledger: dict) -> list[str]:
    path = project / "DESIGN.md"
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8")
    thesis_section = _section(text, "Design thesis")
    thesis_match = re.search(r"(?m)^\*\*(.+?)\*\*\s*$", thesis_section)
    thesis = thesis_match.group(1).strip() if thesis_match else ""
    problems = []
    if not thesis or "<" in thesis:
        problems.append("design thesis is missing")
    elif _generic_thesis(thesis):
        problems.append("design thesis uses generic mood language")
    tension = re.search(r"(?im)^\*\*The tension:\*\*\s*(.+)$", thesis_section)
    if not tension or not tension.group(1).strip() or "<" in tension.group(1):
        problems.append("design tension is missing")
    signature = _section(text, "Signature moment")
    if not re.search(r"(?im)^-\s*\*\*What / where:\*\*\s*(?!<|$).+", signature):
        problems.append("signature moment is not concrete")
    if not re.search(r"(?im)^-\s*\*\*Mobile equivalent:\*\*\s*(?!<|$).+", signature):
        problems.append("signature moment has no mobile equivalent")
    rejections = [
        line for line in _section(text, "Anti-patterns for this project").splitlines()
        if re.match(r"^\s*\d+\.\s+(?!<).+", line)
    ]
    if len(rejections) < 3:
        problems.append("design direction has fewer than three project-specific rejections")
    check_rows = _table_rows(_section(text, "G1 direction check"))
    if len(check_rows) < 10 or any(len(row) < 3 or row[2].strip().lower() not in ("y", "yes") for row in check_rows[:10]):
        problems.append("the complete G1 check is not affirmative")
    alternatives = ledger.get("assessment", {}).get("alternatives_helpful", {}).get("value", False)
    directions = ledger.get("directions", [])
    if alternatives:
        if len(directions) < 2:
            problems.append("the plan called for alternatives but fewer than two directions are recorded")
        else:
            signatures = {(item.get("mechanism"), item.get("experience")) for item in directions}
            if len(signatures) != len(directions):
                problems.append("recorded alternatives do not differ in mechanism and experience")
    return problems


def project_problems(project: Path, stage: str | None = None) -> list[str]:
    ledger = load_ledger(project)
    if ledger is None:
        return []
    problems = ledger_problems(project, ledger)
    problems.extend(claim_problems(project, ledger))
    if stage:
        problems.extend(stage_problems(ledger, stage))
    if stage == "S3" or (project / "DESIGN.md").is_file():
        problems.extend(design_quality_problems(project, ledger))
    return list(dict.fromkeys(problems))


def summary(ledger: dict | None) -> dict:
    if ledger is None:
        return {
            "status": "legacy-untracked", "research_depth": "not recorded",
            "selected": 0, "completed": 0, "references": {"found": 0, "inspected": 0, "inaccessible": 0},
            "decisions": 0,
            "resources": {"evaluated": 0, "selected": 0},
        }
    selected = [item for item in ledger.get("skills", []) if item.get("selected")]
    return {
        "status": "tracked",
        "research_depth": ledger.get("research_depth"),
        "selected": len(selected),
        "completed": sum(item.get("state") in ("completed", "used") for item in selected),
        "references": {
            state: sum(item.get("state") == state for item in ledger.get("references", []))
            for state in REFERENCE_STATES
        },
        "decisions": len(ledger.get("decisions", [])),
        "resources": {
            "evaluated": len(ledger.get("resources", [])),
            "selected": sum(item.get("decision") == "use" for item in ledger.get("resources", [])),
        },
    }


def low_assessment(**overrides) -> dict:
    characteristics = {
        name: {"level": "low", "reason": f"Fixture records low {name.replace('_', ' ')}."}
        for name in DIMENSIONS
    }
    for name, level in overrides.items():
        characteristics[name] = {"level": level, "reason": f"Fixture records {level} {name.replace('_', ' ')}."}
    return {
        "characteristics": characteristics,
        "references_supplied": False,
        "alternatives_helpful": {"value": False, "reason": "One direction is sufficient for this fixture."},
        "social_request": {"value": False, "request": ""},
        "capability_needs": [],
        "research_questions": [],
    }


def self_test() -> int:
    """The cases live in scripts/selftests: checkout only, run inside this module."""
    cases = Path(__file__).resolve().parent / "selftests" / "creative-intelligence.py"
    if not cases.is_file():
        print("This self-test runs from a source checkout; it is not part of the installed product.")
        return 2
    exec(compile(cases.read_text(encoding="utf-8"), str(cases), "exec"), globals())
    return self_test()


def parser() -> argparse.ArgumentParser:
    value = argparse.ArgumentParser(description=__doc__)
    value.add_argument("--self-test", action="store_true")
    return value


def main() -> int:
    args = parser().parse_args()
    if args.self_test:
        return self_test()
    parser().print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
