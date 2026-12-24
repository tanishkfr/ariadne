# scripts/ariadne.py, part 'task_execution': workers, their returns, validation, repair and rendering.
# Not a module: ariadne.py runs it in its own globals, so names resolve across parts.
from __future__ import annotations


# =================================================================== T1 execution
# Ariadne 2.3B: the runtime half of the universal task lifecycle. Everything in
# this section drives one prepared T1 packet through worker selection and
# preflight, authorized execution, return ingestion, independent validation,
# bounded repair, independent review, Proof Pass and human acceptance. The
# engine (task_execution.py) owns the orchestration rules; this runtime owns
# transport, execution identities and persistence, and never keeps a second
# copy of a rule the engine already states.


def _current_task_binding(state: dict, entry: dict) -> tuple[dict, dict]:
    """The task record and prepared attempt the current packet belongs to."""
    manifest = json.loads(read(Path(entry["path"]) / TRANSPORT.MANIFEST_NAME))
    worker_manifest = manifest.get("worker") or {}
    task = TASKX.find_task_for_packet(state, str(worker_manifest.get("task_id", "")))
    if task is None:
        raise RuntimeError_(
            "This packet does not belong to a recorded task; refusing to act on an unattributed boundary."
        )
    attempt = TASKX.attempt_for(task, entry["id"])
    if attempt is None:
        raise RuntimeError_(
            f"No prepared attempt records packet {entry['id']}; the packet is not part of this task's chain."
        )
    scope_problems = TASKX.attempt_scope_problems(task, attempt)
    if scope_problems:
        raise RuntimeError_(
            "The recorded authorization no longer matches this task's declared scope; refusing to act on a "
            "widened correction: " + "; ".join(scope_problems)
        )
    return task, attempt


@contextlib.contextmanager
def task_operation(
    run_root: Path,
    state: dict,
    task: dict,
    kind: str,
    *,
    attempt: Mapping | None = None,
    detail: str = "",
    persist: bool = True,
):
    """Record one durable operation around its side effect.

    The started record is persisted before the side effect, so a process that
    dies mid-operation leaves a recoverable trace. Completion is recorded only
    after the operation returns; a raised error records a failed operation and
    re-raises, never a success. Callers remain responsible for their own state
    writes, so this adds no second persistence path.
    """
    row = TASKX.begin_operation(
        task,
        kind=kind,
        attempt_id=str((attempt or TASKX.latest_attempt(task)).get("attempt_id", "")),
        detail=detail,
    )
    if persist:
        write_state(run_root, state)
    try:
        yield row
    except Exception as error:  # noqa: BLE001 - the failure is recorded, never swallowed
        TASKX.fail_operation(
            task, str(row["operation_id"]), detail=f"{type(error).__name__}: {error}",
            state_value="failed",
        )
        if persist:
            write_state(run_root, state)
        raise
    else:
        TASKX.complete_operation(task, str(row["operation_id"]), detail=detail)
        if persist:
            write_state(run_root, state)


def _record_task_preflight(
    state: dict,
    task: dict,
    attempt: dict,
    *,
    adapter: Mapping,
    selection_record: Mapping,
) -> dict:
    """Record one adapter selection and preflight into task, attempt and registry."""
    required = list(TASKX.preflight_required_capabilities({}))
    declared = [str(item) for item in adapter.get("capabilities") or ()]
    missing = [item for item in required if item not in declared]
    status_value = "available" if not missing else "inadequate"
    record = {
        "recorded_at": now(),
        "adapter": str(adapter.get("id", "")),
        "kind": str(adapter.get("kind", "")),
        "required": required,
        "declared": declared,
        "missing": missing,
        "status": status_value,
        "selection": str(selection_record.get("selection_id", "")),
        "reason": str(selection_record.get("reason", "")),
    }
    attempt["preflight"] = record
    if str(adapter.get("kind")) == TASKX.CLI_HARNESS:
        probe = CAPABILITIES.ExecutableProbe(
            str(adapter.get("command", "")),
            capability_id="implementation",
            adapter=str(adapter.get("id", "")),
            family="worker",
        )
        CAPABILITIES.run_probe(
            state, probe,
            reason="task worker preflight: whether the declared CLI harness exists on PATH",
        )
    else:
        CAPABILITIES.declare(
            state,
            capability_id="implementation",
            adapter=str(adapter.get("id", "")),
            family="worker",
            available=True,
            reason="the caller declared this worker kind for the task; nothing executable was probed",
        )
    return record


def resolve_worker_adapter(args: argparse.Namespace) -> tuple[dict, dict]:
    """The adapter registry for this invocation, including a declared custom harness."""
    registry = TASKX.adapter_registry()
    command_line = str(getattr(args, "worker_command", "") or "").strip()
    if command_line:
        custom = TASKX.custom_adapter("custom", command_line)
        problems = TASKX.adapter_problems(custom)
        if problems:
            raise RuntimeError_("the declared worker command is not usable: " + "; ".join(problems))
        registry["custom"] = custom
    requested = str(getattr(args, "adapter", "") or "").strip()
    selection = TASKX.select_adapter(
        required=TASKX.preflight_required_capabilities({}),
        requested=requested,
        prior_failures=[],
        escalate=bool(getattr(args, "escalate", False)),
        registry=registry,
    )
    return registry, selection


def adapter_for_task(state: dict, task: dict, args: argparse.Namespace) -> tuple[dict, dict, dict]:
    """Select, preflight and record the worker adapter for the current attempt."""
    plan = TASKS.latest_plan(state)
    characterisation = plan.get("characterisation") or {}
    required = TASKX.preflight_required_capabilities(characterisation)
    prior_failures = [
        item for item in EXECUTION.failures(state)
        if str(item.get("task_id", "")) == str(task.get("task_id", ""))
    ]
    registry = TASKX.adapter_registry()
    command_line = str(getattr(args, "worker_command", "") or "").strip()
    requested = str(getattr(args, "adapter", "") or "").strip()
    if command_line:
        registry["custom"] = TASKX.custom_adapter("custom", command_line)
        # An explicit local command line is an explicit choice: use it.
        requested = requested or "custom"
    selection = TASKX.select_adapter(
        required=required,
        requested=requested,
        prior_failures=prior_failures,
        escalate=bool(getattr(args, "escalate", False)),
        registry=registry,
    )
    # 2.4B: model evidence is recorded in shadow, and may reorder an eligible
    # adapter only under an explicit apply_qualified setting plus a recorded
    # human promotion. An explicit adapter request is never overridden.
    routing_mode = str(EFFICIENCY.setting(state, "model_routing"))
    if routing_mode in ("shadow", "apply_qualified") and not requested and selection.get("status") == "selected":
        baseline_id = str((selection.get("chosen") or {}).get("id", ""))
        role = "strong-implementation" if getattr(args, "escalate", False) else "bulk-implementation"
        advice = MODEL_EVIDENCE.adapter_ranking(
            state,
            adapters=registry,
            required=required,
            task_family=str(task.get("intent", "") or "any"),
            role=role,
            baseline_adapter=baseline_id,
            failure_count=len(prior_failures),
        )
        selection["model_evidence"] = dict(advice)
        if routing_mode == "apply_qualified" and advice.get("apply"):
            selection = TASKX.select_adapter(
                required=required,
                requested=requested,
                prior_failures=prior_failures,
                escalate=bool(getattr(args, "escalate", False)),
                registry=registry,
                evidence_ranking=tuple(advice.get("ranking") or ()),
                evidence=dict(advice),
            )
    state.setdefault("adapter_selections", []).append(dict(selection))
    if len(state["adapter_selections"]) > 100:
        state["adapter_selections"] = state["adapter_selections"][-100:]
    if selection.get("status") != "selected":
        emit_event(
            state_event_root(state), "task_blocked", state=state, task_id=str(task.get("task_id", "")),
            stage="T1", reason=str(selection.get("reason", "")),
        )
        raise RuntimeError_(
            "No worker adapter can perform this task: " + str(selection.get("reason", "no capable adapter"))
        )
    chosen_id = str((selection.get("chosen") or {}).get("id", ""))
    adapter = dict(registry.get(chosen_id) or {})
    if not adapter:
        raise RuntimeError_(f"the selected worker adapter {chosen_id!r} is not in the registry")
    return adapter, selection, registry


def state_event_root(state: dict) -> Path:
    value = str(state.get("run_root", "") or "").strip()
    if value:
        return Path(value)
    project = Path(str(state.get("project", "")))
    return default_run_root(project)


def worker_prompt_for(packet: Path, project: Path) -> str:
    """The prompt a CLI harness receives: the bounded packet plus its transport notice."""
    packet_text = read(Path(packet) / TRANSPORT.PACKET_NAME)
    header = [
        "You are the implementation worker for one bounded Ariadne task.",
        f"Work inside the repository: {project}",
        "Follow the task contract in the packet exactly: stay inside the permitted scope, run the",
        "required validation commands, never push, deploy, or read or write secrets, and never claim",
        "a gate or an acceptance decision. When finished, fill the canonical return handoff and write",
        "the complete marked block (BEGIN ARIADNE RETURN HANDOFF ... END ARIADNE RETURN HANDOFF) to the",
        "RETURN TRANSPORT TARGET path named in the packet, including its 'Methods applied' section,",
        "and also print the same marked block in your final response. The **Status:** field must be",
        "exactly one of `complete`, `partial`, or `blocked`, with nothing else on that line.",
        "",
        "===== ARIADNE TASK PACKET =====",
    ]
    return "\n".join(header) + "\n" + packet_text


def terminate_process_tree(process: subprocess.Popen) -> None:
    """Terminate a harness and its descendants after a timeout or cancellation.

    A CLI harness often spawns its own node/python children. Killing only the
    direct process leaves those children editing the repository after Ariadne
    has already recorded the attempt as timed out; that is a real stale-write
    race. Windows is handled with ``taskkill /T`` and POSIX with a process group.
    """
    if process.poll() is not None:
        return
    if os.name == "nt":
        with contextlib.suppress(OSError):
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(process.pid)],
                capture_output=True, text=True, timeout=20,
            )
    else:
        with contextlib.suppress(OSError):
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    with contextlib.suppress(OSError):
        process.kill()
    with contextlib.suppress(Exception):
        process.wait(timeout=10)


