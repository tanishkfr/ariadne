# scripts/ariadne.py, part 'evidence': engine events, host, capabilities, proof and migration.
# Not a module: ariadne.py runs it in its own globals, so names resolve across parts.
from __future__ import annotations


def execution_status_command(args: argparse.Namespace) -> int:
    """Show what the engine created, routed, decided and failed. Read-only."""
    run_root, state = resolve_and_load(args)
    report = EXECUTION.status_report(state)
    context_decision = ROUTING.latest(state, "context_decisions")
    payload = {
        "run_id": state.get("run_id"),
        "executions": report["executions"],
        "open_executions": report["open"],
        "rows": report["rows"],
        "failures": report["failures"],
        "failure_classes": report["failure_classes"],
        "characterisation": ROUTING.latest(state, "characterisations"),
        "routing": ROUTING.latest(state, "routing_decisions"),
        "context": CONTEXT.summarise(context_decision) if context_decision else {},
        "context_policy_version": CONTRACTS.POLICY_VERSION,
        "events": EVENTS.summarise(run_root),
        "recoveries": [item for item in (state.get("recoveries") or []) if isinstance(item, dict)],
    }
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0
    print(f"Executions: {report['executions']} recorded, {report['open']} open.")
    for row in report["rows"][-8:]:
        mismatch = " (requested/reported mismatch)" if row.get("mismatch") else ""
        print(f"  {row['execution_id']} {row['role']} {row['state']} task={row['task_id']}{mismatch}")
    characterisation = payload["characterisation"]
    if characterisation:
        print(
            f"Task: {characterisation['task_type']['value']}; difficulty "
            f"{characterisation['difficulty']['value']}; stakes {characterisation['stakes']['value']}."
        )
    routing = payload["routing"]
    if routing:
        print(f"Route: {ROUTING.describe(routing)}")
    if payload["context"]:
        print("Context: " + CONTEXT.describe(context_decision))
    if report["failure_classes"]:
        print("Failure classes recorded: " + ", ".join(report["failure_classes"]))
    print(f"Engine events: {payload['events']['events']} in {payload['events']['path']}")
    return 0


def engine_events_command(args: argparse.Namespace) -> int:
    """Print the canonical append-only engine event log."""
    run_root = resolve_run_root(args)
    events = EVENTS.read(run_root, limit=int(getattr(args, "limit", 50) or 50))
    payload = {
        "path": str(EVENTS.log_path(run_root)),
        "integrity_problems": EVENTS.integrity_problems(run_root),
        "events": events,
    }
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0
    print(f"Engine events ({len(events)} shown) — {payload['path']}")
    for event in events:
        execution = f" execution={event.get('execution')}" if event.get("execution") else ""
        print(f"  {event.get('seq')}. {event.get('type')} {event.get('task_id')}{execution}")
    if payload["integrity_problems"]:
        print("Integrity: " + "; ".join(payload["integrity_problems"]))
    return 0


def host_status_command(args: argparse.Namespace) -> int:
    """Print the versioned read-only host projection."""
    run_root, state = resolve_and_load(args)
    state["run_root"] = str(run_root)
    report = task_report(state)
    view = HOST.status(state, task_report=report)
    if getattr(args, "json", False):
        print(json.dumps(view, indent=2, sort_keys=True, default=str))
        return 0
    task = view["task"]
    print(f"Task:        {task['task_id']} ({task['lifecycle_state']})")
    print(f"Stage:       {task['stage'] or 'unrecorded'}")
    print(f"Revision:    {task['repository_revision'][:12] or 'UNKNOWN'}")
    print(f"Validation:  {view['verification']['last_validation']['status']}")
    print(f"Review:      {view['verification']['review']['outcome']}")
    print(f"Proof:       {view['verification']['proof']['proof_id'] or 'none'} "
          f"{view['verification']['proof']['acceptance_state']}")
    print(f"Gate:        {view['authority']['pending_gate'] or 'none pending'}")
    print(f"Cursor:      {view['events']['cursor']['seq']}")
    print("Read-only:   this surface cannot approve, validate, review or accept.")
    return 0


