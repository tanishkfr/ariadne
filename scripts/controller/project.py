# scripts/ariadne.py, part 'project': the project workflow: start, status, reasoner choice and discovery.
# Not a module: ariadne.py runs it in its own globals, so names resolve across parts.
from __future__ import annotations


def start(args: argparse.Namespace) -> int:
    project = Path(args.project).resolve()
    adopt_existing = bool(getattr(args, "adopt_existing", False))
    reasoner_id = getattr(args, "reasoner", None) or REASONERS.load_contract()["default"]
    capability = REASONERS.detect(reasoner_id)
    if not REASONERS.selectable(capability):
        raise RuntimeError_(
            f"The requested {reasoner_id} reasoner is unavailable: "
            f"{capability.get('execution', 'not observed')}. Nothing was created."
        )
    reasoner = REASONERS.selection_record(
        reasoner_id,
        "Explicit project-start selection." if getattr(args, "reasoner", None) else "V1.5 default.",
        capability,
        now(),
    )
    run_root = Path(args.run_root).resolve() if args.run_root else default_run_root(project)
    if run_root.exists():
        raise RuntimeError_(
            f"A run directory already exists at {run_root}. Resume it instead of starting over."
        )
    request = args.request
    if args.request_file:
        request = read(Path(args.request_file).resolve()).strip()
    if not request or not request.strip():
        raise RuntimeError_("A new run needs an ordinary-language request")
    existing_entries = ensure_project(project, adopt_existing)
    run_root.mkdir(parents=True)
    run_id = args.run_id or slug(project.name)
    (run_root / LOG_NAME).write_text(initial_log(run_id, project, request), encoding="utf-8")

    packet_id, output = allocate_packet(run_root, run_id, "S1")
    TRANSPORT.prepare(
        transport_namespace(
            stage="S1",
            project=str(project),
            output=str(output),
            packet_id=packet_id,
            provider=reasoner_id,
            request=request,
            adopt_existing=adopt_existing,
            synthetic_validation=args.synthetic_validation,
        )
    )
    state = {
        "schema_version": RUNTIME_SCHEMA,
        "run_id": run_id,
        "project": str(project),
        "run_root": str(run_root),
        "created_at": now(),
        "updated_at": now(),
        "status": "active",
        "request": request.strip(),
        "adopt_existing": adopt_existing,
        "evidence_state": "verified-transport; provider stage not yet observed",
        "packets": [],
        "provider_preflight": None,
        "reasoner": reasoner,
        "reasoner_history": [reasoner],
        "notes": [],
        "human_interventions": [],
        "creative_evidence_required": True,
        "next": "Complete the project brief from the prepared context.",
    }
    STATEMACHINE.apply_transition(
        state,
        CONTRACTS.TransitionRequest(
            kind="stage",
            to="S1",
            reason="A new run starts at the prepared brief boundary.",
            evidence=(str(output), packet_id),
            packet={
                "id": packet_id,
                "stage": "S1",
                "path": str(output),
                "reasoner_output_baseline": reasoner_output_baseline(project, "S1"),
            },
            actor="human",
            operation="start",
        ),
        permitted=True,
    )
    write_state(run_root, state)
    append_log(
        run_root,
        "Project started",
        (
            "An existing project needs a non-destructive verified intake boundary."
            if adopt_existing
            else "A fresh ordinary-language brief needs a verified intake boundary."
        ),
        (
            "Verified: existing project preserved and S1 adoption packet prepared; "
            + f"top-level entries observed: {', '.join(existing_entries) or 'none'}."
            if adopt_existing
            else "Verified: fresh project shell and S1 packet prepared."
        ),
        [str(project / ".gitignore"), str(output / "packet.txt"), str(output / "manifest.json")],
        f"Packet source parity passed; reasoner selected: {reasoner_id}; no provider stage has run.",
        "Ariadne should read and run the prepared project-brief packet.",
    )
    print("Done. The project is ready for its brief and discovery pass.")
    print("From you: nothing to locate or assemble; describe the project normally.")
    return 0


def state_field(text: str, name: str) -> str:
    match = re.search(rf"(?m)^\|\s*\*\*{re.escape(name)}\*\*\s*\|\s*`?([^|`]+)", text)
    return match.group(1).strip() if match else ""


def safe_section(text: str, heading: str) -> str:
    try:
        return TRANSPORT.markdown_section(text, heading)
    except TRANSPORT.PacketError:
        return ""


def plain_markdown(value: str) -> str:
    value = re.sub(r"[`*_]", "", value.strip())
    value = re.sub(r"\[([^]]+)]\([^)]+\)", r"\1", value)
    return re.sub(r"\s+", " ", value).strip()


def first_meaningful_line(section: str) -> str:
    for raw in section.splitlines():
        line = raw.strip()
        if (
            not line
            or line.startswith((">", "|", "#", "```", "~~~"))
            or re.fullmatch(r"[-: ]+", line)
        ):
            continue
        line = re.sub(r"^(?:[-*+] |\d+\.\s+)", "", line)
        value = plain_markdown(line)
        if value and not value.startswith("<"):
            return value
    return "not yet recorded"


def first_meaningful_paragraph(section: str) -> str:
    lines: list[str] = []
    for raw in section.splitlines():
        line = raw.strip()
        if not line:
            if lines:
                break
            continue
        if line.startswith((">", "|", "#", "```", "~~~")) or re.fullmatch(r"[-: ]+", line):
            if lines:
                break
            continue
        if re.match(r"^(?:[-*+] |\d+\.\s+)", line):
            if lines:
                break
            continue
        value = plain_markdown(line)
        if value and not value.startswith("<"):
            lines.append(value)
    return " ".join(lines) if lines else "not yet recorded"