def invoke_cli_adapter(adapter: Mapping, prompt: str, project: Path, timeout: int) -> dict:
    """Run one declared CLI harness with the packet on stdin. Bounded, no shell.

    The process is launched with its own process group so a timeout terminates
    the whole tree, not only the wrapper. A timeout is recorded as ``124`` and
    never as a result; a nonzero exit without a return handoff is classified by
    the caller.
    """
    command = shutil.which(str(adapter.get("command", ""))) or str(adapter.get("command", ""))
    argv = [command, *[str(item) for item in adapter.get("argv") or ()]]
    started = time.monotonic()
    error = ""
    stdout = ""
    stderr = ""
    popen_options: dict = {}
    if os.name == "nt":
        popen_options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        popen_options["start_new_session"] = True
    try:
        process = subprocess.Popen(
            argv, cwd=str(project), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
            shell=False, **popen_options,
        )
        try:
            stdout, stderr = process.communicate(input=prompt, timeout=int(timeout))
            code = int(process.returncode)
        except subprocess.TimeoutExpired:
            terminate_process_tree(process)
            with contextlib.suppress(Exception):
                stdout, stderr = process.communicate(timeout=5)
            code = 124
            error = f"the worker timed out after {int(timeout)}s; its process tree was terminated"
    except OSError as exc:
        code = 127
        error = f"the worker could not be started: {exc}"
    return {
        "argv": argv,
        "returncode": code,
        "stdout": stdout,
        "stderr": stderr,
        "stderr_sha256": hashlib.sha256((stderr or "").encode("utf-8")).hexdigest(),
        "duration_seconds": round(time.monotonic() - started, 3),
        "error": error,
    }


def extract_return_block(text: str) -> str:
    begin = "BEGIN ARIADNE RETURN HANDOFF"
    end = "END ARIADNE RETURN HANDOFF"
    if str(text).count(begin) == 1 and str(text).count(end) == 1:
        return text.split(begin, 1)[1].split(end, 1)[0].strip() + "\n"
    return ""


def record_task_worker_failure(
    state: dict,
    task: dict,
    entry: dict,
    attempt: dict,
    *,
    source: str,
    detail: str,
    evidence: list[str],
    execution_id: str = "",
    retryable: bool | None = None,
) -> None:
    """Record a worker-side failure without fabricating any result.

    Retryability follows the recorded failure taxonomy (``retry_allowed``) unless
    the caller states otherwise, so the bounded repair policy sees the same facts
    an S4B boundary would.
    """
    record_failure(
        state,
        source=source,
        operation=f"task-run:{entry['id']}",
        evidence=evidence or [detail],
        execution_id=execution_id,
        task_id=entry["id"],
        revision_hash=str((attempt.get("baseline") or {}).get("head", "")),
        detail=detail,
    )
    if retryable is None:
        flags = EXECUTION.FAILURE_FLAGS.get(EXECUTION.classify(source), {})
        retryable = bool(flags.get("retry_allowed"))
    TASKX.record_attempt_validation(
        task,
        packet_id=entry["id"],
        status="failed" if retryable else "blocked",
        failure_kind=source,
        failure_reason=detail,
        validation_path="",
        scope_status=str(attempt.get("preflight", {}).get("status", "")),
        retryable=bool(retryable),
    )
    execute_operation = TASKX.started_operation(task, "execute")
    if execute_operation and str(execute_operation.get("attempt_id", "")) == str(attempt.get("attempt_id", "")):
        TASKX.fail_operation(
            task, str(execute_operation.get("operation_id", "")),
            detail=f"worker execution ended without a usable result: {source}",
            evidence=evidence,
        )
    STATEMACHINE.apply_transition(
        state,
        CONTRACTS.TransitionRequest(
            kind="worker-lifecycle",
            to=str(
                STATEMACHINE.repair_or_escalation if retryable
                else STATEMACHINE.escalation_required
            ),
            reason=f"Worker attempt failed without a usable return: {source}",
            evidence=[detail],
            fields={
                "implementation_state": "FAILED" if retryable else "BLOCKED",
                "validation_state": "NOT_RUN",
            },
            actor="runtime",
            operation=f"task-run:{entry['id']}",
        ),
        permitted=True,
    )
    if execution_id:
        record_value = EXECUTION.execution(state, execution_id)
        if record_value is not None and str(record_value.get("state")) not in EXECUTION.TERMINAL_EXECUTION_STATES:
            EXECUTION.fail(
                state, execution_id, source="provider-unavailable" if source == "runtime-unavailable" else source,
                evidence=[detail, *evidence], detail=detail,
            )
    emit_event(
        state_event_root(state), "execution_failed", state=state, task_id=entry["id"],
        stage="T1", execution=execution_id, failure_class=EXECUTION.classify(source), detail=detail,
    )
    state["updated_at"] = now()
    state["next"] = "Inspect the recorded worker failure; escalate or prepare a new attempt deliberately."


def ingest_task_return(
    run_root: Path,
    state: dict,
    entry: dict,
    packet: Path,
    text: str,
    **options,
) -> dict:
    """Record one return; when it is refused, record that and say how to continue.

    The judgement is :func:`_checked_task_return`'s alone. This only closes the
    ingest operation as refused, so the task does not go on reading as if a
    worker were still running.
    """
    def open_workers() -> list[dict]:
        return EXECUTION.open_executions(state, role="implementer", task_id=entry["id"])

    already_open = {str(item.get("execution_id", "")) for item in open_workers()}
    try:
        return _checked_task_return(run_root, state, entry, packet, text, **options)
    except RuntimeError_ as exc:
        # An execution opened only to judge this return ends with the refusal.
        # Left open it reads as a worker still running and jams the next return.
        for item in open_workers():
            if str(item.get("execution_id", "")) not in already_open:
                EXECUTION.abandon(
                    state, str(item.get("execution_id", "")), source="interrupted",
                    evidence=[f"the return for {entry['id']} was refused"], detail=str(exc),
                )
        manifest = json.loads(read(packet / TRANSPORT.MANIFEST_NAME))
        task = TASKX.find_task_for_packet(state, str((manifest.get("worker") or {}).get("task_id", "")))
        attempt = TASKX.attempt_for(task, entry["id"]) if task is not None else None
        if attempt is None or str(attempt.get("state")) not in ("prepared", "running"):
            write_state(run_root, state)
            raise
        operation = TASKX.started_operation(task, "ingest-return") or TASKX.begin_operation(
            task, kind="ingest-return", attempt_id=str(attempt.get("attempt_id", "")),
        )
        TASKX.fail_operation(task, str(operation["operation_id"]), detail=str(exc), state_value="refused")
        write_state(run_root, state)
        # Only a running attempt has a worker to abandon.
        give_up = (
            " To give up this attempt instead: `ariadne.py task-run --project <project> --abandon-open`."
            if str(attempt.get("state")) == "running" else ""
        )
        raise RuntimeError_(
            f"{exc}\n"
            "To continue: put right what is named above (restore any file this task was not allowed to "
            "change), then send the return again with `ariadne.py task-return --input <file> --project "
            "<project>`." + give_up
        ) from None