def host_events_command(args: argparse.Namespace) -> int:
    """Print one durable event page after a cursor; never replays blindly."""
    run_root, _state = resolve_and_load(args)
    cursor = None
    raw = str(getattr(args, "cursor", "") or "")
    if raw:
        try:
            cursor = json.loads(raw)
        except json.JSONDecodeError:
            raise RuntimeError_("--cursor must be the JSON cursor object host-status returned")
        if not isinstance(cursor, dict):
            raise RuntimeError_("--cursor must be a JSON object")
    page = HOST.event_page(run_root, cursor=cursor, limit=int(getattr(args, "limit", 100) or 100))
    if getattr(args, "json", False):
        print(json.dumps(page, indent=2, sort_keys=True, default=str))
    else:
        print(f"Host events: {page['status']} ({len(page.get('events') or [])} shown)")
        for row in page.get("events") or []:
            print(f"  {row['seq']}. {row['type']} {row['task_id']}")
        print(f"Next cursor: {page['next_cursor']['seq']} {page['next_cursor']['digest'][:12]}")
        if page.get("integrity_problems"):
            print("Integrity: " + "; ".join(page["integrity_problems"]))
    return 0 if page.get("status") in ("OK", "EMPTY") else 1


def capability_probe_from_spec(
    spec: dict, *, run_root: Path, reference_adapters: dict, capture_adapters: dict,
):
    """Build one deterministic capability probe from a declared input object."""
    kind = str(spec.get("kind", "") or "")
    family = str(spec.get("family", "tool") or "tool")
    capability_id = str(spec.get("capability_id", "") or "")
    adapter = str(spec.get("adapter", "") or "")
    if kind == "executable":
        return CAPABILITIES.ExecutableProbe(
            str(spec.get("command", "") or capability_id), capability_id=capability_id,
            adapter=adapter, family=family,
        )
    if kind == "fixture-command":
        argv = [str(item) for item in (spec.get("argv") or [])]
        if not argv:
            raise RuntimeError_("a fixture-command probe needs argv")
        probe_root = Path(run_root) / "capability-probes" / (slug(capability_id or argv[0]) or "probe")
        return CAPABILITIES.FixtureCommandProbe(
            argv, cwd=probe_root, capability_id=capability_id or argv[0],
            adapter=adapter, family=family,
            timeout=int(spec.get("timeout", CAPABILITIES.DEFAULT_PROBE_TIMEOUT) or CAPABILITIES.DEFAULT_PROBE_TIMEOUT),
            expect_returncode=int(spec.get("expect_returncode", 0) or 0),
        )
    if kind == "adapter-method":
        pool = {**dict(reference_adapters or {}), **dict(capture_adapters or {})}
        adapter_id = adapter or str(spec.get("adapter_id", "") or "")
        target = pool.get(adapter_id)
        if target is None:
            raise RuntimeError_(
                f"no declared adapter matches {adapter_id!r}; a probe cannot invent an adapter surface"
            )
        return CAPABILITIES.AdapterMethodProbe(target, capability_id, family=family)
    raise RuntimeError_(f"unsupported capability probe kind: {kind!r}")


def adapter_conformance_command(args: argparse.Namespace) -> int:
    """Report the shared worker-adapter conformance matrix (read-only)."""
    matrix = TASKX.conformance_matrix()
    if getattr(args, "json", False):
        print(json.dumps(matrix, indent=2, sort_keys=True, default=str))
        return 0
    print("ADAPTER CONFORMANCE")
    for row in matrix["adapters"]:
        print(
            f"  {row['adapter']:<14} {row['verdict']:<20} "
            f"available={'yes' if row['available'] else 'no'}"
        )
        if row.get("discovery"):
            print(f"    discovery: {row['discovery']}")
        if row.get("failed"):
            print("    failed: " + ", ".join(row["failed"]))
    print()
    print("Live-qualified: " + (", ".join(matrix["live"]) or "none"))
    print("Declared / not live: " + (", ".join(matrix["not_live"]) or "none"))
    print("A declaration is not an integration; live checks are recorded only when executed.")
    return 0


