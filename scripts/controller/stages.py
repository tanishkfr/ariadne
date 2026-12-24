# scripts/ariadne.py, part 'stages': provider preflight, returns, validation, review and the human gates.
# Not a module: ariadne.py runs it in its own globals, so names resolve across parts.
from __future__ import annotations


def preflight_decision(availability: str, quota: str, workload: str) -> tuple[str, str]:
    if availability == "unavailable":
        return "blocked", "The provider is unavailable. Use a fallback or wait."
    if quota == "insufficient":
        return "blocked", "Available usage is insufficient. Split, switch provider, or wait."
    if availability == "limited" and workload == "large":
        return "blocked", "Limited availability is not suitable for one large implementation task."
    if workload == "large" and (availability == "unknown" or quota == "unknown"):
        return "human-check-required", "A large external task needs an observable availability/quota check."
    if availability == "available" and quota == "sufficient":
        return "verified", "Provider and available usage were explicitly confirmed."
    return "reasonably-assumed", "No blocking provider signal is known; the bounded workload may proceed."


def preflight_recommendation(
    decision: str, provider: str, workload: str, fallback: str | None
) -> str:
    if decision in ("verified", "reasonably-assumed", "not-required"):
        return f"Proceed with {provider}; keep the structured return handoff as the continuity boundary."
    if fallback:
        return f"Use {fallback} after recording it in HANDOFF.md and rerunning preflight."
    if decision == "human-check-required":
        return f"Check {provider} once before launch; if capacity is limited, split the work or use the recorded fallback."
    if workload == "large":
        return "Split the implementation into independently returnable tasks or choose an available fallback."
    return "Choose an available provider with the same capability class, then rerun preflight."


# The mapping from an R1 capability class to a concrete vendor model is dated
# runtime knowledge held in this file. It is a source-edit contract, not a live
# lookup: when the model landscape changes, edit these two lines and the matrix in
# recommend_task_routing. Nothing here is ever reported as verified.
MODEL_LANDSCAPE_DATED = "2026-09-05"
MODEL_LANDSCAPE_MODELS = (
    "GPT-5.6 Luna", "GPT-5.6 Terra", "GPT-5.6 Sol", "GPT-6 Astra",
)


def recommend_task_routing(task: dict) -> dict:
    """Recommend capability class, concrete model, effort, session strategy, and rationale.

    TASK -> CAPABILITY CLASS -> MODEL/PROVIDER -> EFFORT -> SESSION STRATEGY

    Dimensions read from the task:
    1. Task complexity                  -> difficulty gate
    2. Ambiguity                        -> difficulty gate
    3. Consequence of error             -> stakes gate
    4. Reversibility                    -> stakes gate
    5. Visual / creative importance     -> stakes gate
    6. Context requirements             -> difficulty gate
    7. Expected iterations (operator judgement; accepted but not automated)
    8. Primary nature (reasoning vs execution vs mechanical) -> capability class
    9. Reliable cost vs expected quality threshold -> the two gates together

    Within R1 the dimensions are not summed or weighted. They collapse into two
    ordinal gates, difficulty and stakes, and escalation requires both. This is a
    judgement aid, not a calibrated model: the tier boundaries are argued, not
    measured, and an operator who disagrees should override the recommendation.
    """
    task_type = task.get("task_type")
    stage = task.get("stage")
    complexity = task.get("complexity", "medium")
    ambiguity = task.get("ambiguity", "medium")
    consequence = task.get("consequence", "medium")
    reversibility = task.get("reversibility", "medium")
    visual_importance = task.get("visual_creative_importance", task.get("visual_importance", "low"))
    context_requirements = task.get("context_requirements", "medium")

    context_state = task.get("context_state", "useful")
    same_objective = task.get("same_objective", True)
    independence_required = (
        task.get("independence_required", False)
        or context_state == "independent_required"
        or stage == "S5"
        or task.get("independent_review", False)
    )

    explicit_provider = str(task.get("provider") or "").strip()
    provider = explicit_provider or "implementation-worker"
    provider_available = task.get("provider_available", True)
    if isinstance(provider_available, str):
        provider_available = provider_available.lower() in ("yes", "true", "available")
    quota_sufficient = task.get("quota_sufficient", True)
    if isinstance(quota_sufficient, str):
        quota_sufficient = quota_sufficient.lower() in ("yes", "true", "sufficient")
    runtime_model = task.get("runtime_model")
    escalated = task.get("escalated", False)

    # 1. Capability class selection (R1-R6)
    if not task_type:
        if stage in ("S5_mechanical", "S6_ship"):
            task_type = "mechanical"
        elif stage in ("S4", "S4B"):
            task_type = "implementation"
        elif stage == "S5":
            task_type = "reasoning"
        elif stage in ("S0", "S1", "S2", "S3", "S4A", "S6_retro"):
            task_type = "reasoning"
        else:
            task_type = "reasoning"

    # Escalation: bugs surviving multiple attempts, conflicting requirements, or core design changes
    if task_type == "implementation" and escalated:
        task_type = "reasoning"
        reversibility = "low"
        consequence = "high"
        ambiguity = "high"

    if task_type == "mechanical":
        cap_class = "R6"
        cap_desc = "R6 Local / free"
        model = "Terminal / Local tools"
        effort = "none"
        cap_why = (
            "Deterministic checks and commands (build, lint, test, git) are free and fast in R6; "
            "reasoning models must never run mechanical builds or checks."
        )
    elif task_type == "browser":
        cap_class = "R4"
        cap_desc = "R4 Browser / visual"
        model = f"{provider} browser tools or Playwright" if explicit_provider else "browser tools or Playwright"
        effort = "low"
        cap_why = "DOM verification and visual interaction QA belong in R4 browser tooling."
    elif task_type == "generative":
        cap_class = "R5"
        cap_desc = "R5 Generative visual"
        model = "Subscription image tooling"
        effort = "medium"
        cap_why = "Generative visual assets and concepts belong in R5."
    elif task_type == "reading":
        cap_class = "R3"
        cap_desc = "R3 Long-context reading"
        model = f"{provider} (codebase indexing)" if explicit_provider else "codebase indexing tools"
        effort = "medium"
        cap_why = "Codebase indexing and cross-file search belong in R3; never paste full codebases into R1."
    elif task_type == "implementation":
        cap_class = "R2"
        cap_desc = "R2 Fast implementation"
        if not provider_available or not quota_sufficient:
            model = task.get("fallback_provider") or "another configured implementation worker"
            effort = "medium"
            cap_why = f"Implementation spec is locked; primary provider {provider} constrained, falling back to {model} without weakening capability."
        else:
            if runtime_model:
                model = f"{provider} ({runtime_model})" if explicit_provider else str(runtime_model)
            elif task.get("interactive_iteration") and explicit_provider:
                model = f"{provider} (interactive implementation model)"
            else:
                model = f"{provider} (default implementation model)"
            effort = "medium"
            cap_why = "The design and handoff are already locked; this is execution rather than new reasoning."
    else:  # reasoning (R1)
        cap_class = "R1"
        cap_desc = "R1 Deep reasoning"

        # Two orthogonal gates decide how much reasoning capability is worth buying.
        #
        #   difficulty -- how hard is this to get right (complexity, ambiguity, context)
        #   stakes     -- how expensive is it to be wrong (consequence, reversibility, value)
        #
        # Escalation requires both axes, never one alone. A hard task whose answer is
        # cheap to check and cheap to undo is better retried on a cheaper model than
        # escalated; an easy task with high stakes needs care and verification rather
        # than a larger model. Neither axis is a score: each is a small ordinal gate.
        if complexity in ("novel", "extreme"):
            difficulty = "exceptional"
        elif complexity == "high" or ambiguity == "high":
            difficulty = "high"
        elif complexity == "low" and ambiguity == "low" and context_requirements != "high":
            difficulty = "low"
        else:
            difficulty = "medium"

        if consequence == "high" or reversibility == "low" or visual_importance == "high":
            stakes = "high"
        elif consequence == "low" and reversibility == "high":
            stakes = "low"
        else:
            stakes = "medium"

        # difficulty x stakes -> concrete R1 model. Read this table as the routing policy.
        r1_matrix = {
            ("low", "low"): "GPT-5.6 Luna",
            ("low", "medium"): "GPT-5.6 Luna",
            ("low", "high"): "GPT-5.6 Terra",
            ("medium", "low"): "GPT-5.6 Luna",
            ("medium", "medium"): "GPT-5.6 Terra",
            ("medium", "high"): "GPT-5.6 Sol",
            ("high", "low"): "GPT-5.6 Terra",
            ("high", "medium"): "GPT-5.6 Sol",
            ("high", "high"): "GPT-5.6 Sol",
            ("exceptional", "low"): "GPT-5.6 Terra",
            ("exceptional", "medium"): "GPT-5.6 Sol",
            ("exceptional", "high"): "GPT-6 Astra",
        }
        r1_reasons = {
            "GPT-5.6 Luna": "Bounded reasoning with limited downside; a stronger model is unlikely to change the answer.",
            "GPT-5.6 Terra": "Balanced analysis where moderate capability is justified without Sol expenditure.",
            "GPT-5.6 Sol": "Difficult and consequential reasoning where a wrong answer is expensive to detect or undo.",
            "GPT-6 Astra": "Exceptional difficulty combined with high stakes; the extra capability is justified here.",
        }

        if not provider_available or not quota_sufficient:
            model = task.get("fallback_provider") or "configured reasoning fallback"
            cap_why = "Primary reasoning provider is constrained; using the configured reasoning fallback without weakening the R1 deep reasoning requirement."
        else:
            model = r1_matrix[(difficulty, stakes)]
            cap_why = f"{r1_reasons[model]} (difficulty {difficulty} / stakes {stakes})"
            if model == "GPT-5.6 Terra" and not task.get("terra_available", True):
                model = "GPT-5.6 Sol"
                cap_why = (
                    "Terra is unavailable in this runtime; escalating rather than under-routing "
                    f"preserves the reasoning capability this task needs (difficulty {difficulty} / stakes {stakes})."
                )

        # Effort follows the same two gates, not the chosen model.
        if difficulty == "exceptional" and stakes == "high":
            effort = "xhigh"
        elif difficulty in ("exceptional", "high") or stakes == "high":
            effort = "high"
        elif difficulty == "low" and stakes == "low":
            effort = "low"
        else:
            effort = "medium"

        # Same damping rule as model selection: when a wrong answer is cheap to detect
        # and cheap to undo, deep deliberation is not worth buying either.
        if stakes == "low" and effort in ("high", "xhigh", "max"):
            effort = "medium"

        # Model compatibility guard. The gates above should not produce these, but the
        # recommendation must never name an effort the target model does not support.
        if model == "GPT-5.6 Luna" and effort in ("high", "xhigh", "max"):
            effort = "medium"
        elif model in ("GPT-5.6 Terra", "GPT-5.6 Sol") and effort in ("xhigh", "max"):
            effort = "high"

    # Session Strategy: Context Value vs Independence
    if independence_required:
        session = "New"
        session_why = "Independent judgement is required; the session must not inherit the author's prior reasoning or justifications."
    elif context_state in ("noisy", "stale") or task.get("drifted", False):
        session = "New"
        session_why = "Accumulated conversation context has drifted or become noisy; fresh context clears stale assumptions."
    elif not same_objective or task.get("project_changed", False) or task.get("major_phase_change", False):
        session = "New"
        session_why = "Changing major objectives or phases; the value of clean context exceeds continuity."
    elif same_objective and context_state == "useful":
        session = "Continue"
        session_why = "The same objective remains active and existing context materially aids continuity."
    else:
        session = "New"
        session_why = "Fresh context is recommended to avoid carrying unnecessary conversation overhead."

    # Staleness: model capabilities, quotas, and pricing drift over time, so every
    # recommendation says where its model name came from. "evidence_class" is not
    # used here: that key already carries two different validated vocabularies
    # elsewhere in Ariadne (reasoners.py, creative-operations.py).
    if runtime_model:
        # The operator read this model out of their own runtime; Ariadne did not check it.
        model_landscape_evidence = "operator-reported"
        model_landscape_dated = None
    elif model in MODEL_LANDSCAPE_MODELS:
        model_landscape_evidence = "unverified"
        model_landscape_dated = MODEL_LANDSCAPE_DATED
    else:
        # Local tooling, provider defaults, and fallbacks name no dated vendor model.
        model_landscape_evidence = "not-applicable"
        model_landscape_dated = None

    return {
        "capability_class": cap_class,
        "capability": cap_desc,
        "model": model,
        "effort": effort,
        "session": session,
        "why": f"{cap_why} {session_why}".strip(),
        "task_why": cap_why,
        "session_why": session_why,
        "model_landscape_dated": model_landscape_dated,
        "model_landscape_evidence": model_landscape_evidence,
    }