def _checked_task_return(
    run_root: Path,
    state: dict,
    entry: dict,
    packet: Path,
    text: str,
    *,
    source_label: str,
    adapter_id: str = "",
    allow_existing_evidence: bool = False,
) -> dict:
    """Validate and record one T1 worker return. Every refusal happens before writing.

    The checks are the S4B checks, bound to the task contract and the task chain:
    return schema, task and role identity, contract hash, execution identity and
    revision, repository scope, and the selected-method report. Nothing here
    converts a worker claim into validation, review or acceptance.
    """
    manifest = json.loads(read(packet / TRANSPORT.MANIFEST_NAME))
    worker_manifest = manifest.get("worker") or {}
    project = Path(state["project"])
    task = TASKX.find_task_for_packet(state, str(worker_manifest.get("task_id", "")))
    if task is None:
        raise RuntimeError_("the return names a task this run does not record; refusing it")
    attempt = TASKX.attempt_for(task, entry["id"])
    if attempt is None:
        raise RuntimeError_("no prepared attempt matches this packet; refusing an unattributed return")
    destination = packet / "evidence" / "return-handoff.md"
    machine_destination = packet / "evidence" / "return-handoff.json"
    reconciling = bool(allow_existing_evidence and destination.is_file())
    if str(attempt.get("state")) in ("returned", "validated", "failed") and not reconciling:
        record_failure(
            state,
            source="duplicate-result",
            operation=f"task-return:{entry['id']}",
            evidence=[source_label, f"attempt state {attempt.get('state')}"],
            task_id=entry["id"],
            revision_hash=str((attempt.get("baseline") or {}).get("head", "")),
            detail="an attempt for this packet already settled; a settled attempt cannot accept another return",
        )
        write_state(run_root, state)
        raise RuntimeError_("Return rejected: this attempt already settled; a return cannot be replayed.")

    problems = TRANSPORT.return_handoff_problems(text)
    if problems:
        raise RuntimeError_("Return handoff rejected: " + "; ".join(problems))
    skill_ids = [str(item.get("id", "")) for item in task.get("skills") or ()]
    method_problems = TASKX.methods_report_problems(text, skill_ids)
    if method_problems:
        raise RuntimeError_("Return handoff rejected: " + "; ".join(method_problems))

    metadata = {}
    for field in (
        "Status", "Task ID", "Worker role", "Provider", "Model", "Effort",
        "Started", "Ended", "Usage", "Cost",
    ):
        match = re.search(rf"(?im)^\*\*{re.escape(field)}:\*\*\s*(.+?)\s*$", text)
        metadata[field.lower()] = match.group(1).strip() if match else "unrecorded"
    if metadata.get("task id") != entry["id"]:
        raise RuntimeError_("Return handoff Task ID does not match the current packet")
    expected_role = str(worker_manifest.get("role", "")).lower()
    if str(metadata.get("worker role", "")).lower() != expected_role:
        raise RuntimeError_("Return handoff Worker role does not match the current packet")

    contract_path = Path(str(manifest.get("task_contract", "") or ""))
    contract_hash = str(worker_manifest.get("contract_sha256", "") or "")
    if not contract_path.is_file() or (contract_hash and sha256(contract_path) != contract_hash):
        record_failure(
            state,
            source="contract",
            operation=f"task-return:{entry['id']}",
            evidence=[source_label, str(contract_path)],
            task_id=entry["id"],
            detail="the task contract changed after packet preparation; the return is bound to a contract that no longer exists",
        )
        write_state(run_root, state)
        raise RuntimeError_(
            "Return handoff rejected: the task contract changed after packet preparation (contract-hash mismatch)."
        )

    open_executions = EXECUTION.open_executions(state, role="implementer", task_id=entry["id"])
    if len(open_executions) > 1:
        record_failure(
            state, source="duplicate-result", operation=f"task-return:{entry['id']}",
            evidence=[source_label], task_id=entry["id"],
            detail="more than one open implementer execution exists for this packet",
        )
        write_state(run_root, state)
        raise RuntimeError_("Return rejected: the attempt has ambiguous open executions; recover them first.")
    if open_executions:
        implementer = open_executions[0]
    elif str(attempt.get("execution_id", "")).strip():
        implementer, execution_problems = named_execution(
            state, str(attempt["execution_id"]), role="implementer", task_id=entry["id"]
        )
        if implementer is None or execution_problems:
            raise RuntimeError_(
                "Return rejected: " + "; ".join(execution_problems or ["the attempt execution is gone"])
            )
    else:
        # The invoking session (or a manual worker) performed a prepared packet;
        # the engine creates the execution identity at ingestion and records that
        # the run itself was not observed. Adopted identity is still an identity:
        # it cannot be replayed, and it cannot review its own work.
        chosen_adapter = adapter_id or "host-session"
        implementer, execution_problems = execution_for_task(
            state, task_id=entry["id"], role="implementer",
            adapter=f"task-worker:{chosen_adapter}",
            invocation=f"task-return (adopted: the prepared packet was performed outside an engine-launched worker; adapter {chosen_adapter})",
            requested={"provider": chosen_adapter, "worker_role": expected_role},
            packet=packet,
            reason="engine identity for the worker the recorded return binds to",
            reuse=False,
        )
        if implementer is None or execution_problems:
            raise RuntimeError_("Return rejected: " + "; ".join(execution_problems or ["no execution identity"]))
    verification = execution_verify_result(state, implementer, entry, packet)
    if verification:
        record_failure(
            state,
            source="stale-revision",
            operation=f"task-return:{entry['id']}",
            evidence=[source_label] + verification,
            execution_id=str(implementer.get("execution_id", "")),
            task_id=entry["id"],
            detail="the submitted return does not belong to the open execution and revision for this attempt",
        )
        write_state(run_root, state)
        raise RuntimeError_("Return handoff rejected: " + "; ".join(verification))

    patterns = TRANSPORT.worker_scope_patterns(
        worker_manifest,
        [entry["id"]]
        + [
            recorded.get("id")
            for recorded in state.get("packets") or []
            if isinstance(recorded, dict) and recorded.get("id")
        ],
    )
    baseline = manifest.get("project_baseline") or {}
    scope = TRANSPORT.worker_scope_check(baseline, TRANSPORT.project_git_snapshot(project), patterns, project)
    if scope["status"] != "within-contract":
        record_failure(
            state,
            source=scope["status"],
            operation=f"task-return:{entry['id']}",
            evidence=[source_label]
            + list(scope.get("outside") or scope.get("sensitive") or scope.get("immutable") or ["repository state changed"]),
            execution_id=str(implementer.get("execution_id", "")),
            task_id=entry["id"],
            detail="the worker's repository changes are outside the bounded task contract",
        )
        write_state(run_root, state)
        raise RuntimeError_(
            "Return handoff rejected: worker changes are "
            + str(scope["status"])
            + ": "
            + ", ".join(
                scope.get("outside") or scope.get("sensitive") or scope.get("immutable")
                or ["the project's git state could not be read, or changed"]
            )
        )
    reported_scope = re.search(r"(?im)^\*\*Scope status:\*\*\s*(.+?)\s*$", text)
    reported_scope = reported_scope.group(1).strip().lower() if reported_scope else "not checked"
    if reported_scope in ("out-of-scope", "dangerous-action", "repository-conflict"):
        record_failure(
            state,
            source=reported_scope,
            operation=f"task-return:{entry['id']}",
            evidence=[source_label, "the worker reported the scope conflict itself"],
            execution_id=str(implementer.get("execution_id", "")),
            task_id=entry["id"],
            detail="the worker reported an out-of-scope, dangerous or conflicting action",
        )
        write_state(run_root, state)
        raise RuntimeError_(
            f"Return handoff rejected: the worker reported {reported_scope}; inspect and escalate instead of continuing."
        )

    return_status = str(metadata.get("status", "")).lower()
    if not reconciling and (destination.exists() or machine_destination.exists()):
        raise RuntimeError_(f"Refusing to overwrite existing return handoff: {destination}")
    reported_provider = str(metadata.get("provider", "") or "")
    reported_model = str(metadata.get("model", "") or "")
    EXECUTION.report(
        state, str(implementer["execution_id"]),
        provider=reported_provider, model=reported_model,
        evidence=f"task return handoff {machine_destination.name}",
    )
    identity = EXECUTION.identity_view(state, str(implementer["execution_id"]))
    if not reconciling:
        destination.write_text(text, encoding="utf-8")
    methods = TASKX.parse_methods_section(text)
    if destination.is_file() and not machine_destination.is_file():
        write_json(
        machine_destination,
        {
            "schema_version": 1,
            "recorded_at": now(),
            "packet_id": entry["id"],
            "task_id": str(task.get("task_id", "")),
            "source": str(destination),
            "source_sha256": sha256(destination),
            "source_label": str(source_label),
            "metadata": metadata,
            "methods": methods,
            "evidence_class": "structured worker report; not a transcript and not independent validation",
            "implementation_state": "IMPLEMENTED" if return_status == "complete" else return_status.upper(),
            "execution": {
                "execution_id": str(implementer["execution_id"]),
                "role": str(implementer.get("role", "")),
                "requested": identity["requested"],
                "reported": identity["reported"],
                "observed": identity["observed"],
                "mismatch": identity["mismatch"],
            },
        },
    )
    current_execution = EXECUTION.execution(state, str(implementer["execution_id"]))
    if current_execution is None or str(current_execution.get("state")) not in EXECUTION.TERMINAL_EXECUTION_STATES:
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
        run_root, "execution_completed", state=state, task_id=entry["id"], stage="T1",
        execution=str(implementer["execution_id"]), role="implementer",
        status=return_status, adapter=str(implementer.get("adapter", "")),
    )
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
            operation=f"task-return:{entry['id']}",
        ),
        permitted=True,
    )
    if str(attempt.get("state")) == "prepared":
        TASKX.start_attempt(
            task,
            packet_id=entry["id"],
            adapter=adapter_id or str(worker_manifest.get("role", "")),
            execution_id=str(implementer["execution_id"]),
            baseline=baseline,
        )
    TASKX.record_attempt_return(
        task,
        packet_id=entry["id"],
        status=return_status,
        return_path=str(destination),
        machine_path=str(machine_destination),
        metadata=metadata,
        methods=methods,
        execution_id=str(implementer["execution_id"]),
    )
    for row in methods:
        evidence_text = str(row.get("evidence", ""))
        if TASKX.PLACEHOLDER_EVIDENCE.match(evidence_text.strip()):
            continue
        try:
            TASKX.set_task_skill(
                task,
                skill_id=str(row.get("skill", "")),
                state_value="invoked",
                mechanism="worker-reported",
                evidence=[evidence_text],
                note="reported in the return handoff; completion awaits evidence the engine can observe",
            )
        except CONTRACTS.ContractError:
            continue
    emit_event(
        run_root, "task_skill_recorded", state=state, task_id=entry["id"], stage="T1",
        reported=len(methods), selected=len(skill_ids),
    )
    worker = worker_state(state)
    # The worker row carries the identity the *engine* launched (the adapter) as
    # the provider, because that is the fact review independence is checked
    # against; the provider the return claims stays recorded as reported.
    engine_provider = str((implementer.get("requested") or {}).get("provider", "")).strip()
    worker.update({
        "task_id": entry["id"],
        "worker_role": expected_role,
        "provider": engine_provider or metadata.get("provider", "unknown"),
        "model": metadata.get("model", "unknown"),
        "started_at": metadata.get("started", "unknown"),
        "ended_at": metadata.get("ended", "unknown"),
        "execution_id": str(implementer["execution_id"]),
        "reported_provider": reported_provider,
        "reported_model": reported_model,
    })
    worker["lifecycle"] = STATEMACHINE.lifecycle_of(state)
    append_worker_telemetry(
        run_root,
        "worker-run",
        task_id=entry["id"],
        worker_role=expected_role,
        provider=metadata.get("provider", "unknown"),
        model=metadata.get("model", "unknown"),
        start=metadata.get("started", "unknown"),
        end=metadata.get("ended", "unknown"),
        duration_seconds=iso_duration(metadata.get("started"), metadata.get("ended")),
        attempt=int((manifest.get("worker") or {}).get("attempt", 1) or 1),
        validation_attempts=0,
        files_changed=str((TASKX.attempt_for(task, entry["id"]) or {}).get("return", {}).get("metadata", {}).get("files", "not recorded")),
        tests_result="reported; independent validation pending",
        review_outcome="not reviewed",
        accepted="unknown",
        usage=metadata.get("usage", "unknown"),
        cost=metadata.get("cost", "unknown"),
        failure_reason="none" if return_status == "complete" else return_status,
    )
    state["updated_at"] = now()
    state["evidence_state"] = "structured task return; transcript and validation remain separate"
    state["next"] = (
        "Run Ariadne's independent task validation; a worker report is not validation."
        if return_status == "complete"
        else "The return is partial or blocked; inspect it before repair or escalation."
    )
    append_log(
        run_root,
        "Task return ingested",
        "The bounded task boundary needs durable implementation state without provider conversation history.",
        f"Recorded a structured {return_status} return for {entry['id']}.",
        [str(destination), str(machine_destination)],
        "Structured worker report; not a transcript and not independent validation.",
        state["next"],
    )
    print(f"Done. The {return_status} task return is recorded.")
    print(f"Next: {state['next']}")
    return {"status": return_status, "attempt": attempt, "execution": str(implementer["execution_id"])}