def numbered_items(section: str) -> list[str]:
    items = []
    for line in section.splitlines():
        match = re.match(r"^\s*\d+\.\s+(.+?)\s*$", line)
        if match:
            value = plain_markdown(match.group(1))
            if value and "<" not in value:
                items.append(value)
    return items


def markdown_table_rows(section: str) -> list[list[str]]:
    rows = []
    for line in section.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [plain_markdown(cell) for cell in line.strip().strip("|").split("|")]
        if not cells or all(re.fullmatch(r"[-: ]*", cell) for cell in cells):
            continue
        rows.append(cells)
    return rows[1:] if len(rows) > 1 else []


def project_mode(project_text: str) -> str:
    match = re.search(r"(?im)^\*\*Mode:\*\*\s*([^·\n]+)", project_text)
    return plain_markdown(match.group(1)) if match else "not yet recorded"


def design_thesis(text: str) -> str:
    """The design thesis line. Single implementation lives in the engine (used by fingerprints)."""
    return POLICY.design_thesis(text)


def canonical_handoff_headings() -> list[str]:
    template = read(ROOT / "templates" / "HANDOFF.md")
    return [
        heading.strip()
        for heading in re.findall(r"(?m)^##\s+(.+?)\s*$", template)
        if heading.strip() != "If the design cannot be built as specified"
    ]


def handoff_context_problems(project: Path) -> list[str]:
    """Validate implementation context without owning the handoff's policy."""
    problems = []
    required = ["PROJECT.md", "DESIGN.md", "AGENTS.md", "HANDOFF.md"]
    missing = [name for name in required if not (project / name).is_file()]
    if missing:
        return ["missing implementation input: " + ", ".join(missing)]

    project_text = read(project / "PROJECT.md")
    design_text = read(project / "DESIGN.md")
    agents_text = read(project / "AGENTS.md")
    handoff_text = read(project / "HANDOFF.md")

    if not re.search(r"(?im)^\*\*Status:\*\*.*locked at G1", design_text):
        problems.append("DESIGN.md does not record a human-locked G1 direction")
    if not re.match(r"G1\b", state_field(agents_text, "Last gate passed")):
        problems.append("AGENTS.md does not record human G1 approval")

    for heading in canonical_handoff_headings():
        if not re.search(rf"(?im)^##\s+{re.escape(heading)}\s*$", handoff_text):
            problems.append(f"HANDOFF.md is missing canonical section: {heading}")
    placeholders = sorted(set(re.findall(r"<[^>\n]+>", handoff_text)))
    if placeholders:
        problems.append("HANDOFF.md still contains placeholders: " + ", ".join(placeholders[:5]))

    design_value = design_thesis(design_text)
    handoff_value = design_thesis(handoff_text)
    if not design_value or not handoff_value:
        problems.append("the approved design thesis is missing from DESIGN.md or HANDOFF.md")
    elif handoff_value != design_value:
        problems.append("HANDOFF.md does not carry the approved design thesis verbatim")

    project_criteria = numbered_items(safe_section(project_text, "Success criteria"))
    handoff_criteria = numbered_items(safe_section(handoff_text, "Outcome and acceptance criteria"))
    if not project_criteria:
        problems.append("PROJECT.md has no concrete success criteria")
    elif handoff_criteria != project_criteria:
        problems.append("HANDOFF.md does not carry PROJECT.md success criteria verbatim")

    if first_meaningful_line(safe_section(handoff_text, "Content readiness")) == "not yet recorded":
        problems.append("HANDOFF.md does not resolve content readiness")
    if first_meaningful_line(safe_section(handoff_text, "Implementer discretion")) == "not yet recorded":
        problems.append("HANDOFF.md does not define implementation judgement boundaries")

    dependencies = markdown_table_rows(safe_section(handoff_text, "Dependencies to install"))
    for row in dependencies:
        if not row or row[0].lower() in ("none", "n/a"):
            continue
        if len(row) < 3 or not row[1] or not row[2] or row[2].lower() in ("pending", "unapproved"):
            problems.append(f"dependency is not versioned and G2-approved: {row[0]}")

    assets = markdown_table_rows(safe_section(handoff_text, "Asset requirements"))
    for row in assets:
        if not row or row[0].lower() in ("none", "n/a"):
            continue
        status = row[1].lower() if len(row) > 1 else ""
        blocking = row[3].lower() if len(row) > 3 else ""
        if blocking in ("yes", "true", "blocking") and status not in ("ready", "substituted"):
            problems.append(f"critical asset is unresolved: {row[0]} ({status or 'unknown'})")

    try:
        handoff_routing(project)
    except RuntimeError_ as exc:
        problems.append(str(exc))
    problems.extend(TRANSPORT.worker_contract_problems(handoff_text))
    if not (ROOT / "templates" / "RETURN-HANDOFF.md").is_file():
        problems.append("canonical implementation return contract is missing")
    problems.extend(CREATIVE.project_problems(project))
    return problems


def packet_evidence(packet: Path, manifest: dict) -> list[str]:
    evidence = []
    transcript = packet / manifest.get("expected_transcript", "evidence/transcript.md")
    if transcript.is_file():
        evidence.append("verbatim transcript")
    if (packet / "evidence" / "stage-result.json").is_file():
        evidence.append("structural stage result")
    if (packet / "evidence" / "return-handoff.md").is_file():
        evidence.append("structured return handoff")
    if (packet / "evidence" / "validation.json").is_file():
        evidence.append("independent worker validation")
    if (packet / "evidence" / "review-judgement.md").is_file():
        evidence.append("independent review judgement")
    return evidence


