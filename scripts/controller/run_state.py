# scripts/ariadne.py, part 'run_state': files, run state, locks, run roots, logs and packet allocation.
# Not a module: ariadne.py runs it in its own globals, so names resolve across parts.
from __future__ import annotations


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def sha256(path: Path) -> str:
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
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        replace_with_retry(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def append_worker_telemetry(run_root: Path, event: str, **values) -> None:
    """Append a small provider-neutral event; absent provider usage stays unknown."""
    record = {
        "schema_version": 1,
        "event": event,
        "recorded_at": now(),
        "task_id": "unknown",
        "worker_role": "unknown",
        "provider": "unknown",
        "model": "unknown",
        "start": "unknown",
        "end": "unknown",
        "duration_seconds": None,
        "attempt": 0,
        "validation_attempts": 0,
        "files_changed": [],
        "tests_result": "not run",
        "escalation_count": 0,
        "review_outcome": "not reviewed",
        "accepted": "unknown",
        "usage": "unknown",
        "cost": "unknown",
        "failure_reason": "none",
    }
    record.update(values)
    path = run_root / TELEMETRY_NAME
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")


def project_engine_event(run_root: Path, event: dict) -> None:
    """Compatibility projection: one legacy telemetry row per canonical engine event.

    ``engine-events.jsonl`` is the structured source of truth; this keeps the
    AR-201 telemetry row schema working for existing consumers without asking
    them to understand the new event contract.
    """
    data = event.get("data") if isinstance(event.get("data"), dict) else {}
    append_worker_telemetry(
        run_root,
        f"engine:{event.get('type', 'unknown')}",
        task_id=str(event.get("task_id") or "unknown"),
        worker_role=str(data.get("worker_role") or data.get("role") or "unknown"),
        provider=str(data.get("provider") or data.get("requested_provider") or "unknown"),
        model=str(data.get("model") or data.get("requested_model") or "unknown"),
        review_outcome=str(data.get("review_outcome") or "not reviewed"),
        failure_reason=str(data.get("failure_class") or "none"),
        usage="unknown",
        cost="unknown",
        execution=str(event.get("execution") or ""),
    )


EVENTS.bind_projector(project_engine_event)


def emit_event(
    run_root: Path,
    event_type: str,
    *,
    state: dict | None = None,
    task_id: str = "",
    stage: str = "",
    execution: str = "",
    actor: str = "",
    **data,
) -> dict:
    """Append one canonical engine event and return it. Never rewrites the log."""
    state = state or {}
    return EVENTS.emit(
        Path(run_root),
        event_type,
        run_id=str(state.get("run_id", "")),
        task_id=str(task_id or ""),
        stage=str(stage or ""),
        execution=str(execution or ""),
        actor=str(actor or ""),
        **data,
    )


def worker_outcome(
    status_value: str,
    failure_kind: str = "none",
    repair_attempts: int = 0,
    repair_limit: int = TRANSPORT.MAX_ROUTINE_REPAIRS,
) -> dict:
    """Classify one independent validation result without selecting a provider.

    The classification itself lives in the engine's transition table so the
    runtime cannot invent a lifecycle value the table does not permit.
    """
    outcome = STATEMACHINE.worker_transition_for(status_value, failure_kind, repair_attempts, repair_limit)
    return {
        "implementation_state": outcome["fields"].get("implementation_state", "IMPLEMENTED"),
        "validation_state": outcome["fields"].get("validation_state", "UNKNOWN"),
        "lifecycle": outcome["to"],
        "retryable": outcome["retryable"],
        "escalation_required": outcome["escalation_required"],
        "next": outcome["next"],
    }


def iso_duration(started: str | None, ended: str | None) -> float | None:
    if not started or not ended:
        return None
    try:
        start_value = datetime.fromisoformat(started)
        end_value = datetime.fromisoformat(ended)
    except ValueError:
        return None
    return max(0.0, (end_value - start_value).total_seconds())


def load_state(run_root: Path, *, migrate: bool | None = None) -> dict:
    """Read run state through the engine (schema gate, explicit migration, no implicit writes)."""
    return PERSISTENCE.load_state(Path(run_root), migrate_state=bool(migrate))


def write_state(run_root: Path, state: dict) -> None:
    """Persist run state through the engine (atomic replace, engine contract marker)."""
    PERSISTENCE.write_state(Path(run_root), state)


def seal_ledger(run_root: Path, state: dict, relative: str, path: Path) -> None:
    """Seal a ledger Ariadne just saved: canonical digest in state, byte copy in the run folder."""
    copy = Path(run_root) / "record-seals" / Path(relative).name
    copy.parent.mkdir(parents=True, exist_ok=True)
    data = Path(path).read_bytes()
    temporary = copy.with_name(f".{copy.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_bytes(data)
        replace_with_retry(temporary, copy)
    finally:
        temporary.unlink(missing_ok=True)
    seals = state.get("record_seals")
    if not isinstance(seals, dict):
        seals = {}
        state["record_seals"] = seals
    seals[str(relative)] = {
        "digest": POLICY.record_digest(json.loads(data.decode("utf-8"))),
        "copy": str(copy.resolve()),
    }


TASK_LOCK_NAME = ".ariadne-run.lock"
TASK_LOCK_WAIT = 15.0
TASK_LOCK_STALE_AFTER = 300.0


def _process_alive(pid: int) -> bool:
    """Whether a recorded lock owner still exists.

    Used only to break a lock whose owner is provably gone after an interrupted
    process. A live process is never overridden. The check is deliberately
    conservative: an unreadable process table answers "alive" so a transient
    probe failure cannot steal a lock from a running command.
    """
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes

            handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
            if not handle:
                return False
            try:
                exit_code = ctypes.c_ulong()
                if not ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                    return True
                return int(exit_code.value) == 259  # STILL_ACTIVE
            finally:
                ctypes.windll.kernel32.CloseHandle(handle)
        except Exception:  # noqa: BLE001 - inability to probe means do not steal
            return True
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def _lock_owner(lock: Path) -> int:
    try:
        raw = lock.read_text(encoding="utf-8", errors="replace").split("|", 1)[0].strip()
        return int(raw)
    except (OSError, ValueError):
        return 0


@contextlib.contextmanager
def run_state_lock(run_root: Path, purpose: str = ""):
    """Serialize task-lifecycle state mutations for one run directory.

    Two processes must never interleave a read-modify-write of the run state:
    every task command that changes durable state holds this lock across its
    load/persist window, so parallel tasks and parallel operators serialise
    instead of overwriting each other. The lock is a plain exclusive file with
    a recorded pid and a stale-age fallback, because the runtime may not assume
    any database or service (ADR-0006). A lock older than the stale threshold is
    broken once and recorded in the log rather than assumed live forever.
    """
    run_root = Path(run_root)
    run_root.mkdir(parents=True, exist_ok=True)
    lock = run_root / TASK_LOCK_NAME
    deadline = time.monotonic() + TASK_LOCK_WAIT
    handle: int | None = None
    while handle is None:
        try:
            handle = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                age = time.time() - lock.stat().st_mtime
            except OSError:
                age = 0.0
            owner = _lock_owner(lock)
            owner_gone = bool(owner) and not _process_alive(owner)
            if owner_gone or age > TASK_LOCK_STALE_AFTER:
                with contextlib.suppress(OSError):
                    lock.unlink()
                append_worker_telemetry(
                    run_root, "stale-lock-broken",
                    provider="runtime", model="run-state-lock",
                    failure_reason=(
                        f"lock owner pid {owner} is gone; the lock was broken for recovery"
                        if owner_gone else
                        f"lock older than {int(TASK_LOCK_STALE_AFTER)}s was broken"
                    ),
                )
                continue
            if time.monotonic() >= deadline:
                raise RuntimeError_(
                    f"Another Ariadne command is changing this run right now ({lock}). "
                    "Nothing was changed here; retry when it finishes."
                )
            time.sleep(0.1)
    try:
        with contextlib.suppress(OSError):
            os.write(handle, f"{os.getpid()}|{purpose}|{now()}".encode("utf-8"))
        with contextlib.suppress(OSError):
            os.close(handle)
        yield
    finally:
        with contextlib.suppress(OSError):
            lock.unlink()


def resolve_and_load(args: argparse.Namespace) -> tuple[Path, dict]:
    """Resolve the run root and read state, honouring an explicit --migrate."""
    run_root = resolve_run_root(args)
    return run_root, load_state(run_root, migrate=getattr(args, "migrate", False))



def slug(value: str) -> str:
    result = re.sub(r"[^A-Za-z0-9]+", "-", value.strip()).strip("-").lower()
    return result or "project"


def default_run_root(project: Path) -> Path:
    return project.parent / f"{project.name}-ariadne"


def discover_run_roots(project: Path) -> list[Path]:
    """Find direct-child runtime directories that explicitly name this project."""
    project = project.resolve()
    candidates = []
    try:
        children = list(project.parent.iterdir())
    except OSError as exc:
        raise RuntimeError_(f"Could not inspect the project parent directory: {exc}") from exc
    for child in children:
        state_path = child / STATE_NAME
        if not state_path.is_file():
            continue
        try:
            value = json.loads(read(state_path))
            recorded = Path(value.get("project", "")).resolve()
        except (json.JSONDecodeError, OSError, RuntimeError):
            continue
        if recorded == project:
            candidates.append(child.resolve())
    return sorted(candidates, key=lambda path: str(path).lower())


def resolve_run_root(args: argparse.Namespace) -> Path:
    explicit = getattr(args, "run_root", None)
    if explicit:
        return Path(explicit).resolve()
    project_arg = getattr(args, "project", None)
    if not project_arg:
        raise RuntimeError_("Supply the project or run location")
    project = Path(project_arg).resolve()
    matches = discover_run_roots(project)
    if not matches:
        raise RuntimeError_(f"No Ariadne run records this project: {project}")
    if len(matches) > 1:
        raise RuntimeError_(
            "More than one Ariadne run records this project; choose one explicitly: "
            + ", ".join(str(path) for path in matches)
        )
    return matches[0]


def git_head() -> str:
    release = ROOT / "RELEASE-MANIFEST.json"
    if release.is_file():
        try:
            value = json.loads(read(release))
            source_commit = str(value.get("source_commit", "")).strip()
            if source_commit:
                return source_commit
        except (OSError, json.JSONDecodeError):
            pass
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True
    )
    return result.stdout.strip() if result.returncode == 0 else "unknown"


def append_log(
    run_root: Path,
    action: str,
    why: str,
    result: str,
    files: list[str] | None = None,
    evidence: str = "",
    next_action: str = "",
) -> None:
    path = run_root / LOG_NAME
    files_text = ", ".join(f"`{item}`" for item in (files or [])) or "none"
    entry = (
        f"\n### {now()} — {action}\n\n"
        f"**Why:** {why}\n\n"
        f"**Result:** {result}\n\n"
        f"**Files:** {files_text}\n\n"
        f"**Evidence:** {evidence or 'none'}\n\n"
        f"**Next:** {next_action or 'none'}\n"
    )
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(entry)


def intervention_summary(state: dict) -> dict:
    rows = state.get("human_interventions", [])
    counts = {
        classification: sum(
            item.get("classification") == classification and item.get("status") != "prevented"
            for item in rows
        )
        for classification in OPERATIONS.INTERVENTION_CLASSES
    }
    def recorded_category(item: dict) -> str | None:
        if item.get("category") in HUMAN_INTERVENTION_CATEGORIES:
            return item["category"]
        need = str(item.get("need", "")).lower()
        if "decide the g1" in need:
            return "creative-decision"
        if "decide g3" in need:
            return "review-decision"
        if need.startswith("start the "):
            return "external-provider-launch"
        if "confirm the external provider" in need:
            return "routine-confirmation"
        return None

    category_counts = {
        category: sum(
            recorded_category(item) == category and item.get("status") != "prevented"
            for item in rows
        )
        for category in HUMAN_INTERVENTION_CATEGORIES
    }
    return {
        "total": sum(item.get("status") != "prevented" for item in rows),
        "necessary_decisions": counts["necessary"],
        "valuable_creative_choices": counts["valuable"],
        "avoidable_interruptions": counts["avoidable"],
        "system_maintenance_interruptions": counts["unacceptable"],
        "by_category": category_counts,
        "mechanical_work": sum(
            category_counts[category]
            for category in ("manual-setup", "file-movement", "prompt-discovery", "routine-confirmation")
        ),
        "external_actions": category_counts["external-provider-launch"],
        "creative_authority": (
            category_counts["creative-decision"] + category_counts["review-decision"]
        ),
        "prevented_interruptions": sum(item.get("status") == "prevented" for item in rows),
        "pending": [item for item in rows if item.get("status") == "pending"],
    }


def ensure_intervention(
    state: dict,
    classification: str,
    need: str,
    reason: str,
    category: str = "unclassified",
    status: str = "pending",
    evidence: str = "",
) -> dict:
    if classification not in OPERATIONS.INTERVENTION_CLASSES:
        raise RuntimeError_(f"Unsupported human intervention classification: {classification}")
    if status not in ("pending", "resolved", "observed", "prevented"):
        raise RuntimeError_(f"Unsupported human intervention status: {status}")
    if category not in HUMAN_INTERVENTION_CATEGORIES:
        raise RuntimeError_(f"Unsupported human intervention category: {category}")
    need = need.strip()
    reason = reason.strip()
    if not need or not reason:
        raise RuntimeError_("A human intervention needs the decision/action and why it matters")
    matches = [
        item for item in state.setdefault("human_interventions", [])
        if item.get("classification") == classification and item.get("need") == need
    ]
    if matches:
        row = matches[-1]
        if not row.get("category"):
            row["category"] = category
        elif row.get("category") != category:
            raise RuntimeError_("That intervention already has a different effort category")
        if row.get("status") == "pending" and status == "resolved":
            row.update({"status": "resolved", "resolved_at": now(), "evidence": evidence})
        return row
    row = {
        "id": f"human-{len(state['human_interventions']) + 1}",
        "classification": classification,
        "category": category,
        "need": need,
        "reason": reason,
        "status": status,
        "recorded_at": now(),
        "evidence": evidence,
    }
    state["human_interventions"].append(row)
    return row


def initial_log(run_id: str, project: Path, request: str) -> str:
    return f"""# Ariadne operations — {run_id}

**Project:** `{project}`
**Started:** {now()}
**Ariadne:** `{git_head()}`

This log answers what happened, why, what changed, what was verified, and what
happens next. Canonical policies remain in Ariadne; this is project history.

## Brief

{request.strip()}

## Evidence language

- **Verified:** directly checked or structurally proven.
- **Reasonably assumed:** supported but not directly observed; reason recorded.
- **Externally unverified:** requires a provider or environment that was not run.
- **Blocked:** missing information materially prevents safe continuation.

## Human intervention budget

- **Necessary:** human authority or an unavoidable external action.
- **Valuable:** a creative choice where human judgement materially improves the work.
- **Avoidable:** routine work Ariadne should have handled.
- **Unacceptable:** the human had to repair Ariadne machinery.

Each intervention also records what kind of effort it was: manual setup, file
movement, prompt discovery, routine confirmation, creative decision, external
provider launch, or review decision. Mechanical work and human authority stay
separate even when both are unavoidable in a particular environment.

Structured counts and pending decisions live in `{STATE_NAME}`. The purpose is
to reduce interruption, not to turn it into a score.

Implementation worker events are appended to `{TELEMETRY_NAME}`. Provider usage
and cost are recorded only when exposed by the worker; otherwise they remain
`unknown`.

## Timeline
"""


def ensure_project(project: Path, adopt_existing: bool = False) -> list[str]:
    project.mkdir(parents=True, exist_ok=True)
    allowed = {".git", ".gitignore"}
    unexpected = sorted(item.name for item in project.iterdir() if item.name not in allowed)
    if unexpected and not adopt_existing:
        raise RuntimeError_(
            "A new Ariadne run needs a fresh project. Existing files found: "
            + ", ".join(unexpected)
            + ". Use --adopt-existing only when preserving this repository is intentional."
        )
    if adopt_existing:
        owned = sorted(name for name in ("PROJECT.md", "AGENTS.md") if (project / name).exists())
        if owned:
            raise RuntimeError_(
                "Existing project already has Ariadne entry documents: "
                + ", ".join(owned)
                + ". Resume its recorded run or migrate those files deliberately; they will not be overwritten."
            )
    ignore = project / ".gitignore"
    if not ignore.exists():
        ignore.write_text(".env\n.env.*\nnode_modules/\n.next/\n", encoding="utf-8")
    if not (project / ".git").exists():
        result = subprocess.run(
            ["git", "init", "-b", "main"], cwd=project, capture_output=True, text=True
        )
        if result.returncode != 0:
            raise RuntimeError_("Could not initialise the project repository: " + result.stderr.strip())
    return unexpected


def transport_namespace(**values) -> argparse.Namespace:
    defaults = dict(
        provider=None,
        worker_role=None,
        packet_id=None,
        parent=None,
        retry=False,
        synthetic_validation=False,
        request=None,
        request_file=None,
        references_file=None,
        references_text=None,
        restart_context=None,
        motion=None,
        assets=None,
        target=None,
        lenses=None,
        # Ariadne 2.3A task packet transport.
        task_plan=None,
        task_contract=None,
        task_request=None,
        task_memory=None,
        task_external_skills=None,
        parent_packet=None,
        attempt=1,
    )
    defaults.update(values)
    return argparse.Namespace(**defaults)


def allocate_packet(run_root: Path, run_id: str, stage: str) -> tuple[str, Path]:
    base = f"{run_id}-{stage}"
    candidate = run_root / base
    if not candidate.exists():
        return base, candidate
    index = 1
    while True:
        packet_id = f"{base}-C{index}"
        candidate = run_root / packet_id
        if not candidate.exists():
            return packet_id, candidate
        index += 1


def reasoner_output_baseline(project: Path, stage: str) -> dict | None:
    relative = MATERIAL_REASONER_OUTPUT.get(stage)
    if not relative:
        return None
    path = project / relative
    return {
        "path": relative,
        "exists": path.is_file(),
        "sha256": sha256(path) if path.is_file() else None,
    }


def current_packet(state: dict, allow_project_drift: bool = False) -> tuple[dict, Path]:
    packets = state.get("packets", [])
    if not packets:
        raise RuntimeError_("Run state has no prepared packet")
    entry = packets[-1]
    path = Path(entry["path"])
    problems = TRANSPORT.verify_packet(path)
    if allow_project_drift and problems:
        manifest = json.loads(read(path / TRANSPORT.MANIFEST_NAME))
        expected_project_drift = {
            f"stale source: {source['path']}"
            for source in manifest.get("sources", [])
            if str(source.get("kind", "")).startswith("project")
        }
        problems = [problem for problem in problems if problem not in expected_project_drift]
    if problems:
        raise RuntimeError_("Current packet is stale or damaged: " + "; ".join(problems))
    return entry, path