def recover_task_validation(
    run_root: Path,
    state: dict,
    entry: dict,
    packet: Path,
    task: dict,
    attempt: dict,
) -> dict:
    """Finalize an attempt from a validation record that was already written.

    This is the crash window between writing ``validation.json`` and persisting
    the run state. The file is durable evidence; the state is not. Recovery
    re-reads the file, proves it belongs to this attempt and this revision, and
    records the lifecycle consequence without rewriting the evidence. A record
    that cannot be proven current is refused, never promoted to a pass.
    """
    destination = packet / "evidence" / "validation.json"
    try:
        value = json.loads(read(destination))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError_(f"Recorded validation evidence is unreadable: {exc}") from exc
    if not isinstance(value, dict):
        raise RuntimeError_("Recorded validation evidence is not an object")
    if (
        str(attempt.get("state")) == "validated"
        and str((attempt.get("validation") or {}).get("status")) == "passed"
    ):
        recorded_digest = str((attempt.get("validation") or {}).get("validation_sha256", ""))
        if recorded_digest and recorded_digest != sha256(destination):
            raise RuntimeError_(
                "The validation record changed after the attempt settled; the old pass is not reused."
            )
        revision = dict((attempt.get("validation") or {}).get("validated_revision") or {})
        current = TRANSPORT.current_implementation_fingerprint(state)
        if revision.get("implementation_fingerprint") and current and revision.get("implementation_fingerprint") != current:
            raise RuntimeError_(
                "The recorded validation cannot be recovered: its revision binding no longer matches the "
                "current implementation. A new validation is required; the old pass is not reused."
            )
        return {
            "status": "passed",
            "failure_kind": "none",
            "failure_reason": "none",
            "retryable": False,
            "escalation_required": False,
            "scope_status": str((attempt.get("validation") or {}).get("scope_status", "unknown")),
            "recovered": True,
            "already_current": True,
        }
    problems = TRANSPORT.worker_validation_problems(value, entry["id"])
    if problems:
        raise RuntimeError_("Recorded validation evidence is malformed: " + "; ".join(problems))
    value = {**value, "attempt_id": str(value.get("attempt_id", attempt.get("attempt_id", "")))}
    if not TASKX.validation_belongs_to(attempt, value):
        raise RuntimeError_(
            "Recorded validation evidence belongs to another attempt or implementing execution; "
            "it cannot settle this correction."
        )
    status_value = str(value.get("status", "blocked"))
    if status_value == "passed":
        revision = dict(value.get("validated_revision") or {})
        recorded = str(revision.get("implementation_fingerprint", ""))
        current = TRANSPORT.current_implementation_fingerprint(state)
        if not recorded or not current or recorded != current:
            raise RuntimeError_(
                "The recorded validation cannot be recovered: its revision binding no longer matches the "
                "current implementation. A new validation is required; the old pass is not reused."
            )
        scope = value.get("scope") if isinstance(value.get("scope"), dict) else {}
        if str(scope.get("status", "")) != "within-contract":
            raise RuntimeError_(
                "The recorded validation cannot be recovered: its scope result is "
                + str(scope.get("status") or "unknown")
            )
    implementer, _impl_problems = named_execution(
        state, str(attempt.get("execution_id", "")), role="implementer", task_id=entry["id"]
    )
    validator, execution_problems = execution_for_task(
        state, task_id=entry["id"], role="validator",
        adapter="scripts/ariadne.py:task-validate (recovery)",
        invocation="task-validate --recover-recorded",
        requested={"provider": str(value.get("executor", "Ariadne local validator")), "model": "local-independent-validator"},
        packet=packet,
        reason="recover the durable validation record written before the interrupted state write",
        reuse=False,
        parent=str((implementer or {}).get("execution_id", "")),
    )
    if execution_problems or validator is None:
        raise RuntimeError_("Recovered validation execution rejected: " + "; ".join(execution_problems or ["no identity"]))
    if status_value == "passed":
        EXECUTION.complete(
            state, str(validator["execution_id"]),
            result={"packet_id": entry["id"], "status": "passed", "artifact": str(destination)},
            evidence=(str(destination),),
        )
    else:
        _update, failure = EXECUTION.fail(
            state, str(validator["execution_id"]),
            source=str(value.get("failure_kind", "routine")),
            evidence=[str(destination), str(value.get("failure_reason", ""))],
            detail=str(value.get("failure_reason", "")),
        )
        emit_event(
            run_root, "execution_failed", state=state, task_id=entry["id"], stage="T1",
            execution=str(validator["execution_id"]), role="validator",
            failure_class=failure["class"], status=status_value,
        )
    manifest = json.loads(read(packet / TRANSPORT.MANIFEST_NAME))
    worker_manifest = manifest.get("worker") or {}
    try:
        repair_attempts = max(0, int(worker_manifest.get("attempt", 1) or 1) - 1)
        repair_limit = int(worker_manifest.get("repair_limit", TRANSPORT.MAX_ROUTINE_REPAIRS) or 0)
    except (TypeError, ValueError):
        repair_attempts, repair_limit = 0, TRANSPORT.MAX_ROUTINE_REPAIRS
    outcome = worker_outcome(
        status_value,
        str(value.get("failure_kind", "routine")),
        repair_attempts,
        repair_limit,
    )
    skill_updates = TASKX.evaluate_skill_evidence(
        task,
        list((attempt.get("return") or {}).get("methods") or ()),
        validation_passed=status_value == "passed",
        review_outcome="",
    )
    STATEMACHINE.apply_transition(
        state,
        CONTRACTS.TransitionRequest(
            kind="worker-lifecycle",
            to=str(outcome["lifecycle"]),
            reason=f"Recovered independent task validation result: {status_value}",
            evidence=(str(destination),),
            fields={
                "implementation_state": outcome["implementation_state"],
                "validation_state": outcome["validation_state"],
                "last_validation": str(destination),
            },
            actor="runtime",
            operation="task-validation-recovery",
        ),
        permitted=True,
    )
    TASKX.record_attempt_validation(
        task,
        packet_id=entry["id"],
        status=status_value,
        failure_kind=str(value.get("failure_kind", "routine")),
        failure_reason=str(value.get("failure_reason", "")),
        validation_path=str(destination),
        scope_status=str((value.get("scope") or {}).get("status", "unknown")),
        commands=list(value.get("commands") or ()),
        skills=skill_updates,
        retryable=bool(outcome["retryable"]),
        validated_revision=dict(value.get("validated_revision") or {}),
    )
    for update in skill_updates:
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
    operation = TASKX.started_operation(task, "validate")
    if operation:
        TASKX.complete_operation(
            task, str(operation.get("operation_id", "")),
            detail=f"validation {status_value} recovered from durable evidence",
            evidence=[str(destination)],
        )
    emit_event(
        run_root, "task_validation_recovered", state=state, task_id=entry["id"], stage="T1",
        status=status_value, validation=str(destination), execution=str(validator["execution_id"]),
    )
    state["updated_at"] = now()
    state["evidence_state"] = f"recovered independent task validation: {outcome['validation_state']}"
    state["next"] = outcome["next"]
    print(f"Ariadne task validation (recovered): {outcome['validation_state']}")
    print(f"Next: {state['next']}")
    return {
        "status": status_value,
        "failure_kind": str(value.get("failure_kind", "routine")),
        "failure_reason": str(value.get("failure_reason", "")),
        "retryable": bool(outcome["retryable"]),
        "escalation_required": bool(outcome["escalation_required"]),
        "scope_status": str((value.get("scope") or {}).get("status", "unknown")),
        "recovered": True,
    }


