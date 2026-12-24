# scripts/ariadne.py, part 'task_review': task-run, review, acceptance, recovery and status.
# Not a module: ariadne.py runs it in its own globals, so names resolve across parts.
from __future__ import annotations


def _resolve_interrupted_attempt(
    state: dict, task: dict, entry: dict, attempt: dict, *, abandon_open: bool = False,
) -> dict:
    """Settle an attempt whose worker execution no longer exists.

    A worker process that died leaves the attempt recorded as running with an
    execution that never returned. ``--abandon-open`` is the operator's explicit
    statement that the worker is gone: the open execution is abandoned through
    the engine (a truthful failure, never a success), and the attempt is recorded
    as interrupted so the bounded repair path can act. Without that statement the
    engine does not guess: an open execution may still be alive.
    """
    if str(attempt.get("state")) != "running":
        return attempt
    open_executions = [
        item for item in EXECUTION.open_executions(state)
        if str(item.get("task_id", "")) == str(entry["id"])
    ]
    if not open_executions:
        record_task_worker_failure(
            state, task, entry, attempt,
            source="interrupted",
            detail="the attempt was running but no open worker execution remains; it is recorded as interrupted",
            evidence=[f"attempt {entry['id']} had no open execution at continuation time"],
            execution_id=str(attempt.get("execution_id", "")),
        )
        return TASKX.attempt_for(task, entry["id"]) or attempt
    if not abandon_open:
        return attempt
    for execution_record in open_executions:
        EXECUTION.abandon(
            state, str(execution_record.get("execution_id", "")),
            source="interrupted",
            evidence=[f"the operator declared the worker for {entry['id']} lost (task-run --abandon-open)"],
            detail="the worker execution never returned and its process is gone",
        )
    record_task_worker_failure(
        state, task, entry, attempt,
        source="interrupted",
        detail="the operator declared the open worker execution lost; the attempt is recorded as interrupted",
        evidence=[f"attempt {entry['id']} abandoned deliberately with --abandon-open"],
        execution_id=str(attempt.get("execution_id", "")),
    )
    return TASKX.attempt_for(task, entry["id"]) or attempt


def task_run_progress(state: dict, run_root: Path, args: argparse.Namespace, attempts_run: int = 1) -> tuple[int, str]:
    """Continue the current attempt from its recorded state; return (exit code, next action).

    ``code 1`` means "a linked repair attempt has been prepared; run it".
    """
    entry, packet = current_packet(state, allow_project_drift=True)
    task, attempt = _current_task_binding(state, entry)
    plan = TASKS.latest_plan(state)
    for candidate in reversed(state.get("task_plans") or []):
        if str(candidate.get("plan_id")) == str(task.get("plan_id")):
            plan = candidate
            break
    if str(attempt.get("state")) == "returned":
        summary = run_task_validation(
            run_root, state, entry, packet,
            timeout=int(getattr(args, "validate_timeout", 120) or 120),
        )
        if summary["status"] != "passed":
            if summary["retryable"] and getattr(args, "auto", True):
                max_attempts = max(1, int(getattr(args, "max_attempts", 3) or 3))
                if attempts_run < max_attempts:
                    prepare_repair_attempt(run_root, state, args=args)
                    return 1, "a bounded repair attempt is prepared"
            return 2, "Inspect the validation failure; repair (task-repair) or escalate."
    if str(attempt.get("state")) == "validated":
        rendered = dict(plan.get("rendered_acceptance") or {})
        if rendered.get("required"):
            task_revision = str(EXECUTION.task_revision(state, packet).get("revision_hash", ""))
            try:
                current_digest = RENDEREDC.source.render_source_digest(Path(state["project"]))
            except Exception:  # noqa: BLE001 - an unreadable source is an unsatisfied capture
                current_digest = ""
            if not TASKX.rendered_satisfied(task, revision_hash=task_revision, source_digest=current_digest):
                # The engine captures its own rendered acceptance evidence: this is
                # Ariadne's step, not an operator errand. A blocked browser is a
                # reported unresolved requirement, not a silent downgrade.
                result, code = _run_task_render(run_root, state, entry, packet, task, plan, rendered, args)
                print(str(result.get("summary", "")))
                if code != 0:
                    if rendered_failure_repairable(task) and getattr(args, "auto", True):
                        max_attempts = max(1, int(getattr(args, "max_attempts", 3) or 3))
                        if attempts_run < max_attempts:
                            prepare_repair_attempt(run_root, state, args=args)
                            return 1, "the rendered acceptance failed; a bounded repair attempt is prepared"
                    return code, str(result.get("summary", "the rendered acceptance requirement is unresolved"))
                task, attempt = _current_task_binding(state, entry)
        review_required = TASKX.review_is_required(plan)
        review = dict(task.get("review") or {})
        if review_required and str(review.get("outcome", "")) == "failed" and TASKX.review_belongs_to(task, review, attempt):
            if getattr(args, "auto", True):
                problems = TASKX.corrective_attempt_problems(task, attempt, repair_kind="review")
                if not problems:
                    prepare_repair_attempt(
                        run_root, state, args=args,
                        reason=f"review {review.get('review_id', '')} directed a correction",
                    )
                    return 1, "a review-directed correction attempt is prepared"
                return 2, "The review requires correction but it cannot be prepared: " + "; ".join(problems)
            return 2, "The review found a defect; prepare a review-directed correction with task-repair."
        if review_required and not TASKX.review_is_current(task):
            review_adapter = str(getattr(args, "review_adapter", "") or "").strip()
            if review_adapter:
                return _run_review_adapter(run_root, state, entry, packet, task, args, review_adapter)
            prepare_task_review_request(run_root, state, entry, packet, task)
            return 0, "The required independent review is prepared; run it with `ariadne.py task-review --run --adapter <id>` or in a fresh session."
        return _run_task_proof(run_root, state, entry, packet, task)
    if str(attempt.get("state")) == "failed":
        validation = dict(attempt.get("validation") or {})
        if validation.get("retryable") and getattr(args, "auto", True):
            max_attempts = max(1, int(getattr(args, "max_attempts", 3) or 3))
            if attempts_run < max_attempts:
                prepare_repair_attempt(run_root, state, args=args)
                return 1, "a bounded repair attempt is prepared"
        return 2, "Inspect the recorded failure; repair (task-repair) or escalate deliberately."
    return 0, TASKX.continuation_point(task, review_required=TASKX.review_is_required(plan))


def _run_review_adapter(
    run_root: Path,
    state: dict,
    entry: dict,
    packet: Path,
    task: dict,
    args: argparse.Namespace,
    adapter_id: str,
) -> tuple[int, str]:
    registry, _selection = resolve_worker_adapter(args)
    adapter = dict(registry.get(adapter_id) or {})
    if not adapter or str(adapter.get("kind")) != TASKX.CLI_HARNESS:
        return 2, f"The review adapter {adapter_id!r} is not a declared CLI harness."
    request_path = prepare_task_review_request(run_root, state, entry, packet, task)
    project = Path(state["project"])
    prompt = (
        "You are the independent reviewer for one bounded Ariadne task. Review the evidence below "
        "adversarially: try to falsify the change rather than restate it. Return the complete marked "
        "QA judgement block (BEGIN QA JUDGEMENT ... END QA JUDGEMENT) exactly as the request specifies, "
        "and also print it in your final response.\n\n"
        + read(request_path)
    )
    result = invoke_cli_adapter(adapter, prompt, project, int(getattr(args, "timeout", 600) or 600))
    raw = result.get("stdout") or ""
    block = extract_return_block(raw)
    if not block:
        match = re.search(r"(?ms)BEGIN QA JUDGEMENT\s*(.*?)\s*END QA JUDGEMENT", str(raw))
        block = (match.group(1).strip() + "\n") if match else ""
    if not block:
        return 2, "The review adapter returned no marked QA judgement; nothing was recorded."
    judgement_file = packet / "evidence" / "review-adapter-output.md"
    if not judgement_file.exists():
        judgement_file.write_text(str(raw), encoding="utf-8")
    return _ingest_task_review(
        run_root, state, entry, packet, task,
        block=block,
        reviewer_identity=f"{adapter_id}:reviewer",
        source_label=str(judgement_file),
        continue_to_proof=True,
    )


