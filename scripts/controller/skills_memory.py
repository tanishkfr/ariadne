# scripts/ariadne.py, part 'skills_memory': external skills and project memory.
# Not a module: ariadne.py runs it in its own globals, so names resolve across parts.
from __future__ import annotations


def _parse_evidence_rows(values) -> list[dict]:
    """``kind=ref[:detail]`` command-line evidence anchors for one memory entry."""
    rows: list[dict] = []
    for raw in values or ():
        text = str(raw)
        kind, _, rest = text.partition("=")
        if not kind.strip() or not rest.strip():
            raise RuntimeError_(f"an evidence anchor must be kind=ref[:detail], not {text!r}")
        ref, _, detail = rest.partition(":")
        rows.append({"kind": kind.strip(), "ref": ref.strip(), "detail": detail.strip()})
    return rows


def skills_discover_command(args: argparse.Namespace) -> int:
    """Inspect trusted catalogues through metadata only. Nothing is written or executed."""
    payload = {"catalogs": [], "candidates": []}
    for raw in args.catalog or ():
        scan = XSKILLS.discover_catalog(Path(raw))
        payload["catalogs"].append({
            "path": str(raw), "available": scan["available"], "reason": scan.get("reason", ""),
            "count": len(scan.get("candidates") or ()),
        })
        for candidate in scan.get("candidates") or ():
            evaluation = XSKILLS.evaluate_candidate(candidate, native_registry=SKILLS.SKILL_REGISTRY)
            payload["candidates"].append(evaluation)
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, sort_keys=True, default=str))
        return 0
    for catalog in payload["catalogs"]:
        state = "available" if catalog["available"] else "unavailable: " + catalog["reason"]
        print(f"Catalogue {catalog['path']}: {state}, {catalog['count']} candidate(s)")
    for evaluation in payload["candidates"]:
        print(
            f"  - {evaluation.get('skill_id') or '(unnamed)'} v{evaluation.get('version') or '?'} "
            f"[{evaluation.get('status')}] {str(evaluation.get('description', ''))[:100]}"
        )
        for problem in evaluation.get("problems") or ():
            print(f"      problem: {problem}")
    print("Nothing was installed. Approve a candidate explicitly (skills-approve) to make it usable.")
    return 0


def _catalog_candidate(catalog: Path, skill_id: str) -> tuple[dict, dict]:
    scan = XSKILLS.discover_catalog(catalog)
    if not scan["available"]:
        raise RuntimeError_(f"the catalogue {catalog} is unavailable: {scan.get('reason', '')}")
    for candidate in scan.get("candidates") or ():
        if str(candidate.get("id", "")) == str(skill_id):
            return candidate, scan
    raise RuntimeError_(f"the catalogue {catalog} contains no skill named {skill_id!r}")


def skills_approve_command(args: argparse.Namespace) -> int:
    """Record a human approval binding one external skill id to one exact digest."""
    run_root, _state = resolve_and_load(args)
    catalog = Path(args.catalog)
    candidate, _scan = _catalog_candidate(catalog, str(args.skill))
    evaluation = XSKILLS.evaluate_candidate(candidate, native_registry=SKILLS.SKILL_REGISTRY)
    problems = XSKILLS.evaluation_problems(evaluation)
    if problems:
        raise RuntimeError_("the candidate evaluation is malformed: " + "; ".join(problems))
    families = [item.strip() for item in str(getattr(args, "families", "") or "").split(",") if item.strip()]
    with run_state_lock(run_root, "skills-approve"):
        state = load_state(run_root)
        approval = XSKILLS.approval_record(
            evaluation,
            identity=str(args.identity),
            scope_families=families,
            note=str(getattr(args, "note", "") or ""),
            catalog=str(catalog),
        )
        recorded_problems = XSKILLS.approval_problems(approval)
        if recorded_problems:
            raise RuntimeError_("the approval record is malformed: " + "; ".join(recorded_problems))
        state.setdefault("external_skill_approvals", []).append(approval)
        emit_event(
            run_root, "external_skill_approved", state=state, task_id="", stage="skills",
            skill=approval["skill_id"], digest=approval["digest"][:16], identity=approval["identity"],
        )
        write_state(run_root, state)
    if getattr(args, "json", False):
        print(json.dumps(approval, indent=2, sort_keys=True, default=str))
    else:
        print(
            f"Approved {approval['skill_id']} at digest {approval['digest'][:12]} for families "
            f"{', '.join(approval['scope']['families']) or 'none declared'}. "
            "Install it (skills-install) before a selection may use it."
        )
    return 0