def run_task_validation(
    run_root: Path,
    state: dict,
    entry: dict,
    packet: Path,
    *,
    timeout: int = 120,
) -> dict:
    """Ariadne's independent validation of one returned T1 attempt.

    The required commands come from the stored task contract (not the worker's
    report, not the manifest copy), the scope is re-checked against the packet's
    repository baseline, and the result is classified by the same state-machine
    table every worker boundary uses. ``validation.json`` is create-only.
    """
    manifest = json.loads(read(packet / TRANSPORT.MANIFEST_NAME))
    worker_manifest = manifest.get("worker") or {}
    project = Path(state["project"])
    task = TASKX.find_task_for_packet(state, str(worker_manifest.get("task_id", "")))
    if task is None:
        raise RuntimeError_("this packet does not belong to a recorded task")
    attempt = TASKX.attempt_for(task, entry["id"])
    if attempt is None:
        raise RuntimeError_("no prepared attempt matches this packet")
    validation_path = packet / "evidence" / "validation.json"
    if validation_path.exists():
        return recover_task_validation(run_root, state, entry, packet, task, attempt)
    if str(attempt.get("state")) != "returned":
        raise RuntimeError_(
            f"Independent validation runs on a returned attempt, not on a {attempt.get('state')} one."
        )
    return_path = packet / "evidence" / "return-handoff.md"
    if not return_path.is_file():
        raise RuntimeError_("Cannot validate a task before the worker return handoff is recorded")

    operation = TASKX.begin_operation(
        task, kind="validate", attempt_id=str(attempt.get("attempt_id", "")),
        detail=f"independent validation of {entry['id']}",
    )
    write_state(run_root, state)

    started = now()
    contract_path = Path(str(manifest.get("task_contract", "") or ""))
    contract_hash = str(worker_manifest.get("contract_sha256", "") or "")
    base_record = {
        "schema_version": TRANSPORT.WORKER_VALIDATION_SCHEMA,
        "kind": "worker-validation",
        "packet_id": entry["id"],
        "attempt_id": str(attempt.get("attempt_id", "")),
        "stage": "T1",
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

    def blocked(failure_kind: str, reason: str) -> dict:
        base_record.update({
            "status": "blocked",
            "failure_kind": failure_kind,
            "failure_reason": reason,
        })
        base_record["ended"] = now()
        base_record["duration_seconds"] = iso_duration(base_record["started"], base_record["ended"]) or 0.0
        return finish_task_validation(run_root, state, entry, packet, task, attempt, base_record)

    if not contract_path.is_file() or (contract_hash and sha256(contract_path) != contract_hash):
        return blocked(
            "contract",
            "the task contract changed after packet preparation; validation would not bind to the contract the worker received.",
        )
    commands = TRANSPORT.validation_commands(read(contract_path))
    manifest_commands = [str(item.get("command", "")) for item in worker_manifest.get("validation_commands") or ()]
    if [str(item.get("command", "")) for item in commands] != manifest_commands:
        return blocked(
            "contract",
            "the task contract's validation rows do not match the prepared packet; refusing a drifted contract.",
        )
    if TRANSPORT.return_handoff_status(read(return_path)) != "complete":
        return blocked(
            "worker-blocked",
            "The worker returned partial or blocked evidence; a repair or escalation decision is needed, not validation.",
        )

    baseline = manifest.get("project_baseline")
    if not isinstance(baseline, dict):
        return blocked("repository-conflict", "The packet has no repository baseline to contain worker changes.")
    patterns = TRANSPORT.worker_scope_patterns(
        worker_manifest,
        [entry["id"]]
        + [
            recorded.get("id")
            for recorded in state.get("packets") or []
            if isinstance(recorded, dict) and recorded.get("id")
        ],
    )
    current = TRANSPORT.project_git_snapshot(project)
    scope = TRANSPORT.worker_scope_check(baseline, current, patterns, project)
    if scope["status"] != "within-contract":
        base_record["scope"] = scope
        return blocked(
            str(scope["status"]),
            "Validation refused: worker changes are "
            + str(scope["status"])
            + ": "
            + ", ".join(scope.get("outside") or scope.get("sensitive") or scope.get("immutable") or ["repository state changed"]),
        )
    base_record["scope"] = scope
    base_record["changed_files"] = scope.get("changed", [])

    bound = min(max(int(timeout or 120), 1), 600)
    command_results: list[dict] = []
    required_failures: list[str] = []
    optional_failures: list[str] = []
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
                encoding="utf-8", errors="replace",
                timeout=bound, shell=False,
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
                "stdout_sha256": hashlib.sha256(str(exc.stdout or "").encode("utf-8")).hexdigest(),
                "stderr_sha256": hashlib.sha256(str(exc.stderr or "").encode("utf-8")).hexdigest(),
                "error": f"timed out after {bound}s",
            })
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
    post_scope = TRANSPORT.worker_scope_check(
        baseline, post_snapshot, patterns, project,
    )
    base_record["scope"] = post_scope
    base_record["changed_files"] = post_scope.get("changed", [])
    if post_scope["status"] != "within-contract":
        base_record["commands"] = command_results
        return blocked(
            str(post_scope["status"]),
            "Validation commands changed repository scope: "
            + ", ".join(post_scope.get("outside") or post_scope.get("sensitive") or ["repository state changed"]),
        )

    ended = now()
    failure_reason = "none"
    if required_failures:
        failure_reason = "Required validation failed: " + ", ".join(required_failures)
        if optional_failures:
            failure_reason += "; optional failures: " + ", ".join(optional_failures)
    elif optional_failures:
        failure_reason = "Required validation passed; optional checks failed: " + ", ".join(optional_failures)
    # Bind the record to the exact implementation bytes the commands ran
    # against. Without this, a correction could edit the tree and a later gate
    # would still read the old pass as current.
    TRANSPORT.attach_validated_revision(base_record, post_snapshot)
    base_record.update({
        "status": "failed" if required_failures else "passed",
        "failure_kind": "routine" if required_failures else "none",
        "failure_reason": failure_reason,
        "commands": command_results,
        "ended": ended,
        "duration_seconds": iso_duration(started, ended) or 0.0,
        "optional_failures": optional_failures,
    })
    return finish_task_validation(run_root, state, entry, packet, task, attempt, base_record)


def finish_task_validation(
    run_root: Path,
    state: dict,
    entry: dict,
    packet: Path,
    task: dict,
    attempt: dict,
    record: dict,
) -> dict:
    """Persist one T1 validation record and move the lifecycle from it."""
    destination = packet / "evidence" / "validation.json"
    if destination.exists():
        raise RuntimeError_(f"Refusing to overwrite existing worker validation: {destination}")
    problems = TRANSPORT.worker_validation_problems(record, entry["id"])
    if problems:
        raise RuntimeError_("Worker validation record is malformed: " + "; ".join(problems))

    manifest = json.loads(read(packet / TRANSPORT.MANIFEST_NAME))
    worker_manifest = manifest.get("worker") or {}
    implementer, _problems = named_execution(
        state, str(attempt.get("execution_id", "")), role="implementer", task_id=entry["id"]
    )
    if implementer is None:
        implementer = find_implementer_execution(state, task_id=entry["id"])
    validator, execution_problems = execution_for_task(
        state, task_id=entry["id"], role="validator",
        adapter="scripts/ariadne.py:task-validate",
        invocation="task-validate",
        requested={"provider": str(record.get("executor", "")), "model": "local-independent-validator"},
        packet=packet,
        reason="independent validation of the recorded task implementation",
        reuse=False,
        parent=str((implementer or {}).get("execution_id", "")),
    )
    if execution_problems:
        raise RuntimeError_("Worker validation rejected: " + "; ".join(execution_problems))
    record = {**record, "execution": {
        "execution_id": str(validator["execution_id"]),
        "role": "validator",
        "parent_execution": str(validator.get("parent_execution", "")),
        "implementing_execution": str((implementer or {}).get("execution_id", "")),
    }}
    try:
        repair_attempts = max(0, int(worker_manifest.get("attempt", 1) or 1) - 1)
        repair_limit = int(worker_manifest.get("repair_limit", TRANSPORT.MAX_ROUTINE_REPAIRS) or 0)
    except (TypeError, ValueError):
        repair_attempts, repair_limit = 0, TRANSPORT.MAX_ROUTINE_REPAIRS
    outcome = worker_outcome(
        str(record.get("status", "blocked")),
        str(record.get("failure_kind", "routine")),
        repair_attempts,
        repair_limit,
    )
    validation_passed = str(record.get("status")) == "passed"
    skill_updates = TASKX.evaluate_skill_evidence(
        task,
        list((attempt.get("return") or {}).get("methods") or ()),
        validation_passed=validation_passed,
        review_outcome="",
    )
    record["skills"] = {
        "updates": skill_updates,
        "completed": [item["skill_id"] for item in skill_updates if item["state"] == "completed"],
        "invoked": [item["skill_id"] for item in skill_updates if item["state"] == "invoked"],
        "unmet": [item["skill_id"] for item in skill_updates if item["state"] == "unmet"],
        "note": "completed means this run observed the method's evidence; invoked means the worker reported it",
    }
    write_json(destination, record)
    if validation_passed:
        EXECUTION.complete(
            state, str(validator["execution_id"]),
            result={"packet_id": entry["id"], "status": "passed", "artifact": str(destination)},
            evidence=(str(destination),),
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
            run_root, "execution_failed", state=state, task_id=entry["id"], stage="T1",
            execution=str(validator["execution_id"]), role="validator",
            failure_class=failure_record["class"], status=str(record.get("status", "")),
        )
    emit_event(
        run_root, "validation_recorded", state=state, task_id=entry["id"], stage="T1",
        execution=str(validator["execution_id"]),
        status=str(record.get("status", "")),
        scope=str((record.get("scope") or {}).get("status", "")),
    )
    STATEMACHINE.apply_transition(
        state,
        CONTRACTS.TransitionRequest(
            kind="worker-lifecycle",
            to=str(outcome["lifecycle"]),
            reason=f"Independent task validation result: {record.get('status')}",
            evidence=(str(destination),),
            fields={
                "implementation_state": outcome["implementation_state"],
                "validation_state": outcome["validation_state"],
                "last_validation": str(destination),
            },
            actor="runtime",
            operation="task-validation",
        ),
        permitted=True,
    )
    TASKX.record_attempt_validation(
        task,
        packet_id=entry["id"],
        status=str(record.get("status", "blocked")),
        failure_kind=str(record.get("failure_kind", "routine")),
        failure_reason=str(record.get("failure_reason", "")),
        validation_path=str(destination),
        scope_status=str((record.get("scope") or {}).get("status", "unknown")),
        commands=list(record.get("commands") or ()),
        skills=skill_updates,
        retryable=bool(outcome["retryable"]),
        validated_revision=dict(record.get("validated_revision") or {}),
    )
    for update in skill_updates:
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
    state["updated_at"] = now()
    state["evidence_state"] = f"independent task validation: {outcome['validation_state']}"
    state["next"] = outcome["next"]
    append_worker_telemetry(
        run_root,
        "worker-validation",
        task_id=entry["id"],
        worker_role=str(worker_manifest.get("role", "unknown")),
        provider=str((record.get("execution") or {}).get("executor", "ariadne-local")),
        model="local-independent-validator",
        start=str(record.get("started", "unknown")),
        end=str(record.get("ended", "unknown")),
        duration_seconds=record.get("duration_seconds"),
        attempt=int(worker_manifest.get("attempt", 1) or 1),
        validation_attempts=1,
        files_changed=record.get("changed_files", []),
        tests_result={item.get("id", "unknown"): item.get("status", "not-run") for item in record.get("commands") or ()},
        failure_reason=str(record.get("failure_reason", "none")),
    )
    append_log(
        run_root,
        "Independent task validation",
        "A worker self-report is not acceptance; Ariadne reran the contract's required checks and inspected repository scope.",
        f"{outcome['validation_state']}: {record.get('failure_reason', 'none')}",
        [str(destination)],
        f"Scope={record.get('scope', {}).get('status', 'unknown')}; commands={len(record.get('commands') or [])}; usage and cost remain unknown for this local validation.",
        state["next"],
    )
    print(f"Ariadne task validation: {outcome['validation_state']}")
    print(f"Scope: {record.get('scope', {}).get('status', 'unknown')}")
    print(f"Checks recorded: {len(record.get('commands') or [])}")
    unmet = [item["skill_id"] for item in skill_updates if item["state"] == "unmet"]
    if unmet:
        print("Method obligations not evidenced: " + ", ".join(unmet) + " (recorded; completion is never assumed)")
    # A settled attempt is durable project intelligence: the failure class, the
    # passing commands, and any recurrence are captured here, engine-side only.
    _memory_settle(run_root, state)
    operation = TASKX.started_operation(task, "validate")
    if operation:
        TASKX.complete_operation(
            task, str(operation.get("operation_id", "")),
            detail=f"validation {record.get('status', 'unknown')} recorded",
            evidence=[str(destination)],
        )
    print(f"Next: {state['next']}")
    return {
        "status": str(record.get("status", "blocked")),
        "failure_kind": str(record.get("failure_kind", "routine")),
        "failure_reason": str(record.get("failure_reason", "")),
        "retryable": bool(outcome["retryable"]),
        "escalation_required": bool(outcome["escalation_required"]),
        "scope_status": str((record.get("scope") or {}).get("status", "unknown")),
    }