def _run_task_proof(
    run_root: Path,
    state: dict,
    entry: dict,
    packet: Path,
    task: dict,
    *,
    print_result: bool = True,
) -> tuple[int, str]:
    manifest = json.loads(read(packet / TRANSPORT.MANIFEST_NAME))
    plan = TASKS.latest_plan(state)
    if not plan or str(plan.get("plan_id")) != str(task.get("plan_id")):
        # A repair attempt of an attached task: the plan that matches is the
        # recorded plan for this task's identity.
        for candidate in reversed(state.get("task_plans") or []):
            if str(candidate.get("plan_id")) == str(task.get("plan_id")):
                plan = candidate
                break
    if not plan:
        return 2, "No recorded task plan matches this task; Proof Pass needs the original request."
    if TASKX.proof_is_current(task):
        # Resuming a task whose engine determination is already recorded must not
        # mint a second receipt: the first one stays the record of this revision.
        return 0, "The engine's determination is already recorded; the human acceptance decision remains (task-accept)."
    attempt = TASKX.attempt_for(task, entry["id"]) or {}
    if str(attempt.get("state")) != "validated":
        return 2, "Proof Pass runs after a validated attempt."
    current_fingerprint = TRANSPORT.current_implementation_fingerprint(state)
    stale = TASKX.validation_current_problems(task, current_fingerprint=current_fingerprint)
    if stale:
        return 2, (
            "Proof Pass refused: the recorded validation no longer describes the current implementation: "
            + "; ".join(stale)
            + " A new correction and a fresh validation are required."
        )
    review_required = TASKX.review_is_required(plan)
    review_record = dict(task.get("review") or {})
    if review_required:
        review_problems = TASKX.review_current_problems(task, required=True)
        if review_problems:
            return 2, "The policy for this task requires a current passing independent review: " + "; ".join(review_problems)
    rendered_plan = dict(plan.get("rendered_acceptance") or {})
    rendered_record = dict(task.get("rendered") or {})
    rendered_capture: dict = {}
    if rendered_plan.get("required"):
        task_revision = str(EXECUTION.task_revision(state, packet).get("revision_hash", ""))
        try:
            current_digest = RENDEREDC.source.render_source_digest(Path(state["project"]))
        except Exception:  # noqa: BLE001 - an unreadable source is an unsatisfied capture
            current_digest = ""
        if not TASKX.rendered_satisfied(task, revision_hash=task_revision, source_digest=current_digest):
            if str(rendered_record.get("status")) == "blocked":
                return 2, (
                    "Rendered acceptance is required and was recorded as blocked — "
                    + str(rendered_record.get("blocked_reason", "no reason recorded"))[:300]
                    + " Proof Pass will not treat an unrendered implementation as visually verified."
                )
            return 2, (
                "Rendered acceptance is required for this task and no capture is recorded for this exact "
                "revision; capture it (task-render) before Proof Pass."
            )
        for row in reversed(rendered_record.get("evidence_sets") or ()):
            if not isinstance(row, Mapping):
                continue
            if str(row.get("revision_hash", "")) == task_revision and str(
                row.get("render_source_digest", "")
            ) == current_digest:
                rendered_capture = dict(row)
                break
    return_record = dict(attempt.get("return") or {})
    proof_operation = TASKX.begin_operation(
        task, kind="proof", attempt_id=str(attempt.get("attempt_id", "")),
        detail=f"Proof Pass for {entry['id']}",
    )
    write_state(run_root, state)
    statements: list[str] = []
    return_path = Path(str(return_record.get("path", "")))
    if return_path.is_file():
        built = TRANSPORT.markdown_section(read(return_path), "What was built")
        for line in TRANSPORT.meaningful_lines(built):
            statements.append(line)
    work_digest = PROOF.work_digest_for(
        str(plan.get("request", "")),
        f"{entry['id']}|{attempt.get('attempt_id', '')}|{manifest.get('packet_sha256', '')}|"
        f"{str((attempt.get('validation') or {}).get('path', ''))}|"
        f"{str((attempt.get('validation') or {}).get('validation_sha256', ''))}|impl:{current_fingerprint}",
    )
    independent_review = {"reviewer": str(review_record.get("reviewer_identity", ""))} if review_record else None
    validation = dict(attempt.get("validation") or {})
    required_passed = [
        item for item in validation.get("commands") or ()
        if item.get("required") and str(item.get("status")) == "passed"
    ]
    evidence_kinds = ["RUNTIME"]
    evidence_observation = ""
    if str(validation.get("status")) == "passed" and required_passed:
        # The engine itself reran the contract's required checks on this exact
        # revision and observed them pass; that is a TEST observation, recorded
        # with its provenance instead of being folded into a generic runtime note.
        evidence_kinds.append("TEST")
        revision = str((manifest.get("project_baseline") or {}).get("head", ""))[:12]
        checks = "; ".join(str(item.get("command", "")) for item in required_passed)
        evidence_observation = (
            f"Ariadne task validation reran the contract's required checks on revision "
            f"{revision or 'unrecorded'}: {checks} (passed); record {validation.get('path', '')}"
        )
    rendered_note = ""
    if rendered_capture:
        set_id = str(rendered_capture.get("evidence_set_id", ""))
        set_record = {}
        for item in RENDEREDC.evidence.evidence_sets(state):
            if str(item.get("evidence_set_id", "")) == set_id:
                set_record = dict(item)
                break
        if set_record:
            # The captured evidence enters the same acceptance evidence ledger the
            # design workflow uses: one mapping function, no second implementation.
            contract_record = PROOF.ensure_contract(
                state, task_text=str(plan.get("request", "")), task_id=str(task.get("task_id", "")),
            )
            requirements = PROOF.ensure_requirements(
                state, contract_record=contract_record, task_text=str(plan.get("request", "")),
            )
            mapping_set = dict(set_record)
            mapping_set["requirement_ids"] = [
                str(item.get("requirement_id", "")) for item in requirements
            ]
            mapping_set.setdefault(
                "producer_execution", str(set_record.get("capture_execution", "")),
            )
            ACCEPTANCE_INTEGRATIONS.from_rendered_evidence_set(
                state, mapping_set,
                contract_id=str(contract_record.get("contract_id", "")),
                contract_revision=str(contract_record.get("revision", "1")),
                task_id=str(task.get("task_id", "")),
            )
            captures = len(set_record.get("captures") or ())
            browser = dict(set_record.get("browser") or {})
            rendered_note = (
                f"Browser-rendered acceptance evidence set {set_id} was captured by the engine "
                f"({captures} capture(s), {browser.get('browser', 'a real browser')}, render source "
                f"digest {str(set_record.get('render_source_digest', ''))[:12]}) at this revision; "
                "the observation is recorded in the acceptance evidence ledger."
            )
        else:
            rendered_note = (
                f"Rendered acceptance evidence set {set_id} is recorded for this revision."
            )
    if rendered_note:
        evidence_observation = "; ".join(item for item in (evidence_observation, rendered_note) if item)
        evidence_kinds.append("SCREENSHOT")
    receipt = PROOF.verify_task(
        state,
        task_text=str(plan.get("request", "")),
        work_digest=work_digest,
        task_id=str(task.get("task_id", "")),
        worker_identity=str(task.get("attempts", [{}])[-1].get("adapter", "") or "worker"),
        completion_statements=tuple(statements[:10]),
        independent_review=independent_review,
        require_independent_review=review_required,
        evidence_kinds=tuple(evidence_kinds),
        evidence_observation=evidence_observation,
        implementation_fingerprint=current_fingerprint,
    )
    receipt = {
        **receipt,
        "packet_id": str(entry["id"]),
        "attempt_id": str(attempt.get("attempt_id", "")),
        "review_id": str(review_record.get("review_id", "")),
        "implementation_fingerprint": current_fingerprint,
    }
    TASKX.record_proof(task, receipt=receipt)
    TASKX.complete_operation(
        task, str(proof_operation["operation_id"]),
        detail=f"Proof Pass {receipt.get('proof_id')} {receipt.get('acceptance_state')}",
    )
    emit_event(
        run_root, "task_proof_recorded", state=state, task_id=entry["id"], stage="T1",
        proof_id=str(receipt.get("proof_id", "")),
        acceptance_state=str(receipt.get("acceptance_state", "")),
    )
    state["updated_at"] = now()
    state["evidence_state"] = f"task proof receipt {receipt.get('proof_id')}: {receipt.get('acceptance_state')}"
    state["next"] = (
        "The engine's determination is recorded; the human acceptance decision remains (task-accept)."
    )
    append_log(
        run_root,
        "Task Proof Pass",
        "Requirement-level verification against the original request, on the independently validated revision.",
        f"{receipt.get('proof_id')}: {receipt.get('acceptance_state')}",
        [],
        "The receipt lists each requirement's verdict; human acceptance is still a separate decision.",
        state["next"],
    )
    if print_result:
        print(PROOF.format_human(receipt, task_title=str(plan.get("request", ""))[:80]))
    return 0, state["next"]