def format_routing_recommendation(rec: dict) -> str:
    effort_str = rec["effort"].capitalize() if rec["effort"] != "none" else "None"
    lines = [
        "RECOMMENDED",
        f"- Capability: {rec['capability']}",
        f"- Model: {rec['model']}",
        f"- Effort: {effort_str}",
        f"- Session: {rec['session']}",
        f"- Why: {rec['why']}",
    ]
    evidence = rec.get("model_landscape_evidence")
    if rec.get("model_landscape_dated"):
        lines.append(
            f"- Model landscape: dated {rec['model_landscape_dated']}, {evidence} "
            "(check the model still exists and still fits before relying on it)"
        )
    elif evidence == "operator-reported":
        lines.append("- Model landscape: operator-reported runtime model; Ariadne did not check it")
    return "\n".join(lines)


def route_command(args: argparse.Namespace) -> int:
    task = {
        "task_type": args.task_type,
        "stage": args.stage,
        "complexity": args.complexity,
        "ambiguity": args.ambiguity,
        "consequence": args.consequence,
        "reversibility": args.reversibility,
        "visual_creative_importance": args.visual_importance,
        "context_requirements": args.context_requirements,
        "context_state": args.context_state,
        "same_objective": args.same_objective,
        "provider_available": args.provider_available,
        "quota_sufficient": args.quota_sufficient,
        "runtime_model": args.runtime_model,
        "escalated": getattr(args, "escalated", False),
    }
    rec = recommend_task_routing(task)
    if getattr(args, "json", False):
        print(json.dumps(rec, indent=2, sort_keys=True))
    else:
        print(format_routing_recommendation(rec))
    return 0