def skills_install_command(args: argparse.Namespace) -> int:
    """Copy one approved external skill into the run's managed store."""
    run_root, _state = resolve_and_load(args)
    catalog = Path(args.catalog)
    candidate, _scan = _catalog_candidate(catalog, str(args.skill))
    with run_state_lock(run_root, "skills-install"):
        state = load_state(run_root)
        approval = None
        for item in state.get("external_skill_approvals") or ():
            if isinstance(item, dict) and str(item.get("skill_id", "")) == str(args.skill):
                approval = item
        if approval is None:
            raise RuntimeError_(
                f"{args.skill!r} has no recorded approval in this run; a discovery is not an installation"
            )
        store_root = run_root / XSKILLS.INSTALL_STORE_DIR
        result = XSKILLS.install_skill(
            Path(str(candidate.get("path", ""))), store_root,
            approval=approval, skill_id=str(args.skill),
        )
        if result.get("installed"):
            emit_event(
                run_root, "external_skill_installed", state=state, task_id="", stage="skills",
                skill=str(args.skill), digest=str(approval.get("digest", ""))[:16],
            )
            write_state(run_root, state)
    if getattr(args, "json", False):
        print(json.dumps(result, indent=2, sort_keys=True, default=str))
    else:
        print(
            f"Installed {args.skill} into {result.get('target')}. "
            + ("An identical digest was already installed." if not result.get("installed") else
               "The skill is selectable for its approved families; it grants no authority.")
        )
    return 0


def skills_status_command(args: argparse.Namespace) -> int:
    """The external-skill trust board: approvals, installs, digests, and staleness."""
    run_root, _state = resolve_and_load(args)
    state = load_state(run_root)
    approvals = [item for item in (state.get("external_skill_approvals") or ()) if isinstance(item, dict)]
    store_root = run_root / XSKILLS.INSTALL_STORE_DIR
    entries, rows = XSKILLS.registry_entries(
        store_root=store_root, approvals=approvals, native_registry=SKILLS.SKILL_REGISTRY,
    )
    payload = {
        "approvals": approvals,
        "registry_rows": rows,
        "installed": XSKILLS.installed_skills(store_root),
        "selectable": sorted(entries),
        "summary": XSKILLS.describe(rows),
    }
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, sort_keys=True, default=str))
        return 0
    print("EXTERNAL SKILLS")
    if not approvals:
        print("No external skill has been approved for this run.")
    for row in rows:
        marker = {"approved": "ok", "stale": "STALE", "rejected": "REFUSED", "untrusted": "missing"}.get(
            str(row.get("status")), str(row.get("status"))
        )
        print(f"  [{marker}] {row.get('skill_id')}: " + ("; ".join(row.get("reasons") or []) or "selectable"))
    print(payload["summary"])
    return 0


def memory_status_command(args: argparse.Namespace) -> int:
    """The project memory board. Read-only: nothing is captured or corrected here."""
    run_root, _state = resolve_and_load(args)
    state = load_state(run_root)
    payload = {
        "status": MEMORY.status(state),
        "problems": MEMORY.memory_problems(state),
        "proposals": [
            {
                "proposal_id": item.get("proposal_id"),
                "status": item.get("status"),
                "kind": item.get("kind"),
                "failure_kind": item.get("failure_kind"),
                "occurrences": item.get("occurrences"),
                "targets": item.get("targets"),
            }
            for item in MEMORY.proposals(state)
        ],
        "entries": [
            {
                "entry_id": item.get("entry_id"),
                "kind": item.get("kind"),
                "status": item.get("status"),
                "occurrences": item.get("occurrences"),
                "text": str(item.get("text", ""))[:200],
            }
            for item in MEMORY.entries(state)
        ],
    }
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, sort_keys=True, default=str))
        return 2 if payload["problems"] else 0
    view = payload["status"]
    print("PROJECT MEMORY")
    print(
        f"  {view['entries']} entr(ies), {view['active']} active; proposals: " + str(view["proposals"])
    )
    for kind, count in (view.get("by_kind") or {}).items():
        print(f"    {kind}: {count}")
    for row in payload["proposals"]:
        print(
            f"  [{row['status']}] {row['proposal_id']} {row['kind']} for {row['failure_kind'][:60]!r} "
            f"({row['occurrences']}x)"
        )
    for problem in payload["problems"]:
        print("  problem: " + problem)
    return 2 if payload["problems"] else 0