def prepare_task_review_request(
    run_root: Path,
    state: dict,
    entry: dict,
    packet: Path,
    task: dict,
) -> Path:
    """Write the isolated review request for the current validated attempt (create-only)."""
    destination = packet / "evidence" / "review-request.md"
    if destination.exists():
        return destination
    plan = TASKS.latest_plan(state)
    for candidate in reversed(state.get("task_plans") or []):
        if str(candidate.get("plan_id")) == str(task.get("plan_id")):
            plan = candidate
            break
    attempt = TASKX.attempt_for(task, entry["id"]) or {}
    validation = dict(attempt.get("validation") or {})
    rendered_section = ""
    rendered = dict(task.get("rendered") or {})
    if rendered.get("required"):
        rows = [row for row in rendered.get("evidence_sets") or () if isinstance(row, Mapping)]
        lines = [
            "## Rendered acceptance evidence",
            "",
            "> This task changes what renders; the engine captured the surface itself. Review",
            "> these captures as evidence about the current revision, and treat any visual claim",
            "> the worker made without them as unverified.",
            "",
            f"**Status:** {rendered.get('status', 'required')}",
        ]
        for row in rows:
            lines.append(
                f"**Evidence set:** {row.get('evidence_set_id')} — captures "
                f"{', '.join(str(item) for item in row.get('capture_ids') or ()) or 'none'}; "
                f"render source digest {str(row.get('render_source_digest', ''))[:12]}; "
                f"manifest {row.get('manifest_path', 'not recorded')}"
            )
        if rendered.get("status") == "blocked":
            lines.append(
                "**Blocked:** " + str(rendered.get("blocked_reason", ""))[:300]
                + " — without captures, no visual verification can be claimed."
            )
        lines.append("")
        rendered_section = "\n".join(lines) + "\n"
    body = f"""# Independent task review request

**Task:** {str((plan or {}).get('request', task.get('objective', ''))).strip()}
**Reviewed revision:** {str(attempt.get('packet_id', ''))}
**Independent validation:** {str(validation.get('status', 'not run'))}
**Validation scope:** {str(validation.get('scope_status', 'not recorded'))}

{rendered_section}Review adversarially: try to falsify the change rather than restate it. Judge only the
revision you can inspect in the repository and the bounded evidence named here. The
allowed recommendations are exactly:

- `present g3` — the task is ready for the human acceptance decision;
- `fix and re-review` — a real defect requires a repair pass;
- `restart the direction` — the approach itself is wrong.

Return the judgement with exactly these sections: a level-two `## Judgement` section
containing `### Accepted patterns`, `### Feel tests`, `### Review lenses`,
`### Findings`, and `### Review recommendation`, and these bold fields:
`**Review target:**`, `**Reviewed independently:** yes`, `**Success criteria reviewed:**`,
`**Recommendation:**`, `**The one thing:**`, `**Lens conflicts:**`. Wrap the complete
block in `BEGIN QA JUDGEMENT` / `END QA JUDGEMENT` markers. Your identity must be a
distinct reviewer identity, not the implementation worker.
"""
    destination.write_text(body, encoding="utf-8")
    print(f"Review request prepared: {destination}")
    return destination