def handoff_routing(project: Path) -> dict[str, str]:
    handoff = project / "HANDOFF.md"
    if not handoff.is_file():
        raise RuntimeError_("Provider preflight requires the completed HANDOFF.md")
    section = TRANSPORT.markdown_section(read(handoff), "Implementation routing")
    values = {}
    for line in section.splitlines():
        if not line.lstrip().startswith("|") or "---" in line:
            continue
        cells = [cell.strip().strip("`") for cell in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[0].lower() != "field":
            values[cells[0].lower()] = cells[1]
    required = ("capability needed", "provider", "model", "effort", "workload", "split", "reason")
    missing = [name for name in required if not values.get(name) or "<" in values[name]]
    if missing:
        raise RuntimeError_("HANDOFF.md has incomplete implementation routing: " + ", ".join(missing))
    contract = TRANSPORT.worker_contract(read(handoff))
    if contract["worker_role"] not in TRANSPORT.WORKER_ROLES:
        raise RuntimeError_("HANDOFF.md has no supported Worker role in its execution contract")
    values["worker role"] = contract["worker_role"]
    return values


def provider_preflight(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    project = Path(state["project"])
    context_problems = handoff_context_problems(project)
    if context_problems:
        raise RuntimeError_(
            "Implementation handoff is not ready: " + "; ".join(context_problems)
        )
    routing = handoff_routing(project)
    provider = args.provider or routing["provider"]
    model = args.model or routing["model"]
    effort = args.effort or routing["effort"].lower()
    workload = args.workload or routing["workload"].lower()
    if effort not in ("low", "medium", "high", "xhigh", "max"):
        raise RuntimeError_(f"HANDOFF.md has unsupported effort: {effort}")
    if workload not in ("small", "medium", "large"):
        raise RuntimeError_(f"HANDOFF.md has unsupported workload: {workload}")
    retained = provider.strip().lower() in ("retain in orchestrator", "orchestrator")
    if retained:
        decision = "not-required"
        reason = "Implementation remains in the orchestrator; no external worker preflight is required."
    else:
        decision, reason = preflight_decision(args.availability, args.quota, workload)
    recommendation = preflight_recommendation(
        decision, provider, workload, args.fallback
    )
    record = {
        "schema_version": 1,
        "checked_at": now(),
        "capability": routing["capability needed"],
        "provider": provider,
        "model": model,
        "effort": effort,
        "workload": workload,
        "availability": args.availability,
        "quota": args.quota,
        "decision": decision,
        "reason": reason,
        "split": routing["split"],
        "routing_reason": routing["reason"],
        "worker_role": routing["worker role"],
        "fallback": args.fallback or "not supplied",
        "recommendation": recommendation,
    }
    write_json(run_root / PREFLIGHT_NAME, record)
    state["provider_preflight"] = record
    state["updated_at"] = now()
    state["next"] = (
        "Prepare the verified external build handoff."
        if decision in ("verified", "reasonably-assumed", "not-required")
        else recommendation
    )
    if decision == "human-check-required":
        ensure_intervention(
            state,
            "necessary",
            "Confirm the external provider's available quota.",
            "A large external task cannot safely proceed from an unobserved capacity assumption.",
            "routine-confirmation",
        )
    write_state(run_root, state)
    append_log(
        run_root,
        "Provider preflight",
        "External implementation should not discover preventable availability limits mid-build.",
        f"{decision}: {reason}",
        [str(run_root / PREFLIGHT_NAME)],
        f"provider={provider}; model={model}; effort={effort}; workload={workload}; availability={args.availability}; quota={args.quota}",
        state["next"],
    )
    print(f"Provider readiness: {decision.replace('-', ' ')}")
    print(reason)
    print(f"Recommendation: {recommendation}")
    return 0 if decision in ("verified", "reasonably-assumed", "not-required") else 2


def handoff_readiness_command(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    project = Path(state["project"])
    problems = handoff_context_problems(project)
    preflight = state.get("provider_preflight") or {}
    decision = preflight.get("decision", "not-run")
    if problems:
        status_value = "blocked"
        next_action = "Complete the named implementation-plan gaps before provider launch."
    elif decision not in ("verified", "reasonably-assumed", "not-required"):
        status_value = "provider-check-needed"
        next_action = "Check the selected provider's current suitability and availability."
    else:
        status_value = "ready"
        next_action = "Start the selected implementation provider with the verified handoff."
    payload = {
        "status": status_value,
        "project": str(project),
        "context_problems": problems,
        "provider_preflight": preflight or "not run",
        "next": next_action,
    }
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        if status_value == "ready":
            print("Ready. The implementation agent has complete, consistent context.")
        elif problems:
            print("Not ready. The implementation plan still has gaps:")
            for problem in problems:
                print(f"- {problem}")
        else:
            print("The implementation plan is complete. Provider readiness still needs one check.")
        print(f"Next: {next_action}")
    return 0 if status_value == "ready" else 2


def structural_result(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    entry, packet = current_packet(state, allow_project_drift=True)
    destination = packet / "evidence" / "stage-result.json"
    if destination.exists():
        raise RuntimeError_(f"Refusing to overwrite existing stage evidence: {destination}")
    project = Path(state["project"])
    files = []
    for value in args.file:
        path = (project / value).resolve() if not Path(value).is_absolute() else Path(value).resolve()
        try:
            path.relative_to(project.resolve())
        except ValueError as exc:
            raise RuntimeError_(f"Stage output is outside the project: {path}") from exc
        if not path.is_file():
            raise RuntimeError_(f"Stage output does not exist: {path}")
        files.append({"path": str(path), "sha256": sha256(path)})
    # AR-202 T2: a same-session stage result is still bound to an engine-created
    # execution, so later validation and review can name what produced it.
    reasoner_execution, _execution_problems = execution_for_task(
        state, task_id=entry["id"], role="reasoner",
        adapter=f"scripts/ariadne.py:record-result ({args.provider})",
        invocation=f"record-result --status {args.status}",
        requested={"provider": str(args.provider or ""), "model": str(args.model or "")},
        packet=packet,
        reason=f"recorded {entry['stage']} stage outputs",
    )
    result = {
        "schema_version": 1,
        "packet_id": entry["id"],
        "stage": entry["stage"],
        "status": args.status,
        "recorded_at": now(),
        "provider": args.provider,
        "model": args.model,
        "summary": args.summary,
        "evidence_class": "structurally-verified; provider transcript not captured",
        "files": files,
        "execution": str((reasoner_execution or {}).get("execution_id", "")),
    }
    write_json(destination, result)
    if reasoner_execution is not None:
        EXECUTION.report(
            state, str(reasoner_execution["execution_id"]),
            provider=str(args.provider or ""), model=str(args.model or ""),
            evidence=f"stage-result {entry['id']}",
        )
        EXECUTION.complete(
            state, str(reasoner_execution["execution_id"]),
            result={"packet_id": entry["id"], "status": args.status, "artifact": str(destination)},
            evidence=tuple(item["path"] for item in files),
        )
        emit_event(
            run_root, "execution_completed", state=state, task_id=entry["id"], stage=entry["stage"],
            execution=str(reasoner_execution["execution_id"]), role="reasoner", status=args.status,
            provider=str(args.provider or ""), model=str(args.model or ""),
        )
    state["updated_at"] = now()
    state["evidence_state"] = result["evidence_class"]
    state["next"] = "Discover and prepare the next valid boundary."
    write_state(run_root, state)
    append_log(
        run_root,
        f"{entry['stage']} result recorded",
        "The project outputs are available but a verbatim transcript is not required for safe structural continuation.",
        f"{args.status}: {args.summary}",
        [item["path"] for item in files] + [str(destination)],
        result["evidence_class"],
        state["next"],
    )
    print("Done. Project outputs were hashed and recorded without fabricating a transcript.")
    return 0


def record_transcript(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    _entry, packet = current_packet(state, allow_project_drift=True)
    source = Path(args.input).resolve()
    if not source.is_file() or source.stat().st_size == 0:
        raise RuntimeError_("Transcript input is missing or empty")
    destination = packet / "evidence" / "transcript.md"
    if destination.exists():
        raise RuntimeError_(f"Refusing to overwrite existing transcript: {destination}")
    shutil.copyfile(source, destination)
    append_log(
        run_root,
        "Verbatim transcript recorded",
        "Provider evidence was available and should be preserved exactly.",
        "Verified byte-for-byte copy.",
        [str(destination)],
        f"SHA-256 {sha256(destination)}",
        "Discover and prepare the next valid boundary.",
    )
    state["evidence_state"] = "verbatim transcript recorded"
    state["updated_at"] = now()
    state["next"] = "Discover and prepare the next valid boundary."
    write_state(run_root, state)
    print("Done. The transcript was preserved verbatim.")
    return 0


def ingest_return(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    entry, packet = current_packet(state, allow_project_drift=True)
    if entry["stage"] != "S4B":
        raise RuntimeError_("Implementation return handoffs belong to the current S4B boundary")
    source = Path(args.input).resolve()
    if not source.is_file():
        raise RuntimeError_(f"Return handoff input is missing: {source}")
    text = read(source)
    begin = "BEGIN ARIADNE RETURN HANDOFF"
    end = "END ARIADNE RETURN HANDOFF"
    if text.count(begin) == 1 and text.count(end) == 1:
        text = text.split(begin, 1)[1].split(end, 1)[0].strip() + "\n"
    problems = TRANSPORT.return_handoff_problems(text)
    if problems:
        raise RuntimeError_("Return handoff rejected: " + "; ".join(problems))
    manifest = worker_manifest(packet)
    destination = packet / "evidence" / "return-handoff.md"
    machine_destination = packet / "evidence" / "return-handoff.json"
    if destination.exists() or machine_destination.exists():
        raise RuntimeError_(f"Refusing to overwrite existing return handoff: {destination}")
    # AR-202 T2: this result must belong to an execution the engine created. A
    # caller-supplied id is verified, never quietly replaced by an adopted one.
    supplied_execution = str(getattr(args, "execution", "") or "").strip()
    implementer, execution_problems = (None, [])
    if supplied_execution:
        implementer, execution_problems = named_execution(
            state, supplied_execution, role="implementer", task_id=entry["id"]
        )
    if implementer is None and not supplied_execution:
        implementer, execution_problems = execution_for_task(
            state, task_id=entry["id"], role="implementer",
            adapter="scripts/ariadne.py:ingest-return",
            invocation="ingest-return (adopted: the packet predates execution binding)",
            requested={
                "provider": str(manifest.get("provider", "")),
                "model": str((state.get("provider_preflight") or {}).get("model", "") or ""),
                "worker_role": str((manifest.get("worker") or {}).get("role", "")),
            },
            packet=packet,
            reason="the return arrived for a packet prepared before execution binding; an engine identity is adopted",
        )
    if execution_problems or implementer is None:
        raise RuntimeError_(
            "Return handoff rejected: "
            + "; ".join(execution_problems or ["no engine-created execution matches this result"])
        )
    verification = execution_verify_result(state, implementer, entry, packet)
    if verification:
        record_failure(
            state,
            source="stale-revision" if any("revision" in item for item in verification) else "duplicate-result",
            operation=f"ingest-return:{entry['id']}",
            evidence=[str(source)] + verification,
            execution_id=str(implementer.get("execution_id", "")),
            task_id=entry["id"],
            revision_hash=str((implementer.get("revision") or {}).get("revision_hash", "")),
            detail="the submitted return does not belong to the open execution for this boundary",
        )
        write_state(run_root, state)
        raise RuntimeError_("Return handoff rejected: " + "; ".join(verification))
    metadata = {}
    for field in (
        "Status", "Task ID", "Worker role", "Provider", "Model", "Effort",
        "Started", "Ended", "Usage", "Cost",
    ):
        match = re.search(rf"(?im)^\*\*{re.escape(field)}:\*\*\s*(.+?)\s*$", text)
        metadata[field.lower()] = match.group(1).strip() if match else "unrecorded"
    expected_worker = manifest.get("worker", {})
    if metadata.get("task id") != entry["id"]:
        raise RuntimeError_("Return handoff Task ID does not match the current packet")
    if metadata.get("worker role", "").lower() != str(expected_worker.get("role", "")).lower():
        raise RuntimeError_("Return handoff Worker role does not match the current packet")
    return_status = metadata["status"].lower()
    sections = {
        slug(heading): safe_section(text, heading).strip()
        for heading in TRANSPORT.RETURN_HANDOFF_HEADINGS
    }
    # AR-202 T14: the worker's runtime claim is recorded as *reported* identity.
    # Only the runtime can observe identity, and this runtime cannot, so observed
    # stays UNKNOWN rather than being manufactured from the claim.
    reported_provider = str(metadata.get("provider", "") or "")
    reported_model = str(metadata.get("model", "") or "")
    EXECUTION.report(
        state, str(implementer["execution_id"]),
        provider=reported_provider, model=reported_model,
        evidence=f"return handoff {machine_destination.name}",
    )
    identity = EXECUTION.identity_view(state, str(implementer["execution_id"]))
    handoff_routing_declared = {}
    if (Path(state["project"]) / "HANDOFF.md").is_file():
        try:
            handoff_routing_declared = handoff_routing(Path(state["project"]))
        except RuntimeError_:
            handoff_routing_declared = {}
    pinned_model = ROUTING.declared_identity_pin(
        state, {"routing": handoff_routing_declared}
    )
    decision, identity_reason = EXECUTION.mismatch_decision(identity, pinned=bool(pinned_model))
    if decision == "refused":
        record_failure(
            state,
            source="provider-mismatch",
            operation=f"ingest-return:{entry['id']}",
            evidence=[str(destination), identity_reason],
            execution_id=str(implementer["execution_id"]),
            task_id=entry["id"],
            revision_hash=str((implementer.get("revision") or {}).get("revision_hash", "")),
            detail=identity_reason,
        )
        write_state(run_root, state)
        raise RuntimeError_("Return handoff rejected: " + identity_reason)
    # Every refusal above happens before the artifact is written, so a rejected
    # return never leaves evidence behind that a later ingest would refuse to replace.
    destination.write_text(text, encoding="utf-8")
    write_json(
        machine_destination,
        {
            "schema_version": 1,
            "recorded_at": now(),
            "packet_id": entry["id"],
            "source": str(destination),
            "source_sha256": sha256(destination),
            "metadata": metadata,
            "sections": sections,
            "evidence_class": "structured provider report; not a transcript or independent review",
            "implementation_state": "IMPLEMENTED" if return_status == "complete" else return_status.upper(),
            "execution": {
                "execution_id": str(implementer["execution_id"]),
                "role": str(implementer.get("role", "")),
                "requested": identity["requested"],
                "reported": identity["reported"],
                "observed": identity["observed"],
                "mismatch": identity["mismatch"],
                "identity_note": identity_reason,
            },
        },
    )
    EXECUTION.complete(
        state, str(implementer["execution_id"]),
        result={
            "packet_id": entry["id"],
            "status": return_status,
            "artifact": str(machine_destination),
            "sha256": sha256(machine_destination),
        },
        evidence=(str(destination),),
    )
    emit_event(
        run_root, "execution_completed", state=state, task_id=entry["id"], stage="S4B",
        execution=str(implementer["execution_id"]), role="implementer",
        status=return_status, mismatch=bool(identity["mismatch"]),
        provider=reported_provider, model=reported_model,
    )
    if identity["mismatch"]:
        emit_event(
            run_root, "execution_observed", state=state, task_id=entry["id"], stage="S4B",
            execution=str(implementer["execution_id"]),
            requested_provider=str(identity["requested"].get("provider", "")),
            reported_provider=reported_provider,
            note=identity_reason,
        )
    worker = worker_state(state)
    worker.update({
        "task_id": entry["id"],
        "worker_role": expected_worker.get("role", "unknown"),
        "provider": metadata.get("provider", "unknown"),
        "model": metadata.get("model", "unknown"),
        "started_at": metadata.get("started", "unknown"),
        "ended_at": metadata.get("ended", "unknown"),
        "execution_id": str(implementer["execution_id"]),
        "reported_provider": reported_provider,
        "reported_model": reported_model,
    })
    STATEMACHINE.apply_transition(
        state,
        CONTRACTS.TransitionRequest(
            kind="worker-lifecycle",
            to=str(
                STATEMACHINE.validation_pending if return_status == "complete"
                else STATEMACHINE.repair_or_escalation
            ),
            reason=f"Worker returned a structured handoff with status {return_status}.",
            evidence=(str(machine_destination),),
            fields={
                "implementation_state": "IMPLEMENTED" if return_status == "complete" else return_status.upper(),
                "validation_state": "NOT_RUN",
            },
            actor="worker",
            operation=f"ingest-return:{entry['id']}",
        ),
        permitted=True,
    )
    worker.update({
        "review_state": worker.get("review_state", "NOT_REVIEWED"),
        "acceptance_state": worker.get("acceptance_state", "UNKNOWN"),
    })
    append_worker_telemetry(
        run_root,
        "worker-run",
        task_id=entry["id"],
        worker_role=expected_worker.get("role", "unknown"),
        provider=metadata.get("provider", "unknown"),
        model=metadata.get("model", "unknown"),
        start=metadata.get("started", "unknown"),
        end=metadata.get("ended", "unknown"),
        duration_seconds=iso_duration(metadata.get("started"), metadata.get("ended")),
        attempt=expected_worker.get("attempt", 1),
        validation_attempts=worker.get("validation_attempts", 0),
        files_changed=sections.get("files-changed", "none"),
        tests_result=sections.get("tests", "not recorded"),
        escalation_count=worker.get("escalation_count", 0),
        review_outcome="not reviewed",
        accepted="unknown",
        usage=metadata.get("usage", "unknown"),
        cost=metadata.get("cost", "unknown"),
        failure_reason="none" if return_status == "complete" else return_status,
    )
    state["updated_at"] = now()
    state["evidence_state"] = "structured external return; transcript remains separate"
    state["next"] = (
        "Run Ariadne's independent worker validation before preparing review."
        if return_status == "complete"
        else "Resume from the incomplete-work section or route the blocker."
    )
    ensure_intervention(
        state,
        "necessary",
        "Start the selected external implementation worker.",
        "The current worker boundary cannot execute without the human opening or authorising that external environment.",
        "external-provider-launch",
        status="resolved",
        evidence=str(destination),
    )
    write_state(run_root, state)
    append_log(
        run_root,
        "Implementation return ingested",
        "Ariadne needs durable implementation state without relying on provider conversation history.",
        f"Validated structured return with status {return_status}.",
        [str(destination), str(machine_destination)],
        "Structured provider report; not a verbatim transcript and not independent QA.",
        state["next"],
    )
    print(f"Done. The {return_status} implementation return is recorded and ready for continuity.")
    return 0


def externalize_validation_output(
    run_root: Path,
    state: dict,
    *,
    command: dict,
    stdout: str,
    stderr: str,
) -> dict:
    """Preserve a large validation output as an artifact instead of dropping it.

    AR-204 T6: today only a digest of the output survives. With the threshold
    profile enabled, a large stdout/stderr stream is written *in full* to
    ``evidence/artifacts`` and the command result keeps the digest, the measured
    size and a bounded excerpt plus a retrieval reference. Small output is
    untouched, so nothing changes for the ordinary case.
    """
    if EFFICIENCY.setting(state, "output_externalization") != "threshold":
        return {}
    threshold = ARTIFACTS.DEFAULT_EXTERNALIZE_AT_BYTES
    fields: dict = {}
    for name, text in (("stdout", stdout), ("stderr", stderr)):
        if len(str(text).encode("utf-8")) <= threshold:
            continue
        record = ARTIFACTS.externalize(
            run_root,
            data=str(text),
            tool=f"validation-{name}",
            command=str(command.get("command", "")),
            task_id="",
            run_id=str(state.get("run_id", "")),
        )
        CONTRACTS.require_collection_capacity(state, "artifacts")
        state.setdefault("artifacts", []).append(record)
        fields[f"{name}_artifact"] = {
            "artifact_id": record["artifact_id"],
            "relative_path": record["relative_path"],
            "sha256": record["sha256"],
            "size": record["size"],
            "status": record["status"],
            "excerpt": record["excerpt"],
            "summary": record["summary"],
        }
    if fields:
        fields["output_externalized"] = True
    return fields


def finish_worker_validation(
    run_root: Path,
    state: dict,
    entry: dict,
    packet: Path,
    record: dict,
) -> int:
    destination = packet / "evidence" / "validation.json"
    if destination.exists():
        raise RuntimeError_(f"Refusing to overwrite existing worker validation: {destination}")
    problems = TRANSPORT.worker_validation_problems(record, entry["id"])
    if problems:
        raise RuntimeError_("Worker validation record is malformed: " + "; ".join(problems))
    # AR-202 T2: validation is its own engine-created execution. It is a fresh
    # identity per attempt and its parent is the implementation it validated, so
    # implementation and validation can never collapse into one provenance.
    implementer = find_implementer_execution(state, task_id=entry["id"])
    validator, execution_problems = execution_for_task(
        state, task_id=entry["id"], role="validator",
        adapter="scripts/ariadne.py:validate-worker",
        invocation="validate-worker",
        requested={
            "provider": str(record.get("executor", "")),
            "model": "local-independent-validator",
        },
        packet=packet,
        reason="independent worker validation of the recorded implementation",
        reuse=False,
        parent=str(implementer.get("execution_id", "")) if implementer else "",
    )
    if execution_problems:
        raise RuntimeError_("Worker validation rejected: " + "; ".join(execution_problems))
    record = {**record, "execution": {
        "execution_id": str(validator["execution_id"]),
        "role": "validator",
        "parent_execution": str(validator.get("parent_execution", "")),
        "implementing_execution": str(implementer.get("execution_id", "")) if implementer else "",
    }}
    write_json(destination, record)
    if record.get("status") == "passed":
        completed_result = {
            "packet_id": entry["id"], "status": "passed", "artifact": str(destination),
        }
        # The engine's own account of the revision it just validated: the
        # acceptance mapper compares the record file's revision claim against
        # this engine-held value, so editing the record afterwards cannot
        # assert a revision the validation never ran against.
        if isinstance(record.get("validated_revision"), dict):
            completed_result["validated_revision"] = dict(record["validated_revision"])
        EXECUTION.complete(
            state, str(validator["execution_id"]),
            result=completed_result,
            evidence=(str(destination),),
        )
        emit_event(
            run_root, "execution_completed", state=state, task_id=entry["id"], stage="S4B",
            execution=str(validator["execution_id"]), role="validator", status="passed",
        )
    else:
        update_record, failure_record = EXECUTION.fail(
            state,
            str(validator["execution_id"]),
            source=str(record.get("failure_kind", "routine")),
            evidence=[str(destination), str(record.get("failure_reason", ""))],
            detail=str(record.get("failure_reason", "")),
        )
        record["execution"]["failure"] = dict(update_record.get("failure") or {})
        write_json(destination, record)
        emit_event(
            run_root, "execution_failed", state=state, task_id=entry["id"], stage="S4B",
            execution=str(validator["execution_id"]), role="validator",
            failure_class=failure_record["class"], status=str(record.get("status", "")),
        )
    emit_event(
        run_root, "validation_recorded", state=state, task_id=entry["id"], stage="S4B",
        execution=str(validator["execution_id"]),
        status=str(record.get("status", "")),
        scope=str((record.get("scope") or {}).get("status", "")),
    )
    manifest = worker_manifest(packet)
    manifest_worker = manifest.get("worker", {})
    row = worker_state(state)
    if row.get("task_id") != entry["id"]:
        row = update_worker_state(state, manifest)
    try:
        repair_attempts = int(manifest_worker.get("attempt", 1)) - 1
        repair_limit = int(manifest_worker.get("repair_limit", TRANSPORT.MAX_ROUTINE_REPAIRS))
    except (TypeError, ValueError):
        repair_attempts = 0
        repair_limit = TRANSPORT.MAX_ROUTINE_REPAIRS
    outcome = worker_outcome(
        record["status"], record.get("failure_kind", "routine"), repair_attempts, repair_limit
    )
    escalation_increment = int(outcome["escalation_required"] and row.get("lifecycle") != "escalation-required")
    row.update({
        "validation_attempts": int(row.get("validation_attempts", 0)) + 1,
        "escalation_count": int(row.get("escalation_count", 0)) + escalation_increment,
    })
    STATEMACHINE.apply_transition(
        state,
        CONTRACTS.TransitionRequest(
            kind="worker-lifecycle",
            to=str(outcome["lifecycle"]),
            reason=f"Independent validation result: {record['status']}",
            evidence=(str(destination),),
            fields={
                "implementation_state": outcome["implementation_state"],
                "validation_state": outcome["validation_state"],
                "last_validation": str(destination),
            },
            actor="runtime",
            operation="independent-validation",
        ),
        permitted=True,
    )
    state["updated_at"] = now()
    state["evidence_state"] = f"independent worker validation: {outcome['validation_state']}"
    state["next"] = outcome["next"]
    write_state(run_root, state)
    command_results = record.get("commands", [])
    append_worker_telemetry(
        run_root,
        "worker-validation",
        task_id=entry["id"],
        worker_role=row.get("worker_role", manifest_worker.get("role", "unknown")),
        provider=row.get("provider", manifest.get("provider", "unknown")),
        model=row.get("model", "unknown"),
        start=record.get("started", "unknown"),
        end=record.get("ended", "unknown"),
        duration_seconds=record.get("duration_seconds"),
        attempt=manifest_worker.get("attempt", 1),
        validation_attempts=row["validation_attempts"],
        files_changed=record.get("changed_files", []),
        tests_result={item.get("id", "unknown"): item.get("status", "not-run") for item in command_results},
        escalation_count=row["escalation_count"],
        review_outcome="not reviewed",
        accepted="unknown",
        failure_reason=record.get("failure_reason", "none"),
    )
    append_log(
        run_root,
        "Independent worker validation",
        "A worker self-report is not acceptance; Ariadne reran the bounded checks and inspected repository scope.",
        f"{outcome['validation_state']}: {record.get('failure_reason', 'none')}",
        [str(destination)],
        f"Scope={record.get('scope', {}).get('status', 'unknown')}; commands={len(command_results)}; provider usage and cost remain unknown for this local validation.",
        state["next"],
    )
    print(f"Ariadne worker validation: {outcome['validation_state']}")
    print(f"Scope: {record.get('scope', {}).get('status', 'unknown')}")
    scope_value = record.get("scope", {})
    if scope_value.get("status") != "within-contract":
        changed_text = ", ".join(scope_value.get("changed", [])) or "none"
        outside_text = ", ".join(scope_value.get("outside", [])) or "none"
        print("Changed paths: " + changed_text)
        print("Outside scope: " + outside_text)
    print(f"Checks recorded: {len(command_results)}")
    print(f"Next: {state['next']}")
    return 0 if record["status"] == "passed" else 2


def validate_worker(args: argparse.Namespace) -> int:
    """Independently validate one S4B result and contain failures before S5."""
    run_root, state = resolve_and_load(args)
    seal_problems = POLICY.record_seal_problems(state, Path(state["project"]))
    if seal_problems:
        raise RuntimeError_("; ".join(seal_problems))
    entry, packet = current_packet(state, allow_project_drift=True)
    if entry["stage"] != "S4B":
        raise RuntimeError_("Independent worker validation belongs to the current S4B boundary")
    manifest = worker_manifest(packet)
    validation_path = packet / "evidence" / "validation.json"
    if validation_path.exists():
        raise RuntimeError_(f"Worker validation is already recorded: {validation_path}")
    return_path = packet / "evidence" / "return-handoff.md"
    if not return_path.is_file():
        target = structured_return_target(packet)
        if target is not None and target.is_file():
            ingest_return(argparse.Namespace(run_root=str(run_root), project=None, input=str(target)))
            state = load_state(run_root)
            entry, packet = current_packet(state, allow_project_drift=True)
            manifest = worker_manifest(packet)
            return_path = packet / "evidence" / "return-handoff.md"
    if not return_path.is_file():
        raise RuntimeError_("Cannot validate S4B before the worker return handoff is recorded")

    started = now()
    project = Path(state["project"])
    handoff_path = project / "HANDOFF.md"
    handoff_text = read(handoff_path) if handoff_path.is_file() else ""
    commands = TRANSPORT.validation_commands(handoff_text)
    worker = manifest.get("worker", {})
    baseline = manifest.get("project_baseline")
    current = TRANSPORT.project_git_snapshot(project)
    # The permission check reads the packet's hash-bound, prepared-time scope -
    # the one canonical representation - never a re-derivation from the live
    # project files. A retry at the same boundary inherits the earlier attempt's
    # baseline, so the earlier attempt's engine-written return file is present on
    # disk but absent from that baseline; it is Ariadne's own evidence, not this
    # worker's change. Ariadne's own evidence ledgers are written by Ariadne
    # commands, not by the worker: treating them as in-contract keeps the runtime
    # from blocking the evidence that its own continuation preconditions require;
    # it does not widen the worker's implementation scope.
    patterns = TRANSPORT.worker_scope_patterns(
        worker,
        [entry["id"]]
        + [
            recorded.get("id")
            for recorded in state.get("packets") or []
            if isinstance(recorded, dict) and recorded.get("id")
        ],
    )

    base_record = {
        "schema_version": TRANSPORT.WORKER_VALIDATION_SCHEMA,
        "kind": "worker-validation",
        "packet_id": entry["id"],
        "stage": "S4B",
        "independent": True,
        "executor": "Ariadne local validator",
        "started": started,
        "ended": now(),
        "duration_seconds": 0.0,
        "scope": {"status": "not-run", "changed": [], "outside": [], "sensitive": [], "immutable": [], "head_changed": False},
        "changed_files": [],
        "commands": [],
        "usage": "unknown",
        "cost": "unknown",
    }

    if TRANSPORT.return_handoff_status(read(return_path)) != "complete":
        base_record.update({
            "status": "blocked",
            "failure_kind": "worker-blocked",
            "failure_reason": "The worker returned partial or blocked evidence; repair or escalate before validation.",
        })
        base_record["ended"] = now()
        base_record["duration_seconds"] = iso_duration(base_record["started"], base_record["ended"]) or 0.0
        return finish_worker_validation(run_root, state, entry, packet, base_record)

    contract_problems = TRANSPORT.worker_contract_problems(handoff_text)
    if contract_problems:
        base_record.update({
            "status": "blocked",
            "failure_kind": "contract",
            "failure_reason": "; ".join(contract_problems),
        })
        base_record["ended"] = now()
        base_record["duration_seconds"] = iso_duration(base_record["started"], base_record["ended"]) or 0.0
        return finish_worker_validation(run_root, state, entry, packet, base_record)

    if not isinstance(baseline, dict):
        base_record.update({
            "status": "blocked",
            "failure_kind": "repository-conflict",
            "failure_reason": "The packet has no repository baseline to contain worker changes.",
        })
        base_record["ended"] = now()
        base_record["duration_seconds"] = iso_duration(base_record["started"], base_record["ended"]) or 0.0
        return finish_worker_validation(run_root, state, entry, packet, base_record)

    scope = TRANSPORT.worker_scope_check(baseline, current, patterns, project)
    base_record["scope"] = scope
    base_record["changed_files"] = scope.get("changed", [])
    contract_hash = worker.get("contract_sha256")
    if contract_hash and sha256(handoff_path) != contract_hash:
        scope = dict(scope)
        scope["status"] = "repository-conflict"
        scope["immutable"] = sorted(set(scope.get("immutable", [])) | {"HANDOFF.md"})
        base_record["scope"] = scope
        base_record.update({
            "status": "blocked",
            "failure_kind": "repository-conflict",
            "failure_reason": "HANDOFF.md changed after packet preparation; the worker contract is immutable for this attempt.",
        })
        base_record["ended"] = now()
        base_record["duration_seconds"] = iso_duration(base_record["started"], base_record["ended"]) or 0.0
        return finish_worker_validation(run_root, state, entry, packet, base_record)

    immutable_sources = {"HANDOFF.md", "DESIGN.md"}
    for source in manifest.get("sources", []):
        source_path = Path(source.get("path", ""))
        if source_path.name.upper() in immutable_sources and source_path.is_file():
            if sha256(source_path) != source.get("source_sha256"):
                scope = dict(scope)
                scope["status"] = "repository-conflict"
                scope["immutable"] = sorted(set(scope.get("immutable", [])) | {source_path.name})
                base_record["scope"] = scope
                base_record.update({
                    "status": "blocked",
                    "failure_kind": "repository-conflict",
                    "failure_reason": f"{source_path.name} changed after packet preparation.",
                })
                base_record["ended"] = now()
                base_record["duration_seconds"] = iso_duration(base_record["started"], base_record["ended"]) or 0.0
                return finish_worker_validation(run_root, state, entry, packet, base_record)

    if scope["status"] != "within-contract":
        failure_kind = scope["status"]
        base_record.update({
            "status": "blocked",
            "failure_kind": failure_kind,
            "failure_reason": (
                f"Worker changes are {scope['status']}: "
                + ", ".join(scope.get("outside") or scope.get("sensitive") or scope.get("immutable") or ["repository state changed"])
            ),
        })
        base_record["ended"] = now()
        base_record["duration_seconds"] = iso_duration(base_record["started"], base_record["ended"]) or 0.0
        return finish_worker_validation(run_root, state, entry, packet, base_record)

    reported_scope = re.search(r"(?im)^\*\*Scope status:\*\*\s*(.+?)\s*$", read(return_path))
    reported_scope = reported_scope.group(1).strip().lower() if reported_scope else "not checked"
    if reported_scope in ("out-of-scope", "dangerous-action", "repository-conflict"):
        scope = dict(scope)
        scope["status"] = reported_scope
        scope["reported_by_worker"] = True
        base_record["scope"] = scope
        base_record.update({
            "status": "blocked",
            "failure_kind": reported_scope,
            "failure_reason": f"Worker reported {reported_scope} in the return handoff; inspect and escalate instead of guessing past the boundary.",
        })
        base_record["ended"] = now()
        base_record["duration_seconds"] = iso_duration(base_record["started"], base_record["ended"]) or 0.0
        return finish_worker_validation(run_root, state, entry, packet, base_record)

    timeout = min(max(int(getattr(args, "timeout", 120)), 1), 600)
    command_results = []
    required_failures = []
    optional_failures = []
    for command in commands:
        result = {
            "id": command["id"],
            "check": command["check"],
            "command": command["command"],
            "required": command["required"],
            "expected": command["expected"],
            "status": "not-run",
            "returncode": None,
            "duration_seconds": None,
            "stdout_sha256": None,
            "stderr_sha256": None,
            "error": command.get("error"),
        }
        if command.get("error"):
            result["status"] = "failed"
            (required_failures if command["required"] else optional_failures).append(command["id"])
            command_results.append(result)
            continue
        command_started = time.monotonic()
        try:
            completed = subprocess.run(
                command["argv"], cwd=project, capture_output=True, text=True,
                timeout=timeout, shell=False,
            )
            result.update({
                "status": "passed" if completed.returncode == 0 else "failed",
                "returncode": completed.returncode,
                "duration_seconds": round(time.monotonic() - command_started, 3),
                "stdout_sha256": hashlib.sha256((completed.stdout or "").encode("utf-8")).hexdigest(),
                "stderr_sha256": hashlib.sha256((completed.stderr or "").encode("utf-8")).hexdigest(),
            })
            result.update(externalize_validation_output(
                run_root, state, command=command, stdout=completed.stdout or "",
                stderr=completed.stderr or "",
            ))
        except subprocess.TimeoutExpired as exc:
            result.update({
                "status": "failed",
                "duration_seconds": round(time.monotonic() - command_started, 3),
                "stdout_sha256": hashlib.sha256((str(exc.stdout or "")).encode("utf-8")).hexdigest(),
                "stderr_sha256": hashlib.sha256((str(exc.stderr or "")).encode("utf-8")).hexdigest(),
                "error": f"timed out after {timeout}s",
            })
            result.update(externalize_validation_output(
                run_root, state, command=command, stdout=str(exc.stdout or ""),
                stderr=str(exc.stderr or ""),
            ))
        except OSError as exc:
            result.update({
                "status": "failed",
                "duration_seconds": round(time.monotonic() - command_started, 3),
                "error": f"could not run validation command: {exc}",
            })
        if result["status"] == "failed":
            (required_failures if command["required"] else optional_failures).append(command["id"])
        command_results.append(result)

    post_snapshot = TRANSPORT.project_git_snapshot(project)
    post_validation_scope = TRANSPORT.worker_scope_check(
        baseline,
        post_snapshot,
        patterns,
        project,
    )
    base_record["scope"] = post_validation_scope
    base_record["changed_files"] = post_validation_scope.get("changed", [])
    if post_validation_scope["status"] != "within-contract":
        scope_paths = (
            post_validation_scope.get("outside")
            or post_validation_scope.get("sensitive")
            or post_validation_scope.get("immutable")
            or ["repository state changed during validation"]
        )
        validation_ended = now()
        base_record.update({
            "status": "blocked",
            "failure_kind": post_validation_scope["status"],
            "failure_reason": (
                "Validation commands changed repository scope: "
                + ", ".join(scope_paths)
            ),
            "commands": command_results,
            "ended": validation_ended,
            "duration_seconds": iso_duration(base_record["started"], validation_ended) or 0.0,
            "optional_failures": optional_failures,
        })
        return finish_worker_validation(run_root, state, entry, packet, base_record)

    ended = now()
    failure_reason = "none"
    if required_failures:
        failure_reason = "Required validation failed: " + ", ".join(required_failures)
        if optional_failures:
            failure_reason += "; optional failures: " + ", ".join(optional_failures)
    elif optional_failures:
        failure_reason = "Required validation passed; optional checks failed: " + ", ".join(optional_failures)
    # The recorded result is bound to the exact implementation bytes the
    # commands ran against, so a later acceptance pass can prove the result is
    # still about the current tree -- or refuse it as stale once the
    # implementation moves. It is attached here, after the post-validation
    # scope check, so the fingerprint describes the tree the commands ended on;
    # when the surface cannot be fingerprinted nothing is attached, because an
    # unprovable record must read as unbound rather than as valid.
    TRANSPORT.attach_validated_revision(base_record, post_snapshot)
    base_record.update({
        "status": "failed" if required_failures else "passed",
        "failure_kind": "routine" if required_failures else "none",
        "failure_reason": failure_reason,
        "commands": command_results,
        "ended": ended,
        "duration_seconds": iso_duration(base_record["started"], ended) or 0.0,
        "optional_failures": optional_failures,
    })
    return finish_worker_validation(run_root, state, entry, packet, base_record)


def review_judgement_problems(text: str) -> list[str]:
    problems = []
    for heading in REVIEW_HEADINGS:
        level = "##" if heading == "Judgement" else "###"
        matches = re.findall(rf"(?im)^{re.escape(level)}\s+{re.escape(heading)}\s*$", text)
        if not matches:
            problems.append(f"review judgement missing section: {heading}")
        elif len(matches) > 1:
            problems.append(f"review judgement duplicates section: {heading}")
    level_two = re.findall(r"(?im)^##\s+(.+?)\s*$", text)
    if level_two != ["Judgement"]:
        problems.append("review judgement contains an unexpected level-two section")
    for field in (
        "Review target", "Reviewed independently", "Success criteria reviewed",
        "Recommendation", "The one thing", "Lens conflicts",
    ):
        if len(re.findall(rf"(?im)^\*\*{re.escape(field)}:\*\*\s*(.+?)\s*$", text)) != 1:
            problems.append(f"review judgement has missing or duplicate field: {field}")
    if not re.search(r"(?im)^\*\*Reviewed independently:\*\*\s*yes\b", text):
        problems.append("review judgement does not attest independent review")
    if re.search(r"<[^>]+>", text):
        problems.append("review judgement still contains placeholders")
    recommendation = re.search(r"(?im)^\*\*Recommendation:\*\*\s*(.+?)\s*$", text)
    allowed = ("fix and re-review", "restart the direction", "present g3")
    if not recommendation or recommendation.group(1).strip().lower() not in allowed:
        problems.append("review judgement has an invalid recommendation")
    return problems


def extract_marked_block(text: str, begin: str, end: str, label: str) -> str:
    if text.count(begin) != 1 or text.count(end) != 1:
        raise RuntimeError_(f"{label} must contain exactly one {begin}/{end} marker pair")
    _before, remainder = text.split(begin, 1)
    block, _after = remainder.split(end, 1)
    return block.strip() + "\n"


def ingest_review(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    entry, packet = current_packet(state, allow_project_drift=True)
    if entry["stage"] != "S5":
        raise RuntimeError_("Independent review judgements belong to the current S5 boundary")
    source = Path(args.input).resolve()
    if not source.is_file() or source.stat().st_size == 0:
        raise RuntimeError_(f"Independent review input is missing or empty: {source}")
    reviewer_identity = str(getattr(args, "reviewer_identity", "") or "").strip()
    review_kind = str(getattr(args, "kind", "") or "experience").strip().lower()
    if review_kind not in CONTRACTS.REVIEW_KINDS:
        raise RuntimeError_(f"Unsupported review kind: {review_kind}")
    # AR-202 T2: the review names two engine-created executions. The implementer
    # is the execution that produced the reviewed revision; the reviewer is a
    # fresh identity for this review, so review and implementation can never be
    # the same execution.
    implementing_task = reviewed_implementation_task(state, packet)
    implementer = find_implementer_execution(state, task_id=implementing_task) if implementing_task else None
    if implementer is None:
        raise RuntimeError_(
            "Independent review rejected: the reviewed implementation has no engine-created "
            "execution record, so review independence cannot be established"
        )
    supplied_execution = str(getattr(args, "execution", "") or "").strip()
    reviewer_execution, execution_problems = named_execution(
        state, supplied_execution, role="reviewer", task_id=entry["id"]
    )
    if supplied_execution and execution_problems:
        raise RuntimeError_("Independent review execution rejected: " + "; ".join(execution_problems))
    if reviewer_execution is None:
        reviewer_execution, execution_problems = execution_for_task(
            state, task_id=entry["id"], role="reviewer",
            adapter="scripts/ariadne.py:ingest-review",
            invocation=f"ingest-review --kind {review_kind}",
            requested={"provider": reviewer_identity, "model": "review-session"},
            packet=packet,
            reason=f"independent {review_kind} review of {implementing_task or entry['id']}",
            reuse=False,
            parent=str(implementer["execution_id"]),
        )
    if execution_problems:
        raise RuntimeError_("Independent review execution rejected: " + "; ".join(execution_problems))
    identity_problems = REVIEWS.independence_problems(
        state,
        reviewer_identity,
        reviewer_execution=str(reviewer_execution.get("execution_id", "")),
        implementing_execution=str(implementer.get("execution_id", "")),
    )
    if identity_problems:
        record_failure(
            state,
            source="out-of-scope",
            operation=f"ingest-review:{entry['id']}",
            evidence=[str(source)] + identity_problems,
            execution_id=str(reviewer_execution.get("execution_id", "")),
            task_id=entry["id"],
            revision_hash=str((reviewer_execution.get("revision") or {}).get("revision_hash", "")),
            detail="; ".join(identity_problems),
        )
        write_state(run_root, state)
        raise RuntimeError_("Independent review identity rejected: " + "; ".join(identity_problems))
    raw = read(source)
    block = extract_marked_block(raw, "BEGIN QA JUDGEMENT", "END QA JUDGEMENT", "Review response")
    problems = review_judgement_problems(block)
    if problems:
        raise RuntimeError_("Review judgement rejected: " + "; ".join(problems))
    evidence_problems = REVIEWS.review_evidence_problems(
        state, packet, review_kind, pending=("recorded review judgement",)
    )
    if evidence_problems:
        raise RuntimeError_("Independent review rejected: " + "; ".join(evidence_problems))
    evidence_dir = packet / "evidence"
    raw_destination = evidence_dir / "review-response.md"
    block_destination = evidence_dir / "review-judgement.md"
    if raw_destination.exists() or block_destination.exists():
        raise RuntimeError_("Refusing to overwrite existing independent review evidence")
    if REVIEWS.current_review(state, packet_id=entry["id"]) is not None:
        raise RuntimeError_("Refusing to overwrite the recorded independent review for this revision")
    project = Path(state["project"])
    qa_path = project / "QA.md"
    if not qa_path.is_file():
        raise RuntimeError_("Independent review ingestion requires the existing mechanical QA.md")
    qa = read(qa_path)
    pattern = r"(?ms)^## Judgement\s*$.*?(?=^## Screenshots\s*$)"
    if not re.search(pattern, qa):
        raise RuntimeError_("QA.md has no replaceable Judgement-to-Screenshots region")
    updated = re.sub(pattern, block.rstrip() + "\n\n", qa, count=1)
    shutil.copyfile(source, raw_destination)
    block_destination.write_text(block, encoding="utf-8")
    qa_path.write_text(updated, encoding="utf-8")
    recommendation = re.search(r"(?im)^\*\*Recommendation:\*\*\s*(.+?)\s*$", block)
    recommendation = recommendation.group(1).strip() if recommendation else "unknown"
    review_record = REVIEWS.build_record(
        state,
        packet,
        reviewer_identity=reviewer_identity,
        review_kind=review_kind,
        reviewer_role=str(getattr(args, "reviewer_role", "") or "independent-reviewer"),
        block=block,
        recommendation=recommendation,
        reviewer_execution=str(reviewer_execution.get("execution_id", "")),
        implementing_execution=str(implementer.get("execution_id", "")),
    )
    review_destination = REVIEWS.store(state, packet, review_record)
    EXECUTION.complete(
        state, str(reviewer_execution["execution_id"]),
        result={
            "packet_id": entry["id"], "outcome": review_record["outcome"],
            "artifact": str(block_destination), "sha256": sha256(block_destination),
        },
        evidence=(str(block_destination), str(review_destination)),
    )
    # The review boundary's own session execution (created when the packet was
    # prepared) ends with the recorded review, so it is never left open and
    # reported later as an interruption.
    for session in EXECUTION.open_executions(state, role="reasoner", task_id=entry["id"]):
        EXECUTION.complete(
            state, str(session["execution_id"]),
            result={"packet_id": entry["id"], "outcome": review_record["outcome"],
                    "artifact": str(review_destination)},
            evidence=(str(review_destination),),
        )
    emit_event(
        run_root, "execution_completed", state=state, task_id=entry["id"], stage="S5",
        execution=str(reviewer_execution["execution_id"]), role="reviewer",
        status=str(review_record["outcome"]),
    )
    emit_event(
        run_root, "review_recorded", state=state, task_id=entry["id"], stage="S5",
        execution=str(reviewer_execution["execution_id"]),
        review_outcome=str(review_record["outcome"]),
        review_kind=review_kind,
        implementing_execution=str(implementer.get("execution_id", "")),
        reviewer_identity=reviewer_identity,
    )
    worker = worker_state(state)
    worker["review_outcome"] = recommendation
    STATEMACHINE.apply_transition(
        state,
        CONTRACTS.TransitionRequest(
            kind="worker-lifecycle",
            to="reviewed",
            reason=f"Recorded {review_kind} review by {reviewer_identity}",
            evidence=(str(block_destination), str(review_destination)),
            fields={"review_state": "REVIEWED"},
            actor="reviewer",
            operation=f"review:{entry['id']}",
        ),
        permitted=True,
    )
    append_worker_telemetry(
        run_root,
        "worker-review",
        task_id=worker.get("task_id", "unknown"),
        worker_role=worker.get("worker_role", "unknown"),
        provider=worker.get("provider", "unknown"),
        model=worker.get("model", "unknown"),
        attempt=worker.get("attempt", 0),
        validation_attempts=worker.get("validation_attempts", 0),
        files_changed=[],
        tests_result="not applicable",
        escalation_count=worker.get("escalation_count", 0),
        review_outcome=worker["review_outcome"],
        accepted="unknown",
        usage="unknown",
        cost="unknown",
    )
    state["updated_at"] = now()
    state["evidence_state"] = "independent review response and judgement recorded"
    if str(review_record.get("outcome")) == "passed":
        state["next"] = "Present mechanical and independent evidence for the human G3 decision."
    else:
        state["next"] = (
            "The independent review returned 'fix and re-review'; prepare the review-directed "
            "S4B correction with `advance` (or `prepare-next --retry`). G3 acceptance is refused "
            "until a corrected revision passes a new independent review."
        )
    ensure_intervention(
        state,
        "necessary",
        "Start the isolated independent review session.",
        "Creative judgement must remain separate from the build context.",
        "external-provider-launch",
        status="resolved",
        evidence=str(raw_destination),
    )
    ensure_intervention(
        state,
        "necessary",
        "Decide G3 from mechanical and independent review evidence.",
        "Only the human can accept the build and any recorded evidence exception.",
        "review-decision",
    )
    write_state(run_root, state)
    append_log(
        run_root,
        "Independent review ingested",
        "The reviewer output must be preserved and applied without manual rewriting or loss of independence.",
        (
            f"Verified marked judgement block; raw response preserved; QA judgement region replaced; "
            f"reviewer {reviewer_identity} recorded on the {review_kind} channel."
        ),
        [str(raw_destination), str(block_destination), str(qa_path), str(review_destination)],
        (
            f"Raw SHA-256 {sha256(raw_destination)}; judgement SHA-256 {sha256(block_destination)}; "
            f"context digest {review_record['context_digest']}"
        ),
        state["next"],
    )
    print("Done. Independent review evidence is recorded without changing its judgement.")
    print("Next: present the combined evidence for the human G3 decision.")
    return 0
    append_worker_telemetry(
        run_root,
        "worker-review",
        task_id=worker.get("task_id", "unknown"),
        worker_role=worker.get("worker_role", "unknown"),
        provider=worker.get("provider", "unknown"),
        model=worker.get("model", "unknown"),
        attempt=worker.get("attempt", 0),
        validation_attempts=worker.get("validation_attempts", 0),
        files_changed=[],
        tests_result="not applicable",
        escalation_count=worker.get("escalation_count", 0),
        review_outcome=worker["review_outcome"],
        accepted="unknown",
        usage="unknown",
        cost="unknown",
    )
    state["updated_at"] = now()
    state["evidence_state"] = "independent review response and judgement recorded"
    state["next"] = "Present mechanical and independent evidence for the human G3 decision."
    ensure_intervention(
        state,
        "necessary",
        "Start the isolated independent review session.",
        "Creative judgement must remain separate from the build context.",
        "external-provider-launch",
        status="resolved",
        evidence=str(raw_destination),
    )
    ensure_intervention(
        state,
        "necessary",
        "Decide G3 from mechanical and independent review evidence.",
        "Only the human can accept the build and any recorded evidence exception.",
        "review-decision",
    )
    write_state(run_root, state)
    append_log(
        run_root,
        "Independent review ingested",
        "The reviewer output must be preserved and applied without manual rewriting or loss of independence.",
        "Verified marked judgement block; raw response preserved; QA judgement region replaced.",
        [str(raw_destination), str(block_destination), str(qa_path)],
        f"Raw SHA-256 {sha256(raw_destination)}; judgement SHA-256 {sha256(block_destination)}",
        state["next"],
    )
    print("Done. Independent review evidence is recorded without changing its judgement.")
    print("Next: present the combined evidence for the human G3 decision.")
    return 0


def approve_gate(args: argparse.Namespace) -> int:
    """Record a human gate decision as an engine approval bound to the current revision.

    This is the only path that satisfies a gate. It is an operator command: it is
    not part of the worker's packet contract, and the runtime never grants a gate
    on the worker's behalf. The record binds the gate to the operation, the
    subject, the current revision fingerprint and the recorded identity, so an
    approval for one revision, target or operation cannot authorize another.
    """
    run_root, state = resolve_and_load(args)
    entry, packet = current_packet(state, allow_project_drift=True)
    gate = str(getattr(args, "gate", "") or "").upper()
    if gate not in CONTRACTS.GATE_SUBJECT_TYPES:
        raise RuntimeError_(
            f"{gate or 'that gate'} is not enforced by the orchestration core; "
            "G4 ship and G5 publish stay human/operator actions outside the engine"
        )
    identity = str(getattr(args, "identity", "") or "").strip()
    note = str(getattr(args, "note", "") or "").strip()
    project = Path(state["project"])
    try:
        if gate == "G1":
            subject = POLICY.design_direction_subject(project)
        elif gate == "G2":
            subject = POLICY.handoff_subject(project)
        else:
            subject = POLICY.review_subject(state, packet)
            if subject is None:
                raise RuntimeError_(
                    "G3 approves a recorded review of the current revision, and no review record exists yet; "
                    "ingest the independent review first"
                )
        record = POLICY.approve(
            state, gate, subject, identity, note, stage=entry["stage"], packet_id=entry["id"],
        )
    except CONTRACTS.EngineError as exc:
        raise RuntimeError_(str(exc)) from exc
    mirror_gate_written = mirror_agents_gate(project, POLICY.highest_gate(state))
    emit_event(
        run_root, "approval_recorded", state=state, task_id=str(record.get("packet_id", entry["id"])),
        stage=entry["stage"], gate=gate, approval=str(record.get("approval_id", "")),
        identity=str(record.get("identity", "")), channel=str(record.get("channel", "")),
        revision=str(record.get("revision_hash", ""))[:12],
    )
    state["updated_at"] = now()
    state["next"] = (
        f"Continue from the {gate}-approved boundary."
        if gate != "G1"
        else "Prepare the implementation plan from the approved direction."
    )
    write_state(run_root, state)
    append_worker_telemetry(
        run_root,
        "gate-approval",
        task_id=str(record.get("packet_id", "unknown")),
        provider=record["identity"],
        model=record["gate"],
        tests_result="not applicable",
        review_outcome=str(record.get("subject_type", "unknown")),
        accepted="unknown",
        usage="unknown",
        cost="unknown",
        failure_reason="none",
    )
    append_log(
        run_root,
        f"{gate} approval recorded",
        "A gate is a human decision; the engine records it as a bound approval instead of reading a document field.",
        (
            f"{record['approval_id']}: {gate} on {subject.subject_id} "
            f"at revision {subject.revision_hash[:12]} by {record['identity']} on channel {record['channel']}."
        ),
        [str(run_root / STATE_NAME)],
        f"Subject detail: {subject.detail or 'not recorded'}; document gate fields remain human-readable mirrors.",
        state["next"],
    )
    print(f"Recorded. {gate} approval {record['approval_id']} is bound to this revision.")
    if gate == "G1" and not mirror_gate_written:
        print("Note: AGENTS.md already recorded that gate; the mirror was left unchanged.")
    print(f"From you: nothing right now. Next: {state['next']}")
    return 0


def mirror_agents_gate(project: Path, gate: str | None) -> bool:
    """Write the human-readable gate mirror into AGENTS.md. Never an enforcement input.

    DESIGN.md is deliberately not rewritten: it is a hash-anchored artifact of the
    recorded direction work, and editing it after the fact would invalidate the
    creative evidence the engine just verified.
    """
    if not gate:
        return False
    path = project / "AGENTS.md"
    if not path.is_file():
        return False
    text = read(path)
    pattern = r"(?m)^(\|\s*\*\*Last gate passed\*\*\s*\|\s*)`?[^|`]+`?(\s*\|)\s*$"
    if not re.search(pattern, text):
        return False
    updated = re.sub(pattern, rf"\g<1>`{gate}`\g<2>", text, count=1)
    if updated == text:
        return False
    path.write_text(updated, encoding="utf-8")
    return True


def record_acceptance(args: argparse.Namespace) -> int:
    """Record the human acceptance outcome without silently granting a gate."""
    run_root, state = resolve_and_load(args)
    entry, packet = current_packet(state, allow_project_drift=True)
    if entry["stage"] != "S5":
        raise RuntimeError_("Acceptance belongs to the current independent-review boundary")
    review_path = packet / "evidence" / "review-judgement.md"
    if not review_path.is_file():
        raise RuntimeError_("Acceptance requires recorded independent review evidence")
    outcome = args.outcome.lower()
    if outcome not in ("accepted", "rejected"):
        raise RuntimeError_("Acceptance outcome must be accepted or rejected")
    review_record = REVIEWS.current_review(state, packet_id=entry["id"])
    if outcome == "accepted" and (
        review_record is None or str(review_record.get("outcome")) != "passed"
    ):
        raise RuntimeError_(
            "Acceptance refused: the current independent review did not pass. A corrected revision "
            "needs a new independent review before G3."
        )
    consumed_approval = ""
    if outcome == "accepted":
        subject = POLICY.review_subject(state, packet)
        if review_record is None:
            raise RuntimeError_(
                "Acceptance requires a recorded review bound to this revision; "
                "ingest the independent review with --reviewer-identity first"
            )
        operation = f"acceptance:{entry['id']}:{subject.revision_hash[:12]}"
        satisfied, reason = POLICY.gate_satisfied(
            state, "G3", subject, consume=operation, operation=operation
        )
        if not satisfied:
            raise RuntimeError_(
                "Accepted requires the human G3 decision to already be recorded: " + reason
            )
        latest = POLICY.approvals(state, "G3")[-1] if POLICY.approvals(state, "G3") else {}
        consumed_approval = str(latest.get("approval_id", ""))
    else:
        # AR-202 approval policy: a rejection is a human decision recorded on its
        # own terms. It is not an acceptance, so it does not consume a G3
        # approval and it can never be reused as future acceptance authority.
        notes = state.setdefault("notes", [])
        notes.append({
            "recorded_at": now(),
            "kind": "recovery",
            "summary": f"Human rejected the reviewed revision at packet {entry['id']}.",
            "evidence_state": "verified",
            "approval_effect": "none: a rejection is not an acceptance and consumes no G3 approval",
        })
    worker = worker_state(state)
    STATEMACHINE.apply_transition(
        state,
        CONTRACTS.TransitionRequest(
            kind="worker-lifecycle",
            to="accepted" if outcome == "accepted" else "rejected",
            reason=f"Human acceptance outcome: {outcome}",
            evidence=(str(review_path),),
            fields={
                "acceptance_state": "ACCEPTED" if outcome == "accepted" else "REJECTED",
                "acceptance_evidence": str(review_path),
            },
            actor="human",
            operation=f"acceptance:{entry['id']}",
        ),
        permitted=True,
    )
    state["updated_at"] = now()
    state["next"] = (
        "Continue with the human-authorised release workflow."
        if outcome == "accepted"
        else "Record the rejection reason and prepare a bounded corrective implementation loop."
    )
    append_worker_telemetry(
        run_root,
        "worker-acceptance",
        task_id=worker.get("task_id", "unknown"),
        worker_role=worker.get("worker_role", "unknown"),
        provider=worker.get("provider", "unknown"),
        model=worker.get("model", "unknown"),
        attempt=worker.get("attempt", 0),
        validation_attempts=worker.get("validation_attempts", 0),
        files_changed=[],
        tests_result="not applicable",
        escalation_count=worker.get("escalation_count", 0),
        review_outcome=worker.get("review_outcome", "unknown"),
        accepted=outcome,
        usage="unknown",
        cost="unknown",
        failure_reason="none" if outcome == "accepted" else "human rejected the reviewed result",
    )
    if outcome == "accepted" and consumed_approval:
        emit_event(
            run_root, "approval_consumed", state=state, task_id=entry["id"], stage="S5",
            approval=consumed_approval, gate="G3", operation=f"acceptance:{entry['id']}",
        )
    elif outcome == "rejected":
        emit_event(
            run_root, "approval_recorded", state=state, task_id=entry["id"], stage="S5",
            gate="G3", decision="rejected",
            note="rejection recorded separately; no G3 approval was consumed",
        )
    write_state(run_root, state)
    append_log(
        run_root,
        "Worker result acceptance recorded",
        "Acceptance is a separate human decision after implementation, validation, and review.",
        f"{outcome}: worker lifecycle is {worker['lifecycle']}.",
        [str(review_path), str(run_root / TELEMETRY_NAME)],
        "No gate was granted or inferred by this command.",
        state["next"],
    )
    print(f"Worker result: {worker['acceptance_state']}")
    print(f"Next: {state['next']}")
    return 0