def capabilities_command(args: argparse.Namespace) -> int:
    """Declare, probe and inspect capability evidence. Read-only unless --input is given."""
    run_root, state = resolve_and_load(args)
    state["run_root"] = str(run_root)
    project = Path(state["project"])
    payload = load_design_input(args.input) if getattr(args, "input", None) else {}
    if payload and not isinstance(payload, dict):
        raise RuntimeError_("capability input must be a JSON object")
    fixture = design_fixture(payload if isinstance(payload, dict) else None)
    reference_adapters, capture_adapters = design_adapters(state, project, fixture)
    declared_rows: list[dict] = []
    probe_rows: list[dict] = []
    for item in (payload.get("declarations") or []) if isinstance(payload, dict) else []:
        record = CAPABILITIES.declare(
            state,
            capability_id=str(item.get("capability_id", "")),
            adapter=str(item.get("adapter", "")),
            family=str(item.get("family", "tool")),
            available=bool(item.get("available", True)),
            reason=str(item.get("reason", "")),
            version=str(item.get("version", "")),
            provider=str(item.get("provider", "")),
            model=str(item.get("model", "")),
            runtime=str(item.get("runtime", "")),
        )
        declared_rows.append(record)
        emit_event(
            run_root, "capability_declared", state=state, task_id=str(item.get("task_id", "") or ""),
            capability=str(record["capability_id"]), adapter=str(record["adapter"]),
            family=str(record["family"]), status=str(record["status"]),
        )
    for item in (payload.get("probes") or []) if isinstance(payload, dict) else []:
        probe = capability_probe_from_spec(
            dict(item), run_root=run_root, reference_adapters=reference_adapters,
            capture_adapters=capture_adapters,
        )
        outcome = CAPABILITIES.run_probe(state, probe)
        probe_rows.append(outcome)
        event_type = "capability_verified" if outcome["status"] == "VERIFIED" else "capability_observed"
        emit_event(
            run_root, event_type, state=state, task_id=str(item.get("task_id", "") or ""),
            capability=str(probe.capability_id), adapter=str(probe.adapter),
            family=str(probe.family), status=str(outcome["status"]),
            mechanism=str(probe.mechanism()), reason=str(outcome.get("reason", "")),
        )
    if declared_rows or probe_rows:
        state["updated_at"] = now()
        write_state(run_root, state)
    family_filter = str(getattr(args, "family", "") or "")
    adapter_filter = str(getattr(args, "adapter", "") or "")
    registry_rows = [
        dict(row) for row in CAPABILITIES.records(state)
        if (not family_filter or str(row.get("family", "")) == family_filter)
        and (not adapter_filter or str(row.get("adapter", "")) == adapter_filter)
    ]
    report = {
        "summary": CAPABILITIES.summarise(state),
        "records": registry_rows,
        "declared": declared_rows,
        "probes": probe_rows,
        "reference_capabilities": REFERENCES.capability_matrix(reference_adapters),
        "capture_capabilities": RENDER.capability_matrix(capture_adapters),
    }
    if getattr(args, "json", False):
        print(json.dumps(report, indent=2, sort_keys=True, default=str))
        return 0
    print(
        f"Capabilities: {report['summary']['records']} observation(s); "
        f"declared {report['summary']['statuses'].get('declared', 0)}, "
        f"available {report['summary']['statuses'].get('available', 0)}, "
        f"exercised {report['summary']['statuses'].get('exercised', 0)}, "
        f"verified {report['summary']['statuses'].get('verified', 0)}, "
        f"unavailable {report['summary']['statuses'].get('unavailable', 0)}."
    )
    for row in registry_rows[-10:]:
        print("  " + CAPABILITIES.describe(row))
    if probe_rows:
        for outcome in probe_rows:
            print(f"  probe {outcome['probe']['probe']} -> {outcome['status']} {outcome.get('reason', '')}".rstrip())
    return 0