def _ingest_task_review(
    run_root: Path,
    state: dict,
    entry: dict,
    packet: Path,
    task: dict,
    *,
    block: str,
    reviewer_identity: str,
    source_label: str,
    continue_to_proof: bool,
    raw_text: str = "",
) -> tuple[int, str]:
    if str(entry["stage"]) != "T1":
        raise RuntimeError_("Task review judgements belong to a T1 boundary")
    if not str(reviewer_identity or "").strip():
        raise RuntimeError_("An independent review needs the reviewer's identity; the implementer cannot review its own work.")
    attempt = TASKX.attempt_for(task, entry["id"]) or {}
    if str(attempt.get("state")) != "validated":
        raise RuntimeError_("The required review runs on a validated attempt; the current attempt is " + str(attempt.get('state')))
    # A review cannot be ingested against a revision whose validation is stale.
    # Check that before creating a reviewer execution, so a refused review leaves
    # no open execution and no partial evidence behind.
    stale = TASKX.validation_current_problems(
        task,
        current_fingerprint=TRANSPORT.current_implementation_fingerprint(state),
    )
    if stale:
        raise RuntimeError_(
            "Independent review rejected: the validated revision is no longer current: "
            + "; ".join(stale)
        )
    problems = review_judgement_problems(block)
    if problems:
        raise RuntimeError_("Review judgement rejected: " + "; ".join(problems))
    evidence_problems = REVIEWS.review_evidence_problems(
        state, packet, "technical", pending=("recorded review judgement",)
    )
    if evidence_problems:
        raise RuntimeError_("Independent review rejected: " + "; ".join(evidence_problems))
    if REVIEWS.current_review(state, packet_id=entry["id"]) is not None:
        raise RuntimeError_(
            "Refusing to overwrite the recorded independent review for this revision; "
            "a corrected revision needs a new attempt, not a second review of the same revision"
        )
    review_operation = TASKX.begin_operation(
        task, kind="review", attempt_id=str(attempt.get("attempt_id", "")),
        detail=f"independent technical review of {entry['id']}",
    )
    write_state(run_root, state)
    implementer = None
    attempt_execution = str(attempt.get("execution_id", ""))
    if attempt_execution:
        implementer, _impl_problems = named_execution(
            state, attempt_execution, role="implementer", task_id=entry["id"]
        )
    if implementer is None:
        raise RuntimeError_(
            "Independent review rejected: the reviewed implementation has no engine-created execution record, "
            "so review independence cannot be established"
        )
    identity = str(reviewer_identity or "").strip().lower()
    task_workers = TASKX.executor_identities(task)
    worker_identities = {value for value in REVIEWS.worker_identities(state) if value}
    if identity and (identity in task_workers or identity in worker_identities):
        record_failure(
            state,
            source="out-of-scope",
            operation=f"task-review:{entry['id']}",
            evidence=[str(source_label), f"reviewer identity {reviewer_identity!r}"],
            execution_id=str(implementer.get("execution_id", "")),
            task_id=entry["id"],
            detail="a reviewer identity matches an implementation identity for this task",
        )
        write_state(run_root, state)
        raise RuntimeError_(
            "Independent review identity rejected: the reviewer identity matches an implementation "
            "identity recorded for this task; an implementer cannot review its own work"
        )
    reviewer_execution, execution_problems = execution_for_task(
        state, task_id=entry["id"], role="reviewer",
        adapter="scripts/ariadne.py:task-review",
        invocation=f"task-review ({source_label})",
        requested={"provider": reviewer_identity, "model": "review-session"},
        packet=packet,
        reason=f"independent technical review of {entry['id']}",
        reuse=False,
        parent=str(implementer.get("execution_id", "")),
    )
    if execution_problems:
        raise RuntimeError_("Independent review execution rejected: " + "; ".join(execution_problems))
    identity_problems = REVIEWS.independence_problems(
        state,
        reviewer_identity,
        reviewer_execution=str(reviewer_execution.get("execution_id", "")),
        implementing_execution=str(implementer.get("execution_id", "")),
    )
    # The reviewer must differ from every execution this task produced, not only
    # the latest implementer: a previous attempt's worker cannot certify a later
    # correction as independent.
    for record in EXECUTION.executions(state):
        if str(record.get("task_id", "")) != str(entry["id"]):
            continue
        if str(record.get("role", "")) not in ("implementer", "validator"):
            continue
        if str(record.get("execution_id", "")) == str(reviewer_execution.get("execution_id", "")):
            identity_problems.append("the reviewer execution is one of this task's implementation executions")
    if identity_problems:
        EXECUTION.fail(
            state, str(reviewer_execution.get("execution_id", "")),
            source="out-of-scope",
            evidence=[str(source_label)] + identity_problems,
            detail="review independence could not be established",
        )
        record_failure(
            state,
            source="out-of-scope",
            operation=f"task-review:{entry['id']}",
            evidence=[str(source_label)] + identity_problems,
            execution_id=str(reviewer_execution.get("execution_id", "")),
            task_id=entry["id"],
            detail="; ".join(identity_problems),
        )
        write_state(run_root, state)
        raise RuntimeError_("Independent review identity rejected: " + "; ".join(identity_problems))
    raw_destination = packet / "evidence" / "review-response.md"
    block_destination = packet / "evidence" / "review-judgement.md"
    if raw_destination.exists() or block_destination.exists():
        raise RuntimeError_("Refusing to overwrite existing independent review evidence")
    if REVIEWS.current_review(state, packet_id=entry["id"]) is not None:
        raise RuntimeError_("Refusing to overwrite the recorded independent review for this revision")
    if raw_text and not raw_destination.exists():
        raw_destination.write_text(raw_text, encoding="utf-8")
    block_destination.write_text(block, encoding="utf-8")
    recommendation = re.search(r"(?im)^\*\*Recommendation:\*\*\s*(.+?)\s*$", block)
    recommendation = recommendation.group(1).strip().lower() if recommendation else "unknown"
    review_record = REVIEWS.build_record(
        state,
        packet,
        reviewer_identity=reviewer_identity,
        review_kind="technical",
        reviewer_role="independent-reviewer",
        block=block,
        recommendation=recommendation,
        reviewer_execution=str(reviewer_execution.get("execution_id", "")),
        implementing_execution=str(implementer.get("execution_id", "")),
        attempt_id=str(attempt.get("attempt_id", "")),
        task_id=str(task.get("task_id", "")),
        validation_sha256=str((attempt.get("validation") or {}).get("validation_sha256", "")),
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
    TASKX.record_review(task, record=review_record)
    _memory_settle(run_root, state)
    if review_record["outcome"] == "passed":
        STATEMACHINE.apply_transition(
            state,
            CONTRACTS.TransitionRequest(
                kind="worker-lifecycle",
                to=str(STATEMACHINE.reviewed),
                reason="An independent technical review passed for this revision.",
                evidence=(str(block_destination),),
                fields={"review_state": "REVIEWED"},
                actor="reviewer",
                operation="task-review",
            ),
            permitted=True,
        )
        for update in TASKX.evaluate_skill_evidence(
            task, list((attempt.get("return") or {}).get("methods") or ()),
            validation_passed=True, review_outcome="passed",
        ):
            try:
                TASKX.set_task_skill(
                    task,
                    skill_id=str(update.get("skill_id", "")),
                    state_value=str(update.get("state", "selected")),
                    mechanism=str(update.get("mechanism", "engine-observation")),
                    evidence=[str(item) for item in update.get("evidence") or ()],
                    note=str(update.get("note", "")),
                )
            except CONTRACTS.ContractError:
                continue
        if continue_to_proof:
            TASKX.complete_operation(
                task, str(review_operation["operation_id"]),
                detail="independent review passed", evidence=[str(block_destination)],
            )
            print(f"Independent review recorded: {review_record['outcome']} ({review_record['review_id']})")
            return _run_task_proof(run_root, state, entry, packet, task)
        state["next"] = "The independent review passed; run the task Proof Pass (task-verify)."
    else:
        record_failure(
            state,
            source="review-failed",
            operation=f"task-review:{entry['id']}",
            evidence=[str(block_destination), str(review_record.get("recommendation", ""))],
            execution_id=str(reviewer_execution.get("execution_id", "")),
            task_id=entry["id"],
            detail="the independent review did not pass; its findings are recorded for a bounded repair",
        )
        state["next"] = "Inspect the recorded review findings and repair within the bounded budget (task-repair)."
        state["evidence_state"] = "independent review recorded: failed"
    emit_event(
        run_root, "review_recorded", state=state, task_id=entry["id"], stage="T1",
        execution=str(reviewer_execution["execution_id"]),
        review_outcome=str(review_record["outcome"]),
        review_kind="technical",
        reviewer_identity=str(reviewer_identity),
        independence=str(review_record.get("independence_level", "")),
    )
    state["updated_at"] = now()
    append_log(
        run_root,
        "Independent task review",
        "Review independence is bound to engine-created executions; a worker cannot review its own work.",
        f"{review_record['outcome']}: {review_record.get('recommendation', '')}",
        [str(block_destination), str(review_destination)],
        f"Independence: {review_record.get('independence_level', 'unknown')}.",
        state["next"],
    )
    print(f"Independent review recorded: {review_record['outcome']} ({review_record['review_id']})")
    print(f"Recommendation: {review_record.get('recommendation')}")
    print(f"Next: {state['next']}")
    TASKX.complete_operation(
        task, str(review_operation["operation_id"]),
        detail=f"independent review {review_record['outcome']}", evidence=[str(block_destination)],
    )
    return (0 if review_record["outcome"] == "passed" else 2), state["next"]


def task_review_command(args: argparse.Namespace) -> int:
    """Prepare or ingest the independent review for the current validated attempt."""
    run_root, _state = resolve_and_load(args)
    with run_state_lock(run_root, "task-review"):
        state = load_state(run_root)
        entry, packet = current_packet(state, allow_project_drift=True)
        if entry["stage"] != "T1":
            raise RuntimeError_("Task review belongs to a T1 boundary")
        task, attempt = _current_task_binding(state, entry)
        if str(attempt.get("state")) != "validated":
            raise RuntimeError_(
                "The required independent review runs after a passed validation; the current attempt is "
                + str(attempt.get("state"))
            )
        if getattr(args, "run", False):
            adapter_id = str(getattr(args, "adapter", "") or "")
            if not adapter_id:
                raise RuntimeError_("Running the review needs --adapter naming the independent harness")
            code, next_action = _run_review_adapter(run_root, state, entry, packet, task, args, adapter_id)
            write_state(run_root, state)
            if code != 1:
                print(f"Next: {next_action}")
            return code
        if getattr(args, "input", None):
            source = Path(args.input).resolve()
            if not source.is_file():
                raise RuntimeError_(f"Review input is missing: {source}")
            raw = read(source)
            block = ""
            if raw.count("BEGIN QA JUDGEMENT") == 1 and raw.count("END QA JUDGEMENT") == 1:
                block = extract_marked_block(raw, "BEGIN QA JUDGEMENT", "END QA JUDGEMENT", "Review response")
            if not block:
                raise RuntimeError_("Review input must contain exactly one BEGIN/END QA JUDGEMENT marker pair")
            code, next_action = _ingest_task_review(
                run_root, state, entry, packet, task,
                block=block,
                reviewer_identity=str(getattr(args, "identity", "") or ""),
                source_label=str(source),
                continue_to_proof=not getattr(args, "no_proof", False),
                raw_text=raw,
            )
            write_state(run_root, state)
            if code == 0:
                print(f"Next: {next_action}")
            return code
        prepare_task_review_request(run_root, state, entry, packet, task)
        print("From you: hand the review request to an independent reviewer, then ingest the result with `ariadne.py task-review --input <file> --identity <reviewer>`.")
        print("Or run a declared harness directly: `ariadne.py task-review --run --adapter claude-code`.")
        write_state(run_root, state)
        return 0


def task_verify_command(args: argparse.Namespace) -> int:
    """Run the engine's Proof Pass for the current task against the original request."""
    run_root, _state = resolve_and_load(args)
    with run_state_lock(run_root, "task-verify"):
        state = load_state(run_root)
        entry, packet = current_packet(state, allow_project_drift=True)
        if entry["stage"] != "T1":
            raise RuntimeError_("Task Proof Pass belongs to a T1 boundary")
        task, _attempt = _current_task_binding(state, entry)
        if TASKX.proof_is_current(task):
            raise RuntimeError_(
                f"This task already carries a current proof receipt ({task['proof'].get('proof_id')}); a new pass is a deliberate new task, not a re-run."
            )
        code, next_action = _run_task_proof(run_root, state, entry, packet, task)
        write_state(run_root, state)
        if code == 2:
            print(next_action)
        return code


def task_accept_command(args: argparse.Namespace) -> int:
    """Record the human acceptance or rejection decision. Never synthesised."""
    run_root, _state = resolve_and_load(args)
    identity = str(getattr(args, "identity", "") or "").strip()
    outcome = str(getattr(args, "outcome", "") or "").strip().lower()
    if outcome not in ("accepted", "rejected"):
        raise RuntimeError_("--outcome must be accepted or rejected; the engine records the human's decision")
    if not identity:
        raise RuntimeError_("--identity must name the human making the decision; the engine cannot mint it")
    with run_state_lock(run_root, "task-accept"):
        state = load_state(run_root)
        entry, packet = current_packet(state, allow_project_drift=True)
        if entry["stage"] != "T1":
            raise RuntimeError_("Task acceptance belongs to a T1 boundary")
        task, attempt = _current_task_binding(state, entry)
        plan = {}
        for candidate in reversed(state.get("task_plans") or []):
            if str(candidate.get("plan_id")) == str(task.get("plan_id")):
                plan = candidate
                break
        if not task.get("proof"):
            raise RuntimeError_(
                "The engine's Proof Pass has not been recorded for this task; acceptance needs the verified revision."
            )
        proof_problems = TASKX.proof_current_problems(task)
        if proof_problems:
            raise RuntimeError_("Acceptance refused: " + "; ".join(proof_problems))
        proof_record = PROOF.get_receipt(state, str((task.get("proof") or {}).get("proof_id", "")))
        if proof_record is None:
            raise RuntimeError_(
                "Acceptance refused: the task names a proof receipt that is not in the run's durable receipt store"
            )
        if str(proof_record.get("task_id", "")) and str(proof_record.get("task_id")) != str(task.get("task_id", "")):
            raise RuntimeError_("Acceptance refused: the proof receipt belongs to another task")
        receipt_problems = PROOF.receipt_problems(proof_record)
        if receipt_problems:
            # The store is append-only, but the run state is a file an operator
            # (or a corrupted write) can edit. Existence and task identity are
            # not integrity: the digest has to bind the receipt's contents at
            # the moment acceptance is recorded, or a tampered verdict is proof.
            raise RuntimeError_(
                "Acceptance refused: the proof receipt is malformed or no longer matches its digest: "
                + "; ".join(receipt_problems)
            )
        stale = TASKX.validation_current_problems(
            task,
            current_fingerprint=TRANSPORT.current_implementation_fingerprint(state),
        )
        if stale:
            raise RuntimeError_(
                "Acceptance refused: the implementation no longer matches the validated revision: "
                + "; ".join(stale)
            )
        review_required = TASKX.review_is_required(plan)
        if review_required:
            review_problems = TASKX.review_current_problems(task, required=True)
            if review_problems:
                raise RuntimeError_(
                    "This task's policy requires a current independent review and none has passed: "
                    + "; ".join(review_problems)
                )
        review = dict(task.get("review") or {})
        lifecycle = STATEMACHINE.lifecycle_of(state)
        if review_required:
            # The reviewed lifecycle carries the human decision, exactly like the
            # S4B boundary: a validated worker cannot jump to accepted, because
            # that hop is how review gets skipped.
            STATEMACHINE.apply_transition(
                state,
                CONTRACTS.TransitionRequest(
                    kind="worker-lifecycle",
                    to=str(STATEMACHINE.accepted if outcome == "accepted" else STATEMACHINE.rejected),
                    reason=f"The human operator {identity} recorded the acceptance decision after review.",
                    evidence=(str((task.get("proof") or {}).get("proof_id", "")), str(getattr(args, "reason", "") or "")),
                    fields={
                        "acceptance_state": "ACCEPTED" if outcome == "accepted" else "REJECTED",
                        "acceptance_evidence": str((task.get("proof") or {}).get("proof_id", "")),
                    },
                    actor=identity,
                    operation="task-accept",
                ),
                permitted=True,
            )
        else:
            # The plan required no review boundary for this task. The worker
            # lifecycle stays validated (the engine never mints a review), and
            # the human decision is recorded on its own terms in the task record
            # and the notes, never as a lifecycle state the table does not allow.
            state.setdefault("notes", []).append({
                "recorded_at": now(),
                "kind": "recovery" if outcome == "rejected" else "decision",
                "summary": (
                    f"Human {identity} recorded {outcome} for the review-free task {entry['id']} "
                    f"after its Proof Pass."
                ),
                "evidence_state": "verified",
                "approval_effect": (
                    "this record is the task's G3 acceptance decision; it grants nothing else "
                    "and consumes no approval"
                ),
            })
        accept_operation = TASKX.begin_operation(
            task, kind="accept", attempt_id=str(attempt.get("attempt_id", "")),
            detail=f"human {outcome} decision by {identity}",
        )
        write_state(run_root, state)
        TASKX.record_acceptance(
            task, outcome=outcome, identity=identity,
            reason=str(getattr(args, "reason", "") or ""),
        )
        TASKX.complete_operation(
            task, str(accept_operation["operation_id"]),
            detail=f"human acceptance recorded: {outcome}",
            evidence=[str((task.get("proof") or {}).get("proof_id", ""))],
        )
        _memory_settle(run_root, state)
        emit_event(
            run_root,
            "task_accepted" if outcome == "accepted" else "task_rejected",
            state=state, task_id=entry["id"], stage="T1",
            identity=identity,
            proof_id=str((task.get("proof") or {}).get("proof_id", "")),
            acceptance_state=str((task.get("proof") or {}).get("acceptance_state", "")),
            review_outcome=str(review.get("outcome", "")),
        )
        # Project the settled attempts into versioned measurement rows now that
        # the human decision exists. A completed attempt without this decision
        # would remain completed-but-not-accepted, which is exactly the
        # distinction the report must preserve.
        ENGINE_API.record_task_measurements(state, task_id=str(task.get("task_id", "")))
        state["updated_at"] = now()
        state["evidence_state"] = f"human acceptance recorded: {outcome} by {identity}"
        state["next"] = (
            "Complete. The verified task was accepted by the human."
            if outcome == "accepted" else
            "The human rejected the result; inspect the recorded reason and decide repair or abandonment."
        )
        write_state(run_root, state)
    append_log(
        run_root,
        f"Task {outcome}",
        "Acceptance is a human decision; the engine records it and never grants it.",
        f"{identity}: {outcome} ({str(getattr(args, 'reason', '') or 'no reason recorded')})",
        [str(entry.get("path", ""))],
        f"Proof: {(task.get('proof') or {}).get('proof_id', 'none')}; review: {review.get('outcome', 'not required')}.",
        state["next"],
    )
    print(f"Recorded: {outcome} by {identity}.")
    print(f"Next: {state['next']}")
    return 0


def task_report(state: dict, *, task_id: str = "") -> dict:
    """The durable resume view for one task (or the current one), from records only."""
    task = TASKX.find_task(state, task_id) if task_id else TASKX.current_task(state)
    if task is None:
        return {"status": "no-task", "tasks": len(TASKX.task_records(state))}
    plan = {}
    for candidate in reversed(state.get("task_plans") or []):
        if str(candidate.get("plan_id")) == str(task.get("plan_id")):
            plan = candidate
            break
    review_required = TASKX.review_is_required(plan)
    project = Path(str(state.get("project", "")))
    current_head = str(TRANSPORT.project_git_snapshot(project).get("head", "")) if project.is_dir() else ""
    current_fingerprint = (
        TRANSPORT.current_implementation_fingerprint(state) if project.is_dir() else ""
    )
    baseline_head = str((task.get("baseline") or {}).get("head", ""))
    latest_attempt = TASKX.latest_attempt(task)
    validation_freshness = TASKX.validation_current_problems(
        task, current_fingerprint=current_fingerprint
    )
    status_value = TASKX.task_status_value(
        task, review_required=review_required, evidence_current=not validation_freshness,
    )
    review_blockers = TASKX.review_current_problems(task, required=review_required)
    recovery = TASKX.recovery_view(
        task,
        review_required=review_required,
        current_head=current_head,
        current_fingerprint=current_fingerprint,
        open_executions=EXECUTION.open_executions(state),
    )
    selected_worker = {}
    if state.get("adapter_selections"):
        selection = state["adapter_selections"][-1]
        selected_worker = {
            "adapter": str((selection.get("chosen") or {}).get("id", "")),
            "kind": str((selection.get("chosen") or {}).get("kind", "")),
            "reason": str(selection.get("reason", "")),
            "selection_id": str(selection.get("selection_id", "")),
            "preflight": dict(latest_attempt.get("preflight") or {}),
        }
    current_operation = {}
    operation_id = str(task.get("current_operation", ""))
    for row in reversed(task.get("operations") or ()):
        if str(row.get("operation_id", "")) == operation_id:
            current_operation = dict(row)
            break
    attempt_rows = []
    for attempt in task.get("attempts") or ():
        validation = dict(attempt.get("validation") or {})
        attempt_rows.append({
            "packet_id": str(attempt.get("packet_id", "")),
            "attempt": attempt.get("attempt", 1),
            "state": str(attempt.get("state", "")),
            "adapter": str(attempt.get("adapter", "")),
            "return_status": str((attempt.get("return") or {}).get("status", "")),
            "validation_status": str(validation.get("status", "")),
            "failure_kind": str(validation.get("failure_kind", "")),
            "retryable": bool(validation.get("retryable")),
        })
    open_executions = [
        {
            "execution_id": str(item.get("execution_id", "")),
            "role": str(item.get("role", "")),
            "state": str(item.get("state", "")),
            "task_id": str(item.get("task_id", "")),
        }
        for item in EXECUTION.open_executions(state)
        if str(item.get("task_id", "")) in {str(row.get("packet_id", "")) for row in task.get("attempts") or ()}
    ]
    skills = [
        {
            "id": str(item.get("id", "")),
            "state": str(item.get("state", "")),
            "mechanism": str(item.get("mechanism", "")),
            "mandatory": bool(item.get("mandatory")),
        }
        for item in task.get("skills") or ()
    ]
    return {
        "task_id": str(task.get("task_id", "")),
        "plan_id": str(task.get("plan_id", "")),
        "objective": str(task.get("objective", "")),
        "intent": str(task.get("intent", "")),
        "execution_path": str(task.get("execution_path", "")),
        "status": status_value,
        "review_required": review_required,
        "attempts": attempt_rows,
        "open_executions": open_executions,
        "skills": skills,
        "skills_unmet": [item["id"] for item in skills if item["state"] == "unmet"],
        "review": dict(task.get("review") or {}),
        "rendered": {
            "required": bool((task.get("rendered") or {}).get("required")),
            "status": str((task.get("rendered") or {}).get("status", "")),
            "blocked_reason": str((task.get("rendered") or {}).get("blocked_reason", "")),
            "evidence_sets": list((task.get("rendered") or {}).get("evidence_sets") or []),
            "interaction": bool((task.get("rendered") or {}).get("interaction")),
        },
        "proof": dict(task.get("proof") or {}),
        "acceptance": dict(task.get("acceptance") or {}),
        "baseline_head": baseline_head,
        "current_head": current_head,
        "revision_drift": bool(baseline_head and current_head and baseline_head != current_head),
        "current_attempt": {
            "attempt_id": str(latest_attempt.get("attempt_id", "")),
            "packet_id": str(latest_attempt.get("packet_id", "")),
            "attempt": latest_attempt.get("attempt", 1),
            "state": str(latest_attempt.get("state", "")),
            "repair_kind": str(latest_attempt.get("repair_kind", "")),
            "parent_attempt_id": str(latest_attempt.get("parent_attempt_id", "")),
        },
        "selected_worker": selected_worker,
        "current_operation": current_operation,
        "last_validation": {
            "status": str((latest_attempt.get("validation") or {}).get("status", "")),
            "failure_kind": str((latest_attempt.get("validation") or {}).get("failure_kind", "")),
            "path": str((latest_attempt.get("validation") or {}).get("path", "")),
            "validated_revision": dict((latest_attempt.get("validation") or {}).get("validated_revision") or {}),
            "fresh": not validation_freshness,
            "problems": validation_freshness,
        },
        "review_findings": list((task.get("review") or {}).get("findings") or []),
        "review_blockers": review_blockers,
        "review_corrections": int(task.get("review_corrections", TASKX.review_correction_count(task)) or 0),
        "review_correction_limit": int(task.get("review_correction_limit", TASKX.MAX_REVIEW_CORRECTIONS) or 0),
        "evidence_freshness": "current" if not validation_freshness else "stale-or-unproven",
        "gates": {
            "ahead": list(((plan.get("approvals") or {}).get("gates_ahead") or [])),
            "human_acceptance_pending": status_value in ("verified",),
            "human_acceptance_recorded": str((task.get("acceptance") or {}).get("outcome", "")),
            "human_decision_required": bool(recovery.get("required_human_action")),
            "approvals_recorded": len(state.get("approvals") or ()),
        },
        "recovery": recovery,
        "continuation": TASKX.continuation_point(task, review_required=review_required),
    }


def task_recover_command(args: argparse.Namespace) -> int:
    """Report the durable recovery view for a T1 task, or resume a safe continuation.

    Without ``--apply`` this is read-only and never guesses that a worker
    finished. With ``--apply`` it marks the interrupted operation truthfully and
    delegates to the same ``task-run`` lifecycle the ordinary resume uses; it
    never invents a result, never consumes an approval, and never duplicates an
    attempt. When the next step needs a human decision, it stops and names it.
    """
    run_root, state = resolve_and_load(args)
    entry, _packet = current_packet(state, allow_project_drift=True)
    if entry["stage"] != "T1":
        raise RuntimeError_("task-recover reports the T1 task lifecycle; the current boundary is " + str(entry["stage"]))
    report = task_report(state)
    recovery = dict(report.get("recovery") or {})
    if not getattr(args, "apply", False):
        if getattr(args, "json", False):
            print(json.dumps(recovery, indent=2, sort_keys=True, default=str))
        else:
            print("RECOVERY")
            print(f"Task:          {recovery.get('task_id')}")
            print(f"State:         {recovery.get('status')}")
            print(f"Attempt:       {recovery.get('current_attempt_id')} ({recovery.get('attempt_state')})")
            print(f"Last durable:  {(recovery.get('last_durable_operation') or {}).get('kind', 'none')}")
            interrupted = recovery.get("interrupted_operation") or {}
            print(f"Interrupted:   {interrupted.get('kind', 'none') if interrupted else 'none'}")
            print(f"Safe resume:   {recovery.get('safe_continuation')}")
            print(f"Revision:      {str((recovery.get('last_verified_revision') or {}).get('head', 'not recorded'))[:12]}")
            if recovery.get("required_human_action"):
                print(f"Needs you:     {recovery.get('required_human_action')}")
        return 0
    with run_state_lock(run_root, "task-recover"):
        state = load_state(run_root)
        entry, _packet = current_packet(state, allow_project_drift=True)
        task, attempt = _current_task_binding(state, entry)
        plan = TASKS.latest_plan(state)
        for candidate in reversed(state.get("task_plans") or []):
            if str(candidate.get("plan_id")) == str(task.get("plan_id")):
                plan = candidate
                break
        review_required = TASKX.review_is_required(plan)
        current_head = str(TRANSPORT.project_git_snapshot(Path(state["project"])).get("head", ""))
        recovery = TASKX.recovery_view(
            task,
            review_required=review_required,
            current_head=current_head,
            current_fingerprint=TRANSPORT.current_implementation_fingerprint(state),
            open_executions=EXECUTION.open_executions(state),
        )
        safe = str(recovery.get("safe_continuation", ""))
        if safe in ("wait-or-abandon-open", "resubmit-return") and not getattr(args, "abandon_open", False):
            print("Recovery stopped: " + str(recovery.get("required_human_action", "")))
            return 2
        if safe in ("stop-stale-evidence", "escalate"):
            print("Recovery stopped: " + str(recovery.get("required_human_action") or "the task cannot be resumed safely."))
            return 2
        if safe in ("none", "accept"):
            print("No automatic continuation is safe or needed. " + str(
                recovery.get("required_human_action") or "The human decision remains."
            ))
            return 0
        interrupted = dict(recovery.get("interrupted_operation") or {})
        if interrupted:
            TASKX.fail_operation(
                task, str(interrupted.get("operation_id", "")),
                detail="recovery recorded that this operation was interrupted; its effect is re-established from evidence",
                state_value="interrupted",
            )
            write_state(run_root, state)
        emit_event(
            run_root, "task_recovered", state=state, task_id=str(task.get("task_id", "")), stage="T1",
            safe_continuation=safe, interrupted=str(interrupted.get("kind", "")),
        )
        write_state(run_root, state)
    print(f"Recovery resuming: {safe}")
    if getattr(args, "escalate", False) and not str(getattr(args, "worker_role", "") or ""):
        order = list(TRANSPORT.WORKER_ROLES)
        current = str(worker_state(state).get("worker_role", "bulk")).strip() or "bulk"
        index = order.index(current) if current in order else 0
        setattr(args, "worker_role", order[min(index + 1, len(order) - 1)])
    return task_run_command(args)


def task_status_command(args: argparse.Namespace) -> int:
    """The task briefing: what happened, what is pending, and the safe continuation point."""
    run_root, state = resolve_and_load(args)
    entry, _packet = current_packet(state, allow_project_drift=True)
    if entry["stage"] != "T1":
        raise RuntimeError_(
            "The task briefing belongs to a T1 task boundary; this run's current boundary is "
            + str(entry["stage"])
            + ". Use `status` for the creative-project view."
        )
    task_id = str(getattr(args, "task", "") or "")
    report = task_report(state, task_id=task_id)
    payload = {
        "run_id": str(state.get("run_id", "")),
        "project": str(state.get("project", "")),
        "mode": str(state.get("mode", "project")),
        "task": report,
        "tasks_recorded": len(TASKX.task_records(state)),
        "updated_at": str(state.get("updated_at", "")),
    }
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, sort_keys=True, default=str))
        return 0
    if report.get("status") == "no-task":
        print("This run records no bounded task yet.")
        return 0
    print("TASK")
    print(f"Request:      {report['objective'][:160]}")
    print(f"Task:         {report['task_id']}")
    print(f"State:        {report['status']}")
    worker = dict(report.get("selected_worker") or {})
    if worker.get("adapter"):
        print(f"Worker:       {worker.get('adapter')} ({worker.get('kind', 'unknown')})")
        if worker.get("reason"):
            print(f"Why:          {str(worker.get('reason'))[:180]}")
    operation = dict(report.get("current_operation") or {})
    if operation:
        print(f"Operation:    {operation.get('kind')} / {operation.get('state')}")
    if report["attempts"]:
        print("Attempts:")
        for row in report["attempts"]:
            detail = row["validation_status"] or row["return_status"] or row["state"]
            adapter = row["adapter"] or "not yet selected"
            print(f"  - attempt {row['attempt']} ({adapter}): {row['state']} / {detail}")
    if report["open_executions"]:
        print("Open executions: " + "; ".join(
            f"{item['role']} {item['state']}" for item in report["open_executions"]
        ) + " (recover or abandon deliberately)")
    if report["skills"]:
        counts: dict[str, list[str]] = {}
        for item in report["skills"]:
            counts.setdefault(item["state"], []).append(item["id"])
        print("Methods: " + "; ".join(
            f"{state_name} {', '.join(ids)}" for state_name, ids in sorted(counts.items())
        ))
    if report["review"]:
        print(f"Review:       {report['review'].get('outcome')} ({report['review'].get('reviewer_identity', '')})")
    rendered = dict(report.get("rendered") or {})
    if rendered.get("required"):
        detail = rendered.get("status", "required")
        if rendered.get("status") == "captured":
            detail += f" ({len(rendered.get('evidence_sets') or [])} evidence set(s))"
        elif rendered.get("blocked_reason"):
            detail += " — " + str(rendered.get("blocked_reason"))[:160]
        print(f"Rendered:     {detail}")
    if report["proof"]:
        print(f"Proof:        {report['proof'].get('proof_id')} / {report['proof'].get('acceptance_state')}")
    if report["acceptance"]:
        print(f"Acceptance:   {report['acceptance'].get('outcome')} by {report['acceptance'].get('identity')}")
    if report["revision_drift"]:
        print("Note:         the repository HEAD moved since this task's baseline; a stale return will be refused.")
    print(f"Evidence:     {report.get('evidence_freshness')} (validation: {report['last_validation'].get('status') or 'none'})")
    if report.get("review_corrections"):
        print(
            f"Corrections:  {report.get('review_corrections')}/{report.get('review_correction_limit')} "
            "review-directed"
        )
    recovery = dict(report.get("recovery") or {})
    if recovery.get("interrupted_operation"):
        print(f"Recovery:     interrupted {recovery['interrupted_operation'].get('kind')} operation")
    if recovery.get("safe_continuation") and recovery.get("safe_continuation") != "none":
        print(f"Safe resume:  {recovery.get('safe_continuation')}")
    if recovery.get("required_human_action"):
        print(f"Needs you:    {recovery.get('required_human_action')[:220]}")
    gates = [item for item in report["gates"]["ahead"]]
    if gates:
        print(f"Gates ahead:  {', '.join(gates)} (none granted by this run)")
    print(f"Next:         {report['continuation']}")
    return 0