def latest_evidence_path(state: dict, name: str) -> Path | None:
    for entry in reversed(state.get("packets", [])):
        candidate = Path(entry["path"]) / "evidence" / name
        if candidate.is_file():
            return candidate
    return None


def current_or_latest_evidence_path(state: dict, name: str) -> Path | None:
    """Do not let a completed parent make a fresh S4B retry look complete."""
    packets = state.get("packets", [])
    if not packets:
        return None
    current = packets[-1]
    candidate = Path(current["path"]) / "evidence" / name
    if candidate.is_file():
        return candidate
    if current.get("stage") == "S4B":
        return None
    return latest_evidence_path(state, name)


def project_runtime(project: Path) -> dict:
    agents = project / "AGENTS.md"
    result = {"stage": "unrecorded", "gate": "unrecorded", "next_prompt": "unrecorded"}
    if agents.is_file():
        text = read(agents)
        result = {
            "stage": state_field(text, "Stage") or "unrecorded",
            "gate": state_field(text, "Last gate passed") or "unrecorded",
            "next_prompt": state_field(text, "Next prompt") or "unrecorded",
        }
    return result


def retry_count(state: dict, stage: str) -> int:
    count = 0
    for entry in state.get("packets", []):
        if entry.get("stage") != stage:
            continue
        manifest = Path(entry["path"]) / TRANSPORT.MANIFEST_NAME
        if manifest.is_file():
            try:
                count += int(bool(json.loads(read(manifest)).get("retry")))
            except (json.JSONDecodeError, OSError):
                continue
    return count


def worker_state(state: dict) -> dict:
    return state.setdefault("worker", {})


def worker_manifest(packet: Path) -> dict:
    try:
        manifest = json.loads(read(packet / TRANSPORT.MANIFEST_NAME))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError_(f"Worker packet manifest is unavailable: {exc}") from exc
    value = manifest.get("worker")
    if not isinstance(value, dict):
        raise RuntimeError_("Current S4B packet has no worker contract manifest")
    return manifest


def update_worker_state(
    state: dict,
    manifest: dict,
    preflight: dict | None = None,
    escalation_increment: int = 0,
    execution: dict | None = None,
) -> dict:
    value = manifest.get("worker") or {}
    previous = worker_state(state)
    previous_lifecycle = STATEMACHINE.lifecycle_of(state)
    preflight = preflight or state.get("provider_preflight") or {}
    execution = execution or {}
    row = {
        "task_id": value.get("task_id", manifest.get("packet_id")),
        "worker_role": value.get("role", "unknown"),
        "provider": manifest.get("provider") or preflight.get("provider", "unknown"),
        "model": preflight.get("model", previous.get("model", "unknown")),
        "attempt": value.get("attempt", 1),
        "repair_limit": value.get("repair_limit", TRANSPORT.MAX_ROUTINE_REPAIRS),
        "repair_attempts": max(0, int(value.get("attempt", 1)) - 1),
        "validation_attempts": int(previous.get("validation_attempts", 0)),
        "escalation_count": int(previous.get("escalation_count", 0)) + escalation_increment,
        "baseline": manifest.get("project_baseline", {}),
        "telemetry": TELEMETRY_NAME,
        "lifecycle": previous_lifecycle,
        "execution_id": str(execution.get("execution_id", "")),
        "execution_binding": str(execution.get("adapter", "")),
    }
    state["worker"] = row
    STATEMACHINE.apply_transition(
        state,
        CONTRACTS.TransitionRequest(
            kind="worker-lifecycle",
            to="baseline",
            reason="A new worker attempt starts from the recorded baseline.",
            evidence=(str(row.get("task_id", "")),),
            fields={
                "implementation_state": "NOT_STARTED",
                "validation_state": "NOT_RUN",
                "review_state": "NOT_REVIEWED",
                "acceptance_state": "UNKNOWN",
            },
            actor="runtime",
            operation="worker-attempt",
        ),
        permitted=True,
    )
    return row


def provider_evidence(run_root: Path, state: dict, return_record: dict) -> dict:
    """Project selected, executed, and successful-return states without inference."""
    preflight = state.get("provider_preflight") or {}
    selected_provider = preflight.get("provider")
    selected = {
        "state": "selected" if selected_provider else "not-selected",
        "provider": selected_provider or "not recorded",
        "evidence": str(run_root / PREFLIGHT_NAME) if selected_provider else "none",
    }
    transcript = current_or_latest_evidence_path(state, "transcript.md")
    returned = current_or_latest_evidence_path(state, "return-handoff.md")
    if transcript:
        executed = {"state": "observed-in-transcript", "evidence": str(transcript)}
    elif returned:
        executed = {"state": "reported-by-provider-return", "evidence": str(returned)}
    else:
        executed = {"state": "not-observed", "evidence": "none"}
    return_status = str(return_record.get("metadata", {}).get("status", "")).strip().lower()
    if not returned:
        successful_return = {"state": "not-returned", "evidence": "none"}
    elif return_status == "complete":
        successful_return = {"state": "reported-complete", "evidence": str(returned)}
    else:
        successful_return = {
            "state": f"reported-{return_status or 'unknown'}", "evidence": str(returned)
        }
    validation_path = current_or_latest_evidence_path(state, "validation.json")
    validation = {}
    if validation_path:
        try:
            validation = json.loads(read(validation_path))
        except (OSError, json.JSONDecodeError):
            validation = {}
    validation_status = validation.get("status")
    independent_validation = {
        "state": (
            "validated" if validation_status == "passed"
            else f"{validation_status}" if validation_status in ("failed", "blocked")
            else "not-run"
        ),
        "evidence": str(validation_path) if validation_path else "none",
    }
    return {
        "selected": selected,
        "executed": executed,
        "returned_successfully": successful_return,
        "independent_validation": independent_validation,
    }