def verify_command(args: argparse.Namespace) -> int:
    """Record or inspect a verification claim. A declaration never verifies itself."""
    run_root, state = resolve_and_load(args)
    state["run_root"] = str(run_root)
    if getattr(args, "status", False):
        current = None
        dependency_values = getattr(args, "dependency", None) or []
        if dependency_values:
            current = {}
            for item in dependency_values:
                name, _, value = str(item).partition("=")
                current[name.strip()] = value.strip()
        report = VERIFICATION.status(state, subject=str(getattr(args, "subject", "") or ""), current=current)
        payload = {"status": report, "summary": VERIFICATION.summarise(state)}
        if getattr(args, "json", False):
            print(json.dumps(payload, indent=2, sort_keys=True, default=str))
        else:
            print(f"Verification: {report['level']} across {report['records']} record(s).")
            for row in report["details"][-8:]:
                print(f"  {row['verification_id']} {row['level']} {row['subject']}: {row['claim']}")
        return 0
    payload = load_design_input(args.input) if getattr(args, "input", None) else {}
    if not isinstance(payload, dict) or not payload:
        raise RuntimeError_("verify needs --input with the claim to record, or --status to inspect")
    emit_event(
        run_root, "verification_started", state=state, task_id=str(payload.get("task_id", "") or ""),
        subject=str(payload.get("subject", "")), level=str(payload.get("level", "")),
        execution=str(payload.get("execution", "") or ""),
    )
    try:
        record = VERIFICATION.create(
            state,
            subject=str(payload.get("subject", "")),
            claim=str(payload.get("claim", "")),
            level=str(payload.get("level", "OBSERVED")),
            method=str(payload.get("method", "")),
            execution_id=str(payload.get("execution", "") or ""),
            verifier_execution_id=str(payload.get("verifier_execution", "") or ""),
            revision=str(payload.get("revision", "") or ""),
            evidence=payload.get("evidence") or [],
            reproduced_artifact=payload.get("reproduced_artifact") or None,
            dependencies=payload.get("dependencies") or {},
            limitations=payload.get("limitations") or [],
            task_id=str(payload.get("task_id", "") or ""),
            subject_type=str(payload.get("subject_type", "") or ""),
            observed_anchor=str(payload.get("observed_anchor", "") or ""),
        )
    except CONTRACTS.ContractError as exc:
        emit_event(
            run_root, "verification_failed", state=state, task_id=str(payload.get("task_id", "") or ""),
            subject=str(payload.get("subject", "")), reason=str(exc),
        )
        write_state(run_root, state)
        raise
    event_type = {
        "OBSERVED": "verification_observed",
        "REPRODUCED": "verification_reproduced",
        "INDEPENDENTLY_REPRODUCED": "verification_reproduced",
        "VERIFIED": "verification_reproduced",
    }.get(str(record.get("level", "")), "verification_observed")
    emit_event(
        run_root, event_type, state=state, task_id=str(payload.get("task_id", "") or ""),
        subject=str(record["subject"]), verification=str(record["verification_id"]),
        level=str(record["level"]), execution=str(record.get("execution_id", "")),
    )
    state["updated_at"] = now()
    write_state(run_root, state)
    if getattr(args, "json", False):
        print(json.dumps({"record": record, "summary": VERIFICATION.summarise(state)}, indent=2, sort_keys=True, default=str))
        return 0
    print(f"Recorded {VERIFICATION.describe(record)}")
    return 0


def _read_text_arg(value: str | None, what: str) -> str:
    if not value:
        raise RuntimeError_(f"Proof Pass needs {what}")
    path = Path(str(value))
    if path.is_file():
        return path.read_text(encoding="utf-8")
    return str(value)


def _work_ref_for_args(args: argparse.Namespace) -> str:
    """The CLI's contribution to the pass revision: the named work root.

    The implementation fingerprint is deliberately not composed here -- the
    Proof Pass binds the implementation itself (``PROOF.verify_task``), so the
    CLI, APIs and MCP doors cannot drift into weighing the same work at
    different revisions.
    """
    work_root = getattr(args, "work_root", None) or getattr(args, "against", None)
    # --against names the task/spec file; --work-root names the work directory.
    # When only --against is given, the digest binds task text + work root path.
    ref = ""
    work_path = getattr(args, "work_root", None)
    if work_path:
        root = Path(str(work_path)).resolve()
        if not root.exists():
            raise RuntimeError_(f"work root does not exist: {work_path}")
        names = sorted(p.name for p in root.iterdir())[:50]
        ref = str(root) + "|" + "|".join(names)
    elif work_root and not Path(str(work_root)).is_file():
        ref = str(work_root)
    return ref