def task_run_command(args: argparse.Namespace) -> int:
    """Drive a prepared T1 task through worker execution and the engine's lifecycle.

    The loop is bounded by the task's own repair limit: run the prepared attempt,
    ingest the return, validate independently, and — while a retryable failure
    remains inside the budget — prepare and run exactly one linked repair at a
    time. Nothing loops forever, nothing repeats an identical strategy after a
    strategy-changing failure, and no result is ever fabricated when a worker
    cannot run.
    """
    run_root, _state = resolve_and_load(args)
    state = load_state(run_root)
    entry, packet = current_packet(state, allow_project_drift=True)
    if entry["stage"] != "T1":
        # A creative run whose current boundary is not a task: fall back to the
        # existing continuation machinery rather than pretending it is a task.
        raise RuntimeError_("task-run drives a T1 task boundary; the current boundary is " + str(entry["stage"]))
    task, attempt = _current_task_binding(state, entry)
    attempt = _resolve_interrupted_attempt(
        state, task, entry, attempt, abandon_open=bool(getattr(args, "abandon_open", False)),
    )
    if str(attempt.get("state")) == "running":
        return_target = structured_return_target(packet)
        recorded_return = packet / "evidence" / "return-handoff.md"
        if (return_target is not None and return_target.is_file()) or recorded_return.is_file():
            # The worker or the runtime wrote its return before the interruption;
            # continuing is safe because the evidence is read, not invented.
            return _task_run_continue(run_root, args, attempts_run=int(getattr(args, "_attempts_run", 0) or 0))
        raise RuntimeError_(
            "An attempt execution is open. If the worker is gone, say so deliberately with "
            "`ariadne.py task-run --abandon-open` (the execution is abandoned as a truthful "
            "failure and the attempt is recorded as interrupted)."
        )
    if str(attempt.get("state")) in ("returned", "validated", "failed"):
        return _task_run_continue(run_root, args, attempts_run=int(getattr(args, "_attempts_run", 0) or 0))
    if str(attempt.get("state")) != "prepared":
        raise RuntimeError_(f"task-run cannot continue from attempt state {attempt.get('state')}")

    attempts_run = int(getattr(args, "_attempts_run", 0) or 0)
    max_attempts = max(1, int(getattr(args, "max_attempts", 3) or 3))
    while True:
        attempts_run += 1
        with run_state_lock(run_root, "task-run-start"):
            state = load_state(run_root)
            entry, packet = current_packet(state, allow_project_drift=True)
            task, attempt = _current_task_binding(state, entry)
            if str(attempt.get("state")) != "prepared":
                break
            adapter, selection, _registry = adapter_for_task(state, task, args)
            manifest = json.loads(read(packet / TRANSPORT.MANIFEST_NAME))
            execution_record, execution_problems = execution_for_task(
                state, task_id=entry["id"], role="implementer",
                adapter=f"task-worker:{adapter.get('id')}",
                invocation=" ".join([str(adapter.get("command", "")), *[str(item) for item in adapter.get("argv") or ()]]).strip(),
                requested={
                    "provider": str(adapter.get("id", "")),
                    "worker_role": str((manifest.get("worker") or {}).get("role", "bulk")),
                },
                packet=packet,
                reason=f"engine-launched worker attempt {attempt.get('attempt')} for {entry['id']}",
                reuse=False,
            )
            if execution_problems or execution_record is None:
                raise RuntimeError_("Worker execution rejected: " + "; ".join(execution_problems or ["no identity"]))
            preflight = _record_task_preflight(
                state, task, attempt, adapter=adapter, selection_record=selection,
            )
            emit_event(
                run_root, "task_worker_selected", state=state, task_id=entry["id"], stage="T1",
                adapter=str(adapter.get("id", "")), kind=str(adapter.get("kind", "")),
                status=str(preflight.get("status", "")),
                reason=str(selection.get("reason", "")),
            )
            TASKX.start_attempt(
                task,
                packet_id=entry["id"],
                adapter=str(adapter.get("id", "")),
                execution_id=str(execution_record["execution_id"]),
                baseline=manifest.get("project_baseline"),
            )
            emit_event(
                run_root, "execution_started", state=state, task_id=entry["id"], stage="T1",
                execution=str(execution_record["execution_id"]), role="implementer",
                adapter=str(adapter.get("id", "")),
            )
            append_worker_telemetry(
                run_root, "worker-launched",
                task_id=entry["id"],
                worker_role=str((manifest.get("worker") or {}).get("role", "bulk")),
                provider=str(adapter.get("id", "")),
                model="harness-owned",
                attempt=int(attempt.get("attempt", 1) or 1),
                failure_reason="none",
            )
            write_state(run_root, state)
            execute_operation_id = ""
            if str(adapter.get("kind")) == TASKX.CLI_HARNESS:
                execute_operation = TASKX.begin_operation(
                    task, kind="execute", attempt_id=str(attempt.get("attempt_id", "")),
                    detail=f"{adapter.get('id')} worker execution attempt {attempt.get('attempt')}",
                )
                execute_operation_id = str(execute_operation["operation_id"])
                write_state(run_root, state)
        if str(adapter.get("kind")) in (TASKX.HOST_SESSION, TASKX.MANUAL):
            print(f"The attempt is bound to the {adapter.get('title')} worker.")
            print(f"Packet: {packet / TRANSPORT.PACKET_NAME}")
            print(f"Task: {entry['id']}")
            print("Perform the packet in that session, then record the return:")
            print(f"  python scripts/ariadne.py task-return --input <return file> --adapter {adapter.get('id')}")
            print("Ariadne then validates the result itself; the return is never acceptance.")
            return 0

        project = Path(state["project"])
        prompt = worker_prompt_for(packet, project)
        timeout = min(max(int(getattr(args, "timeout", 1800) or 1800), 30), 7200)
        print(f"Running {adapter.get('title')} on attempt {attempt.get('attempt')} (bounded by {timeout}s)...")
        result = invoke_cli_adapter(adapter, prompt, project, timeout)
        transcript = packet / "evidence" / "transcript.md"
        if result["stdout"] and not transcript.exists():
            transcript.write_text(str(result["stdout"]), encoding="utf-8")
        if result["stderr"] and not (packet / "evidence" / "stderr.log").exists():
            (packet / "evidence" / "stderr.log").write_text(str(result["stderr"]), encoding="utf-8")
        with run_state_lock(run_root, "task-run-ingest"):
            state = load_state(run_root)
            entry, packet = current_packet(state, allow_project_drift=True)
            task, attempt = _current_task_binding(state, entry)
            return_status = ""
            return_target = structured_return_target(packet)
            target_text = ""
            if return_target is not None and return_target.is_file():
                target_text = read(return_target)
                if return_target.is_file():
                    target_text = extract_return_block(target_text) or target_text
            stdout_block = extract_return_block(result["stdout"])
            chosen_text = target_text or stdout_block
            if execute_operation_id:
                if result["error"] or not chosen_text:
                    TASKX.fail_operation(
                        task, execute_operation_id,
                        detail=str(result["error"] or "the worker produced no marked return handoff"),
                        evidence=[str(transcript)] if transcript.exists() else [],
                    )
                else:
                    TASKX.complete_operation(
                        task, execute_operation_id,
                        detail=f"worker exited {result['returncode']} and produced a return handoff",
                        evidence=[str(transcript), str(return_target)] if return_target else [str(transcript)],
                    )
            if result["error"] or (result["returncode"] != 0 and not chosen_text):
                source = "validation-timeout" if result["returncode"] == 124 else (
                    "runtime-unavailable" if result["returncode"] == 127 else "provider-unavailable"
                )
                record_task_worker_failure(
                    state, task, entry, attempt,
                    source=source,
                    detail=str(result["error"] or f"the worker exited {result['returncode']} without a return handoff"),
                    evidence=[str(transcript)] if transcript.exists() else [str(adapter.get("id", ""))],
                    execution_id=str(attempt.get("execution_id", "")),
                )
                write_state(run_root, state)
                return 2
            if not chosen_text:
                record_task_worker_failure(
                    state, task, entry, attempt,
                    source="worker-blocked",
                    detail="the worker exited without a marked return handoff; nothing can be ingested",
                    evidence=[str(transcript)] if transcript.exists() else [str(adapter.get("id", ""))],
                    execution_id=str(attempt.get("execution_id", "")),
                )
                write_state(run_root, state)
                print("The worker produced no return handoff; the failure is recorded.")
                return 2
            ingest_operation = TASKX.begin_operation(
                task, kind="ingest-return", attempt_id=str(attempt.get("attempt_id", "")),
                detail=f"ingest return for {entry['id']}",
            )
            write_state(run_root, state)
            ingest_task_return(
                run_root, state, entry, packet, chosen_text,
                source_label=str(return_target) if target_text else str(transcript),
                adapter_id=str(adapter.get("id", "")),
            )
            TASKX.complete_operation(
                task, str(ingest_operation["operation_id"]),
                detail="structured return recorded",
                evidence=[str(packet / "evidence" / "return-handoff.md")],
            )
            summary = run_task_validation(
                run_root, state, entry, packet,
                timeout=int(getattr(args, "validate_timeout", 120) or 120),
            )
            write_state(run_root, state)
        if summary["status"] == "passed":
            break
        if not summary["retryable"] or not getattr(args, "auto", True) or attempts_run >= max_attempts:
            print("Stopping: " + ("the repair budget or the attempt cap is reached" if summary["retryable"] else "the failure does not enter routine repair"))
            return 2
        with run_state_lock(run_root, "task-repair"):
            state = load_state(run_root)
            entry, output, task = prepare_repair_attempt(run_root, state, args=args)
            write_state(run_root, state)
        print(f"Prepared bounded repair attempt {len(task.get('attempts') or [])} at {output}.")
    return _task_run_continue(run_root, args, attempts_run=attempts_run)