def rendered_failure_repairable(task: Mapping) -> bool:
    """Whether a blocked rendered acceptance describes repairable implementation.

    A capture that ran and failed (a missing interaction effect, an incomplete
    set) is a finding about the revision the worker produced, so the bounded
    repair path applies. A capture that could not run at all (no browser, no
    declared surface) is an environment fact the worker cannot fix, and sending
    it back to the worker would waste the repair budget and teach it to argue
    with its tools.
    """
    rendered = dict(task.get("rendered") or {})
    if str(rendered.get("status")) != "blocked":
        return False
    reason = str(rendered.get("blocked_reason", ""))
    return reason.startswith(("CAPTURE_FAILED", "CAPTURE_INCOMPLETE"))


def prepare_repair_attempt(
    run_root: Path,
    state: dict,
    *,
    escalate: bool = False,
    reason: str = "",
    args: argparse.Namespace,
) -> tuple[dict, Path, dict]:
    """Prepare one bounded repair attempt linked to the settled attempt.

    Called by ``task-repair`` and by automatic continuation after a retryable
    validation failure or a failed rendered acceptance. The bounded repair
    budget and the blocked-return rules come from ``policy.repair_allowed``;
    review failures and rendered-acceptance failures may also trigger repair,
    because both are findings about the same revision.
    """
    entry, packet = current_packet(state, allow_project_drift=True)
    if entry["stage"] != "T1":
        raise RuntimeError_("A bounded repair attempt belongs to a T1 task boundary")
    task, attempt = _current_task_binding(state, entry)
    rendered = dict(task.get("rendered") or {})
    rendered_failed = (
        str(attempt.get("state")) == "validated"
        and str(rendered.get("packet_id", "")) == str(entry["id"])
        and rendered_failure_repairable(task)
    )
    validation = dict(attempt.get("validation") or {})
    review = dict(task.get("review") or {})
    review_failed = (
        str(review.get("outcome")) == "failed"
        and TASKX.review_belongs_to(task, review, attempt)
    )
    review_correction = bool(review_failed and str(attempt.get("state")) == "validated")
    if str(attempt.get("state")) != "failed" and not rendered_failed and not review_correction:
        raise RuntimeError_(
            "A repair attempt is prepared after a failed attempt, a failed rendered acceptance, "
            f"or a failed review of the current validated attempt — not after a {attempt.get('state')} one."
        )
    if review_correction:
        repair_kind = "review"
        problems = TASKX.corrective_attempt_problems(task, attempt, repair_kind=repair_kind)
        if problems:
            raise RuntimeError_("Review-directed correction refused: " + "; ".join(problems) + " Nothing was prepared.")
    elif rendered_failed:
        repair_kind = "rendered"
    elif bool(escalate):
        repair_kind = "escalation"
    elif str(validation.get("failure_kind")) == "interrupted":
        repair_kind = "interruption"
    else:
        repair_kind = "routine"
    if not validation.get("retryable") and not review_correction and not rendered_failed and not escalate:
        manifest = json.loads(read(packet / TRANSPORT.MANIFEST_NAME))
        worker_manifest = manifest.get("worker") or {}
        try:
            repair_attempts = max(0, int(worker_manifest.get("attempt", 1) or 1) - 1)
            repair_limit = int(worker_manifest.get("repair_limit", TRANSPORT.MAX_ROUTINE_REPAIRS) or 0)
        except (TypeError, ValueError):
            repair_attempts, repair_limit = 0, TRANSPORT.MAX_ROUTINE_REPAIRS
        outcome = STATEMACHINE.worker_transition_for(
            str(validation.get("status", "failed")),
            str(validation.get("failure_kind", "routine")),
            repair_attempts,
            repair_limit,
        )
        raise RuntimeError_(
            "Routine repair is not available for this attempt: "
            + str(validation.get("failure_reason") or "the recorded failure does not enter routine repair")
            + " "
            + str(outcome.get("next", ""))
            + " Use --escalate with a stronger worker if the work should continue."
        )
    if not escalate and not review_correction:
        allowed, why = POLICY.repair_allowed(state)
        if not allowed:
            raise RuntimeError_(why + " Nothing was prepared.")
    plan = TASKS.latest_plan(state)
    if not plan:
        raise RuntimeError_("this run records no task plan; nothing was prepared")
    repair_operation = TASKX.begin_operation(
        task, kind="repair", attempt_id=str(attempt.get("attempt_id", "")),
        detail=f"prepare {repair_kind} correction attempt {len(task.get('attempts') or ()) + 1}",
    )
    write_state(run_root, state)
    attempt_number = len(task.get("attempts") or ()) + 1
    # A repair continues from the parent's recorded evidence. An interrupted
    # attempt has no return and no validation, so its engine-recorded outcome is
    # written beside the packet (create-only) as the bounded evidence a retry
    # may continue from; nothing is invented about what the worker produced.
    evidence_dir = packet / "evidence"
    if rendered_failed:
        # The engine's own record of the failed capture is the bounded evidence a
        # repair continues from; it is written create-only and never overwritten.
        evidence_dir.mkdir(parents=True, exist_ok=True)
        if not (evidence_dir / "rendered-acceptance.json").is_file():
            write_json(
                evidence_dir / "rendered-acceptance.json",
                {
                    "schema_version": 1,
                    "kind": "rendered-acceptance",
                    "recorded_at": now(),
                    "packet_id": entry["id"],
                    "status": "blocked",
                    "failure_kind": "rendered-acceptance",
                    "failure_reason": str(rendered.get("blocked_reason", ""))[:400],
                    "evidence_sets": [
                        str(row.get("evidence_set_id", "")) for row in rendered.get("evidence_sets") or ()
                        if isinstance(row, Mapping)
                    ],
                    "provenance": (
                        "engine-recorded rendered-acceptance outcome from the browser capture; "
                        "no visual success is claimed and nothing is inferred beyond the capture record"
                    ),
                },
            )
    has_evidence = any(
        (evidence_dir / name).is_file()
        for name in ("validation.json", "return-handoff.md", "attempt-outcome.json")
    )
    if not has_evidence:
        evidence_dir.mkdir(parents=True, exist_ok=True)
        write_json(
            evidence_dir / "attempt-outcome.json",
            {
                "schema_version": 1,
                "kind": "attempt-outcome",
                "recorded_at": now(),
                "packet_id": entry["id"],
                "status": str(validation.get("status", "failed")),
                "failure_kind": str(validation.get("failure_kind", "interrupted")),
                "failure_reason": str(validation.get("failure_reason", "the attempt did not produce a return")),
                "retryable": bool(validation.get("retryable")),
                "provenance": (
                    "engine-recorded attempt outcome; the worker produced no return handoff, "
                    "and nothing is inferred about what it did"
                ),
            },
        )
    review_context = None
    if review_correction:
        findings = [str(item) for item in review.get("findings") or () if str(item).strip()]
        recommendation = str(review.get("recommendation", "fix and re-review"))
        review_context = {
            "parent_task_id": str(entry["id"]),
            "source": "review-finding",
            "status": "review-failed",
            "failure_kind": "review-finding",
            "failure_reason": (
                f"independent review {review.get('review_id', '')} returned "
                f"{recommendation}: " + ("; ".join(findings) or "no findings text was recorded")
            )[:1200],
            "failed_checks": findings[:20],
            "outside": [],
            "review_id": str(review.get("review_id", "")),
            "review_recommendation": recommendation,
            "review_findings": findings[:20],
            "directive": (
                "Correct only the recorded review findings inside the existing permitted scope, "
                "re-run the task contract's required checks on the corrected revision, and require "
                "a new independent review. This directive cannot widen scope or waive a check."
            ),
        }
    entry_new, output, _task = prepare_task_boundary(
        project=Path(state["project"]),
        plan=plan,
        args=args,
        run_root=run_root,
        state=state,
        attempt=attempt_number,
        retry=True,
        parent_packet=str(packet),
        repair_kind=repair_kind,
        parent_attempt=attempt,
        review_record=review if review_correction else None,
        directive=review_context or {},
        retry_context_override=(
            review_context
            if review_correction else
            {
                "parent_task_id": str(entry["id"]),
                "status": "rendered-acceptance-failed",
                "failure_kind": "rendered-acceptance",
                "failure_reason": str(rendered.get("blocked_reason", ""))[:400],
                "failed_checks": [str(rendered.get("blocked_reason", ""))[:200]],
                "outside": [],
            }
            if rendered_failed else None
        ),
    )
    if review_correction:
        # The review has now been acted on. It is preserved in history, but it
        # no longer sits in the current gate slot: the corrected revision needs
        # a new independent review before anything can be proved or accepted.
        TASKX.supersede_review(
            task,
            reason=(
                f"review {review.get('review_id', '')} directed correction "
                f"{entry_new['id']}; the corrected revision requires re-review"
            ),
        )
        task["review_corrections"] = TASKX.review_correction_count(task)
        emit_event(
            run_root, "task_review_correction_authorized", state=state, task_id=entry_new["id"],
            stage="T1", parent=str(entry["id"]), review=str(review.get("review_id", "")),
            recommendation=str(review.get("recommendation", "")),
            corrective_attempt=int(attempt_number),
            budget_remaining=max(0, int(task.get("review_correction_limit", 0)) - int(task.get("review_corrections", 0))),
        )
    emit_event(
        run_root, "task_repair_prepared", state=state, task_id=entry_new["id"], stage="T1",
        previous=str(entry["id"]), attempt=attempt_number,
        reason=str(reason or validation.get("failure_reason") or review.get("recommendation") or ""),
        escalate=bool(escalate),
    )
    TASKX.complete_operation(
        task, str(repair_operation["operation_id"]),
        detail=f"{repair_kind} correction attempt prepared",
        evidence=[str(output)],
    )
    return entry_new, output, _task