def project_intelligence(
    run_root: Path, state: dict, entry: dict, packet: Path, manifest: dict
) -> dict:
    project = Path(state["project"])
    project_text = read(project / "PROJECT.md") if (project / "PROJECT.md").is_file() else ""
    design_text = read(project / "DESIGN.md") if (project / "DESIGN.md").is_file() else ""
    handoff_text = read(project / "HANDOFF.md") if (project / "HANDOFF.md").is_file() else ""
    qa_text = read(project / "QA.md") if (project / "QA.md").is_file() else ""
    runtime = project_runtime(project)
    stage = entry["stage"]
    creative_ledger = CREATIVE.load_ledger(project)
    creative_summary = CREATIVE.summary(creative_ledger)
    seal_problems = POLICY.record_seal_problems(state, project)

    def sealed(ledger_module, problems: list[str]) -> list[str]:
        name = ledger_module.LEDGER_RELATIVE.as_posix()
        return [item for item in seal_problems if item.startswith(name)] + list(problems)

    creative_problems = sealed(CREATIVE, CREATIVE.project_problems(project))
    operations_ledger = OPERATIONS.load_ledger(project)
    operations_summary = OPERATIONS.summary(operations_ledger)
    operations_problems = sealed(OPERATIONS, OPERATIONS.project_problems(project))
    creative_quality = {
        "state": "not-reviewed",
        "strongest": "not yet observed",
        "weakest": "not yet observed",
        "highest_value_improvement": "not yet identified",
        "iteration": "not reviewed",
    }
    if operations_ledger and operations_ledger.get("creative_reviews"):
        latest_review = operations_ledger["creative_reviews"][-1]
        creative_quality = {
            "state": (
                "ready"
                if latest_review.get("iteration") == "no"
                else "needs-human"
                if latest_review.get("iteration") == "conditional"
                else "needs-iteration"
            ),
            "strongest": latest_review.get("strongest", "not recorded"),
            "weakest": latest_review.get("weakest", "not recorded"),
            "highest_value_improvement": latest_review.get(
                "highest_value_improvement", "not recorded"
            ),
            "iteration": latest_review.get("iteration", "not recorded"),
            "review_id": latest_review.get("id", "not recorded"),
        }

    open_rows = markdown_table_rows(safe_section(project_text, "Open questions"))
    blocking_questions = [
        row[1] if len(row) > 1 else row[0]
        for row in open_rows
        if row and row[-1].lower() in ("yes", "true", "blocking") and "<" not in " ".join(row)
    ]
    reference_rows = [
        row for row in markdown_table_rows(safe_section(project_text, "References"))
        if row and "<" not in " ".join(row)
    ]
    constraint_rows = [
        row for row in markdown_table_rows(safe_section(project_text, "Constraints"))
        if row and "<" not in " ".join(row)
    ]
    fixed_decisions = [
        row for row in markdown_table_rows(safe_section(handoff_text, "Decisions that are fixed"))
        if row and "<" not in " ".join(row)
    ]
    design_value = design_thesis(design_text)
    g1_locked = bool(re.search(r"(?im)^\*\*Status:\*\*.*locked at G1", design_text))

    health = []

    def add(area: str, status_value: str, detail: str) -> None:
        health.append({"area": area, "state": status_value, "detail": detail})

    brief_ready = bool(project_text and (project / "AGENTS.md").is_file())
    add("brief", "ready" if brief_ready else "pending", "Goal and project runtime state are recorded." if brief_ready else "The project brief is still being developed.")

    if (project / "RESEARCH.md").is_file():
        add("research", "ready", "Focused research evidence is recorded.")
    elif blocking_questions:
        add("research", "attention", f"{len(blocking_questions)} blocking question(s) need evidence.")
    else:
        add("research", "not-needed", "No blocking research question is recorded.")

    if creative_ledger is None:
        if state.get("creative_evidence_required"):
            add("creative evidence", "attention", "Skill and research planning has not been recorded yet.")
        else:
            add("creative evidence", "not-needed", "Legacy run: creative provenance was not required when it started.")
    elif creative_problems:
        add("creative evidence", "attention", creative_problems[0])
    else:
        references = creative_summary["references"]
        add(
            "creative evidence",
            "ready",
            (
                f"{creative_summary['completed']}/{creative_summary['selected']} selected capabilities completed or used; "
                f"{references['inspected']} inspected reference(s), {creative_summary['decisions']} traced decision(s)."
            ),
        )

    if operations_ledger is None:
        if g1_locked and stage in ("S4A", "S4B", "S5", "S6"):
            add("design trace", "attention", "The approved direction has no generated implementation/visual-QA trace yet.")
        else:
            add("design trace", "not-needed", "Post-G1 trace begins only after the direction is human-approved.")
    elif operations_problems:
        add("design trace", "attention", operations_problems[0])
    else:
        add(
            "design trace",
            "ready",
            (
                f"{operations_summary['requirements']} approved requirement(s); "
                f"{operations_summary['implemented']} implemented and "
                f"{operations_summary['observed']} directly observed."
            ),
        )

    if stage in ("S4B", "S5", "S6"):
        review_problems = sealed(OPERATIONS, OPERATIONS.project_problems(project, "review"))
        if review_problems:
            add("creative quality", "attention", review_problems[0])
        else:
            add(
                "creative quality",
                "ready",
                "Rendered evidence, drift classification, and the latest internal review are complete.",
            )
    else:
        add("creative quality", "not-needed", "Rendered creative review begins during implementation.")

    if g1_locked and design_value:
        add("direction", "ready", "The human-approved thesis is locked at G1.")
    elif design_text:
        add("direction", "needs-human", "A direction exists and needs human judgement at G1.")
    else:
        add("direction", "pending", "No design direction has been written yet.")

    design_assets = markdown_table_rows(safe_section(design_text, "Asset direction"))
    unresolved_assets = [
        row[0] for row in design_assets
        if row and len(row) > 3 and row[3].lower() in ("yes", "true", "blocking")
        and len(row) > 1 and row[1].lower() not in ("yes", "ready", "substituted")
    ]
    if unresolved_assets:
        add("assets", "attention", "Critical assets unresolved: " + ", ".join(unresolved_assets))
    elif design_text:
        add("assets", "ready", "No unresolved critical asset is recorded.")
    else:
        add("assets", "pending", "Asset needs are decided with the design direction.")

    dependency_rows = [
        row for row in markdown_table_rows(safe_section(handoff_text, "Dependencies to install"))
        if row and row[0].lower() not in ("none", "n/a")
    ]
    unapproved = [
        row[0] for row in dependency_rows
        if len(row) < 3 or not row[2] or row[2].lower() in ("pending", "unapproved")
    ]
    if unapproved:
        add("dependencies", "attention", "G2 approval missing: " + ", ".join(unapproved))
    elif handoff_text:
        add("dependencies", "ready", f"{len(dependency_rows)} approved dependency item(s); no unresolved G2 item." if dependency_rows else "No external dependency is required.")
    else:
        add("dependencies", "pending", "Dependencies are decided in the implementation plan.")

    if handoff_text:
        readiness = handoff_context_problems(project)
        add("handoff", "attention" if readiness else "ready", readiness[0] if readiness else "Implementation context is complete and internally consistent.")
    else:
        add("handoff", "pending", "The implementation plan has not been written yet.")

    preflight = state.get("provider_preflight") or {}
    decision = preflight.get("decision")
    if decision in ("verified", "reasonably-assumed", "not-required"):
        add("provider", "ready", preflight.get("reason", "Provider route is ready."))
    elif decision in ("blocked", "human-check-required"):
        add("provider", "attention", preflight.get("reason", "Provider route needs attention."))
    else:
        add("provider", "pending", "Provider readiness is checked immediately before implementation.")

    returned = current_or_latest_evidence_path(state, "return-handoff.md")
    machine_return = current_or_latest_evidence_path(state, "return-handoff.json")
    validation_path = current_or_latest_evidence_path(state, "validation.json")
    validation_record = {}
    if validation_path:
        try:
            validation_record = json.loads(read(validation_path))
        except (OSError, json.JSONDecodeError):
            validation_record = {}
    return_record = {}
    if machine_return:
        try:
            return_record = json.loads(read(machine_return))
        except json.JSONDecodeError:
            return_record = {}
    worker_row = state.get("worker") or {}
    if returned and returned.is_file() and TRANSPORT.return_handoff_status(read(returned)) == "complete":
        add("implementation", "ready", "A complete structured implementation return is recorded.")
    elif stage == "S4B":
        add("implementation", "in-progress", "Implementation has not returned complete evidence yet.")
    elif stage in ("S5", "S6"):
        add("implementation", "ready", "Implementation reached verification.")
    else:
        add("implementation", "pending", "Implementation has not started.")

    if validation_record.get("status") == "passed":
        add("worker validation", "ready", "Ariadne independently reran the required checks and confirmed scope.")
    elif validation_record.get("status") in ("failed", "blocked"):
        outcome = worker_outcome(
            validation_record["status"],
            validation_record.get("failure_kind", "routine"),
            int((state.get("worker") or {}).get("repair_attempts", 0)),
        )
        add("worker validation", "attention", outcome["next"])
    elif stage == "S4B" and returned:
        add("worker validation", "attention", "The implementation is reported; Ariadne independent validation is still pending.")

    review_recorded = (packet / "evidence" / "review-judgement.md").is_file()
    if review_recorded or ("**Reviewed independently:** yes" in qa_text):
        add("QA", "needs-human", "Mechanical and independent evidence are ready for human G3 judgement.")
    elif qa_text:
        add("QA", "attention", "Mechanical QA exists; independent review is not yet recorded.")
    else:
        add("QA", "pending", "QA evidence is created during and after implementation.")

    add("continuity", "ready", "The current packet, parent provenance, and evidence boundary verify.")
    attention = [item for item in health if item["state"] in ("attention", "needs-human")]
    if any(item["state"] == "attention" for item in attention):
        overall = "attention"
    elif any(item["state"] == "needs-human" for item in attention):
        overall = "needs-human"
    else:
        overall = "on-track"

    if stage == "S3" and design_text and not g1_locked:
        human_need = "Review the proposed design direction and approve, reject, or redirect it."
    elif decision == "human-check-required":
        human_need = "Confirm the selected provider's current availability and usable quota."
    elif stage == "S4B" and not returned:
        human_need = "Start the selected implementation provider with the prepared handoff."
    elif stage == "S4B" and validation_record.get("status") == "failed":
        human_need = worker_outcome(
            "failed", validation_record.get("failure_kind", "routine"),
            int((state.get("worker") or {}).get("repair_attempts", 0)),
        )["next"]
    elif stage == "S4B" and validation_record.get("status") == "blocked":
        human_need = "Escalate the blocked worker result with the recorded conflict or safety finding."
    elif stage == "S4B" and returned and validation_record.get("status") != "passed":
        human_need = "Run Ariadne's independent worker validation before continuing to review."
    elif stage == "S5" and review_recorded:
        human_need = "Decide whether the combined build and review evidence is acceptable at G3."
    else:
        human_need = "Nothing right now; Ariadne can continue the current work."

    notes = state.get("notes", [])
    return_sections = return_record.get("sections", {})
    completed_work = first_meaningful_line(return_sections.get("what-was-built", ""))
    known_issues = first_meaningful_line(return_sections.get("known-issues", ""))
    if known_issues.lower() in ("none", "none known"):
        known_issues = "none known"
    lessons = [item["summary"] for item in notes if item.get("kind") == "lesson"]
    risks = [
        item["summary"] for item in notes
        if item.get("kind") in ("risk", "evidence-gap")
    ]
    return {
        "project_name": project.name,
        "mode": project_mode(project_text),
        "goal": first_meaningful_paragraph(safe_section(project_text, "Goal")),
        "current_work": FRIENDLY_STAGES.get(stage, stage),
        "approved_direction": design_value if g1_locked else "not yet approved",
        "proposed_direction": design_value if design_value and not g1_locked else "none",
        "rejected_direction_attempts": retry_count(state, "S3"),
        "blocking_questions": blocking_questions,
        "open_questions": [row[1] if len(row) > 1 else row[0] for row in open_rows if row],
        "constraints": [dict(name=row[0], detail=row[1] if len(row) > 1 else "") for row in constraint_rows],
        "references": [row[0] for row in reference_rows],
        "important_decisions": [dict(name=row[0], value=row[1] if len(row) > 1 else "") for row in fixed_decisions],
        "implementation": {
            "status": return_record.get("metadata", {}).get("status", "not returned"),
            "provider": worker_row.get(
                "provider", return_record.get("metadata", {}).get("provider", "not yet selected")
            ),
            "model": worker_row.get(
                "model", return_record.get("metadata", {}).get("model", "not yet selected")
            ),
            "completed_work": completed_work,
            "known_issues": known_issues,
            "files_changed": return_record.get("sections", {}).get("files-changed", "not recorded"),
            "task_id": worker_row.get("task_id", "not assigned"),
            "worker_role": worker_row.get("worker_role", "not assigned"),
            "attempt": worker_row.get("attempt", 0),
            "validation_attempts": worker_row.get("validation_attempts", 0),
            "implementation_state": worker_row.get("implementation_state", "UNKNOWN"),
            "validation_state": worker_row.get("validation_state", "UNKNOWN"),
            "review_state": worker_row.get("review_state", "UNKNOWN"),
            "acceptance_state": worker_row.get("acceptance_state", "UNKNOWN"),
            "escalation_count": worker_row.get("escalation_count", 0),
            "telemetry": str(run_root / TELEMETRY_NAME),
        },
        "provider_evidence": provider_evidence(run_root, state, return_record),
        "risks_and_evidence_gaps": risks,
        "lessons": lessons,
        "runtime_state": runtime,
        "creative": creative_summary,
        "creative_operations": operations_summary,
        "creative_quality": creative_quality,
        "human_effort": intervention_summary(state),
        "health": health,
        "overall_health": overall,
        "notes": notes,
        "next_recommended_action": state.get("next", "Continue from the current verified boundary."),
        "needs_from_human": human_need,
        "evidence": packet_evidence(packet, manifest) or ["not yet recorded"],
        "operations_log": str(run_root / LOG_NAME),
    }