def _task_run_continue(run_root: Path, args: argparse.Namespace, attempts_run: int = 0) -> int:
    """Continue from wherever the current task actually stands. Host-facing."""
    code = 0
    next_action = ""
    with run_state_lock(run_root, "task-continue"):
        state = load_state(run_root)
        entry, packet = current_packet(state, allow_project_drift=True)
        task, attempt = _current_task_binding(state, entry)
        attempt = _resolve_interrupted_attempt(
            state, task, entry, attempt, abandon_open=bool(getattr(args, "abandon_open", False)),
        )
        plan = TASKS.latest_plan(state)
        for candidate in reversed(state.get("task_plans") or []):
            if str(candidate.get("plan_id")) == str(task.get("plan_id")):
                plan = candidate
                break
        review_required = TASKX.review_is_required(plan)
        if str(attempt.get("state")) == "running":
            validation_file = packet / "evidence" / "validation.json"
            if validation_file.is_file():
                try:
                    run_task_validation(
                        run_root, state, entry, packet,
                        timeout=int(getattr(args, "validate_timeout", 120) or 120),
                    )
                except RuntimeError_ as exc:
                    print(str(exc))
                    write_state(run_root, state)
                    return 2
                attempts_run += 1
            else:
                return_target = structured_return_target(packet)
                recorded_return = packet / "evidence" / "return-handoff.md"
                target_path = (
                    return_target if return_target is not None and return_target.is_file()
                    else recorded_return if recorded_return.is_file() else None
                )
                if target_path is not None:
                    text = extract_return_block(read(target_path)) or read(target_path)
                    try:
                        ingest_task_return(
                            run_root, state, entry, packet, text,
                            source_label=str(target_path), adapter_id=str(attempt.get("adapter", "")),
                            allow_existing_evidence=bool(recorded_return.is_file()),
                        )
                    except RuntimeError_ as exc:
                        print(str(exc))
                        write_state(run_root, state)
                        return 2
                    attempts_run += 1
                    run_task_validation(
                        run_root, state, entry, packet,
                        timeout=int(getattr(args, "validate_timeout", 120) or 120),
                    )
                else:
                    print("The prepared attempt has not returned yet.")
                    print(f"Next: {TASKX.continuation_point(task, review_required=review_required)}")
                    return 0
        code, next_action = task_run_progress(state, run_root, args, attempts_run + 1)
        write_state(run_root, state)
    if code == 1:
        # A linked repair attempt was prepared; run it now, bounded. The lock is
        # released first, because the run itself takes it again.
        attempts_run += 1
        max_attempts = max(1, int(getattr(args, "max_attempts", 3) or 3))
        if attempts_run < max_attempts:
            setattr(args, "_attempts_run", attempts_run)
            return task_run_command(args)
        print("Stopping: the attempt cap is reached.")
        return 2
    if next_action:
        print(f"Next: {next_action}")
    return code