def task_return_command(args: argparse.Namespace) -> int:
    """Ingest one T1 worker return produced in any environment, then continue."""
    run_root, _state = resolve_and_load(args)
    source = Path(args.input).resolve()
    if not source.is_file():
        raise RuntimeError_(f"Return handoff input is missing: {source}")
    raw = read(source)
    text = extract_return_block(raw) or raw
    with run_state_lock(run_root, "task-return"):
        state = load_state(run_root)
        entry, packet = current_packet(state, allow_project_drift=True)
        if entry["stage"] != "T1":
            raise RuntimeError_("Task returns belong to a T1 task boundary; the current boundary is " + str(entry["stage"]))
        task, attempt = _current_task_binding(state, entry)
        ingest_operation = TASKX.begin_operation(
            task, kind="ingest-return", attempt_id=str(attempt.get("attempt_id", "")),
            detail=f"ingest operator-supplied return for {entry['id']}",
        )
        write_state(run_root, state)
        result = ingest_task_return(
            run_root, state, entry, packet, text,
            source_label=str(source),
            adapter_id=str(getattr(args, "adapter", "") or ""),
        )
        TASKX.complete_operation(
            task, str(ingest_operation["operation_id"]),
            detail="structured return recorded from an external session",
            evidence=[str(packet / "evidence" / "return-handoff.md")],
        )
        write_state(run_root, state)
    if result["status"] == "complete" and not getattr(args, "no_validate", False):
        with run_state_lock(run_root, "task-validate"):
            state = load_state(run_root)
            entry, packet = current_packet(state, allow_project_drift=True)
            summary = run_task_validation(
                run_root, state, entry, packet,
                timeout=int(getattr(args, "validate_timeout", getattr(args, "timeout", 120)) or 120),
            )
            write_state(run_root, state)
        if summary["status"] != "passed":
            return 2
        # The return's validation is the engine's; continue through the remaining
        # permitted actions (review when the plan requires it, then Proof Pass)
        # without asking the operator to trigger another command.
        return _task_run_continue(run_root, args, attempts_run=1)
    return 0


def task_validate_command(args: argparse.Namespace) -> int:
    """Independently validate the current returned T1 attempt."""
    run_root, _state = resolve_and_load(args)
    with run_state_lock(run_root, "task-validate"):
        state = load_state(run_root)
        entry, packet = current_packet(state, allow_project_drift=True)
        if entry["stage"] != "T1":
            raise RuntimeError_("Task validation belongs to a T1 boundary")
        summary = run_task_validation(
            run_root, state, entry, packet,
            timeout=int(getattr(args, "timeout", 120) or 120),
        )
        write_state(run_root, state)
    return 0 if summary["status"] == "passed" else 2


def task_repair_command(args: argparse.Namespace) -> int:
    """Prepare one bounded repair attempt from the settled failure."""
    run_root, _state = resolve_and_load(args)
    with run_state_lock(run_root, "task-repair"):
        state = load_state(run_root)
        if bool(getattr(args, "escalate", False)) and not str(getattr(args, "worker_role", "") or ""):
            order = list(TRANSPORT.WORKER_ROLES)
            current = str(worker_state(state).get("worker_role", "bulk")).strip() or "bulk"
            index = order.index(current) if current in order else 0
            setattr(args, "worker_role", order[min(index + 1, len(order) - 1)])
        entry, output, task = prepare_repair_attempt(
            run_root, state,
            escalate=bool(getattr(args, "escalate", False)),
            reason=str(getattr(args, "reason", "") or ""),
            args=args,
        )
        write_state(run_root, state)
    print(f"Done. A bounded repair attempt is prepared at {output}.")
    print(f"Task: {entry['id']} (attempt {len(task.get('attempts') or [])})")
    print("From you: nothing yet — run it with `ariadne.py task-run`, or perform it in this session and record the return with `ariadne.py task-return`.")
    return 0


def _task_plan_for(state: dict, task: dict) -> dict:
    """The recorded plan that prepared this task, newest first."""
    for candidate in reversed(state.get("task_plans") or []):
        if str(candidate.get("plan_id")) == str(task.get("plan_id")):
            return dict(candidate)
    return {}


def _render_targets(rendered: dict, *, request: str) -> list[dict]:
    """The bounded capture targets for one task: the surface, and the interactions it declared.

    Each target carries its materiality basis: the requirement for the surface's
    own viewport, and the declared interaction for each requested action. No
    target exists because nobody objected to it. An expectation rides on the
    target it belongs to: the route's own content on the surface target, and the
    interaction's *effect* on the interaction target, so a dead handler fails the
    capture that claims its effect.
    """
    target = dict(rendered.get("target") or {})
    route = str(target.get("route", "") or "/")
    basis = [{"basis": "REQUIREMENT", "reason": f"the task request names a rendered surface: {request[:140]}"}]
    surface_expect = [str(item) for item in target.get("expect") or ()]
    surface = RENDEREDC.plan.viewport_state(
        route=route, state="default", basis=basis,
        notes="the task's primary surface at the primary viewport",
    )
    if surface_expect:
        surface["expected_content"] = surface_expect
    rows = [surface]
    for index, action in enumerate(target.get("actions") or (), start=1):
        descriptor = dict(action) if isinstance(action, Mapping) else {"kind": "click", "selector": str(action)}
        kind = str(descriptor.pop("kind", "click") or "click")
        expect = [str(item) for item in descriptor.pop("expect", []) or []]
        row = RENDEREDC.plan.interaction_state(
            route=route,
            state=f"interaction-{index}-{kind}",
            action={"kind": kind, **descriptor},
            basis=[{
                "basis": "MATERIALITY",
                "reason": f"the task declares this interaction as required evidence ({kind} {descriptor.get('selector', '')})",
            }],
            notes="declared interaction capture",
        )
        if expect:
            row["expected_content"] = expect
        rows.append(row)
    return rows


def _project_serve_dir(project: Path, rendered: dict) -> Path:
    """The static surface to serve for a capture, inside the project and nowhere else."""
    target = dict(rendered.get("target") or {})
    raw = str(target.get("serve_dir", "") or "").strip()
    base = (project / raw).resolve() if raw else project.resolve()
    inside = base == project.resolve() or str(base).startswith(str(project.resolve()) + os.sep)
    if not inside:
        raise RuntimeError_(
            f"the render serve directory {raw!r} resolves outside the project; captures may only "
            "render the project's own surface"
        )
    if not base.is_dir():
        raise RuntimeError_(
            f"the render serve directory {base} does not exist; build the surface first "
            "(or pass --render-serve-dir at task planning)"
        )
    return base


def task_render_command(args: argparse.Namespace) -> int:
    """Capture the required browser-rendered acceptance evidence for this task.

    This is the one wiring between the T1 lifecycle and the AR-222 rendered
    pipeline: the same capture plan, adapter and evidence ladder the design
    workflow uses, bound to this task's revision. A missing browser is recorded
    as a blocked requirement, never as a pass, and nothing here can grant a gate
    or accept the task.
    """
    run_root, _state = resolve_and_load(args)
    with run_state_lock(run_root, "task-render"):
        state = load_state(run_root)
        entry, packet = current_packet(state, allow_project_drift=True)
        if entry["stage"] != "T1":
            raise RuntimeError_("Rendered acceptance belongs to a T1 task boundary")
        task, attempt = _current_task_binding(state, entry)
        if str(attempt.get("state")) != "validated":
            raise RuntimeError_(
                "Rendered acceptance captures the validated revision; the current attempt is "
                + str(attempt.get("state") or "unrecorded")
                + ". Validate first (task-validate), then capture."
            )
        plan = _task_plan_for(state, task)
        rendered = dict(plan.get("rendered_acceptance") or {})
        if not rendered.get("required"):
            print("Rendered acceptance is not required for this task; nothing was captured.")
            return 0
        result, code = _run_task_render(run_root, state, entry, packet, task, plan, rendered, args)
        write_state(run_root, state)
    if getattr(args, "json", False):
        print(json.dumps(result, indent=2, sort_keys=True, default=str))
    else:
        print(result.get("summary", ""))
    return code


