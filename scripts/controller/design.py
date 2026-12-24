# scripts/ariadne.py, part 'design': creative intelligence, operations and design work.
# Not a module: ariadne.py runs it in its own globals, so names resolve across parts.
from __future__ import annotations


def creative_plan(args: argparse.Namespace) -> int:
    """Create the hidden skill/research plan: at S1 normally, or once, late, with the gap recorded.

    Creative planning belongs immediately after the project brief, and that stays
    the intended order. A run that reached a later boundary without one used to be
    dead-ended here with no legitimate path forward (found by the AR-2.3C
    end-to-end acceptance run, where the operator advanced past the brief before
    recording the plan). Refusing a *replacement* ledger is still absolute, and a
    late plan cannot pretend it was timely: the lateness, the stage it was
    recorded at, and the reason are stored inside the ledger itself.
    """
    run_root, state = resolve_and_load(args)
    entry, packet = current_packet(state, allow_project_drift=True)
    project = Path(state["project"])
    seal_problems = POLICY.record_seal_problems(state, project)
    if seal_problems:
        raise RuntimeError_("; ".join(seal_problems))
    late = False
    if entry["stage"] != "S1":
        if CREATIVE.ledger_path(project).exists():
            raise RuntimeError_("Creative planning is already recorded; update evidence instead of replacing it")
        late = True
    if CREATIVE.ledger_path(project).exists():
        raise RuntimeError_("Creative planning is already recorded; update evidence instead of replacing it")
    for name in ("PROJECT.md", "AGENTS.md"):
        if not (project / name).is_file():
            raise RuntimeError_(f"Creative planning needs the completed project brief: {name}")
    source = Path(args.input).resolve()
    if not source.is_file() or source.stat().st_size == 0:
        raise RuntimeError_("Creative assessment input is missing or empty")
    try:
        assessment = json.loads(read(source))
        ledger = CREATIVE.create_ledger(project, assessment)
        if late:
            ledger["late_planning"] = {
                "recorded_at_stage": str(entry["stage"]),
                "recorded_at": now(),
                "reason": (
                    "the run advanced past the project brief before the creative plan was recorded; "
                    "the plan is recorded late and flagged rather than hidden, and no earlier boundary "
                    "is rewritten"
                ),
            }
        CREATIVE.record_skill_event(ledger, {
            "skill": "intake",
            "state": "invoked",
            "evidence_path": str(packet / TRANSPORT.MANIFEST_NAME),
        })
        CREATIVE.record_skill_event(ledger, {
            "skill": "intake",
            "state": "completed",
            "output_path": str(project / "PROJECT.md"),
            "result": "The completed brief supplied the creative assessment.",
            "usefulness": "useful",
        })
        destination = CREATIVE.save_ledger(project, ledger)
        seal_ledger(run_root, state, CREATIVE.LEDGER_RELATIVE.as_posix(), destination)
    except (json.JSONDecodeError, CREATIVE.CreativeError) as exc:
        raise RuntimeError_(str(exc)) from exc
    selected = [item for item in ledger["skills"] if item.get("selected")]
    optional = [item for item in selected if not item.get("mandatory")]
    state["updated_at"] = now()
    state["next"] = "Continue with the focused creative work selected for this project."
    write_state(run_root, state)
    append_log(
        run_root,
        "Creative work planned",
        "The project brief now contains enough information to select useful methods without invoking every skill.",
        (
            f"Research depth {ledger['research_depth']}; {len(selected)} capabilities selected, "
            f"including {len(optional)} optional project-specific method(s)."
        ),
        [str(destination)],
        "Selection reasons and intended outputs are recorded; no selected skill is claimed invoked except intake.",
        state["next"],
    )
    reference = next(item for item in ledger["skills"] if item["name"] == "reference-analysis")
    component = next(item for item in ledger["skills"] if item["name"] == "component-research")
    choices = []
    if reference["selected"]:
        choices.append("a focused reference pass")
    if component["selected"]:
        choices.append("targeted interaction research")
    print("Done. I chose the creative work this project actually needs.")
    print("Plan: " + (" and ".join(choices) if choices else "no extra research beyond the brief and direction work" ) + ".")
    print("From you: nothing right now.")
    return 0


def record_creative(args: argparse.Namespace) -> int:
    """Apply structured skill, source, conflict, direction, or decision evidence."""
    run_root, state = resolve_and_load(args)
    project = Path(state["project"])
    seal_problems = POLICY.record_seal_problems(state, project)
    if seal_problems:
        raise RuntimeError_("; ".join(seal_problems))
    ledger = CREATIVE.load_ledger(project)
    if ledger is None:
        raise RuntimeError_("Creative planning has not been recorded for this project")
    source = Path(args.input).resolve()
    if not source.is_file() or source.stat().st_size == 0:
        raise RuntimeError_("Creative evidence input is missing or empty")
    try:
        value = json.loads(read(source))
        CREATIVE.apply_events(ledger, value)
        problems = CREATIVE.ledger_problems(project, ledger)
        if problems:
            raise CREATIVE.CreativeError("; ".join(problems))
        destination = CREATIVE.save_ledger(project, ledger)
        seal_ledger(run_root, state, CREATIVE.LEDGER_RELATIVE.as_posix(), destination)
    except (json.JSONDecodeError, CREATIVE.CreativeError) as exc:
        raise RuntimeError_(str(exc)) from exc
    creative_summary = CREATIVE.summary(ledger)
    state["updated_at"] = now()
    write_state(run_root, state)
    append_log(
        run_root,
        "Creative evidence recorded",
        "Skill execution, source inspection, and downstream use are distinct states and must survive conversation loss.",
        (
            f"{creative_summary['completed']}/{creative_summary['selected']} selected capabilities completed or used; "
            f"{creative_summary['references']['inspected']} reference(s) carry inspection artifacts; "
            f"{creative_summary['decisions']} traced decision(s)."
        ),
        [str(source), str(destination)],
        f"Input SHA-256 {sha256(source)}; ledger validation passed.",
        state.get("next", "Continue from the current verified boundary."),
    )
    print("Done. I recorded what actually ran and what it influenced.")
    print("From you: nothing right now.")
    return 0