def status(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    entry, packet = current_packet(state, allow_project_drift=True)
    if entry["stage"] == "T1":
        # A bounded task boundary answers with the task briefing, not the
        # creative-project intelligence view; internal IDs stay in --json.
        return task_status_command(argparse.Namespace(
            run_root=str(run_root), project=None, task="", json=bool(getattr(args, "json", False)),
            migrate=False,
        ))
    manifest = json.loads(read(packet / TRANSPORT.MANIFEST_NAME))
    intelligence = project_intelligence(run_root, state, entry, packet, manifest)
    payload = {
        "run_id": state["run_id"],
        "project": state["project"],
        "status": state["status"],
        "current_boundary": entry["stage"],
        "packet": str(packet / "packet.txt"),
        "packet_verified": True,
        "reasoner": REASONERS.selected(state),
        "intelligence": intelligence,
        "provider_preflight": state.get("provider_preflight") or "not run",
    }
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        attention = [
            item for item in intelligence["health"]
            if item["state"] in ("attention", "needs-human")
        ]
        print(f"{intelligence['project_name']}")
        print(f"Goal: {intelligence['goal']}")
        print(f"Where we left off: {intelligence['current_work']}.")
        print(f"Reasoner: {REASONERS.selected(state)['id']}.")
        worker_info = intelligence["implementation"]
        if worker_info["task_id"] != "not assigned":
            print(
                f"Worker: {worker_info['worker_role']} via {worker_info['provider']} "
                f"(attempt {worker_info['attempt']})."
            )
            print(
                "Worker state: "
                f"{worker_info['implementation_state']} / "
                f"{worker_info['validation_state']} / "
                f"{worker_info['review_state']} / "
                f"{worker_info['acceptance_state']}."
            )
            if worker_info["files_changed"] not in ("not recorded", "none"):
                print(f"Files changed: {worker_info['files_changed']}")
            if worker_info["completed_work"] not in ("not yet recorded", "none"):
                print(f"Worker report: {worker_info['completed_work']}")
        if intelligence["approved_direction"] != "not yet approved":
            print(f"Approved direction: {intelligence['approved_direction']}")
        elif intelligence["proposed_direction"] != "none":
            print(f"Proposed direction (G1 pending): {intelligence['proposed_direction']}")
        else:
            print("Direction: not yet proposed")
        print(f"Project health: {intelligence['overall_health'].replace('-', ' ')}")
        quality = intelligence["creative_quality"]
        if quality["state"] != "not-reviewed":
            print(f"Strongest observed: {quality['strongest']}")
            print(f"Weakest observed: {quality['weakest']}")
            print(f"Creative iteration: {quality['iteration']}")
        effort = intelligence["human_effort"]
        print(
            "Human effort: "
            f"{effort['creative_authority']} creative/review decision(s), "
            f"{effort['external_actions']} external action(s), "
            f"{effort['mechanical_work']} mechanical interruption(s)."
        )
        if attention:
            print("Attention: " + "; ".join(item["detail"] for item in attention))
        print(f"Next: {intelligence['next_recommended_action']}")
        print(f"From you: {intelligence['needs_from_human']}")
    return 0


def reasoner_status(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    contract = REASONERS.load_contract()
    selection = REASONERS.selected(state, contract)
    identifier = args.reasoner or selection["id"]
    capability = REASONERS.detect(identifier, contract)
    payload = {
        "default": contract["default"],
        "selected": selection,
        "checked": capability,
        "workflow_capabilities": contract["providers"][identifier]["capabilities"],
        "reasoning_stages": contract["reasoning_stages"],
        "implementation_boundary": "S4B remains controlled by HANDOFF.md, the worker contract, independent validation, and provider preflight",
    }
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(f"Selected reasoner: {selection['id']} ({selection.get('classification', 'unverified')})")
        print(f"Checked reasoner: {identifier} — {capability['availability']}")
        print(f"Version: {capability['version']}")
        print(f"Execution evidence: {capability['execution']}")
        print("Next: keep the selected reasoner, or use select-reasoner for an explicit switch.")
    return 0 if REASONERS.selectable(capability) else 2


MATERIAL_REASONER_OUTPUT = {
    "S1": "PROJECT.md",
    "S2": "RESEARCH.md",
    "S3": "DESIGN.md",
    "S4A": "HANDOFF.md",
    "S6": "RETROSPECTIVE.md",
}


def material_reasoner_output(state: dict, entry: dict, packet: Path) -> Path | None:
    if stage_has_evidence(packet):
        return packet / "evidence"
    relative = MATERIAL_REASONER_OUTPUT.get(entry["stage"])
    candidate = Path(state["project"]) / relative if relative else None
    if not candidate:
        return None
    baseline = entry.get("reasoner_output_baseline")
    if isinstance(baseline, dict) and baseline.get("path") == relative:
        exists = candidate.is_file()
        if exists != bool(baseline.get("exists")):
            return candidate
        if exists and sha256(candidate) != baseline.get("sha256"):
            return candidate
        return None
    return candidate if candidate.is_file() and candidate.stat().st_size else None


def preserved_s5_parameters(packet: Path) -> tuple[str, str]:
    text = read(packet / TRANSPORT.PACKET_NAME)
    target = re.search(r"(?m)^TARGET:\s+(.+?)\s*$", text)
    lenses = re.search(r"(?m)^LENSES:\s+(.+?)\s*$", text)
    if not target or not lenses or "<" in target.group(1) or "<" in lenses.group(1):
        raise RuntimeError_("Current S5 packet has no preserved target/lens parameters")
    return target.group(1).strip(), lenses.group(1).strip()


def reasoner_retry_args(run_root: Path, entry: dict, packet: Path) -> argparse.Namespace:
    values = dict(
        run_root=str(run_root), project=None, stage=entry["stage"], retry=True,
        provider=None, references_file=None, references_text=None, restart_context=None,
        motion=None, assets=None, target=None, lenses=None,
        synthetic_validation=TRANSPORT.is_within(packet, ROOT),
    )
    if entry["stage"] == "S3":
        references, motion, assets = preserved_s3_parameters(packet)
        manifest = json.loads(read(packet / TRANSPORT.MANIFEST_NAME))
        restart = next(
            (
                item.get("path")
                for item in manifest.get("sources", [])
                if item.get("kind") == "continuation-restart-context"
            ),
            None,
        )
        values.update(
            references_text=references,
            motion=motion,
            assets=assets,
            restart_context=restart,
        )
    elif entry["stage"] == "S5":
        target, lenses = preserved_s5_parameters(packet)
        values.update(target=target, lenses=lenses)
    return argparse.Namespace(**values)


def select_reasoner(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    entry, packet = current_packet(state, allow_project_drift=True)
    contract = REASONERS.load_contract()
    capability = REASONERS.detect(args.reasoner, contract)
    current = REASONERS.selected(state, contract)
    if not REASONERS.selectable(capability):
        blocked = REASONERS.selection_record(
            args.reasoner, args.reason, capability, now(), status="blocked"
        )
        state.setdefault("reasoner_history", []).append(blocked)
        state["updated_at"] = now()
        write_state(run_root, state)
        append_log(
            run_root,
            "Reasoner selection blocked",
            args.reason,
            f"{args.reasoner} remains unavailable; {current['id']} remains selected.",
            evidence=capability.get("execution", "not observed"),
            next_action="Keep the current reasoner or make the external provider available.",
        )
        print(f"Stopped. {args.reasoner} is unavailable; {current['id']} remains selected.")
        return 2

    selection = REASONERS.selection_record(args.reasoner, args.reason, capability, now())
    if current["id"] == args.reasoner:
        state["reasoner"] = selection
        state.setdefault("reasoner_history", []).append(selection)
        state["updated_at"] = now()
        write_state(run_root, state)
        print(f"Done. {args.reasoner} remains the selected reasoner; capability evidence was refreshed.")
        return 0

    material = material_reasoner_output(state, entry, packet)
    if entry["stage"] not in contract["reasoning_stages"] or material:
        state["reasoner"] = selection
        state.setdefault("reasoner_history", []).append(selection)
        state["updated_at"] = now()
        state["next"] = (
            f"Finish the current {entry['stage']} boundary; {args.reasoner} applies at the next reasoning stage."
        )
        write_state(run_root, state)
        append_log(
            run_root,
            "Reasoner switch queued",
            args.reason,
            f"{current['id']} -> {args.reasoner}; current material state was preserved.",
            [str(material)] if material else [],
            "No gate or current implementation boundary changed.",
            state["next"],
        )
        print(f"Done. {args.reasoner} will be used at the next reasoning boundary.")
        return 0

    retry_args = reasoner_retry_args(run_root, entry, packet)
    evidence = packet / "evidence" / "reasoner-switch.json"
    if evidence.exists():
        raise RuntimeError_(f"Refusing to overwrite reasoner switch evidence: {evidence}")
    record = REASONERS.continuity_record(
        "reasoner-switch", entry["id"], entry["stage"], current["id"], args.reasoner,
        args.reason, "verified", now(),
    )
    write_json(evidence, record)
    state["reasoner"] = selection
    state.setdefault("reasoner_history", []).append(selection)
    state["updated_at"] = now()
    write_state(run_root, state)
    append_log(
        run_root,
        "Reasoner switched",
        args.reason,
        f"{current['id']} -> {args.reasoner}; a linked same-stage child will use canonical state.",
        [str(evidence)],
        "Verified selection and immutable parent continuity; no gate changed.",
        f"Prepare the linked {entry['stage']} child.",
    )
    return prepare_next(retry_args)


def record_reasoner_failure(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    entry, packet = current_packet(state, allow_project_drift=True)
    manifest = json.loads(read(packet / TRANSPORT.MANIFEST_NAME))
    contract = REASONERS.load_contract()
    if entry["stage"] not in contract["reasoning_stages"]:
        raise RuntimeError_("Reasoner failure recovery does not own the S4B implementation boundary")
    from_reasoner = manifest.get("provider")
    if from_reasoner not in contract["providers"]:
        raise RuntimeError_(f"Current packet has no supported reasoner provider: {from_reasoner}")
    destination = packet / "evidence" / "reasoner-failure.json"
    if destination.exists():
        raise RuntimeError_(f"Refusing to overwrite reasoner failure evidence: {destination}")
    material = material_reasoner_output(state, entry, packet)
    safe_fallback = from_reasoner != "codex" and material is None
    record = REASONERS.continuity_record(
        "reasoner-failure", entry["id"], entry["stage"], from_reasoner,
        "codex" if safe_fallback else None, args.summary, args.evidence, now(),
    )
    write_json(destination, record)
    state.setdefault("reasoner_history", []).append({"event": "failure", **record})
    if not safe_fallback:
        state["updated_at"] = now()
        state["next"] = (
            "Decide how to preserve or continue the material partial output."
            if material
            else "Resolve the Codex failure before continuing; no unverified automatic fallback is selected."
        )
        write_state(run_root, state)
        append_log(
            run_root,
            "Reasoner failure recorded",
            "A provider failure must not become completion or silently replace material creative work.",
            args.summary,
            [str(destination)] + ([str(material)] if material else []),
            f"{args.evidence}; no gate changed and no fallback packet was created.",
            state["next"],
        )
        print(f"Paused. The {from_reasoner} failure was preserved; no automatic fallback was safe.")
        return 2

    retry_args = reasoner_retry_args(run_root, entry, packet)
    capability = REASONERS.detect("codex", contract)
    fallback = REASONERS.selection_record(
        "codex", f"Safe fallback after {from_reasoner} failure: {args.summary}",
        capability, now(), status="fallback",
    )
    state["reasoner"] = fallback
    state.setdefault("reasoner_history", []).append(fallback)
    state["updated_at"] = now()
    write_state(run_root, state)
    append_log(
        run_root,
        "Reasoner fallback prepared",
        "No material stage output existed, so retrying from canonical state cannot erase a creative decision.",
        f"{from_reasoner} -> codex after: {args.summary}",
        [str(destination)],
        f"{args.evidence}; no gate changed.",
        f"Prepare the linked {entry['stage']} Codex retry.",
    )
    return prepare_next(retry_args)


def discover(args: argparse.Namespace) -> int:
    project = Path(args.project).resolve()
    matches = discover_run_roots(project)
    if not matches:
        raise RuntimeError_(f"No Ariadne run records this project: {project}")
    payload = {"project": str(project), "runs": [str(path) for path in matches]}
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        if len(matches) == 1:
            print(f"Found Ariadne run for {project.name}: {matches[0]}")
        else:
            print(f"Found {len(matches)} Ariadne runs for {project.name}:")
            for path in matches:
                print(f"  {path}")
            print("Choose the intended run explicitly; Ariadne will not guess between histories.")
    return 0 if len(matches) == 1 else 2