def _run_task_render(
    run_root: Path,
    state: dict,
    entry: dict,
    packet: Path,
    task: dict,
    plan: dict,
    rendered: dict,
    args: argparse.Namespace,
) -> tuple[dict, int]:
    """The lock-protected capture attempt. Records its outcome either way."""
    project = Path(state["project"]).resolve()
    request = str(plan.get("request", task.get("objective", "")))
    task_revision = str(EXECUTION.task_revision(state, packet).get("revision_hash", ""))
    binding = RENDEREDC.source.bind(project)
    source_digest = str(binding.get("render_source_digest", ""))
    if TASKX.rendered_satisfied(task, revision_hash=task_revision, source_digest=source_digest):
        return {
            "status": "already-captured",
            "revision_hash": task_revision,
            "render_source_digest": source_digest,
            "summary": (
                "Rendered acceptance evidence for this exact revision is already recorded; "
                "no second capture was made."
            ),
        }, 0
    adapters = RENDEREDC.adapter.select_adapters(
        run_root, launch_command=[sys.executable, "--version"], allow_hosts=["127.0.0.1"],
    )
    browser = adapters.get("chromium-render")
    available, reason = browser.available() if browser is not None else (False, "no render adapter is registered")
    if not available:
        blocked_reason = (
            "RENDER_CAPABILITY_UNAVAILABLE: this task requires browser-rendered acceptance evidence, "
            "and no usable browser capture capability exists here: " + str(reason)
        )
        TASKX.record_rendered(task, status="blocked", packet_id=str(entry["id"]), blocked_reason=blocked_reason)
        emit_event(
            run_root, "task_rendered_blocked", state=state, task_id=entry["id"], stage="T1",
            reason=blocked_reason[:300],
        )
        append_log(
            run_root, "Rendered acceptance blocked", request[:160],
            blocked_reason, [], 
            "The requirement stays unresolved: this task cannot claim visual verification here.",
            "Provide a browser capture capability, or record the limitation and continue without a visual claim.",
        )
        return {
            "status": "blocked",
            "reason": blocked_reason,
            "summary": (
                "Rendered acceptance is REQUIRED and could not be captured: " + str(reason)
                + ". The requirement is recorded as unresolved; the task cannot claim visual success."
            ),
        }, 2
    implementer = find_implementer_execution(state, task_id=entry["id"])
    parent = str((implementer or {}).get("execution_id", ""))
    try:
        serve_dir = _project_serve_dir(project, rendered)
    except RuntimeError_ as error:
        blocked_reason = f"RENDER_SURFACE_UNAVAILABLE: {error}"
        TASKX.record_rendered(task, status="blocked", packet_id=str(entry["id"]), blocked_reason=blocked_reason)
        emit_event(
            run_root, "task_rendered_blocked", state=state, task_id=entry["id"], stage="T1",
            reason=blocked_reason[:300],
        )
        append_log(
            run_root, "Rendered acceptance blocked", request[:160], blocked_reason, [],
            "The requirement stays unresolved: this task cannot claim visual verification here.",
            "Provide the rendered surface (build it, or declare --render-serve-dir), or record the limitation.",
        )
        return {
            "status": "blocked",
            "reason": blocked_reason,
            "summary": (
                "Rendered acceptance is REQUIRED and could not be captured: " + str(error)
                + " The requirement is recorded as unresolved; the task cannot claim visual success."
            ),
        }, 2
    capture_execution, execution_problems = execution_for_task(
        state, task_id=entry["id"], role="validator",
        adapter="scripts/ariadne.py:task-render",
        invocation="task-render (AR-222 browser capture)",
        requested={"engine": "playwright"},
        packet=packet,
        reason=f"browser-rendered acceptance capture for {entry['id']}",
        reuse=False,
        parent=parent,
    )
    if execution_problems or capture_execution is None:
        raise RuntimeError_("Rendered capture execution rejected: " + "; ".join(execution_problems))
    execution_id = str(capture_execution.get("execution_id", ""))
    server = RENDEREDC.adapter.LocalServer(serve_dir)
    directory = run_root / RENDER.CAPTURE_DIR / f"task-{slug(str(entry['id']))}"
    directory.mkdir(parents=True, exist_ok=True)
    try:
        base_url = server.start()
        handler = Path(tempfile.gettempdir()) / f"ariadne-serve-{server.port}.py"
        capture_plan = RENDEREDC.plan.create_for_task(
            task_id=str(entry["id"]),
            request=request,
            binding=binding,
            target_surface=f"http://127.0.0.1:{server.port}/",
            launch_command=[sys.executable, str(handler), str(serve_dir), str(server.port)],
            targets=_render_targets(rendered, request=request),
        )
        browser.launch()
        try:
            manifest = RENDEREDC.evidence.execute(
                capture_plan,
                adapter=browser,
                binding=binding,
                directory=directory,
                base_url=base_url,
                allow_hosts=["127.0.0.1"],
                capture_execution=execution_id,
            )
        finally:
            browser.shutdown()
    except Exception as error:  # noqa: BLE001 - a capture error is a recorded failure, never a pass
        EXECUTION.fail(
            state, execution_id,
            source="capture-failed",
            evidence=[f"task-render failed for {entry['id']}: {error}"],
            detail="the browser capture could not complete; no rendered evidence was recorded",
        )
        blocked_reason = f"CAPTURE_FAILED: {error}"
        TASKX.record_rendered(task, status="blocked", packet_id=str(entry["id"]), blocked_reason=blocked_reason)
        emit_event(
            run_root, "task_rendered_blocked", state=state, task_id=entry["id"], stage="T1",
            reason=blocked_reason[:300],
        )
        append_log(
            run_root, "Rendered acceptance failed", request[:160], blocked_reason, [],
            "No rendered evidence was recorded; the visual requirement stays unresolved.",
            "Inspect the capture failure and retry task-render after the cause is addressed.",
        )
        return {
            "status": "failed",
            "reason": blocked_reason,
            "summary": "Rendered capture failed: " + str(error) + " — nothing was recorded as evidence.",
        }, 2
    finally:
        server.shutdown()
    captures = [row for row in manifest.get("captures") or () if isinstance(row, Mapping)]
    if str(manifest.get("status")) != "COMPLETE":
        skipped = "; ".join(
            f"{row.get('route')}/{row.get('state')}: {row.get('reason_skipped')}"
            for row in manifest.get("skipped") or ()
            if isinstance(row, Mapping)
        ) or "no capture targets succeeded"
        EXECUTION.fail(
            state, execution_id,
            source="capture-incomplete",
            evidence=[f"rendered evidence set {manifest.get('evidence_set_id')}: {manifest.get('status')}", skipped],
            detail="the capture set is incomplete; a partial render cannot prove the whole requirement",
        )
        blocked_reason = f"CAPTURE_INCOMPLETE ({manifest.get('status')}): {skipped[:400]}"
        TASKX.record_rendered(task, status="blocked", packet_id=str(entry["id"]), blocked_reason=blocked_reason)
        emit_event(
            run_root, "task_rendered_blocked", state=state, task_id=entry["id"], stage="T1",
            reason=blocked_reason[:300],
        )
        state["updated_at"] = now()
        return {
            "status": "blocked",
            "reason": blocked_reason,
            "summary": "Rendered capture was incomplete: " + skipped + " — the visual requirement stays unresolved.",
        }, 2
    records = RENDEREDC.evidence.record_evidence(
        state, manifest,
        task_id=str(entry["id"]),
        capture_execution=execution_id,
    )
    RENDEREDC.evidence.append(state, manifest)
    TASKX.record_rendered(
        task,
        status="captured",
        packet_id=str(entry["id"]),
        evidence_set_id=str(manifest.get("evidence_set_id", "")),
        capture_ids=[str(row.get("capture_id", "")) for row in captures],
        evidence_ids=[str(row.get("evidence_id", "")) for row in records],
        revision_hash=task_revision,
        render_source_digest=source_digest,
        manifest_path=str(directory / RENDEREDC.evidence.MANIFEST_NAME),
    )
    EXECUTION.complete(
        state, execution_id,
        result={
            "packet_id": entry["id"],
            "evidence_set_id": str(manifest.get("evidence_set_id", "")),
            "captures": len(captures),
            "render_source_digest": source_digest,
        },
        evidence=(str(directory / RENDEREDC.evidence.MANIFEST_NAME),),
    )
    emit_event(
        run_root, "task_rendered", state=state, task_id=entry["id"], stage="T1",
        evidence_set=str(manifest.get("evidence_set_id", "")),
        captures=len(captures),
        render_source_digest=source_digest[:16],
        execution=execution_id,
    )
    state["updated_at"] = now()
    state["next"] = (
        "Rendered acceptance is captured for this revision; continue with the independent review "
        "or Proof Pass."
    )
    append_log(
        run_root, "Rendered acceptance captured", request[:160],
        f"Evidence set {manifest.get('evidence_set_id')}: {len(captures)} capture(s) bound to "
        f"render source digest {source_digest[:12]} at revision {task_revision[:12]}.",
        [str(directory / RENDEREDC.evidence.MANIFEST_NAME)],
        "The captures were produced by the engine's AR-222 pipeline; they are evidence, not approval.",
        state["next"],
    )
    return {
        "status": "captured",
        "evidence_set_id": str(manifest.get("evidence_set_id", "")),
        "capture_ids": [str(row.get("capture_id", "")) for row in captures],
        "evidence_ids": [str(row.get("evidence_id", "")) for row in records],
        "revision_hash": task_revision,
        "render_source_digest": source_digest,
        "summary": (
            f"Captured {len(captures)} rendered surface(s) for {entry['id']} at revision "
            f"{task_revision[:12]} (render source {source_digest[:12]}); evidence set "
            f"{manifest.get('evidence_set_id')}."
        ),
    }, 0