def proof_verify_command(args: argparse.Namespace) -> int:
    """AR-224 Proof Pass: original request + work in, Proof Receipt out.

    Legacy `verify --input/--status` still routes to verify_command; this is the
    outcome-oriented surface. Zero-arg form resolves the single active contract
    and refuses ambiguity rather than choosing.
    """
    # legacy compatibility: explicit old flags keep old semantics
    if getattr(args, "input", None) or getattr(args, "status", False):
        return verify_command(args)
    run_root, state = resolve_and_load(args)
    state["run_root"] = str(run_root)
    against = getattr(args, "against", None)
    inline_task = getattr(args, "task", None)
    task_text = ""
    task_id = str(getattr(args, "task_id", "") or "")
    if against:
        task_text = _read_text_arg(against, "--against task/spec")
        if not task_id and Path(str(against)).is_file():
            task_id = Path(str(against)).stem or "proof-task"
    elif inline_task:
        task_text = _read_text_arg(inline_task, "--task text")
    else:
        # zero-arg: current context must uniquely identify the contract
        contract_record = PROOF.resolve_zero_arg(state, task_id=task_id)
        task_text = str(contract_record.get("source_text", ""))
        task_id = str(contract_record.get("task_id", "") or task_id)
        if not task_text.strip():
            raise RuntimeError_("current context names a contract with no retrievable request text; supply --against")
    if not task_id:
        task_id = "proof-task"
    statements: list[str] = []
    claims_arg = getattr(args, "claims", None)
    if claims_arg:
        raw = _read_text_arg(claims_arg, "--claims")
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                statements = [str(s) for s in parsed]
            elif isinstance(parsed, dict) and isinstance(parsed.get("claims"), list):
                statements = [str(s) for s in parsed["claims"]]
            else:
                statements = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        except json.JSONDecodeError:
            statements = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    explicit_digest = str(getattr(args, "work_digest", "") or "").strip()
    if explicit_digest and not re.fullmatch(r"[0-9a-f]{16,64}", explicit_digest):
        raise RuntimeError_("work digest must be hex 16-64 chars")
    try:
        receipt = PROOF.verify_task(
            state, task_text=task_text, work_ref=_work_ref_for_args(args),
            work_digest=explicit_digest, task_id=task_id,
            completion_statements=tuple(statements),
        )
    except CONTRACTS.ContractError as exc:
        raise RuntimeError_(str(exc)) from exc
    state["updated_at"] = now()
    write_state(run_root, state)
    code = PROOF.exit_code_for(str(receipt.get("acceptance_state", "")))
    if getattr(args, "json", False):
        print(json.dumps(receipt, indent=2, sort_keys=True, default=str))
        return code
    print(PROOF.format_human(receipt, task_title=task_text[:80]))
    mapping = receipt.get("validation_mapping") if isinstance(receipt, dict) else None
    if isinstance(mapping, dict):
        for row in mapping.get("recorded") or []:
            print(
                "Recorded engine validation as TEST evidence: packet "
                f"{row.get('source_record_id', '')} ({row.get('evidence_id', '')})."
            )
        for row in mapping.get("refused") or []:
            print(
                "Refused recorded engine validation "
                f"{row.get('packet_id') or '(unknown packet)'}: {row.get('reason', 'no reason recorded')}"
            )
    return code