def memory_record_command(args: argparse.Namespace) -> int:
    """Record one durable project fact with its evidence anchors."""
    run_root, _state = resolve_and_load(args)
    evidence = _parse_evidence_rows(getattr(args, "evidence", None))
    with run_state_lock(run_root, "memory-record"):
        state = load_state(run_root)
        entry = MEMORY.record(
            state,
            kind=str(args.kind),
            text=str(args.text),
            evidence=evidence,
            recorded_by=str(getattr(args, "identity", "") or "operator"),
            families=[str(item) for item in (getattr(args, "family", None) or ())],
            paths=[str(item) for item in (getattr(args, "path", None) or ())],
            trust="human-declared" if str(getattr(args, "identity", "") or "").strip() else "engine-observed",
        )
        emit_event(
            run_root, "memory_recorded", state=state, task_id="", stage="memory",
            entry=str(entry.get("entry_id", "")), kind=str(entry.get("kind", "")),
        )
        write_state(run_root, state)
    if getattr(args, "json", False):
        print(json.dumps(entry, indent=2, sort_keys=True, default=str))
    else:
        print(
            f"Recorded {entry.get('entry_id')} ({entry.get('kind')}) with "
            f"{len(entry.get('evidence') or [])} evidence anchor(s); occurrences now "
            f"{entry.get('occurrences', 1)}."
        )
        print("Memory is data for later tasks; it grants nothing and is never policy.")
    return 0


def memory_correct_command(args: argparse.Namespace) -> int:
    """Correct one entry without deleting its history."""
    run_root, _state = resolve_and_load(args)
    with run_state_lock(run_root, "memory-correct"):
        state = load_state(run_root)
        result = MEMORY.correct(
            state,
            entry_id=str(args.entry),
            reason=str(args.reason),
            replacement_text=str(getattr(args, "text", "") or ""),
            identity=str(getattr(args, "identity", "") or ""),
        )
        emit_event(
            run_root, "memory_corrected", state=state, task_id="", stage="memory",
            entry=str(args.entry),
            replacement=str((result.get("replacement") or {}).get("entry_id", "")),
        )
        write_state(run_root, state)
    if getattr(args, "json", False):
        print(json.dumps(result, indent=2, sort_keys=True, default=str))
    else:
        print(
            f"Corrected {args.entry}: the original is kept and marked corrected"
            + (f"; replacement {result['replacement'].get('entry_id')} supersedes it."
               if result.get("replacement") else ".")
        )
    return 0


def memory_proposals_command(args: argparse.Namespace) -> int:
    """The repeated-failure enforcement proposals and their state."""
    run_root, _state = resolve_and_load(args)
    state = load_state(run_root)
    payload = {
        "proposals": MEMORY.proposals(state),
        "pending_candidates": MEMORY.enforcement_candidates(state),
    }
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, sort_keys=True, default=str))
        return 0
    if not payload["proposals"] and not payload["pending_candidates"]:
        print("No repeated failure has reached the enforcement threshold; nothing is proposed.")
        return 0
    for item in payload["proposals"]:
        authorization = dict(item.get("authorization") or {})
        print(
            f"  [{item.get('status')}] {item.get('proposal_id')} — {item.get('kind')}: "
            f"{str(item.get('statement', ''))[:120]}"
        )
        if authorization:
            print(f"      authorized by {authorization.get('kind')} ({authorization.get('identity') or authorization.get('task_id')})")
    for item in payload["pending_candidates"]:
        print(
            f"  [candidate] {item.get('kind')} for {str(item.get('failure_kind', ''))[:80]!r} "
            f"({item.get('occurrences')}x) — rerun a settling task command to record it"
        )
    return 0


