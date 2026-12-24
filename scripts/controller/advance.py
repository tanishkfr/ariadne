# scripts/ariadne.py, part 'advance': notes, authorization, restart, advance and contract checks.
# Not a module: ariadne.py runs it in its own globals, so names resolve across parts.
from __future__ import annotations


def record_intervention(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    before = len(state.get("human_interventions", []))
    row = ensure_intervention(
        state,
        args.classification,
        args.need,
        args.reason,
        args.category,
        status=args.status,
        evidence=args.evidence or "",
    )
    if len(state.get("human_interventions", [])) == before and row.get("status") != "resolved":
        raise RuntimeError_("That human intervention is already recorded")
    state["updated_at"] = now()
    write_state(run_root, state)
    append_log(
        run_root,
        f"Human intervention classified {args.classification.upper()}",
        args.reason,
        f"{args.status}: {args.need}",
        evidence=args.evidence or "classification recorded in runtime state",
        next_action=state.get("next", "Continue from the current verified boundary."),
    )
    print(f"Done. Human intervention recorded as {args.classification.upper()} ({args.status}).")
    return 0


def record_note(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    note = {
        "recorded_at": now(),
        "kind": args.kind,
        "summary": args.summary.strip(),
        "evidence_state": args.evidence,
    }
    if not note["summary"]:
        raise RuntimeError_("A project note needs a concrete summary")
    notes = state.setdefault("notes", [])
    if any(
        item.get("kind") == note["kind"] and item.get("summary") == note["summary"]
        for item in notes
    ):
        raise RuntimeError_("That project note is already recorded")
    notes.append(note)
    state["updated_at"] = now()
    write_state(run_root, state)
    append_log(
        run_root,
        f"Project {args.kind.replace('-', ' ')} recorded",
        "Project continuity needs durable facts that should not be reconstructed from chat.",
        note["summary"],
        evidence=note["evidence_state"],
        next_action=state.get("next", "Continue from the current verified boundary."),
    )
    print("Done. I added that fact to the project's durable history.")
    return 0


def resolve_authorization(args: argparse.Namespace) -> int:
    """Record the human authorization that resolves one blocked worker boundary.

    An authorization refusal is a stop, not a routing input (ADR-0212). This is
    its only resolution surface: the human decides, once, by recorded identity,
    that the contract has been reconciled and the boundary may be re-entered.
    The decision is bound to exactly one recorded refusal and one contract
    revision, verifies against the live repository that the reconciled contract
    actually covers every refused path and every current deviation from the
    attempt's baseline, permits exactly one new attempt, and leaves the refusal,
    the failed attempt, and its evidence untouched in history.
    """
    run_root, state = resolve_and_load(args)
    entry, packet = current_packet(state, allow_project_drift=True)
    if entry["stage"] != "S4B":
        raise RuntimeError_(
            "Authorization resolution is currently defined for the S4B implementation boundary only"
        )
    identity = str(getattr(args, "identity", "") or "").strip()
    if not identity or re.search(r"[\r\n]", identity):
        raise RuntimeError_("A recorded human authorization needs the authorising identity on one line")
    failures = [item for item in (state.get("failures") or []) if isinstance(item, dict)]
    if not failures:
        raise RuntimeError_("There is no recorded worker failure to resolve")
    failure = failures[-1]
    if str(failure.get("class", "")) != "AUTHORIZATION_FAILURE":
        raise RuntimeError_(
            "The last recorded failure is not an authorization refusal; routine repair and "
            "escalation policy govern that boundary instead"
        )
    if str(failure.get("failure_id", "")) != str(getattr(args, "failure", "") or ""):
        raise RuntimeError_(
            f"Name the exact refusal being resolved: the recorded failure is "
            f"{failure.get('failure_id', 'unknown')}"
        )
    if isinstance(failure.get("resolution"), dict):
        raise RuntimeError_("That authorization refusal already has a recorded resolution")
    if str(failure.get("task_id", "")) != entry["id"]:
        raise RuntimeError_("The recorded refusal belongs to a different boundary than the current packet")

    project = Path(state["project"])
    handoff_path = project / "HANDOFF.md"
    if not handoff_path.is_file():
        raise RuntimeError_("The S4B contract is missing; there is nothing reconciled to authorize")
    handoff_text = read(handoff_path)
    contract_problems = TRANSPORT.worker_contract_problems(handoff_text)
    contract_problems.extend(TRANSPORT.worker_plan_scope_problems(handoff_text, stage="S4B"))
    if contract_problems:
        raise RuntimeError_(
            "The current contract is not reconciled, so there is nothing to authorize: "
            + "; ".join(contract_problems)
        )

    evidence_paths = [Path(str(item)) for item in (failure.get("evidence") or []) if str(item)]
    validation_record = next(
        (path for path in evidence_paths if path.is_file() and path.name == "validation.json"),
        None,
    )
    if validation_record is None:
        raise RuntimeError_("The refusal's validation evidence is missing; never resolve an unrecorded refusal")
    try:
        validation = json.loads(read(validation_record))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError_(f"The refusal's validation evidence is malformed: {exc}") from exc
    refused_paths = [str(item) for item in ((validation.get("scope") or {}).get("outside") or [])]

    contract = TRANSPORT.worker_contract(handoff_text)
    permitted = [
        str(row[0]).strip("`").replace("\\", "/")
        for row in contract.get("scope_rows", []) if row and str(row[0]).strip()
    ]
    manifest = worker_manifest(packet)
    baseline = manifest.get("project_baseline")
    if not isinstance(baseline, dict):
        raise RuntimeError_("The current attempt has no baseline to compare the repository against")
    current = TRANSPORT.project_git_snapshot(project)
    refreshed_baseline, _ = TRANSPORT.refresh_baseline_contract_documents(baseline, current)
    patterns = TRANSPORT.worker_scope_patterns(
        {"scope": [{"path": path} for path in permitted]},
        [entry["id"]]
        + [
            recorded.get("id")
            for recorded in state.get("packets") or []
            if isinstance(recorded, dict) and recorded.get("id")
        ],
    )
    uncovered = [
        path for path in refused_paths if not TRANSPORT.scope_covers_path(path, patterns)
    ]
    if uncovered:
        raise RuntimeError_(
            "The reconciled contract does not cover the refused paths; resolve only a fully "
            "covered boundary. Uncovered: " + ", ".join(uncovered)
        )
    scope = TRANSPORT.worker_scope_check(refreshed_baseline, current, patterns, project)
    if scope["status"] != "within-contract":
        residual = (
            scope.get("outside") or scope.get("sensitive") or scope.get("immutable")
            or ["repository state changed"]
        )
        raise RuntimeError_(
            f"The reconciled contract does not fully cover the repository state "
            f"({scope['status']}): " + ", ".join(str(item) for item in residual)
        )

    resolution = {
        "resolution_id": CONTRACTS.new_record_id("res"),
        "failure_id": str(failure.get("failure_id", "")),
        "task_id": entry["id"],
        "identity": identity,
        "note": str(getattr(args, "note", "") or "").strip(),
        "recorded_at": now(),
        "contract_sha256": sha256(handoff_path),
        "covered_paths": refused_paths,
        "evidence": str(validation_record),
    }
    failure["resolution"] = resolution
    emit_event(
        run_root, "authorization_resolved", state=state, task_id=entry["id"], stage="S4B",
        resolution=resolution["resolution_id"], failure=resolution["failure_id"],
        identity=identity, contract=resolution["contract_sha256"][:12],
    )
    state["updated_at"] = now()
    state["next"] = (
        "Prepare the authorized S4B re-entry (advance --retry) under the reconciled contract; "
        "the resolution permits exactly one new attempt."
    )
    write_state(run_root, state)
    append_log(
        run_root,
        "Authorization refusal resolved by human decision",
        "An authorization refusal is a stop; only the human can decide that a reconciled contract may re-enter the boundary.",
        (
            f"{resolution['resolution_id']}: {resolution['failure_id']} resolved by {identity}; "
            f"contract {resolution['contract_sha256'][:12]}; refused paths now covered: "
            f"{', '.join(refused_paths) or 'none'}. The failed attempt and its evidence remain in place."
        ),
        [str(validation_record)],
        "The resolution is bound to one contract revision and permits exactly one new attempt.",
        state["next"],
    )
    print(
        f"Recorded. Authorization {resolution['resolution_id']} resolves {resolution['failure_id']} "
        "for one new attempt under the reconciled contract."
    )
    print(f"From you: nothing right now. Next: {state['next']}")
    return 0


def consume_authorization_resolution(state: dict, boundary_id: str, packet_id: str) -> dict | None:
    """Spend the one recorded human authorization on the attempt it just created.

    One resolution, one new attempt: once the authorized packet exists, the
    resolution records which attempt consumed it, and a further re-entry needs a
    new human decision rather than a retry.
    """
    resolution = POLICY.authorization_resolution(state, boundary_id)
    if resolution is None or str(resolution.get("consumed_by", "")):
        return None
    resolution["consumed_by"] = str(packet_id)
    resolution["consumed_at"] = now()
    return resolution


def preserved_s3_parameters(packet: Path) -> tuple[str, str, str]:
    manifest = json.loads(read(packet / TRANSPORT.MANIFEST_NAME))
    delivered_names = {
        str(item.get("path", "")).replace("\\", "/").rsplit("/", 1)[-1]
        for item in manifest.get("sources", [])
        if item.get("delivered", True)
    }
    packet_text = read(packet / TRANSPORT.PACKET_NAME)
    match = re.search(
        r"(?ms)^===== BEGIN current S3 prompt block \|.*? =====\r?\n"
        r"(.*?)^===== END current S3 prompt block =====\s*$",
        packet_text,
    )
    if not match:
        raise RuntimeError_("Current S3 packet has no readable prompt block")
    references = re.search(
        r"(?ms)^REFERENCES:\s*(.*?)(?=\r?\n\r?\nSTEP 1 - REFERENCES)",
        match.group(1),
    )
    if not references or not references.group(1).strip():
        raise RuntimeError_("Current S3 packet has no preserved reference parameter")
    motion = "yes" if "DESIGN-MOTION.md" in delivered_names else "no"
    assets = "yes" if "DESIGN-ASSETS.md" in delivered_names else "no"
    return references.group(1).strip(), motion, assets


def restart_direction(args: argparse.Namespace) -> int:
    """Archive a rejected S3 direction and prepare its verified same-stage child."""
    run_root, state = resolve_and_load(args)
    entry, packet = current_packet(state, allow_project_drift=True)
    if entry["stage"] != "S3":
        raise RuntimeError_("A design-direction restart belongs to the current S3 boundary")
    project = Path(state["project"])
    design_path = project / "DESIGN.md"
    if not design_path.is_file() or design_path.stat().st_size == 0:
        raise RuntimeError_("A design-direction restart needs the rejected DESIGN.md")
    design = read(design_path)
    if re.search(r"(?im)^\*\*Status:\*\*.*locked at G1", design):
        raise RuntimeError_("A G1-locked direction cannot use the pre-G1 restart path")
    reason = args.reason.strip()
    if not reason:
        raise RuntimeError_("A design-direction restart needs the human's concrete reason")
    thesis = design_thesis(design) or "thesis not extractable; rejected DESIGN.md preserved verbatim"
    context_path = packet / "evidence" / "rejected-direction.md"
    if context_path.exists():
        raise RuntimeError_(f"Refusing to overwrite rejected-direction evidence: {context_path}")
    context_path.write_text(
        "# Rejected S3 direction context\n\n"
        f"**Parent packet:** `{entry['id']}`  \n"
        f"**Restart layer:** `design direction`  \n"
        f"**Human reason:** {reason}  \n"
        f"**Rejected thesis:** {thesis}\n\n"
        "The following DESIGN.md is preserved verbatim as rejected evidence. "
        "It is context for a materially different S3 proposal, not an approved direction.\n\n"
        "===== BEGIN REJECTED DESIGN.md =====\n"
        + design.rstrip()
        + "\n===== END REJECTED DESIGN.md =====\n",
        encoding="utf-8",
    )
    if not stage_has_evidence(packet):
        files = ["DESIGN.md"] + (["AGENTS.md"] if (project / "AGENTS.md").is_file() else [])
        structural_result(argparse.Namespace(
            run_root=str(run_root), project=None, status="complete",
            provider="orchestrator", model="not recorded",
            summary="Design direction was presented and rejected before G1.",
            file=files,
        ))
    record_note(argparse.Namespace(
        run_root=str(run_root), project=None, kind="rejected-direction",
        summary=f"Rejected thesis: {thesis}. Human reason: {reason}",
        evidence="verified",
    ))
    references, motion, assets = preserved_s3_parameters(packet)
    append_log(
        run_root,
        "Design direction restart prepared",
        "The human rejected the pre-G1 direction; Ariadne must preserve it without making them reconstruct context.",
        "Rejected DESIGN.md and the human reason were preserved verbatim; G1 remains unresolved.",
        [str(context_path)],
        f"SHA-256 {sha256(context_path)}",
        "Prepare a materially different S3 direction from the verified restart context.",
    )
    return prepare_next(argparse.Namespace(
        run_root=str(run_root), project=None, stage="S3", retry=True,
        provider=None, references_file=None, references_text=references,
        restart_context=str(context_path), motion=motion, assets=assets,
        target=None, lenses=None, synthetic_validation=args.synthetic_validation,
    ))


def stage_has_evidence(packet: Path) -> bool:
    evidence = packet / "evidence"
    return any(
        (evidence / name).is_file()
        for name in (
            "transcript.md", "stage-result.json", "return-handoff.md",
            "validation.json", "review-judgement.md",
        )
    )


def structured_return_target(packet: Path) -> Path | None:
    manifest_path = packet / TRANSPORT.MANIFEST_NAME
    if not manifest_path.is_file():
        return None
    manifest = json.loads(read(manifest_path))
    value = manifest.get("return_target")
    if not value:
        return None
    target = Path(value).resolve()
    project = Path(manifest.get("project", "")).resolve()
    expected = (
        project / ".ariadne" / "returns" / f"{manifest.get('packet_id')}.md"
    ).resolve()
    if target != expected:
        raise RuntimeError_("The S4B structured return target does not match this packet")
    return target


def advance(args: argparse.Namespace) -> int:
    """Record obvious same-session outputs and continue through routine boundaries."""
    run_root, state = resolve_and_load(args)
    entry, packet = current_packet(state, allow_project_drift=True)
    stage = entry["stage"]
    project = Path(state["project"])

    if stage == "T1":
        # The bounded task boundary continues through the task lifecycle, not
        # the creative stage chain: ingest a return on disk, validate, prepare a
        # review request or bounded repair, and run Proof Pass.
        return task_advance(run_root, state, args)

    if stage == "S4B" and not (packet / "evidence" / "return-handoff.md").is_file():
        target = structured_return_target(packet)
        if target is not None and target.is_file():
            ingest_return(
                argparse.Namespace(
                    run_root=str(run_root),
                    project=None,
                    input=str(target),
                )
            )
            state = load_state(run_root)
            entry, packet = current_packet(state, allow_project_drift=True)

    if stage == "S4B":
        returned = packet / "evidence" / "return-handoff.md"
        validation = packet / "evidence" / "validation.json"
        if returned.is_file() and TRANSPORT.return_handoff_status(read(returned)) == "complete" and not validation.is_file():
            result = validate_worker(argparse.Namespace(run_root=str(run_root), project=None, timeout=120))
            if result != 0:
                state = load_state(run_root)
                try:
                    validation_value = json.loads(read(packet / "evidence" / "validation.json"))
                except (OSError, json.JSONDecodeError):
                    return result
                outcome = worker_outcome(
                    validation_value.get("status", "blocked"),
                    validation_value.get("failure_kind", "routine"),
                    int((state.get("worker") or {}).get("repair_attempts", 0)),
                )
                resolution = POLICY.authorization_resolution(state, entry["id"])
                if outcome["retryable"] or (
                    resolution is not None and not str(resolution.get("consumed_by", ""))
                ):
                    return prepare_next(argparse.Namespace(
                        run_root=str(run_root), project=None, stage=None, retry=True,
                        provider=None, worker_role=None, escalate=False,
                        references_file=None, references_text=None, restart_context=None,
                        motion=None, assets=None, target=None, lenses=None,
                        synthetic_validation=getattr(args, "synthetic_validation", False),
                    ))
                return result
            state = load_state(run_root)
            entry, packet = current_packet(state, allow_project_drift=True)
        if validation.is_file():
            try:
                validation_value = json.loads(read(validation))
            except (OSError, json.JSONDecodeError) as exc:
                raise RuntimeError_(f"Worker validation evidence is malformed: {exc}") from exc
            if validation_value.get("status") != "passed":
                outcome = worker_outcome(
                    validation_value.get("status", "blocked"),
                    validation_value.get("failure_kind", "routine"),
                    int((state.get("worker") or {}).get("repair_attempts", 0)),
                )
                resolution = POLICY.authorization_resolution(state, entry["id"])
                if outcome["retryable"] or (
                    resolution is not None and not str(resolution.get("consumed_by", ""))
                ):
                    return prepare_next(argparse.Namespace(
                        run_root=str(run_root), project=None, stage=None, retry=True,
                        provider=None, worker_role=None, escalate=False,
                        references_file=None, references_text=None, restart_context=None,
                        motion=None, assets=None, target=None, lenses=None,
                        synthetic_validation=getattr(args, "synthetic_validation", False),
                    ))
                print("Paused. " + outcome["next"])
                return 2

    if not stage_has_evidence(packet):
        expected = EXPECTED_STAGE_OUTPUTS.get(stage)
        if stage == "S3":
            design = read(project / "DESIGN.md") if (project / "DESIGN.md").is_file() else ""
            if design:
                creative_problems = POLICY.creative_evidence_problems(state, project)
                if creative_problems:
                    state["next"] = "Resolve the unsupported creative evidence before asking for G1."
                    state["updated_at"] = now()
                    write_state(run_root, state)
                    append_log(
                        run_root,
                        "Creative evidence blocked G1 presentation",
                        "A design claim cannot prove its own research or skill execution by assertion alone.",
                        "; ".join(creative_problems),
                        [str(CREATIVE.ledger_path(project))] if CREATIVE.ledger_path(project).is_file() else [],
                        "No G1 request or continuation was created.",
                        state["next"],
                    )
                    print("I found creative claims that are not supported yet.")
                    print("First issue: " + creative_problems[0])
                    print("From you: nothing; I need to resolve or honestly downgrade that claim first.")
                    return 2
            gate_problems = POLICY.g1_problems(state, project)
            if gate_problems:
                ensure_intervention(
                    state,
                    "necessary",
                    "Decide the G1 creative direction.",
                    "Only the human can approve, reject, or redirect the proposed thesis.",
                    "creative-decision",
                )
                state["next"] = (
                    "Only the human can grant G1: approve the proposed design direction with the operator "
                    "approval command, or redirect it."
                )
                state["updated_at"] = now()
                write_state(run_root, state)
                append_log(
                    run_root,
                    "Creative decision requested",
                    "The design direction exists, but Ariadne cannot grant G1 for the human.",
                    "No continuation or stage evidence was created. " + "; ".join(gate_problems),
                    next_action=state["next"],
                )
                print("I have a design direction ready for your judgement.")
                print("From you: approve it, reject it, or redirect it.")
                return 2
        if expected:
            missing = [name for name in expected if not (project / name).is_file()]
            if missing:
                print(f"Paused. {FRIENDLY_STAGES.get(stage, stage).capitalize()} is not complete yet.")
                print("Missing: " + ", ".join(missing))
                return 2
            recorded_files = list(expected)
            if CREATIVE.ledger_path(project).is_file():
                recorded_files.append(CREATIVE.LEDGER_RELATIVE.as_posix())
            structural_result(
                argparse.Namespace(
                    run_root=str(run_root),
                    project=None,
                    status="complete",
                    provider=args.provider,
                    model=args.model,
                    summary=f"{FRIENDLY_STAGES.get(stage, stage).capitalize()} complete.",
                    file=recorded_files,
                )
            )
        elif stage in ("S4B", "S5"):
            state["next"] = (
                "Return the complete implementation handoff."
                if stage == "S4B"
                else "Complete the independent review and return its marked judgement."
            )
            state["updated_at"] = now()
            write_state(run_root, state)
            print(f"Paused. {state['next']}")
            return 2

    retry = False
    if stage == "S4B":
        returned = packet / "evidence" / "return-handoff.md"
        retry = returned.is_file() and TRANSPORT.return_handoff_status(read(returned)) != "complete"
        if retry and TRANSPORT.return_handoff_status(read(returned)) == "blocked":
            state["next"] = "Worker returned BLOCKED; inspect the recorded conflict or safety finding and use --escalate for a stronger worker."
            state["updated_at"] = now()
            write_state(run_root, state)
            append_log(
                run_root,
                "Blocked worker return held",
                "A blocked worker report is a boundary signal, not a routine repair request.",
                "No automatic retry was created.",
                [str(returned)],
                "Use an explicit stronger worker or senior reasoning escalation after inspecting the return.",
                state["next"],
            )
            print("Paused. " + state["next"])
            return 2

    return prepare_next(
        argparse.Namespace(
            run_root=str(run_root),
            project=None,
            stage=None,
            retry=retry,
            provider=args.transport_provider,
            worker_role=None,
            escalate=False,
            references_file=args.references_file,
            motion=args.motion,
            assets=args.assets,
            target=args.target,
            lenses=args.lenses,
            synthetic_validation=args.synthetic_validation,
        )
    )


def infer_next_stage(state: dict) -> tuple[str | None, str]:
    entry, _packet = current_packet(state, allow_project_drift=True)
    stage = entry["stage"]
    project = Path(state["project"])
    if stage == "S1":
        if not (project / "PROJECT.md").is_file() or not (project / "AGENTS.md").is_file():
            return None, "The project brief is not complete yet."
        try:
            TRANSPORT.extract_blocking_questions(read(project / "PROJECT.md"))
            return "S2", "Blocking research questions are recorded in PROJECT.md."
        except TRANSPORT.PacketError:
            return "S3", "The project brief is complete and no blocking research question is recorded."
    if stage == "S2":
        return ("S3", "Research evidence is ready.") if (project / "RESEARCH.md").is_file() else (None, "Research is incomplete.")
    if stage == "S3":
        design = read(project / "DESIGN.md") if (project / "DESIGN.md").is_file() else ""
        agents = read(project / "AGENTS.md") if (project / "AGENTS.md").is_file() else ""
        if re.search(r"(?im)^\*\*Status:\*\*.*locked at G1", design) and re.match(r"G1\b", state_field(agents, "Last gate passed")):
            return "S4A", "The human-approved direction is locked at G1."
        return None, "A human must approve the creative direction at G1."
    if stage == "S4A":
        if not (project / "HANDOFF.md").is_file():
            return None, "The implementation handoff is incomplete."
        context_problems = handoff_context_problems(project)
        if context_problems:
            return None, "The implementation handoff is incomplete: " + "; ".join(context_problems)
        preflight = state.get("provider_preflight") or {}
        if preflight.get("decision") not in ("verified", "reasonably-assumed", "not-required"):
            return None, "Provider preflight must clear before the external build handoff."
        return "S4B", "The handoff is complete and provider preflight cleared."
    if stage == "S4B":
        returned = _packet / "evidence" / "return-handoff.md"
        if not returned.is_file():
            return None, "The structured implementation return is missing; complete or recover it before independent review."
        if TRANSPORT.return_handoff_status(read(returned)) != "complete":
            return None, "Implementation returned partial or blocked; resume it before independent review."
        if not (project / "QA.md").is_file():
            return None, "Implementation or mechanical QA is incomplete."
        validation_path = _packet / "evidence" / "validation.json"
        if not validation_path.is_file():
            return None, "Ariadne's independent worker validation is missing; do not trust the worker self-report."
        try:
            validation = json.loads(read(validation_path))
        except (OSError, json.JSONDecodeError) as exc:
            return None, f"Independent worker validation is malformed: {exc}"
        problems = TRANSPORT.worker_validation_problems(validation, entry["id"])
        if problems:
            return None, "Independent worker validation is malformed: " + "; ".join(problems)
        if validation.get("status") != "passed":
            return None, "Independent worker validation did not pass; repair or escalate before review."
        return "S5", "Mechanical QA exists and Ariadne independently validated the worker result; review can be isolated."
    if stage == "S5":
        return None, "The human must decide G3, then explicitly authorise any G4 ship action."
    if stage == "S6":
        return None, "The project retrospective is complete."
    return None, f"No production transition is defined for {stage}."


def execution_for_task(
    state: dict,
    *,
    task_id: str,
    role: str,
    adapter: str = "",
    invocation: str = "",
    requested: dict | None = None,
    packet: Path | None = None,
    reason: str = "",
    create_if_missing: bool = True,
    reuse: bool = True,
    parent: str = "",
) -> tuple[dict | None, list[str]]:
    """The engine-owned execution identity for one task and role.

    Reuses the open execution the engine already created for this boundary, or
    creates one. A caller never chooses the id; ``--execution`` only ever names
    an execution the engine created. ``reuse=False`` creates a fresh identity
    for a role that legitimately repeats (each independent validation attempt is
    its own execution).
    """
    if reuse:
        existing = EXECUTION.latest_execution(state, role=role, task_id=str(task_id))
        if existing is not None:
            if str(existing.get("state")) in EXECUTION.TERMINAL_EXECUTION_STATES:
                return existing, [
                    f"execution {existing.get('execution_id')} already finished as {existing.get('state')}; "
                    "a finished execution cannot accept another result"
                ]
            return existing, []
    if not create_if_missing:
        return None, [
            f"no engine-created {role} execution exists for task {task_id}; "
            "the engine creates execution identities at the boundary, they are not supplied"
        ]
    record = EXECUTION.create(
        state,
        task_id=str(task_id),
        role=role,
        adapter=adapter,
        invocation=invocation,
        requested=requested or {},
        revision=EXECUTION.task_revision(state, packet),
        reason=reason,
        parent=parent,
    )
    EXECUTION.mark_started(state, record["execution_id"])
    return record, []


def named_execution(state: dict, execution_id: str, *, role: str = "", task_id: str = "") -> tuple[dict | None, list[str]]:
    """Resolve a caller-supplied execution id against the engine's own records."""
    execution_id = str(execution_id or "").strip()
    if not execution_id:
        return None, []
    record = EXECUTION.execution(state, execution_id)
    if record is None:
        return None, [
            f"execution {execution_id!r} was not created by this engine; a result must name a "
            "recorded execution, and the engine never accepts a caller-chosen id"
        ]
    problems = CONTRACTS.execution_problems(record)
    if problems:
        return record, ["the named execution record is not usable: " + "; ".join(problems)]
    if role and str(record.get("role", "")) != role:
        problems.append(
            f"execution {execution_id} is a {record.get('role')} execution, not a {role} execution"
        )
    if task_id and str(record.get("task_id", "")) != str(task_id):
        problems.append(
            f"execution {execution_id} was created for task {record.get('task_id')}, not {task_id}"
        )
    return record, problems


def execution_verify_result(state: dict, execution: dict, entry: dict, packet: Path) -> list[str]:
    """Preconditions for accepting a result for one execution, bound to this revision."""
    revision = EXECUTION.task_revision(state, packet)["revision_hash"]
    return EXECUTION.verify_result(
        state,
        str(execution.get("execution_id", "")),
        role=str(execution.get("role", "implementer")),
        task_id=str(entry.get("id", "")),
        revision_hash=revision,
    )


def record_failure(
    state: dict,
    *,
    source: str,
    operation: str,
    evidence: tuple[str, ...] | list[str],
    execution_id: str = "",
    task_id: str = "",
    revision_hash: str = "",
    detail: str = "",
) -> dict:
    """Classify and record one failure, naming the strategy that produced it."""
    strategy = ""
    if execution_id:
        record_value = EXECUTION.execution(state, str(execution_id))
        if record_value is not None:
            strategy = EXECUTION.strategy_id(record_value)
    return EXECUTION.record_failure(
        state,
        source=source,
        operation=operation,
        evidence=evidence,
        execution_id=execution_id,
        task_id=task_id,
        revision_hash=revision_hash,
        detail=detail,
        strategy=strategy,
    )


def find_implementer_execution(state: dict, *, task_id: str) -> dict | None:
    """The execution that produced the implementation for a task (any state)."""
    return EXECUTION.latest_execution(state, role="implementer", task_id=str(task_id))


def reviewed_implementation_task(state: dict, packet: Path) -> str:
    """The implementation task a review boundary reviews.

    The recorded worker row is authoritative when it exists. Otherwise the most
    recent S4B packet in the recorded chain is used, so a linked S5 -> S5 retry
    (which parents the previous *review* packet, not the build) still names the
    build it reviews.
    """
    worker_task = str((state.get("worker") or {}).get("task_id", "") or "")
    packets = [item for item in (state.get("packets") or []) if isinstance(item, dict)]
    if worker_task and any(str(item.get("id", "")) == worker_task for item in packets):
        return worker_task
    s4b = [str(item.get("id", "")) for item in packets if item.get("stage") == "S4B"]
    if s4b:
        return s4b[-1]
    manifest = {}
    manifest_path = Path(packet) / TRANSPORT.MANIFEST_NAME
    if manifest_path.is_file():
        try:
            manifest = json.loads(read(manifest_path))
        except (OSError, json.JSONDecodeError):
            manifest = {}
    return str((manifest or {}).get("parent_id", "") or "")


def prepare_next(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    entry, parent = current_packet(state, allow_project_drift=True)
    escalate = bool(getattr(args, "escalate", False))
    review_correction = False
    if entry["stage"] == "S5":
        review = REVIEWS.current_review(state, packet_id=str(entry["id"]))
        if (
            review is not None
            and str(review.get("outcome")) == "failed"
            and str(review.get("recommendation", "")).lower() == "fix and re-review"
        ):
            review_correction = True
    if escalate:
        if entry["stage"] != "S4B":
            raise RuntimeError_("Escalation is currently defined for the implementation worker boundary only")
        if args.stage and args.stage != entry["stage"]:
            raise RuntimeError_("Worker escalation must remain at the current S4B boundary")
        args.retry = True
    stage, reason = infer_next_stage(state)
    if review_correction:
        if args.stage and str(args.stage) != "S4B":
            raise RuntimeError_("A review-directed correction must re-enter the S4B implementation boundary")
        stage = "S4B"
        args.retry = True
        reason = (
            "The independent review returned 'fix and re-review'; this is a review-directed "
            "correction of the same revision, not a new direction or a routine retry."
        )
    elif args.retry:
        requested = args.stage or entry["stage"]
        if requested != entry["stage"]:
            raise RuntimeError_("A retry must repeat the current boundary")
        stage = requested
        reason = "The current boundary is being retried without overwriting prior evidence."
    elif args.stage and args.stage != stage:
        raise RuntimeError_(
            f"Requested {args.stage}, but the current project state permits only {stage or 'no continuation'}"
        )
    if not stage:
        state["next"] = reason
        state["updated_at"] = now()
        write_state(run_root, state)
        append_log(run_root, "Continuation paused", reason, "No packet created.", next_action=reason)
        print(f"Paused: {reason}")
        return 2
    # One precondition set for every continuation path (advance delegates here too).
    continuation = POLICY.continuation_problems(state, stage, project=Path(state["project"]))
    if continuation:
        reason = "; ".join(continuation)
        state["next"] = reason
        state["updated_at"] = now()
        write_state(run_root, state)
        append_log(
            run_root,
            "Continuation paused",
            "The requested boundary does not satisfy its preconditions; no packet was created.",
            reason,
            "No stage transition was applied.",
            next_action=reason,
        )
        print(f"Paused: {reason}")
        return 2
    worker_role = getattr(args, "worker_role", None)
    project = Path(state["project"])
    handoff_path = project / "HANDOFF.md"
    handoff_contract = TRANSPORT.worker_contract(read(handoff_path)) if handoff_path.is_file() else {}
    packet_id, output = allocate_packet(run_root, state["run_id"], stage)
    # AR-202 T3: deterministic task characterisation from the evidence that exists.
    characterisation = ROUTING.characterize(
        state,
        project=project,
        stage=stage,
        task_id=packet_id,
        transport=TRANSPORT,
        request=state.get("request"),
        dependencies=tuple(POLICY.declared_dependencies(project)),
    )
    ROUTING.record_characterisation(state, characterisation)
    emit_event(
        run_root, "task_characterized", state=state, task_id=packet_id, stage=stage,
        characterisation_id=characterisation["characterisation_id"],
        difficulty=characterisation["difficulty"]["value"],
        stakes=characterisation["stakes"]["value"],
        required_capabilities=[item["id"] for item in characterisation["required_capabilities"]],
    )
    requested_provider = args.provider
    routing_decision: dict = {}
    if stage == "S4B":
        current_manifest = json.loads(read(parent / TRANSPORT.MANIFEST_NAME))
        current_worker = current_manifest.get("worker") or {}
        current_role = current_worker.get("role") or handoff_contract.get("worker_role")
        if args.retry and entry["stage"] == "S4B" and not escalate:
            retry_problems = POLICY.retry_problems(state, parent)
            if retry_problems:
                raise RuntimeError_(" ".join(retry_problems))
            resolution = POLICY.authorization_resolution(state, entry["id"])
            if resolution is not None:
                current_contract = sha256(handoff_path) if handoff_path.is_file() else ""
                if current_contract != str(resolution.get("contract_sha256", "")):
                    raise RuntimeError_(
                        "The handoff contract changed after the recorded authorization resolution; "
                        "record a new resolution for the renewed contract."
                    )
        # AR-202 T5: the worker role is an executable routing decision, not an index lookup.
        routing_decision = ROUTING.route(
            state, stage=stage, characterisation=characterisation, task_id=packet_id,
            declared_role=str(current_role or ""), escalate=escalate,
            requested_role=str(worker_role or ""),
        )
        ROUTING.record(state, routing_decision)
        emit_event(
            run_root, "route_selected", state=state, task_id=packet_id, stage=stage,
            status=routing_decision["status"], rule=routing_decision["rule"],
            reason=routing_decision["reason"],
            requested_provider=str((routing_decision.get("requested") or {}).get("provider", "")),
            worker_role=str((routing_decision.get("chosen") or {}).get("id", "")),
        )
        if routing_decision["status"] in ("no-route", "blocked"):
            return pause_continuation(
                run_root, state, routing_decision["reason"],
                why="No authorized execution strategy satisfies this boundary; no packet was created.",
            )
        worker_role = str(routing_decision["chosen"]["id"])
        packet_provider = requested_provider or transport_provider(state.get("provider_preflight"))
    elif stage in REASONERS.load_contract()["reasoning_stages"]:
        chosen = REASONERS.selected(state)["id"]
        if requested_provider and requested_provider != chosen:
            raise RuntimeError_(
                f"Reasoner override {requested_provider!r} does not match the recorded selection "
                f"{chosen!r}; use select-reasoner so the switch is preserved."
            )
        capability = REASONERS.detect(chosen)
        if not REASONERS.selectable(capability):
            raise RuntimeError_(
                f"Selected reasoner {chosen} is unavailable: "
                f"{capability.get('execution', 'not observed')}. No packet was created."
            )
        routing_decision = ROUTING.route(
            state, stage=stage, characterisation=characterisation, task_id=packet_id,
            reasoner_selection=REASONERS.selected(state),
            reasoner_contract=REASONERS.load_contract(),
            reasoner_capability=capability,
        )
        ROUTING.record(state, routing_decision)
        emit_event(
            run_root, "route_selected", state=state, task_id=packet_id, stage=stage,
            status=routing_decision["status"], rule=routing_decision["rule"],
            reason=routing_decision["reason"],
            requested_provider=str((routing_decision.get("requested") or {}).get("provider", "")),
        )
        if routing_decision["status"] in ("no-route", "blocked"):
            return pause_continuation(
                run_root, state, routing_decision["reason"],
                why="No authorized reasoning candidate satisfies this boundary; no packet was created.",
            )
        packet_provider = str(routing_decision["chosen"]["id"])
    else:
        packet_provider = requested_provider or transport_provider(state.get("provider_preflight"))
    if entry["stage"] == "S3" and stage == "S4A":
        g1_record = next(
            (
                record for record in reversed(POLICY.approvals(state, "G1"))
                if record.get("channel") == CONTRACTS.APPROVAL_CHANNEL_HUMAN
            ),
            None,
        )
        ensure_intervention(
            state,
            "necessary",
            "Decide the G1 creative direction.",
            "Only the human can approve, reject, or redirect the proposed thesis.",
            "creative-decision",
            status="resolved",
            evidence=(
                f"Recorded G1 approval {g1_record['approval_id']} by {g1_record['identity']} "
                f"bound to revision {str(g1_record['revision_hash'])[:12]}."
                if g1_record else "G1 approval recorded."
            ),
        )
    if stage == "S4B":
        seal_problems = POLICY.record_seal_problems(state, Path(state["project"]))
        if seal_problems:
            raise RuntimeError_("; ".join(seal_problems))
        if OPERATIONS.load_ledger(Path(state["project"])) is None:
            try:
                operations_ledger = OPERATIONS.create_ledger(Path(state["project"]))
                operations_destination = OPERATIONS.save_ledger(Path(state["project"]), operations_ledger)
            except OPERATIONS.OperationsError as exc:
                raise RuntimeError_(str(exc)) from exc
            seal_ledger(run_root, state, OPERATIONS.LEDGER_RELATIVE.as_posix(), operations_destination)
            # Keep the seal even if preparing the sheet fails below.
            persisted = load_state(run_root)
            persisted["record_seals"] = state["record_seals"]
            write_state(run_root, persisted)
            append_log(
                run_root,
                "Design-to-implementation trace generated",
                "The approved direction needs project-specific implementation and visual-QA targets before the build starts.",
                f"Verified: {len(operations_ledger['requirements'])} approved requirement(s) and a prioritised visual-QA plan generated.",
                [str(operations_destination)],
                "Derived from locked DESIGN.md, HANDOFF.md, PROJECT.md, and AGENTS.md; no gate was granted.",
                "Prepare the verified implementation packet.",
            )
    kwargs = dict(
        stage=stage,
        project=state["project"],
        output=str(output),
        packet_id=packet_id,
        parent=str(parent),
        retry=args.retry,
        provider=packet_provider,
        worker_role=worker_role,
        references_file=args.references_file,
        references_text=getattr(args, "references_text", None),
        restart_context=getattr(args, "restart_context", None),
        motion=args.motion,
        assets=args.assets,
        target=args.target,
        lenses=args.lenses,
        synthetic_validation=args.synthetic_validation,
        request=state.get("request"),
    )
    transport_args = transport_namespace(**kwargs)
    # AR-202 T4: one recorded decision per candidate source, then a plan that can
    # only omit a source the transport declared removable (never add one).
    # The cache is guarded by the *project* revision (the baseline head) rather
    # than the parent packet id, so a same-stage retry reuses unchanged source
    # hashes while a moved project revision invalidates them conservatively.
    parent_revision = EXECUTION.task_revision(state, parent)
    revision_hash = str(parent_revision.get("baseline") or parent_revision.get("revision_hash", ""))
    candidates = TRANSPORT.plan_sources(stage, project, transport_args)
    context_decision = CONTEXT.decide(
        state,
        stage=stage,
        candidates=candidates,
        characterisation=characterisation,
        run_root=run_root,
        revision_hash=revision_hash,
        reduction=str(EFFICIENCY.setting(state, "context_reduction")),
    )
    context_plan = CONTEXT.plan(context_decision)
    TRANSPORT.prepare(transport_args, context_plan=context_plan)
    prepared_manifest = json.loads(read(output / TRANSPORT.MANIFEST_NAME))
    final_context = CONTEXT.finalise(context_decision, prepared_manifest)
    CONTEXT.record(state, final_context)
    CONTEXT.update_cache(run_root, state, final_context, prepared_manifest, revision_hash=revision_hash)
    context_metrics = CONTEXT.summarise(final_context)
    emit_event(
        run_root, "context_decided", state=state, task_id=packet_id, stage=stage,
        decision=final_context["decision_id"], **context_metrics,
    )
    for invalidation in (final_context.get("cache") or {}).get("invalidated", []) or []:
        emit_event(
            run_root, "context_invalidated", state=state, task_id=packet_id, stage=stage,
            path=str(invalidation.get("path", "")), reason=str(invalidation.get("reason", "")),
        )
    if context_metrics["cache_hits"]:
        emit_event(
            run_root, "context_cache_hit", state=state, task_id=packet_id, stage=stage,
            hits=context_metrics["cache_hits"],
        )
    STATEMACHINE.apply_transition(
        state,
        CONTRACTS.TransitionRequest(
            kind="stage",
            to=stage,
            reason=reason or f"Prepare {FRIENDLY_STAGES.get(stage, stage)}.",
            evidence=(str(output), packet_id),
            packet={
                "id": packet_id,
                "stage": stage,
                "path": str(output),
                "reasoner_output_baseline": reasoner_output_baseline(Path(state["project"]), stage),
            },
            actor="runtime",
            operation=f"prepare:{stage}",
        ),
        permitted=True,
    )
    # AR-202 T2: the engine creates the execution identity for the boundary it
    # just prepared, before any worker or session can claim one.
    if stage == "S4B" and args.retry:
        consumed_resolution = consume_authorization_resolution(state, entry["id"], packet_id)
        if consumed_resolution is not None:
            emit_event(
                run_root, "authorization_resolution_consumed", state=state, task_id=packet_id,
                stage=stage, resolution=consumed_resolution["resolution_id"],
                failure=str(consumed_resolution.get("failure_id", "")),
            )
    requested_identity = {
        "provider": str(packet_provider or ""),
        "model": str((state.get("provider_preflight") or {}).get("model", "") or ""),
        "effort": str((state.get("provider_preflight") or {}).get("effort", "") or ""),
        "worker_role": str(worker_role or ""),
    }
    boundary_execution = None
    execution_problems = []
    if stage == "S4B":
        boundary_role = "implementer"
        boundary_adapter = "scripts/prepare-stage.py:worker"
        boundary_reason = "prepared S4B implementation boundary"
        boundary_invocation = f"prepare-next --stage S4B (attempt from {entry['id']})"
    elif stage in REASONERS.load_contract()["reasoning_stages"]:
        boundary_role = "reasoner"
        boundary_adapter = f"reasoners.py:{packet_provider}"
        boundary_reason = f"prepared {stage} reasoning boundary"
        boundary_invocation = f"prepare-next --stage {stage}"
    else:
        boundary_role = ""
        boundary_adapter = boundary_reason = boundary_invocation = ""
    if boundary_role:
        boundary_execution, execution_problems = execution_for_task(
            state, task_id=packet_id, role=boundary_role,
            adapter=boundary_adapter, invocation=boundary_invocation,
            requested=requested_identity, packet=output, reason=boundary_reason,
        )
        if execution_problems:
            # A finished identity is never reused for a boundary that has not run
            # yet: create the fresh one instead of proceeding with a closed record.
            boundary_execution, execution_problems = execution_for_task(
                state, task_id=packet_id, role=boundary_role,
                adapter=boundary_adapter, invocation=boundary_invocation,
                requested=requested_identity, packet=output, reason=boundary_reason,
                reuse=False,
            )
        if execution_problems and boundary_execution is None:
            raise RuntimeError_(" ".join(execution_problems))
    if boundary_execution is not None:
        emit_event(
            run_root, "execution_created", state=state, task_id=packet_id, stage=stage,
            execution=boundary_execution["execution_id"], role=boundary_execution["role"],
            adapter=boundary_execution["adapter"],
            requested_provider=str(requested_identity["provider"]),
            requested_model=str(requested_identity["model"]),
        )
        emit_event(
            run_root, "execution_started", state=state, task_id=packet_id, stage=stage,
            execution=boundary_execution["execution_id"], role=boundary_execution["role"],
        )
    if stage == "S4B":
        worker = update_worker_state(
            state,
            prepared_manifest,
            state.get("provider_preflight"),
            escalation_increment=1 if escalate else 0,
            execution=boundary_execution or {},
        )
        append_worker_telemetry(
            run_root,
            "worker-prepared",
            task_id=worker.get("task_id", packet_id),
            worker_role=worker.get("worker_role", worker_role),
            provider=worker.get("provider", packet_provider or "unknown"),
            model=worker.get("model", "unknown"),
            attempt=worker.get("attempt", 1),
            validation_attempts=worker.get("validation_attempts", 0),
            files_changed=[],
            tests_result="not run",
            escalation_count=worker.get("escalation_count", 0),
            review_outcome="not reviewed",
            accepted="unknown",
            usage="unknown",
            cost="unknown",
            execution=str(worker.get("execution_id", "")),
        )
    state["updated_at"] = now()
    state["evidence_state"] = "verified-transport; stage not yet observed"
    state["next"] = f"Continue with {FRIENDLY_STAGES.get(stage, stage)}."
    if stage == "S4B":
        ensure_intervention(
            state,
            "necessary",
            "Start the selected external implementation worker.",
            "The current worker boundary cannot execute without the human opening or authorising that external environment.",
            "external-provider-launch",
        )
    elif stage == "S5":
        ensure_intervention(
            state,
            "necessary",
            "Start the isolated independent review session.",
            "Creative judgement must remain separate from the build context.",
            "external-provider-launch",
        )
    write_state(run_root, state)
    append_log(
        run_root,
        f"Prepared {stage}",
        reason,
        "Verified packet, source parity, parent provenance, and continuation structure.",
        [str(output / "packet.txt"), str(output / "manifest.json")],
        "Transport verified; provider behaviour not yet observed.",
        state["next"],
    )
    print(f"Done. I prepared everything needed for {FRIENDLY_STAGES.get(stage, stage)}.")
    if stage == "S4B":
        print(f"Worker task: {worker_role}; start the selected implementation worker when you are ready.")
    elif stage == "S5":
        print("From you: open one fresh independent review session with the prepared context.")
    else:
        print("From you: nothing right now.")
    return 0


def pause_continuation(run_root: Path, state: dict, reason: str, *, why: str = "") -> int:
    """Record why no packet was created and pause. Nothing is transitioned."""
    state["next"] = reason
    state["updated_at"] = now()
    write_state(run_root, state)
    append_log(
        run_root,
        "Continuation paused",
        why or "The requested boundary does not satisfy its preconditions; no packet was created.",
        reason,
        "No stage transition was applied.",
        next_action=reason,
    )
    print(f"Paused: {reason}")
    return 2


def transport_provider(preflight: dict | None) -> str | None:
    if not preflight:
        return None
    value = str(preflight.get("provider", "")).strip()
    return value or None


def skill_contract_problems(
    skill_text: str | None = None,
    interface_text: str | None = None,
    installation_example: str | None = None,
) -> list[str]:
    skill_path = ROOT / ".agents" / "skills" / "ariadne" / "SKILL.md"
    interface_path = ROOT / ".agents" / "skills" / "ariadne" / "agents" / "openai.yaml"
    example_path = ROOT / ".agents" / "skills" / "ariadne" / "references" / "installation.example.json"
    if skill_text is None:
        skill_text = read(skill_path)
    if interface_text is None:
        interface_text = read(interface_path)
    if installation_example is None:
        installation_example = read(example_path)
    problems = []
    frontmatter = re.match(r"(?s)^---\s*\n(.*?)\n---\s*\n", skill_text)
    if not frontmatter:
        problems.append("ariadne skill has no YAML frontmatter")
    else:
        header = frontmatter.group(1)
        name = re.search(r"(?m)^name:\s*(.+?)\s*$", header)
        description = re.search(r"(?m)^description:\s*(.+?)\s*$", header)
        if not name or name.group(1).strip() != "ariadne":
            problems.append("ariadne skill name must be ariadne")
        if not description or not all(
            token in description.group(1).lower() for token in ("ariadne", "start", "resume")
        ):
            problems.append("ariadne skill description must advertise start and resume triggers")
    for token in ("display_name:", "short_description:", "default_prompt:", "Ariadne"):
        if token not in interface_text:
            problems.append(f"ariadne skill interface missing: {token}")
    try:
        example = json.loads(installation_example)
        if not example.get("ariadne_root"):
            problems.append("ariadne installation example has no ariadne_root")
    except json.JSONDecodeError:
        problems.append("ariadne installation example is malformed")
    for token in (
        "scripts/ariadne.py", "discover --project", "provider preflight",
        "handoff-readiness", "ariadne.py advance", "record-note",
        "restart-direction", "resolve-authorization",
        "ingest-return", "validate-worker", "ingest-review", "record-acceptance",
        "worker-telemetry.jsonl", "same-stage retry", "--adopt-existing",
        "creative-plan", "record-creative", "creative-check",
        "operations-plan", "record-operations", "operations-check",
        "skill-activation",
        "reasoner-status", "select-reasoner", "record-reasoner-failure",
        "references/creative-operations.md",
        "task-plan", "task-start",
        "Never grant a gate",
    ):
        if token not in skill_text:
            problems.append(f"ariadne skill missing runtime boundary: {token}")
    return problems


def repository_contract_problems() -> list[str]:
    problems = []
    required = [
        ROOT / ".agents" / "skills" / "ariadne" / "SKILL.md",
        ROOT / "templates" / "RETURN-HANDOFF.md",
        ROOT / "templates" / "HANDOFF.md",
        ROOT / "prompts" / "build-kickoff.md",
        ROOT / ".agents" / "skills" / "ariadne" / "agents" / "openai.yaml",
        ROOT / ".agents" / "skills" / "ariadne" / "references" / "installation.example.json",
        ROOT / "scripts" / "install-ariadne-skill.py",
        ROOT / "prompts" / "project-review.md",
        ROOT / "scripts" / "creative-intelligence.py",
        ROOT / ".agents" / "skills" / "ariadne" / "references" / "creative-intelligence.md",
        ROOT / "scripts" / "creative-operations.py",
        ROOT / ".agents" / "skills" / "ariadne" / "references" / "creative-operations.md",
        ROOT / "skills" / "visual-qa.md",
        ROOT / "skills" / "creative-review.md",
        ROOT / "skills" / "social-strategy.md",
        ROOT / "templates" / "SOCIAL-STRATEGY.md",
        ROOT / "scripts" / "reasoners.py",
        ROOT / "adapters" / "reasoners.json",
        ROOT / "adapters" / "reasoner-contract.md",
        # Ariadne 2.3A universal task entry: the lightweight workflow is only
        # real when its prompt, its policy, and its skill methods are present.
        ROOT / "prompts" / "task-kickoff.md",
        ROOT / "docs" / "policies" / "TASK-ROUTING.md",
        ROOT / "skills" / "root-cause.md",
        ROOT / "skills" / "anti-slop.md",
    ]
    for path in required:
        if not path.is_file():
            problems.append(f"runtime contract source missing: {path.relative_to(ROOT)}")
    if problems:
        return problems
    problems.extend(skill_contract_problems())
    return_template = read(required[1])
    for heading in TRANSPORT.RETURN_HANDOFF_HEADINGS:
        if f"## {heading}" not in return_template:
            problems.append(f"return-handoff template missing section: {heading}")
    handoff = read(required[2])
    for token in (
        "## Outcome and acceptance criteria",
        "## Content readiness",
        "## Implementer discretion",
        "## Implementation routing",
        "## Worker execution contract",
        "## Validation commands",
        "Routine repair limit",
        "Permitted files and systems",
        "## Return handoff",
        "provider preflight",
    ):
        if token not in handoff:
            problems.append(f"HANDOFF template missing runtime contract: {token}")
    build = read(required[3])
    for token in (
        "success criterion VERBATIM",
        "content readiness",
        "implementer discretion",
        "templates/RETURN-HANDOFF.md",
        "BEGIN/END markers",
        "provider availability",
        "bounded contract",
        "routine repair",
        "independent validation",
    ):
        if token not in build:
            problems.append(f"S4 prompt missing runtime contract: {token}")
    if "templates/RETURN-HANDOFF.md" not in TRANSPORT.STAGES["S4B"]["canonical_inputs"]:
        problems.append("S4B packet does not deliver the return-handoff template")
    review = read(required[7])
    for token in ("BEGIN QA JUDGEMENT", "END QA JUDGEMENT", "## Judgement"):
        if token not in review:
            problems.append(f"S5 prompt missing review-ingestion contract: {token}")
    problems.extend(OPERATIONS.repository_contract_problems())
    problems.extend(REASONERS.contract_problems())
    return problems


def filled_return(status_value: str = "complete", task_id: str = "fixture-S4B") -> str:
    sections = "\n\n".join(f"## {heading}\n\nnone" for heading in TRANSPORT.RETURN_HANDOFF_HEADINGS)
    return (
        "# IMPLEMENTATION RETURN HANDOFF: Fixture\n\n"
        f"**Status:** {status_value}\n**Task ID:** {task_id}\n**Worker role:** bulk\n"
        "**Provider:** fixture\n**Model:** fixture-model\n"
        "**Effort:** medium\n**Started:** 2026-08-23\n**Ended:** 2026-08-23\n"
        "**Usage:** unknown\n**Cost:** unknown\n"
        "**Scope status:** within-contract\n**Unexpected actions or conflicts:** none\n\n"
        + sections
        + "\n"
    )


def filled_review() -> str:
    return """Reviewer summary.

BEGIN QA JUDGEMENT
## Judgement

**Review target:** http://127.0.0.1:3000
**Reviewed independently:** yes - no project or build context was supplied
**Success criteria reviewed:** 1. The interaction has a clear response.

### Accepted patterns

none

### Feel tests

- **Five-second:** specific
- **Swap:** passes
- **Recall:** clear

### Review lenses

| Lens | Score | Verdict | Blocking | The one thing |
|---|---|---|---|---|
| creative-director | 40/50 | Ship | none | none |

### Findings

none

### Review recommendation

**Recommendation:** Present G3
**The one thing:** none
**Lens conflicts:** none
END QA JUDGEMENT

NEXT: Present G3.
"""


def filled_handoff() -> str:
    return """# HANDOFF: Fixture

**To:** Implementer on fixture · **From:** Architect · **Date:** 2026-08-23 · **G1 approved:** 2026-08-23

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
| Typography | system sans, 6x ratio |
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


def self_test() -> int:
    """The cases live in scripts/selftests: checkout only, run inside this module."""
    cases = Path(__file__).resolve().parent / "selftests" / "ariadne.py"
    if not cases.is_file():
        print("This self-test runs from a source checkout; it is not part of the installed product.")
        return 2
    exec(compile(cases.read_text(encoding="utf-8"), str(cases), "exec"), globals())
    return self_test()