def proof_show_command(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    proof_id = str(getattr(args, "proof_id", "") or getattr(args, "proof", "") or "").strip()
    if not proof_id:
        raise RuntimeError_("supply a proof id (VP-NNNN)")
    row = PROOF.get_receipt(state, proof_id)
    if row is None:
        raise RuntimeError_(f"no proof receipt {proof_id!r}")
    if getattr(args, "json", False):
        print(json.dumps(row, indent=2, sort_keys=True, default=str))
        return 0
    print(PROOF.format_human(row))
    return 0


def proof_compare_command(args: argparse.Namespace) -> int:
    run_root, state = resolve_and_load(args)
    before = str(getattr(args, "before", "") or "").strip() or str(getattr(args, "proof_a", "") or "").strip()
    after = str(getattr(args, "after", "") or "").strip() or str(getattr(args, "proof_b", "") or "").strip()
    # positional: `ariadne compare VP-001 VP-002`
    rest = getattr(args, "proofs", None) or []
    if (not before or not after) and len(rest) >= 2:
        before, after = str(rest[0]), str(rest[1])
    if not before or not after:
        raise RuntimeError_("supply two proof ids to compare")
    try:
        comp = PROOF.compare_receipts(PROOF.get_receipt(state, before), PROOF.get_receipt(state, after))
    except CONTRACTS.ContractError as exc:
        raise RuntimeError_(str(exc)) from exc
    if comp is None:
        raise RuntimeError_("comparison refused")
    if getattr(args, "json", False):
        print(json.dumps(comp, indent=2, sort_keys=True, default=str))
        return 0
    print(PROOF.format_comparison_human(comp))
    return 0


def provenance_command(args: argparse.Namespace) -> int:
    """Inspect engine-bound execution provenance. Read-only unless an observation is recorded."""
    run_root, state = resolve_and_load(args)
    execution_id = str(getattr(args, "execution", "") or "")
    source = str(getattr(args, "provider_source", "") or "")
    if source:
        if not execution_id:
            raise RuntimeError_("recording a provider observation needs --execution")
        observation = PROVENANCE.record_provider_observation(
            state, execution_id,
            provider=str(getattr(args, "provider_name", "") or ""),
            model=str(getattr(args, "provider_model", "") or ""),
            request_id=str(getattr(args, "provider_request_id", "") or ""),
            run_id=str(getattr(args, "provider_run_id", "") or ""),
            source=source,
        )
        emit_event(
            run_root, "execution_identity_observed", state=state, execution=execution_id,
            provider=str(observation.get("provider", "")), model=str(observation.get("model", "")),
            observer=str(observation.get("source", "")), request_id=str(observation.get("request_id", "")),
        )
        state["updated_at"] = now()
        write_state(run_root, state)
    if execution_id:
        payload = {
            "provenance": PROVENANCE.execution_provenance(state, execution_id),
            "observation_check": PROVENANCE.verify_observation_chain(state, execution_id),
            "usage": EXECUTION.usage_view(state, execution_id),
        }
    else:
        task_id = str(getattr(args, "task_id", "") or "")
        rows = [
            PROVENANCE.execution_provenance(state, str(record.get("execution_id", "")))
            for record in PROVENANCE.executions(state)
            if not task_id or str(record.get("task_id", "")) == task_id
        ]
        payload = {"executions": rows, "telemetry": EXECUTION.telemetry_summary(state)}
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, sort_keys=True, default=str))
        return 0
    if execution_id:
        view = payload["provenance"]
        print(f"{view['execution_id']} {view['role']} {view['state']} task={view['task_id']}")
        for field in ("provider", "model"):
            claim = view["claims"][field]
            print(f"  {field}: {claim['value']} ({claim['level']})")
        if view["provider_request_id"]:
            print(f"  provider request: {view['provider_request_id']}")
        print(f"  provenance digest: {view['provenance_digest'][:16]}")
        if not payload["observation_check"]["ok"]:
            print("  observation problems: " + "; ".join(payload["observation_check"]["problems"]))
        return 0
    print(f"Executions: {len(payload['executions'])}")
    for row in payload["executions"][-10:]:
        claims = row["claims"]
        print(
            f"  {row['execution_id']} {row['role']} {row['state']} "
            f"provider={claims['provider']['value']} ({claims['provider']['level']}) "
            f"model={claims['model']['value']} ({claims['model']['level']})"
        )
    return 0