def creative_check(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    entry, _packet = current_packet(state, allow_project_drift=True)
    project = Path(state["project"])
    seal_problems = POLICY.record_seal_problems(state, project)
    if seal_problems:
        ledger = None
        problems = seal_problems
    else:
        ledger = CREATIVE.load_ledger(project)
        problems = CREATIVE.project_problems(project, entry["stage"])
    payload = {
        "status": "ready" if not problems else "blocked",
        "project": str(project),
        "stage": entry["stage"],
        "summary": CREATIVE.summary(ledger),
        "problems": problems,
    }
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    elif problems:
        print("I found creative claims that are not supported yet:")
        for problem in problems:
            print(f"- {problem}")
        print("Next: record the missing execution or inspection evidence; do not rewrite the claim as a pass.")
    else:
        print("Ready. Skill execution, source inspection, and design use are traceable.")
        print("From you: nothing right now.")
    return 0 if not problems else 2


def operations_plan(args: argparse.Namespace) -> int:
    """Derive post-G1 implementation and visual-QA targets from locked documents."""
    run_root, state = resolve_and_load(args)
    project = Path(state["project"])
    seal_problems = POLICY.record_seal_problems(state, project)
    if seal_problems:
        raise RuntimeError_("; ".join(seal_problems))
    if OPERATIONS.ledger_path(project).exists():
        raise RuntimeError_("Creative operations planning is already recorded; do not replace its evidence")
    try:
        ledger = OPERATIONS.create_ledger(project)
        destination = OPERATIONS.save_ledger(project, ledger)
        seal_ledger(run_root, state, OPERATIONS.LEDGER_RELATIVE.as_posix(), destination)
    except OPERATIONS.OperationsError as exc:
        raise RuntimeError_(str(exc)) from exc
    state["updated_at"] = now()
    write_state(run_root, state)
    append_log(
        run_root,
        "Design-to-implementation trace generated",
        "Approved design decisions need explicit implementation and project-specific visual-QA targets.",
        f"Verified: {len(ledger['requirements'])} approved requirement(s) and {len(ledger['visual_qa_plan']['targets'])} QA target(s) generated.",
        [str(destination)],
        "Inputs are hashed; this evidence does not approve implementation or a gate.",
        state.get("next", "Continue from the current verified boundary."),
    )
    print("Done. The approved direction now has a traceable implementation and visual-QA plan.")
    print("From you: nothing right now.")
    return 0


def record_operations(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    project = Path(state["project"])
    seal_problems = POLICY.record_seal_problems(state, project)
    if seal_problems:
        raise RuntimeError_("; ".join(seal_problems))
    ledger = OPERATIONS.load_ledger(project)
    if ledger is None:
        raise RuntimeError_("Post-G1 creative operations planning has not been recorded")
    source = Path(args.input).resolve()
    if not source.is_file() or source.stat().st_size == 0:
        raise RuntimeError_("Creative operations input is missing or empty")
    try:
        value = json.loads(read(source))
        OPERATIONS.apply_events(project, ledger, value)
        problems = OPERATIONS.ledger_problems(project, ledger)
        if problems:
            raise OPERATIONS.OperationsError("; ".join(problems))
        destination = OPERATIONS.save_ledger(project, ledger)
        seal_ledger(run_root, state, OPERATIONS.LEDGER_RELATIVE.as_posix(), destination)
    except (json.JSONDecodeError, OPERATIONS.OperationsError) as exc:
        raise RuntimeError_(str(exc)) from exc
    result = OPERATIONS.summary(ledger)
    state["updated_at"] = now()
    write_state(run_root, state)
    append_log(
        run_root,
        "Creative operations evidence recorded",
        "Implementation, rendered evidence, drift, creative judgement, social strategy, user-provided results, and learning must remain separate claims.",
        (
            f"{result['implemented']}/{result['requirements']} requirement(s) implemented; "
            f"{result['observed']} observed/verified visual result(s); "
            f"{result['creative_reviews']} actionable creative review(s); "
            f"{result['social_strategies']} optional social strategy record(s); "
            f"{result['social_results']} user-provided result(s); "
            f"{result['social_learnings']} bounded learning record(s)."
        ),
        [str(source), str(destination)],
        f"Input SHA-256 {sha256(source)}; ledger validation passed.",
        state.get("next", "Continue from the current verified boundary."),
    )
    print("Done. I recorded the post-G1 evidence without promoting assumptions to observations.")
    print("From you: nothing right now.")
    return 0


def operations_check(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    project = Path(state["project"])
    seal_problems = POLICY.record_seal_problems(state, project)
    if seal_problems:
        ledger = None
        problems = seal_problems
    else:
        ledger = OPERATIONS.load_ledger(project)
        problems = OPERATIONS.project_problems(project, args.require)
    payload = {
        "status": "ready" if ledger is not None and not problems else "blocked",
        "project": str(project),
        "summary": OPERATIONS.summary(ledger),
        "required_evidence": args.require,
        "problems": (
            problems
            if (ledger is not None or seal_problems)
            else ["post-G1 creative operations are not recorded"]
        ),
    }
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    elif payload["problems"]:
        print("I found post-G1 evidence gaps:")
        for problem in payload["problems"]:
            print(f"- {problem}")
        print("Next: record the missing implementation or observation evidence; do not rewrite it as verified.")
    else:
        print("Ready. Approved decisions, implementation mappings, visual evidence, and creative review remain traceable.")
        print("From you: nothing right now.")
    return 0 if not payload["problems"] else 2


def record_revision(args: argparse.Namespace) -> int:
    """Re-record stale evidence for one changed document; grants no gate."""
    run_root, state = resolve_and_load(args)
    project = Path(state["project"]).resolve()
    seal_problems = POLICY.record_seal_problems(state, project)
    if seal_problems:
        raise RuntimeError_("; ".join(seal_problems))
    reason = str(getattr(args, "reason", "") or "").strip()
    if not reason:
        raise RuntimeError_("record-revision needs a reason: why the document changed")
    raw_file = str(getattr(args, "file", "") or "").strip()
    if not raw_file:
        raise RuntimeError_("record-revision needs the changed document with --file")
    target = Path(raw_file)
    if not target.is_absolute():
        target = project / target
    target = target.resolve()
    try:
        target.relative_to(project)
    except ValueError as exc:
        raise RuntimeError_(
            "record-revision only re-records documents inside the project repository"
        ) from exc
    if not target.is_file() or target.stat().st_size == 0:
        raise RuntimeError_(f"record-revision cannot re-record a missing or empty document: {target}")
    creative_ledger = CREATIVE.load_ledger(project)
    operations_ledger = OPERATIONS.load_ledger(project)
    if creative_ledger is None and operations_ledger is None:
        raise RuntimeError_(
            "nothing recorded for this project has changed; record-revision has nothing to update"
        )
    creative_updates = 0
    operations_updates = 0
    try:
        if creative_ledger is not None:
            creative_updates = CREATIVE.revise_artifact(project, creative_ledger, target, reason)
        if operations_ledger is not None:
            operations_updates = OPERATIONS.revise_artifact(project, operations_ledger, target, reason)
    except (CREATIVE.CreativeError, OPERATIONS.OperationsError) as exc:
        raise RuntimeError_(str(exc)) from exc
    if not creative_updates and not operations_updates:
        raise RuntimeError_(
            f"nothing recorded for {target.name} has changed; record-revision has nothing to update"
        )
    target_text = str(target)
    remaining: list[str] = []
    if creative_ledger is not None and creative_updates:
        remaining.extend(
            problem for problem in CREATIVE.ledger_problems(project, creative_ledger)
            if target_text in problem
        )
    if operations_ledger is not None and operations_updates:
        remaining.extend(
            problem for problem in OPERATIONS.ledger_problems(project, operations_ledger)
            if target_text in problem
        )
    if remaining:
        raise RuntimeError_(
            f"record-revision cannot make {target.name} current: " + "; ".join(remaining)
        )
    saved: list[str] = []
    if creative_updates:
        destination = CREATIVE.save_ledger(project, creative_ledger)
        seal_ledger(run_root, state, CREATIVE.LEDGER_RELATIVE.as_posix(), destination)
        saved.append(str(destination))
    if operations_updates:
        destination = OPERATIONS.save_ledger(project, operations_ledger)
        seal_ledger(run_root, state, OPERATIONS.LEDGER_RELATIVE.as_posix(), destination)
        saved.append(str(destination))
    state["updated_at"] = now()
    write_state(run_root, state)
    append_log(
        run_root,
        "Document revision recorded",
        "A changed document was re-recorded against the same decisions; no gate or approval changed.",
        (
            f"Re-recorded {creative_updates} creative-evidence record(s) and "
            f"{operations_updates} creative-operations record(s) for {target.name}."
        ),
        saved,
        f"Reason: {reason}",
        state.get("next", "Continue from the current verified boundary."),
    )
    print(f"Done. I re-recorded {creative_updates + operations_updates} record(s) for {target.name}.")
    print("No gate or approval was changed.")
    print("From you: nothing right now.")
    return 0


# ---------------------------------------------------- AR-202D design intelligence


def load_design_input(path_value) -> dict | list:
    """Read one design-workflow input file: an event list or a declaration document."""
    source = Path(str(path_value)).resolve()
    if not source.is_file() or source.stat().st_size == 0:
        raise RuntimeError_(f"Design input is missing or empty: {source}")
    try:
        return json.loads(read(source))
    except json.JSONDecodeError as exc:
        raise RuntimeError_(f"Design input is not valid JSON: {exc}") from exc


def design_fixture(value: dict | None) -> dict:
    """The declared deterministic adapters an operator may point design work at.

    Nothing here reaches the network. The only adapters that can *produce*
    evidence are the offline fixture, the project's own reference directory and a
    declared observer; every other adapter reports its own unavailability.
    """
    value = value if isinstance(value, dict) else {}
    return {
        "references": value.get("references_fixture") if isinstance(value.get("references_fixture"), dict) else None,
        "capture": value.get("capture_fixture") if isinstance(value.get("capture_fixture"), dict) else None,
        "declared_observer": value.get("declared_observer") if isinstance(value.get("declared_observer"), dict) else None,
        "fixture_root": str(value.get("fixture_root", "") or ""),
    }


def design_adapters(state: dict, project: Path, fixture: dict) -> tuple[dict, dict]:
    """Build the declared reference and capture adapters for this run."""
    fixture_root = Path(fixture["fixture_root"]) if fixture.get("fixture_root") else None
    run_root = Path(state.get("run_root", "") or project)
    reference_adapters = REFERENCES.default_adapters(
        project, fixture=fixture.get("references"), fixture_root=fixture_root,
    )
    capture_adapters = RENDER.default_adapters(
        run_root,
        fixture=fixture.get("capture"),
        declared_observer=fixture.get("declared_observer"),
        project=project,
    )
    return reference_adapters, capture_adapters


def design_revision_hash(state: dict, packet: Path | None) -> str:
    """The revision a design record binds to: the boundary's own task revision."""
    return str((EXECUTION.task_revision(state, packet) or {}).get("revision_hash", ""))


def design_capture_adapter(capture_adapters: dict, adapter_id: str):
    adapter = capture_adapters.get(str(adapter_id))
    if adapter is None:
        raise RuntimeError_(
            f"no capture adapter named {adapter_id!r} is configured here; available: "
            + (", ".join(sorted(capture_adapters)) or "none")
        )
    available, reason = adapter.available()
    if not available:
        raise RuntimeError_(
            f"capture adapter {adapter_id!r} reports itself unavailable: {reason or 'no reason recorded'}. "
            "A capability that is not configured cannot produce rendered evidence."
        )
    return adapter


def design_plan_command(args: argparse.Namespace) -> int:
    """Characterise one task for design, select the pipeline, and route its evidence needs."""
    run_root, state = resolve_and_load(args)
    entry, packet = current_packet(state, allow_project_drift=True)
    project = Path(state["project"])
    state["run_root"] = str(run_root)
    payload = load_design_input(args.input) if getattr(args, "input", None) else {}
    fixture = design_fixture(payload)
    reference_adapters, capture_adapters = design_adapters(state, project, fixture)
    stage = str(getattr(args, "stage", "") or entry["stage"])
    request = str(getattr(args, "request", "") or state.get("request", "") or "")
    characterisation = DESIGN.characterize(
        state, project=project, stage=stage, request=request, task_id=entry["id"],
        transport=TRANSPORT, characterisation=ROUTING.latest(state, "characterisations"),
        reference_adapters=reference_adapters, capture_adapters=capture_adapters,
        declared=payload.get("declared"),
    )
    DESIGN.record_characterisation(state, characterisation)
    plan = DESIGN.plan(state, characterisation, task_id=entry["id"])
    characteristics = characterisation["characteristics"]
    emit_event(
        run_root, "design_task_characterized", state=state, task_id=entry["id"], stage=stage,
        characterisation=str(characterisation["characterisation_id"]),
        depth=str(plan.get("depth", "")),
        design=str(characteristics["design_task"]["value"]),
        reference_research=str(characteristics["reference_research"]["value"]),
        rendered_qa=str(characteristics["rendered_qa"]["value"]),
    )
    emit_event(
        run_root, "design_plan_selected", state=state, task_id=entry["id"], stage=stage,
        plan=str(plan.get("plan_id", "")), depth=str(plan.get("depth", "")),
        skipped=",".join(
            name for name, row in (plan.get("stages") or {}).items() if row.get("selection") == "SKIPPED"
        ),
    )
    evidence_route = ROUTING.route_evidence(
        state, stage=stage, design_characterisation=characterisation,
        reference_adapters=reference_adapters, capture_adapters=capture_adapters,
        task_id=entry["id"],
        evidence_policy=str(getattr(args, "evidence_policy", "") or "declared"),
    )
    ROUTING.record(state, evidence_route)
    emit_event(
        run_root, "route_selected", state=state, task_id=entry["id"], stage=stage,
        decision=str(evidence_route.get("decision_id", "")),
        route_kind="design-evidence", status=str(evidence_route.get("status", "")),
        rule=str(evidence_route.get("rule", "")), reason=str(evidence_route.get("reason", "")),
    )
    state["updated_at"] = now()
    blocked = evidence_route.get("status") != "selected"
    state["next"] = (
        "Record the design evidence the plan requires, then implement."
        if not blocked
        else "Reference or capture capability is unavailable; record the blocker instead of the evidence."
    )
    write_state(run_root, state)
    if getattr(args, "json", False):
        print(json.dumps({
            "characterisation": characterisation, "plan": plan, "evidence_route": evidence_route,
        }, indent=2, sort_keys=True, default=str))
        return 0 if not blocked else 2
    print(
        f"Design task: {characteristics['design_task']['value']} (depth {plan.get('depth')}); "
        f"visual {characteristics['visual_design']['value']}, "
        f"reference research {characteristics['reference_research']['value']}, "
        f"rendered QA {characteristics['rendered_qa']['value']}."
    )
    selected = [
        f"{name}:{row['selection']}" for name, row in (plan.get("stages") or {}).items()
        if row.get("selection") != "SKIPPED"
    ]
    print("Pipeline: " + (", ".join(selected) or "no design stages selected"))
    if blocked:
        print("Evidence route blocked: " + str(evidence_route.get("reason")))
        print("Next: record the blocker honestly; do not describe evidence that was never produced.")
        return 2
    print("Next: record the evidence this plan requires before implementing.")
    print("From you: nothing right now.")
    return 0


def design_capture_event(
    state: dict, entry: dict, event: dict, run_root: Path, capture_adapters: dict, revision: str,
) -> dict:
    """Run one declared capture adapter and record the artifact as rendered evidence."""
    spec = dict(event.get("capture") or {})
    if not spec:
        raise RuntimeError_("a rendered-evidence event must declare the capture it performed")
    adapter_id = str(spec.get("adapter", "offline-fixture") or "offline-fixture")
    adapter = design_capture_adapter(capture_adapters, adapter_id)
    kind = str(spec.get("kind", "screenshot") or "screenshot")
    if kind not in adapter.capabilities():
        raise RuntimeError_(
            f"capture adapter {adapter_id!r} does not declare the {kind!r} capability; "
            "evidence cannot come from a capability that was never declared"
        )
    capture_execution, execution_problems = execution_for_task(
        state, task_id=entry["id"], role="validator",
        adapter=f"scripts/ariadne.py:design-capture:{adapter_id}",
        invocation=f"record-design capture {kind}",
        requested={"provider": adapter_id, "model": kind},
        packet=None,
        reason=f"design capture for {entry['id']}",
        reuse=False,
    )
    if execution_problems:
        raise RuntimeError_("design capture execution rejected: " + "; ".join(execution_problems))
    artifact = adapter.capture(spec)
    extra = dict(artifact.extra)
    extra["capture_spec"] = spec
    record_value = RENDER.record(
        state,
        task_id=entry["id"],
        revision_hash=str(event.get("revision_hash", "") or revision),
        artifact=RENDER.CaptureArtifact(
            kind=artifact.kind, path=artifact.path, sha256=artifact.sha256,
            viewport=artifact.viewport, environment=artifact.environment,
            method=artifact.method, observation=artifact.observation, extra=extra,
        ),
        adapter=adapter_id,
        adapter_available=True,
        capture_execution=str(capture_execution.get("execution_id", "")),
        requirement_id=str(event.get("requirement_id", "")),
        direction_id=str(event.get("direction_id", "")),
    )
    emit_event(
        run_root, "rendered_evidence_recorded", state=state, task_id=entry["id"],
        stage=entry["stage"], evidence=str(record_value["evidence_id"]),
        evidence_kind=kind, evidence_state=str(record_value["state"]), adapter=adapter_id,
        viewport=str((record_value.get("viewport") or {}).get("width", "")),
        execution=str(capture_execution.get("execution_id", "")),
    )
    return record_value


def design_implementing_task(state: dict, entry: dict) -> str:
    """The task whose implementation a design critique reviews.

    Never guesses from a missing packet: the recorded worker row wins, then the
    most recent packet for this stage, then the current task itself.
    """
    worker_task = str((state.get("worker") or {}).get("task_id", "") or "")
    packets = [item for item in (state.get("packets") or []) if isinstance(item, dict)]
    if worker_task and any(str(item.get("id", "")) == worker_task for item in packets):
        return worker_task
    for stage in ("S4B", str(entry.get("stage", ""))):
        rows = [str(item.get("id", "")) for item in packets if str(item.get("stage", "")) == stage]
        if rows:
            return rows[-1]
    return str(entry.get("id", ""))


def design_review_event(
    state: dict, entry: dict, event: dict, run_root: Path, revision: str = "",
) -> dict:
    """Ingest an independent critique bound to engine-created executions."""
    reviewer_identity = str(event.get("reviewer_identity", "") or "").strip()
    implementing_task = design_implementing_task(state, entry)
    implementer = find_implementer_execution(state, task_id=implementing_task)
    if implementer is None:
        raise RuntimeError_(
            "design review rejected: the reviewed implementation has no engine-created execution, "
            "so review independence cannot be established (DESIGN_REVIEW_FAILURE). A critique binds "
            "to an implementer execution and a separate reviewer execution; it cannot be recorded "
            "before the implementation it judges exists."
        )
    reviewer_execution, execution_problems = execution_for_task(
        state, task_id=entry["id"], role="reviewer",
        adapter="scripts/ariadne.py:record-design:review",
        invocation="record-design review",
        requested={"provider": reviewer_identity, "model": "design-critique"},
        packet=None,
        reason=f"independent design critique of {implementing_task}",
        reuse=False,
        parent=str(implementer["execution_id"]),
    )
    if execution_problems:
        raise RuntimeError_("design review execution rejected: " + "; ".join(execution_problems))
    direction = DESIGN.direction(state, str(event.get("direction_id", ""))) or DESIGN.active_direction(
        state, task_id=entry["id"],
    )
    if not direction:
        raise RuntimeError_(
            "a design critique needs the approved direction it judges against; none is recorded"
        )
    emit_event(
        run_root, "design_review_started", state=state, task_id=entry["id"], stage=entry["stage"],
        direction=str(direction.get("direction_id", "")),
        reviewer_execution=str(reviewer_execution.get("execution_id", "")),
        implementing_execution=str(implementer["execution_id"]),
    )
    record_value = CRITIQUE.build_review(
        state,
        task_id=entry["id"],
        direction_id=str(direction.get("direction_id", "")),
        findings=event.get("findings") or [],
        reviewer_identity=reviewer_identity,
        reviewer_execution=str(reviewer_execution.get("execution_id", "")),
        implementing_execution=str(implementer["execution_id"]),
        requirement_ids=event.get("requirement_ids") or [],
        evidence_ids=event.get("evidence_ids") or [],
        outcome=str(event.get("outcome", "passed") or "passed"),
        differential=str(event.get("differential", "")),
        qa_records=event.get("qa") or {},
        reviewer_role=str(event.get("reviewer_role", "independent-reviewer")),
        revision_hash=str(event.get("revision_hash", "") or revision),
    )
    emit_event(
        run_root, "review_recorded", state=state, task_id=entry["id"], stage=entry["stage"],
        review=str(record_value["review_id"]), outcome=str(record_value["outcome"]),
        findings=len(record_value.get("findings") or []),
        direction_revision=str(record_value.get("direction_revision", "")),
    )
    for finding in record_value.get("findings") or []:
        emit_event(
            run_root, "design_finding_recorded", state=state, task_id=entry["id"], stage=entry["stage"],
            finding=str(finding.get("finding_id")), dimension=str(finding.get("dimension")),
            severity=str(finding.get("severity")), finding_state=str(finding.get("state", "open")),
        )
    return record_value


def _design_reference_event(
    state: dict, entry: dict, event: dict, kind: str, project: Path, run_root: Path,
) -> dict:
    if kind in ("reference", "reference-discovered"):
        record_value = REFERENCES.register(
            state,
            source=str(event.get("source", "")),
            locator=str(event.get("locator", "")),
            title=str(event.get("title", "") or event.get("source", "")),
            source_type=str(event.get("source_type", "local-file")),
            adapter=str(event.get("adapter", "")),
            task_id=entry["id"], query=str(event.get("query", "")),
        )
        emit_event(
            run_root, "reference_found", state=state, task_id=entry["id"], stage=entry["stage"],
            reference=str(record_value["reference_id"]), source=str(record_value["source"]),
            source_type=str(record_value["source_type"]), adapter=str(record_value["adapter"]),
        )
        return record_value
    if kind == "reference-accessible":
        record_value = REFERENCES.mark_accessible(
            state, str(event.get("reference_id", "")),
            content_sha256=str(event.get("content_sha256", "")),
            size=int(event.get("size", 0) or 0),
            mime=str(event.get("mime", "")),
            licence_note=str(event.get("licence_note", "")),
            adapter=str(event.get("adapter", "")),
        )
        emit_event(
            run_root, "reference_accessed", state=state, task_id=entry["id"], stage=entry["stage"],
            reference=str(record_value["reference_id"]),
            digest=str((record_value.get("content") or {}).get("sha256", ""))[:12],
        )
        return record_value
    if kind == "reference-inaccessible":
        record_value = REFERENCES.mark_inaccessible(
            state, str(event.get("reference_id", "")), blocker=str(event.get("blocker", "")),
        )
        emit_event(
            run_root, "reference_inspected", state=state, task_id=entry["id"], stage=entry["stage"],
            reference=str(record_value["reference_id"]), inspection_outcome="inaccessible",
            blocker=str(event.get("blocker", "")),
        )
        return record_value
    if kind == "reference-inspection":
        record_value = REFERENCES.inspect(
            state, str(event.get("reference_id", "")),
            inspection_type=str(event.get("inspection_type", "")),
            observations=[str(item) for item in (event.get("observations") or [])],
            evidence_path=Path(str(event.get("evidence_path", ""))),
            project=project,
            claim_kinds=[str(item) for item in (event.get("claim_kinds") or [])],
            viewport=event.get("viewport") if isinstance(event.get("viewport"), dict) else None,
            mechanisms=[str(item) for item in (event.get("mechanisms") or [])],
        )
        latest = (record_value.get("inspections") or [{}])[-1]
        emit_event(
            run_root, "reference_inspected", state=state, task_id=entry["id"], stage=entry["stage"],
            reference=str(record_value["reference_id"]), inspection_type=str(latest.get("type", "")),
            observations=len(latest.get("observations") or []),
            artifact=str((latest.get("evidence") or {}).get("sha256", ""))[:12],
        )
        return record_value
    if kind == "reference-analysis":
        record_value = REFERENCES.analyse(
            state, str(event.get("reference_id", "")), findings=event.get("findings") or [],
        )
        emit_event(
            run_root, "reference_analysed", state=state, task_id=entry["id"], stage=entry["stage"],
            reference=str(record_value["reference_id"]),
            findings=len(((record_value.get("analysis") or {}).get("findings")) or []),
        )
        return record_value
    if kind == "reference-used":
        record_value = REFERENCES.mark_used(
            state, str(event.get("reference_id", "")),
            decision=str(event.get("decision", "")), principle=str(event.get("principle", "")),
            artifact_path=Path(str(event.get("artifact_path", ""))),
            artifact_anchor=str(event.get("artifact_anchor", "")),
            requirement_id=str(event.get("requirement_id", "")),
            direction_id=str(event.get("direction_id", "")),
            claim_kind=str(event.get("claim_kind", "")),
        )
        emit_event(
            run_root, "reference_used", state=state, task_id=entry["id"], stage=entry["stage"],
            reference=str(record_value["reference_id"]), decision=str(event.get("decision", "")),
        )
        return record_value
    raise RuntimeError_(f"unsupported design reference event: {kind!r}")


REFERENCE_EVENT_TYPES = (
    "reference", "reference-discovered", "reference-accessible", "reference-inaccessible",
    "reference-inspection", "reference-analysis", "reference-used",
)


def record_design(args: argparse.Namespace) -> int:
    """Apply one batch of design-intelligence events through the engine's own enforcement."""
    run_root, state = resolve_and_load(args)
    entry, packet = current_packet(state, allow_project_drift=True)
    project = Path(state["project"])
    state["run_root"] = str(run_root)
    value = load_design_input(args.input)
    events = value.get("events") if isinstance(value, dict) else value
    if isinstance(events, dict):
        events = [events]
    if not isinstance(events, list) or not events:
        raise RuntimeError_("record-design needs at least one event")
    fixture = design_fixture(value if isinstance(value, dict) else {})
    reference_adapters, capture_adapters = design_adapters(state, project, fixture)
    revision = design_revision_hash(state, packet)
    applied = 0
    for event in events:
        if not isinstance(event, dict):
            raise RuntimeError_("every design event must be an object")
        kind = str(event.get("type", "") or "")
        if kind in REFERENCE_EVENT_TYPES:
            _design_reference_event(state, entry, event, kind, project, run_root)
        elif kind == "component":
            record_value = COMPONENTS.evaluate(
                state,
                need=str(event.get("need", "")), task_id=entry["id"],
                rung=str(event.get("rung", "")), name=str(event.get("name", "")),
                capability=str(event.get("capability", "")),
                alternatives=event.get("alternatives") or [],
                existing_equivalent=event.get("existing_equivalent") or {},
                findings=event.get("findings") or {},
                approved_dependencies=[str(item) for item in (event.get("approved_dependencies") or [])],
                registry=COMPONENTS.default_registry(ROOT),
                registry_entry=str(event.get("registry_entry", "")),
                project_paths=[str(item) for item in (event.get("project_paths") or [])],
                approval_id=str(event.get("approval_id", "")),
                note=str(event.get("note", "")),
            )
            emit_event(
                run_root, "component_candidate_evaluated", state=state, task_id=entry["id"], stage=entry["stage"],
                candidate=str(record_value["candidate_id"]),
                name=str((record_value.get("candidate") or {}).get("name", "")),
                rung=str(record_value["rung"]), decision=str(record_value["decision"]),
                approval_required=bool(record_value["approval_required"]),
            )
        elif kind == "direction":
            record_value = DESIGN.create_direction(
                state,
                task_id=entry["id"],
                goal=str(event.get("goal", "")),
                scope=str(event.get("scope", "")),
                product_context=event.get("product_context") or [],
                key_hierarchy=event.get("key_hierarchy") or [],
                interaction_principles=event.get("interaction_principles") or [],
                visual_principles=event.get("visual_principles") or [],
                content_principles=event.get("content_principles") or [],
                constraints=event.get("constraints") or [],
                existing_system=event.get("existing_system") or [],
                reference_findings_adopted=event.get("reference_findings_adopted") or [],
                findings_rejected=event.get("findings_rejected") or [],
                accessibility_requirements=event.get("accessibility_requirements") or [],
                responsive_requirements=event.get("responsive_requirements") or [],
                approved_deviations=event.get("approved_deviations") or [],
                revision_hash=revision,
            )
            emit_event(
                run_root, "design_direction_created", state=state, task_id=entry["id"], stage=entry["stage"],
                direction=str(record_value["direction_id"]), direction_status=str(record_value["status"]),
                revision=str(record_value["revision_hash"])[:12],
            )
        elif kind == "requirement":
            record_value = DESIGN.record_requirement(
                state,
                requirement_id=str(event.get("requirement_id", "")),
                evidence_kind=str(event.get("evidence_kind", "")),
                task_id=entry["id"],
                decision=event.get("decision") or {},
                implementation=event.get("implementation") or {},
                evidence_ids=event.get("evidence_ids") or [],
                state_name=str(event.get("state_name", "")),
                rejection_reason=str(event.get("rejection_reason", "")),
                viewport=str(event.get("viewport", "")),
                revision_hash=str(event.get("revision_hash", "") or revision),
                note=str(event.get("note", "")),
            )
            emit_event(
                run_root, "design_requirement_recorded", state=state, task_id=entry["id"], stage=entry["stage"],
                record=str(record_value["record_id"]), requirement=str(record_value["requirement_id"]),
                requirement_state=str(record_value["state"]), evidence_kind=str(record_value["evidence_kind"]),
            )
        elif kind == "source-suggests":
            record_value = RENDER.record_source_suggests(
                state, task_id=entry["id"],
                revision_hash=str(event.get("revision_hash", "") or revision),
                source_path=Path(str(event.get("source_path", ""))),
                source_anchor=str(event.get("source_anchor", "")),
                observation=str(event.get("observation", "")),
                requirement_id=str(event.get("requirement_id", "")),
            )
            emit_event(
                run_root, "rendered_evidence_recorded", state=state, task_id=entry["id"], stage=entry["stage"],
                evidence=str(record_value["evidence_id"]), evidence_kind="source",
                evidence_state="SOURCE_SUGGESTS",
            )
        elif kind == "rendered-evidence":
            design_capture_event(state, entry, event, run_root, capture_adapters, revision)
        elif kind == "rendered-observe":
            record_value = RENDER.observe(
                state, str(event.get("evidence_id", "")),
                artifact={
                    "path": str(event.get("artifact_path", "")),
                    "sha256": str(event.get("artifact_sha256", "")),
                },
                observation=str(event.get("observation", "")),
                kind=str(event.get("kind", "interaction") or "interaction"),
            )
            emit_event(
                run_root, "rendered_evidence_recorded", state=state, task_id=entry["id"], stage=entry["stage"],
                evidence=str(record_value["evidence_id"]), evidence_kind=str(event.get("kind", "interaction")),
                evidence_state="OBSERVED",
            )
        elif kind == "rendered-verify":
            evidence_id = str(event.get("evidence_id", ""))
            original = RENDER.by_id(state, evidence_id)
            if original is None:
                raise RuntimeError_(f"no rendered evidence matches {evidence_id!r}")
            spec = dict(((original.get("extra") or {}).get("capture_spec")) or {})
            if not spec:
                raise RuntimeError_(
                    "this rendered evidence records no capture spec, so it cannot be re-produced by an "
                    "independent execution; verification is refused rather than declared"
                )
            adapter = design_capture_adapter(capture_adapters, str(original.get("adapter", "")))
            verification_execution, execution_problems = execution_for_task(
                state, task_id=entry["id"], role="validator",
                adapter=f"scripts/ariadne.py:design-verify:{adapter.id}",
                invocation="record-design verify",
                requested={"provider": adapter.id, "model": "reproduction"},
                packet=None,
                reason=f"independent re-production of {evidence_id}",
                reuse=False,
            )
            if execution_problems:
                raise RuntimeError_("design verification execution rejected: " + "; ".join(execution_problems))
            # The re-produced artifact must be a different file than the original
            # capture -- re-hashing one file is not re-production -- so the
            # re-capture writes under its own subdirectory of the capture root.
            reproduced = adapter.capture({**spec, "subdir": "reproduced"})
            record_value = RENDER.verify(
                state, evidence_id,
                verification_execution=str(verification_execution.get("execution_id", "")),
                reproduced_artifact={"path": reproduced.path, "sha256": reproduced.sha256},
                method=f"independent re-capture by {adapter.id}",
                tolerance=str(event.get("tolerance", "exact") or "exact"),
            )
            emit_event(
                run_root, "rendered_evidence_verified", state=state, task_id=entry["id"], stage=entry["stage"],
                evidence=str(record_value["evidence_id"]),
                execution=str(verification_execution.get("execution_id", "")),
                digest=str(reproduced.sha256)[:12],
            )
        elif kind == "rendered-unverified":
            record_value = RENDER.mark_unverified(
                state, task_id=entry["id"],
                revision_hash=str(event.get("revision_hash", "") or revision),
                requirement_id=str(event.get("requirement_id", "")),
                blocker=str(event.get("blocker", "")),
                viewport=event.get("viewport") if isinstance(event.get("viewport"), dict) else None,
            )
            emit_event(
                run_root, "rendered_evidence_recorded", state=state, task_id=entry["id"], stage=entry["stage"],
                evidence=str(record_value["evidence_id"]), evidence_state="UNVERIFIED",
                blocker=str(event.get("blocker", "")),
            )
        elif kind == "review":
            design_review_event(state, entry, event, run_root, revision)
        elif kind == "refinement":
            record_value = CRITIQUE.propose_refinement(
                state, str(event.get("finding_id", "")), task_id=entry["id"],
                artifact=str(event.get("artifact", "")),
                intended_change=str(event.get("intended_change", "")),
                permitted_scope=event.get("permitted_scope") or [],
                expected_evidence=event.get("expected_evidence") or [],
                regression_checks=event.get("regression_checks") or [],
                revision_hash=str(event.get("revision_hash", "") or revision),
            )
            emit_event(
                run_root, "refinement_started", state=state, task_id=entry["id"], stage=entry["stage"],
                refinement=str(record_value["refinement_id"]), finding=str(record_value["finding_id"]),
                scope=",".join(str(item) for item in record_value["permitted_scope"]),
            )
        elif kind == "refinement-result":
            record_value = CRITIQUE.record_refinement(
                state, str(event.get("refinement_id", "")),
                applied=bool(event.get("applied", True)),
                changed_artifacts=event.get("changed_artifacts") or [],
                revalidated=event.get("revalidated") or {},
                recaptured=event.get("recaptured") or [],
                regressions=event.get("regressions") or [],
                notes=str(event.get("notes", "")),
            )
            CRITIQUE.resolve_findings(
                state, str(event.get("refinement_id", "")),
                resolved=event.get("resolved") or [],
                still_open=event.get("still_open") or [],
            )
            emit_event(
                run_root, "refinement_completed", state=state, task_id=entry["id"], stage=entry["stage"],
                refinement=str(record_value["refinement_id"]), refinement_state=str(record_value["state"]),
                regressions=len(record_value.get("regressions") or []),
                resolved=bool(record_value.get("resolved")),
            )
        else:
            raise RuntimeError_(f"unsupported design event type: {kind!r}")
        applied += 1
    state["updated_at"] = now()
    state["next"] = "Review the recorded design evidence for gaps before continuing."
    write_state(run_root, state)
    print(f"Recorded {applied} design event(s).")
    print("Evidence states were enforced: a claim the recorded evidence cannot support was refused.")
    print("From you: nothing right now.")
    return 0


def design_check_command(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    project = Path(state["project"])
    report = DESIGN.report(state)
    problems = list(report["problems"])
    requirement = POLICY.design_evidence_requirement(state, project, "S5")
    if requirement.get("required") and requirement.get("state") != "satisfied":
        problems.append(str(requirement.get("detail", "")))
    payload = {
        "status": "blocked" if problems else "tracked",
        "project": str(project),
        "report": report,
        "problems": list(dict.fromkeys(problems)),
    }
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, sort_keys=True, default=str))
        return 0 if not problems else 2
    if problems:
        print("I found design-evidence gaps:")
        for problem in payload["problems"]:
            print(f"- {problem}")
        print("Next: record the missing evidence, or record the blocker honestly.")
        return 2
    print(
        "Tracked. References, component choices, direction, requirements, rendered evidence and "
        "critique remain traceable."
    )
    print("From you: nothing right now.")
    return 0


def design_implementation_plan_command(args: argparse.Namespace) -> int:
    """Show the implementation plans a run compiled, and what each obliges (AR-221).

    Read-only, like every other inspection verb. It reports each constraint with the
    basis it came from, the treatments that were bound, the prohibitions, and the
    mechanical checks that would certify the result. It does not claim the result
    looks right and does not offer to run anything.
    """
    run_root, state = resolve_and_load(args)
    view = API.implementation_plans(state, task_id=getattr(args, "task", "") or "")
    if getattr(args, "json", False):
        print(json.dumps(view, indent=2, sort_keys=True, default=str))
        return 0
    latest = view.get("latest") or {}
    if not latest:
        print("No implementation plan recorded in this run.")
        for problem in view.get("problems") or []:
            print(f"  problem: {problem}")
        return 0
    print(IMPLEMENTATION_PLAN.summarise(latest))
    if latest.get("component_reuse_decisions"):
        print("\nComponent reuse")
        for row in latest["component_reuse_decisions"]:
            print(f"  {row.get('need')}: {row.get('decision')}")
            print(f"    {row.get('reason')}")
    if latest.get("implementation_references"):
        print("\nImplementation references")
        for row in latest["implementation_references"]:
            print(
                f"  {row.get('source')} [{row.get('reuse_status')}, {row.get('license') or 'licence unknown'}]"
            )
            print(f"    files: {', '.join(row.get('files_inspected') or []) or 'none recorded'}")
            if row.get("aesthetic_inherited"):
                print("    note: this reference's aesthetic was adopted, which needs justification")
    if view.get("problems"):
        print("\nPlan problems")
        for problem in view["problems"]:
            print(f"  - {problem}")
    return 0


def design_component_inventory_command(args: argparse.Namespace) -> int:
    """Show what the project already provides, and how each primitive will be obtained.

    The reuse ladder runs before anything is generated, so this surface is the place
    to check that decision rather than after the fact. External registries appear
    last in the order and never as a default.
    """
    run_root, state = resolve_and_load(args)
    view = API.inspect_component_inventory(state, task_id=getattr(args, "task", "") or "")
    if getattr(args, "json", False):
        print(json.dumps(view, indent=2, sort_keys=True, default=str))
        return 0
    record = view.get("inventory") or {}
    if not record:
        print("No component inventory recorded in this run.")
        return 0
    primitives = record.get("primitives") or {}
    search = record.get("search") or {}
    print("Project Component Inventory")
    print(f"  files scanned:    {record.get('component_files_scanned', 0)}")
    print(f"  search:           {'fallback scan' if search.get('fallback_scan_used') else 'declared directories'}")
    print(f"  families present: {', '.join(primitives.get('present') or []) or 'none'}")
    print(f"  families absent:  {', '.join(primitives.get('absent') or []) or 'none'}")
    variables = (record.get("tokens") or {}).get("css_variables") or {}
    print(f"  design tokens:    {len(variables)} CSS variables in "
          f"{', '.join((record.get('tokens') or {}).get('files') or []) or 'no named file'}")
    print("\nComponent reuse decisions")
    for row in view.get("reuse_decisions") or []:
        target = f" ({row['existing_component']})" if row.get("existing_component") else ""
        print(f"  {row.get('need')}: {row.get('decision')}{target}")
        print(f"    {row.get('reason')}")
    return 0


def design_implementation_trace_command(args: argparse.Namespace) -> int:
    """Print the chain from requirement to changed file, gaps included.

    Every break is printed. A trace that quietly repaired itself would be worse than
    no trace, because it would manufacture the confidence this command exists to let
    a reader check.
    """
    run_root, state = resolve_and_load(args)
    report = API.inspect_implementation_trace(state, plan_id=getattr(args, "plan", "") or "")
    if getattr(args, "json", False):
        print(json.dumps(report, indent=2, sort_keys=True, default=str))
        return 0
    if not report.get("found"):
        for gap in report.get("gaps") or []:
            print(gap)
        return 0
    print(IMPLEMENTATION_CHANGES.render_trace(report))
    summary = report.get("summary") or {}
    print(
        f"\n{summary.get('changes', 0)} change(s); material {summary.get('material', 0)}, "
        f"grounded {summary.get('grounded_material', 0)}, "
        f"ungrounded {summary.get('ungrounded_material', 0)}"
    )
    return 0


def design_references_command(args: argparse.Namespace) -> int:
    """Show the design evidence behind a run (AR-220 inspection surface).

    Deliberately narrow and read-only: it prints what was inspected, how it was
    classified, and what it was used for. It starts nothing, fetches nothing and
    writes nothing, so inspecting the evidence can never change the evidence.

    The wording is the public product language - Design References, Reference Set,
    Design Evidence, Design Direction - with source providers named only in the
    provenance detail, because "getdesign mode" would describe the tool rather
    than the evidence.
    """
    run_root, state = resolve_and_load(args)
    records = [record for record in REFERENCES.references(state) if record.get("classification")]
    if getattr(args, "json", False):
        print(json.dumps(
            {
                "references": [_reference_view(record) for record in records],
                "reference_sets": [
                    REFERENCE_SETS.summarise(record)
                    for record in REFERENCE_SETS.reference_sets(state)
                ],
                "capabilities": design_reference_capability_view(),
            },
            indent=2, sort_keys=True, default=str,
        ))
        return 0
    if not records:
        print("No classified design references recorded in this run.")
        return 0
    print("Design Evidence")
    for record in records:
        classification = record.get("classification", {})
        print(
            f"  {record.get('title', record['reference_id'])}\n"
            f"    Source: {classification.get('source_provider', 'unknown')}"
            f" ({classification.get('source_kind', 'unclassified')})\n"
            f"    Evidence: {classification.get('evidence_level', 'unknown')}"
            f" · retrieved {classification.get('retrieved_at', 'unknown')}\n"
            f"    Observations: {len(record.get('observed_patterns') or [])}"
            f" · state {record.get('state', 'unknown')}"
        )
        for limitation in list(record.get("limitations") or [])[:2]:
            print(f"    Limitation: {limitation}")
        attempts = (record.get("injection_scan") or {}).get("instruction_attempts") or []
        if attempts:
            print(
                f"    Note: source text attempted {len(attempts)} instruction(s); recorded as data, "
                "granting nothing"
            )
    for summary_line in REFERENCE_SETS.reference_sets(state):
        print()
        print(REFERENCE_SETS.summarise(summary_line))
    return 0


def design_reference_capability_command(args: argparse.Namespace) -> int:
    """Report which design-reference transports exist and which are available."""
    view = design_reference_capability_view()
    if getattr(args, "json", False):
        print(json.dumps(view, indent=2, sort_keys=True, default=str))
        return 0
    print("Design Reference capability")
    for row in view["transports"]:
        state_text = "available" if row.get("enabled") else "unavailable"
        print(f"  {row.get('id')}: {state_text}")
        if row.get("unavailable_reason"):
            print(f"    {row['unavailable_reason']}")
    print(f"  external reference capability: {view['external']['external_reference_capability']}")
    print("  no transport is required for Ariadne to design")
    return 0


def design_reference_capability_view() -> dict:
    """The honest availability of every declared design-reference transport."""
    matrix = DESIGN_REFERENCE.capability_matrix()
    return {
        "transports": matrix["transports"],
        "external": DESIGN_REFERENCE.external_capability_state(),
        "required_for_core": False,
    }


def _reference_view(record: dict) -> dict:
    classification = record.get("classification") if isinstance(record.get("classification"), dict) else {}
    return {
        "reference_id": record.get("reference_id"),
        "title": record.get("title"),
        "state": record.get("state"),
        "source_provider": classification.get("source_provider"),
        "source_kind": classification.get("source_kind"),
        "evidence_level": classification.get("evidence_level"),
        "access_mode": classification.get("access_mode"),
        "freshness": classification.get("freshness"),
        "retrieved_at": classification.get("retrieved_at"),
        "content_digest": classification.get("content_digest"),
        "normalized_digest": record.get("normalized_digest"),
        "observed_patterns": len(record.get("observed_patterns") or []),
        "limitations": list(record.get("limitations") or []),
        "instruction_attempts": len((record.get("injection_scan") or {}).get("instruction_attempts") or []),
    }


def design_report_command(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    report = DESIGN.report(state)
    if getattr(args, "json", False):
        print(json.dumps(report, indent=2, sort_keys=True, default=str))
        return 0
    measurements = report["measurements"]
    references = measurements["references"]
    print(
        f"Design depth {report['depth'] or 'not characterised'}; "
        f"references found {references['found']}, inspected {references['inspected']}, "
        f"analysed {references['analysed']}, used {references['used']}, "
        f"inaccessible {references['inaccessible']}."
    )
    print(
        f"Requirements tracked {measurements['requirements']['tracked']} "
        f"(observed {measurements['requirements']['observed']}, "
        f"verified {measurements['requirements']['verified']}); "
        f"rendered evidence {measurements['rendered_evidence']['records']}; "
        f"critique findings {measurements['critique']['findings']} "
        f"({measurements['critique']['resolved']} resolved, "
        f"{measurements['critique']['remaining']} remaining)."
    )
    print(
        f"Component candidates {measurements['components']['candidates']} "
        f"({measurements['components']['dependencies_avoided']} needs solved without a new dependency); "
        f"refinement cycles {measurements['refinement']['attempts']} "
        f"(regressions {measurements['refinement']['regressions']})."
    )
    print("From you: nothing right now.")
    return 0


def approve_design_direction(args: argparse.Namespace) -> int:
    """Record the human G1D approval of one engine design-direction record."""
    run_root, state = resolve_and_load(args)
    entry, packet = current_packet(state, allow_project_drift=True)
    direction_id = str(getattr(args, "direction", "") or "").strip()
    if not direction_id:
        direction = DESIGN.latest_direction(state, task_id=entry["id"]) or DESIGN.active_direction(state, task_id=entry["id"])
        direction_id = str(direction.get("direction_id", ""))
    if not direction_id:
        raise RuntimeError_("no design-direction record exists to approve")
    identity = str(getattr(args, "identity", "") or "").strip()
    if DESIGN.direction(state, direction_id) is None:
        raise RuntimeError_(f"no design-direction record matches {direction_id!r}")
    try:
        approval = DESIGN.approve_direction(
            state, direction_id, identity=identity,
            note=str(getattr(args, "note", "") or ""),
            stage=entry["stage"], packet_id=entry["id"],
        )
    except CONTRACTS.EngineError as exc:
        raise RuntimeError_(str(exc)) from exc
    emit_event(
        run_root, "design_direction_approved", state=state, task_id=entry["id"], stage=entry["stage"],
        direction=direction_id, approval=str(approval.get("approval_id", "")),
        identity=str(approval.get("identity", "")), channel=str(approval.get("channel", "")),
        revision=str(approval.get("revision_hash", ""))[:12],
    )
    state["updated_at"] = now()
    state["next"] = "Implement within the approved design direction."
    write_state(run_root, state)
    print(
        f"Approved design direction {direction_id} for revision "
        f"{str(approval.get('revision_hash', ''))[:12]} as {identity}."
    )
    print("The approval is invalidated automatically if the direction changes materially.")
    print("From you: nothing right now.")
    return 0