def memory_authorize_command(args: argparse.Namespace) -> int:
    """Authorize one proposal: by a human identity, or by a covering task's scope."""
    run_root, _state = resolve_and_load(args)
    with run_state_lock(run_root, "memory-authorize"):
        state = load_state(run_root)
        task_flag = str(getattr(args, "task", "") or "")
        identity = str(getattr(args, "identity", "") or "")
        if task_flag:
            task = TASKX.find_task(state, task_flag)
            if task is None:
                raise RuntimeError_(f"no recorded task {task_flag!r} in this run")
            plan = _task_plan_for(state, task)
            scope = [str(item) for item in (plan.get("scope") or {}).get("declared") or ()]
            result = MEMORY.authorize_for_task(
                state, str(args.proposal), task_scope=scope, task_id=task_flag,
            )
        elif identity:
            result = MEMORY.authorize_by_human(
                state, str(args.proposal), identity=identity,
                reason=str(getattr(args, "reason", "") or ""),
            )
        else:
            raise RuntimeError_(
                "authorising a proposal needs either --identity (a human decision) or "
                "--task (a recorded task whose scope already covers the proposal's targets)"
            )
        if result.get("authorized"):
            emit_event(
                run_root, "enforcement_authorized", state=state, task_id=task_flag, stage="memory",
                proposal=str(args.proposal),
                kind=str((result.get("proposal") or {}).get("authorization", {}).get("kind", "")),
            )
            write_state(run_root, state)
    if getattr(args, "json", False):
        print(json.dumps(result, indent=2, sort_keys=True, default=str))
    else:
        print(("Authorized: " if result.get("authorized") else "Not authorized: ") + str(result.get("reason", "")))
        print("Authorization does not implement the correction; implementation evidence is recorded when it exists.")
    return 0 if result.get("authorized") else 2


def _memory_settle(run_root: Path, state: dict) -> dict:
    """Derive memory from settled facts and propose corrections for repeats.

    Called at the points where evidence settles (validation, review, acceptance).
    Idempotent by construction: identical facts collapse into occurrence counts,
    and no proposal is duplicated. It runs engine-side only and cannot be
    reached from a worker return.
    """
    head = ""
    tasks = [item for item in (state.get("tasks") or ()) if isinstance(item, dict)]
    if tasks:
        head = str((tasks[-1].get("baseline") or {}).get("head", ""))
    captured = MEMORY.capture_from_state(state, head=head)
    candidates = MEMORY.enforcement_candidates(state)
    added = MEMORY.record_proposals(state, candidates)
    auto_authorized: list[str] = []
    if tasks:
        current = tasks[-1]
        plan = _task_plan_for(state, current)
        scope = [str(item) for item in (plan.get("scope") or {}).get("declared") or ()]
        for proposal in added:
            decision = MEMORY.authorize_for_task(
                state, str(proposal.get("proposal_id", "")),
                task_scope=scope, task_id=str(current.get("task_id", "")),
            )
            if decision.get("authorized"):
                auto_authorized.append(str(proposal.get("proposal_id", "")))
    for proposal_id in auto_authorized:
        emit_event(
            run_root, "enforcement_authorized", state=state, task_id=str(tasks[-1].get("task_id", "")) if tasks else "",
            stage="memory", proposal=proposal_id, kind="task-scope",
        )
    if captured.get("recorded"):
        emit_event(
            run_root, "memory_captured", state=state, task_id="", stage="memory",
            recorded=int(captured.get("recorded", 0)),
            occurrences=int(captured.get("occurrences", 0)),
        )
    for proposal in added:
        emit_event(
            run_root, "enforcement_proposed", state=state, task_id="", stage="memory",
            proposal=str(proposal.get("proposal_id", "")),
            kind=str(proposal.get("kind", "")),
            occurrences=int(proposal.get("occurrences", 0) or 0),
        )
    return {"captured": captured, "proposed": len(added), "authorized": len(auto_authorized)}