def recover_command(args: argparse.Namespace) -> int:
    """Inspect divergences and, where a safe action exists, apply it explicitly."""
    run_root, state = resolve_and_load(args)
    apply_action = str(getattr(args, "apply", "") or "")
    if not apply_action:
        proposals = RECOVERY.propose(run_root, state, target=str(getattr(args, "target", "") or ""))
        if args.json:
            print(json.dumps(proposals, indent=2, sort_keys=True))
            return 0 if proposals.get("status") == "clean" else 2
        if proposals["status"] == "clean":
            print("Clean. No divergence is recorded.")
            return 0
        print("Divergences found:")
        for item in proposals["proposals"]:
            safe = "safe" if item.get("safe") else "REFUSED"
            print(f"- {item.get('finding')} [{safe}] {item.get('target')}: {item.get('reason')}")
            if item.get("action"):
                print(f"  apply: --apply {item['action']} --target {item['target']}")
        return 2
    identity = str(getattr(args, "identity", "") or "")
    reason = str(getattr(args, "reason", "") or "")
    if not identity or not reason:
        raise RuntimeError_("--apply requires --identity and --reason so the recovery is attributable")
    target = str(getattr(args, "target", "") or "")
    proposals = RECOVERY.propose(run_root, state, target=target, action=apply_action)
    if not proposals["proposals"]:
        raise RuntimeError_("No current divergence matches that recovery request")
    if len(proposals["proposals"]) > 1 and not target:
        raise RuntimeError_("Several divergences match; name one with --target")
    proposal = proposals["proposals"][0]
    emit_event(
        run_root, "recovery_proposed", state=state, task_id=proposal.get("target", ""),
        action=apply_action, safe=bool(proposal.get("safe")), reason=str(proposal.get("reason", "")),
    )
    packet_entry = None
    if apply_action == "adopt-packet":
        packet_id = str(proposal["target"])
        packet_dir = run_root / packet_id
        manifest_path = packet_dir / TRANSPORT.MANIFEST_NAME
        if not manifest_path.is_file():
            raise RuntimeError_("The orphan packet directory has no manifest; nothing was changed")
        orphan_manifest = json.loads(read(manifest_path))
        stage = str(orphan_manifest.get("stage", ""))
        packet_entry = {
            "id": packet_id,
            "stage": stage,
            "path": str(packet_dir),
            "reasoner_output_baseline": reasoner_output_baseline(Path(state["project"]), stage),
        }
    state, record = RECOVERY.apply(
        run_root, state, action=apply_action, target=str(proposal["target"]),
        identity=identity, reason=reason, project=Path(state["project"]),
        packet_entry=packet_entry, policy=POLICY,
    )
    state["updated_at"] = now()
    state["next"] = f"Recovery applied: {apply_action} on {record['target']}."
    write_state(run_root, state)
    emit_event(
        run_root, "recovery_applied", state=state, task_id=str(record["target"]),
        action=apply_action, recovery=str(record["recovery_id"]), identity=identity,
        outcome="applied", reason=reason,
    )
    append_log(
        run_root,
        f"Recovery {apply_action} applied",
        "An operator resolved a known interruption state through the engine's own transition boundary.",
        f"{record['recovery_id']}: {record['reason']}",
        [str(record.get("before", "")), str(record.get("after", ""))],
        "; ".join(str(item) for item in record.get("evidence", [])) or "no additional evidence",
        state["next"],
    )
    print(f"Done. {apply_action} was applied to {record['target']} and recorded as {record['recovery_id']}.")
    return 0


def runtime_version() -> str:
    """The release version this runtime tree carries (VERSION is canonical)."""
    path = ROOT / "VERSION"
    return read(path).strip() if path.is_file() else "unknown"


def migrate_command(args: argparse.Namespace) -> int:
    """Inspect, apply or roll back the explicit v1 -> v2 run-state migration."""
    run_root = resolve_run_root(args)
    if getattr(args, "rollback", False):
        action = "rollback"
    elif getattr(args, "apply", False):
        action = "apply"
    else:
        action = "plan"
    try:
        if action == "plan":
            value = MIGRATION.plan(run_root)
        elif action == "apply":
            value = MIGRATION.apply(run_root)
        else:
            value = MIGRATION.rollback(run_root)
    except CONTRACTS.ContractError as exc:
        print(f"STOPPED: {exc}")
        return 1
    sys.stdout.write(MIGRATION.render(value))
    if action != "plan":
        evidence = value.get("evidence") or value.get("rollback") or {}
        append_log(
            run_root,
            f"Migration {action}",
            "The operator ran the explicit v1 -> v2 run-state migration.",
            "migrated" if action == "apply" else "rolled back to the preserved pre-migration bytes",
            [str(evidence.get("backup") or evidence.get("restored_from") or "")],
            json.dumps(evidence, sort_keys=True),
            "Continue with the normal Ariadne commands." if action == "apply"
            else "The migrated state is preserved if it is needed again.",
        )
    return 0