def task_advance(run_root: Path, state: dict, args: argparse.Namespace) -> int:
    """The host-driven continuation for a T1 boundary, used by ``advance``.

    It does the engine's next permitted action without launching a worker:
    ingest a structured return that is already on disk, validate it, prepare a
    review request or a bounded repair, run Proof Pass, and otherwise report the
    exact next action. It never invents a worker run.
    """
    entry, packet = current_packet(state, allow_project_drift=True)
    if entry["stage"] != "T1":
        return 2
    task, attempt = _current_task_binding(state, entry)
    plan = TASKS.latest_plan(state)
    for candidate in reversed(state.get("task_plans") or []):
        if str(candidate.get("plan_id")) == str(task.get("plan_id")):
            plan = candidate
            break
    review_required = TASKX.review_is_required(plan)
    status_value = TASKX.task_status_value(task, review_required=review_required)
    if status_value in ("accepted", "rejected"):
        print(TASKX.continuation_point(task, review_required=review_required))
        return 0
    if str(attempt.get("state")) == "running":
        return _task_run_continue(run_root, args)
    if str(attempt.get("state")) == "returned":
        with run_state_lock(run_root, "task-advance"):
            state = load_state(run_root)
            entry2, packet2 = current_packet(state, allow_project_drift=True)
            summary = run_task_validation(
                run_root, state, entry2, packet2,
                timeout=int(getattr(args, "validate_timeout", 120) or 120),
            )
            write_state(run_root, state)
        state = load_state(run_root)
        entry, packet = current_packet(state, allow_project_drift=True)
        task, attempt = _current_task_binding(state, entry)
    if str(attempt.get("state")) == "failed":
        validation = dict(attempt.get("validation") or {})
        if validation.get("retryable"):
            print("The attempt failed validation; preparing one bounded repair.")
            return task_repair_command(args)
        print("The attempt is blocked or out of budget; inspect the recorded failure and escalate deliberately.")
        return 2
    if str(attempt.get("state")) == "validated":
        rendered = dict(plan.get("rendered_acceptance") or {})
        if rendered.get("required"):
            task_revision = str(EXECUTION.task_revision(state, packet).get("revision_hash", ""))
            try:
                current_digest = RENDEREDC.source.render_source_digest(Path(state["project"]))
            except Exception:  # noqa: BLE001 - an unreadable source is an unsatisfied capture
                current_digest = ""
            if not TASKX.rendered_satisfied(task, revision_hash=task_revision, source_digest=current_digest):
                if rendered_failure_repairable(task):
                    entry_new, output, _task_record = prepare_repair_attempt(run_root, state, args=args)
                    print(
                        "Next: the required rendered acceptance failed on this revision; bounded repair "
                        f"attempt {entry_new['id']} is prepared ({output})."
                    )
                    return 0
                print(
                    "Next: this task requires browser-rendered acceptance evidence for this revision; "
                    "capture it with `ariadne.py task-render`."
                )
                return 0
        review = dict(task.get("review") or {})
        if review_required and TASKX.review_belongs_to(task, review, attempt) and str(review.get("outcome", "")) == "failed":
            problems = TASKX.corrective_attempt_problems(task, attempt, repair_kind="review")
            if problems:
                print("The review requires correction but it cannot be prepared: " + "; ".join(problems))
                return 2
            entry_new, output, _task_record = prepare_repair_attempt(
                run_root, state, args=args,
                reason=f"review {review.get('review_id', '')} directed a correction",
            )
            print(
                "Next: the independent review found a defect; review-directed correction "
                f"attempt {entry_new['id']} is prepared ({output})."
            )
            return 0
        if review_required and not TASKX.review_is_current(task):
            prepare_task_review_request(run_root, state, entry, packet, task)
            print("Next: run the independent review in a fresh session, then record it with `ariadne.py task-review --input <file> --identity <reviewer>`.")
            return 0
        code, next_action = _run_task_proof(run_root, state, entry, packet, task)
        state["updated_at"] = now()
        write_state(run_root, state)
        print(f"Next: {next_action}")
        return code
    if str(attempt.get("state")) == "prepared":
        print(f"Next: {TASKX.continuation_point(task, review_required=review_required)}")
        return 0
    print(f"Next: {TASKX.continuation_point(task, review_required=review_required)}")
    return 0
