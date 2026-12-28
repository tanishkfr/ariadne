# Self-test of scripts/ariadne.py, moved out of the shipped file. It runs in that module's
# globals (see its self_test), so every name below resolves exactly as it did there.
# ruff: noqa: F821


def operations_log_problems(text: str) -> list[str]:
    problems = []
    for token in ("# Ariadne operations", "## Brief", "## Evidence language", "## Timeline"):
        if token not in text:
            problems.append(f"operations log missing: {token}")
    return problems


@contextlib.contextmanager
def self_test_workspace():
    path = ROOT / "validation" / f"ariadne-self-test-{uuid.uuid4().hex}"
    path.mkdir()
    try:
        yield path
    finally:
        if path.exists():
            last_error = None
            for attempt in range(10):
                try:
                    shutil.rmtree(path)
                    last_error = None
                    break
                except PermissionError as exc:
                    last_error = exc
                    time.sleep(0.1 * (attempt + 1))
            if last_error is not None:
                raise last_error


def self_test() -> int:
    cases = []

    def case(name: str, passed: bool) -> None:
        cases.append((name, passed))

    replace_attempts = []

    def transient_replace(_source: Path, _target: Path) -> None:
        replace_attempts.append(1)
        if len(replace_attempts) < 3:
            raise PermissionError("fixture sharing violation")

    replace_with_retry(
        Path("fixture.tmp"), Path("fixture.json"), attempts=3,
        replace=transient_replace, sleep=lambda _delay: None,
    )
    case("atomic state write retries transient sharing violations", len(replace_attempts) == 3)
    try:
        replace_with_retry(
            Path("fixture.tmp"), Path("fixture.json"), attempts=2,
            replace=lambda _source, _target: (_ for _ in ()).throw(
                PermissionError("fixture persistent denial")
            ),
            sleep=lambda _delay: None,
        )
        persistent_replace_failed = False
    except PermissionError:
        persistent_replace_failed = True
    case("atomic state write does not hide persistent denial", persistent_replace_failed)

    case("repository runtime contracts pass (positive control)", not repository_contract_problems())
    with self_test_workspace() as first_workspace, self_test_workspace() as second_workspace:
        case(
            "independent runtime self-test workspaces do not collide",
            first_workspace != second_workspace and first_workspace.exists() and second_workspace.exists(),
        )
    canonical_skill = read(ROOT / ".agents" / "skills" / "ariadne" / "SKILL.md")
    canonical_interface = read(ROOT / ".agents" / "skills" / "ariadne" / "agents" / "openai.yaml")
    canonical_install = read(ROOT / ".agents" / "skills" / "ariadne" / "references" / "installation.example.json")
    case("skill discovery contract passes (positive control)", not skill_contract_problems(canonical_skill, canonical_interface, canonical_install))
    case("skill trigger drift is detected", bool(skill_contract_problems(canonical_skill.replace("resume", "continue", 1), canonical_interface, canonical_install)))
    case("skill name drift is detected", bool(skill_contract_problems(canonical_skill.replace("name: ariadne", "name: wrong-name", 1), canonical_interface, canonical_install)))
    case("skill UI drift is detected", bool(skill_contract_problems(canonical_skill, canonical_interface.replace("default_prompt:", "prompt:"), canonical_install)))
    case(
        "skill adoption boundary drift is detected",
        bool(skill_contract_problems(canonical_skill.replace("--adopt-existing", "--migrate-existing", 1), canonical_interface, canonical_install)),
    )
    case("available sufficient provider passes", preflight_decision("available", "sufficient", "large")[0] == "verified")
    case("insufficient quota blocks", preflight_decision("available", "insufficient", "medium")[0] == "blocked")
    case("unknown quota blocks a large handoff", preflight_decision("available", "unknown", "large")[0] == "human-check-required")
    case("bounded unknown provider is a recorded assumption", preflight_decision("unknown", "unknown", "small")[0] == "reasonably-assumed")
    case(
        "blocked provider recommends the supplied fallback",
        "Claude Code" in preflight_recommendation("blocked", "Cursor", "large", "Claude Code"),
    )
    case(
        "Claude Code retains an explicit implementation transport identity",
        transport_provider({"provider": "Claude Code"}) == "Claude Code",
    )
    case(
        "a model name is not relabelled as the Cursor provider",
        transport_provider({"provider": "Grok"}) == "Grok",
    )
    case("complete return handoff passes (positive control)", not TRANSPORT.return_handoff_problems(filled_return()))
    case("missing return section fails", bool(TRANSPORT.return_handoff_problems(filled_return().replace("## Known issues", "## Notes"))))
    case("invalid return status fails", bool(TRANSPORT.return_handoff_problems(filled_return("done"))))
    case(
        "worker lifecycle A: routine implementation can validate immediately",
        worker_outcome("passed")["validation_state"] == "VALIDATED"
        and not worker_outcome("passed")["escalation_required"],
    )
    first_failure = worker_outcome("failed", "routine", 0, 2)
    repaired = worker_outcome("passed", "none", 1, 2)
    case(
        "worker lifecycle B: one routine validation failure has a bounded repair path",
        first_failure["retryable"] and first_failure["lifecycle"] == "routine-repair"
        and repaired["validation_state"] == "VALIDATED",
    )
    exhausted = worker_outcome("failed", "routine", 2, 2)
    case(
        "worker lifecycle C: repeated routine failure stops and escalates",
        not exhausted["retryable"] and exhausted["escalation_required"]
        and exhausted["lifecycle"] == "escalation-required",
    )
    conflict = worker_outcome("blocked", "repository-conflict", 0, 2)
    case(
        "worker lifecycle D: repository conflict escalates without speculative repair",
        conflict["escalation_required"] and not conflict["retryable"],
    )
    blocked_routine = worker_outcome("blocked", "routine", 0, 2)
    case(
        "worker lifecycle D2: any blocked result cannot enter routine repair",
        blocked_routine["escalation_required"] and not blocked_routine["retryable"],
    )
    dangerous_scope = TRANSPORT.worker_scope_check(
        {"state": "clean", "head": "fixture", "entries": []},
        {"state": "dirty", "head": "fixture", "entries": [{"path": ".env", "status": "??", "exists": True, "sha256": "x"}]},
        ["src/**"],
    )
    case(
        "worker lifecycle E: sensitive or out-of-scope changes are blocked",
        dangerous_scope["status"] == "dangerous-action",
    )
    validation_unknowns = {
        "schema_version": TRANSPORT.WORKER_VALIDATION_SCHEMA,
        "kind": "worker-validation", "packet_id": "fixture", "stage": "S4B",
        "status": "passed", "independent": True,
        "scope": {"status": "within-contract"}, "failure_kind": "none",
        "commands": [], "usage": "unknown", "cost": "unknown",
    }
    case(
        "worker lifecycle F: unavailable usage and cost remain explicitly unknown",
        not TRANSPORT.worker_validation_problems(validation_unknowns, "fixture"),
    )
    case(
        "worker lifecycle G: provider/model swaps preserve the same role contract",
        transport_provider({"provider": "Command Code GOAT"}) == "Command Code GOAT"
        and transport_provider({"provider": "OpenCode"}) == "OpenCode"
        and TRANSPORT.worker_contract(filled_handoff())["worker_role"] == "bulk",
    )
    review_block = extract_marked_block(
        filled_review(), "BEGIN QA JUDGEMENT", "END QA JUDGEMENT", "Review response"
    )
    case("review judgement contract passes (positive control)", not review_judgement_problems(review_block))
    case("review placeholder is detected", bool(review_judgement_problems(review_block.replace("none", "<pending>", 1))))
    case("review independence omission is detected", bool(review_judgement_problems(review_block.replace("yes -", "no -", 1))))
    case("review section injection is detected", bool(review_judgement_problems(review_block + "\n## Screenshots\n\nnone\n")))
    case("duplicate return section is detected", bool(TRANSPORT.return_handoff_problems(filled_return() + "\n## Known issues\n\nnone\n")))
    try:
        extract_marked_block(
            filled_review().replace("BEGIN QA JUDGEMENT", "BEGIN REVIEW"),
            "BEGIN QA JUDGEMENT", "END QA JUDGEMENT", "Review response",
        )
        missing_review_marker = False
    except RuntimeError_:
        missing_review_marker = True
    case("missing review marker is detected", missing_review_marker)

    with self_test_workspace() as workspace:
        project = workspace / "project"
        run_root = workspace / "run"

        def runtime_args(**values) -> argparse.Namespace:
            defaults = dict(
                run_root=str(run_root), project=None, stage=None, retry=False,
                provider=None, model=None, effort=None, workload=None,
                transport_provider=None,
                availability="unknown", quota="unknown", fallback=None,
                references_file=None, references_text=None, restart_context=None,
                motion=None, assets=None, target=None,
                lenses=None, synthetic_validation=True,
                reasoner=None, reason="fixture reason", summary="fixture failure",
                evidence="blocked", json=False, migrate=False,
                reviewer_identity="self-test-independent-reviewer", reviewer_role=None,
                kind=None, gate=None, identity=None, note=None, outcome=None, role=None,
                escalate=False, worker_role=None, input=None, status=None, file=None,
                timeout=120,
            )
            defaults.update(values)
            return argparse.Namespace(**defaults)

        real_detect = REASONERS.detect

        def fixture_detect(identifier: str, contract: dict | None = None) -> dict:
            if identifier == "claude":
                return {
                    "id": "claude", "availability": "detected",
                    "classification": "reasonably-assumed", "version": "fixture-cli",
                    "executable": "fixture/claude", "execution": "fixture only; live execution unverified",
                }
            return real_detect(identifier, contract)

        blocked_project = workspace / "claude-unavailable-project"
        blocked_run = workspace / "claude-unavailable-run"
        REASONERS.detect = lambda identifier, contract=None: (
            {
                "id": identifier, "availability": "unavailable", "classification": "blocked",
                "version": "not observed", "executable": "not found", "execution": "fixture unavailable",
            }
            if identifier == "claude" else real_detect(identifier, contract)
        )
        try:
            start(argparse.Namespace(
                project=str(blocked_project), run_root=str(blocked_run), run_id="blocked",
                request="Fixture Claude start.", request_file=None, reasoner="claude",
                adopt_existing=False, synthetic_validation=True,
            ))
            unavailable_start_blocked = False
        except RuntimeError_:
            unavailable_start_blocked = True
        finally:
            REASONERS.detect = real_detect
        case(
            "unavailable Claude start leaves no project or run",
            unavailable_start_blocked and not blocked_project.exists() and not blocked_run.exists(),
        )

        adopted_project = workspace / "adopted-project"
        adopted_project.mkdir()
        adopted_readme = adopted_project / "README.md"
        adopted_readme.write_text("# Existing app\n", encoding="utf-8")
        adopted_run = workspace / "adopted-run"
        start(
            argparse.Namespace(
                project=str(adopted_project), run_root=str(adopted_run), run_id="adopted",
                request="Adopt this existing app without changing it.", request_file=None,
                adopt_existing=True, synthetic_validation=True,
            )
        )
        adopted_state = load_state(adopted_run)
        adopted_entry, adopted_packet = current_packet(adopted_state)
        case(
            "runtime adopts an existing project without destructive overwrite",
            adopted_state["adopt_existing"] is True
            and adopted_entry["stage"] == "S1"
            and read(adopted_readme) == "# Existing app\n"
            and "EXISTING-PROJECT ADOPTION CONTEXT" in read(adopted_packet / "packet.txt"),
        )

        protected_project = workspace / "protected-project"
        protected_project.mkdir()
        (protected_project / "PROJECT.md").write_text("existing brief\n", encoding="utf-8")
        try:
            start(
                argparse.Namespace(
                    project=str(protected_project), run_root=str(workspace / "protected-run"),
                    run_id="protected", request="Adopt it.", request_file=None,
                    adopt_existing=True, synthetic_validation=True,
                )
            )
            protected_entry_refused = False
        except RuntimeError_ as exc:
            protected_entry_refused = "PROJECT.md" in str(exc)
        case("runtime refuses to overwrite existing Ariadne entry documents", protected_entry_refused)

        start(
            argparse.Namespace(
                project=str(project), run_root=str(run_root), run_id="fixture",
                request="Build a small typographic experiment.", request_file=None,
                synthetic_validation=True,
            )
        )
        state = load_state(run_root)
        case("start creates one verified S1 packet", len(state["packets"]) == 1 and not TRANSPORT.verify_packet(Path(state["packets"][0]["path"])))
        case("legacy-compatible start records Codex as the default reasoner", REASONERS.selected(state)["id"] == "codex")
        REASONERS.detect = fixture_detect
        try:
            select_reasoner(runtime_args(reasoner="claude", reason="Explicit fixture switch to Claude."))
            claude_state = load_state(run_root)
            claude_entry, claude_packet = current_packet(claude_state)
            claude_manifest = json.loads(read(claude_packet / TRANSPORT.MANIFEST_NAME))
            codex_to_claude = (
                claude_manifest["provider"] == "claude"
                and claude_manifest["parent_evidence_kind"] == "reasoner-switch"
                and not (project / "CLAUDE.md").exists()
            )
            select_reasoner(runtime_args(reasoner="codex", reason="Explicit fixture switch back to Codex."))
            codex_state = load_state(run_root)
            _codex_entry, codex_packet = current_packet(codex_state)
            codex_manifest = json.loads(read(codex_packet / TRANSPORT.MANIFEST_NAME))
            claude_to_codex = (
                codex_manifest["provider"] == "codex"
                and codex_manifest["parent_id"] == claude_entry["id"]
                and codex_manifest["parent_evidence_kind"] == "reasoner-switch"
            )
        finally:
            REASONERS.detect = real_detect
        case("Codex to Claude creates a linked provider-neutral S1 child", codex_to_claude)
        case("Claude to Codex continues from durable S1 state", claude_to_codex)
        fallback_project = workspace / "fallback-project"
        fallback_run = workspace / "fallback-run"
        REASONERS.detect = fixture_detect
        try:
            start(argparse.Namespace(
                project=str(fallback_project), run_root=str(fallback_run), run_id="fallback",
                request="Test safe reasoner fallback.", request_file=None, reasoner="claude",
                adopt_existing=False, synthetic_validation=True,
            ))
            fallback_result = record_reasoner_failure(argparse.Namespace(
                run_root=str(fallback_run), project=None,
                summary="Fixture Claude session stopped before writing output.", evidence="blocked",
            ))
            fallback_state = load_state(fallback_run)
            _fallback_entry, fallback_packet = current_packet(fallback_state)
            fallback_manifest = json.loads(read(fallback_packet / TRANSPORT.MANIFEST_NAME))
        finally:
            REASONERS.detect = real_detect
        case(
            "empty Claude failure falls back to a linked Codex retry",
            fallback_result == 0
            and fallback_manifest["provider"] == "codex"
            and fallback_manifest["parent_evidence_kind"] == "reasoner-failure"
            and REASONERS.selected(fallback_state)["id"] == "codex",
        )

        material_project = workspace / "material-failure-project"
        material_run = workspace / "material-failure-run"
        REASONERS.detect = fixture_detect
        try:
            start(argparse.Namespace(
                project=str(material_project), run_root=str(material_run), run_id="material",
                request="Test material reasoner failure.", request_file=None, reasoner="claude",
                adopt_existing=False, synthetic_validation=True,
            ))
            (material_project / "PROJECT.md").write_text(
                "# PROJECT\n\nPartial provider output.\n", encoding="utf-8"
            )
            material_result = record_reasoner_failure(argparse.Namespace(
                run_root=str(material_run), project=None,
                summary="Fixture Claude stopped after writing a partial brief.", evidence="blocked",
            ))
            material_state = load_state(material_run)
        finally:
            REASONERS.detect = real_detect
        case(
            "material Claude failure pauses without automatic creative replacement",
            material_result == 2
            and len(material_state["packets"]) == 1
            and REASONERS.selected(material_state)["id"] == "claude"
            and (Path(material_state["packets"][0]["path"]) / "evidence" / "reasoner-failure.json").is_file(),
        )
        case("start creates a readable operations log", not operations_log_problems(read(run_root / LOG_NAME)))
        try:
            start(
                argparse.Namespace(
                    project=str(project), run_root=str(run_root), run_id="fixture",
                    request="duplicate", request_file=None, synthetic_validation=True,
                )
            )
            duplicate_blocked = False
        except RuntimeError_:
            duplicate_blocked = True
        case("duplicate run is refused", duplicate_blocked)
        project_text = (
            "# PROJECT\n\n## Goal\n\nTest a typographic interaction.\n\n"
            "## Accepted patterns\n\n| Pattern | Reason | Rationale type |\n|---|---|---|\n\n"
            "## Success criteria\n\n1. The interaction has a clear response.\n\n"
            "## Open questions\n\nNone.\n"
        )
        (project / "PROJECT.md").write_text(project_text, encoding="utf-8")
        (project / "AGENTS.md").write_text(
            "## Current state\n\n| **Stage** | `S1` |\n| **Last gate passed** | `none` |\n"
            "| **Next prompt** | `prompts/design-direction.md` |\n",
            encoding="utf-8",
        )
        structural_result(
            argparse.Namespace(
                run_root=str(run_root), status="complete", provider="fixture",
                model="fixture", summary="S1 complete", file=["PROJECT.md", "AGENTS.md"],
            )
        )
        state = load_state(run_root)
        _entry, packet = current_packet(state)
        structural = packet / "evidence" / "stage-result.json"
        parent_manifest = json.loads(read(packet / TRANSPORT.MANIFEST_NAME))
        case("structural result passes (positive control)", not TRANSPORT.stage_result_problems(structural, parent_manifest))
        before = read(structural)
        (project / "PROJECT.md").write_text(read(project / "PROJECT.md") + "changed\n", encoding="utf-8")
        case("changed structural output is stale", bool(TRANSPORT.stage_result_problems(structural, parent_manifest)))
        (project / "PROJECT.md").write_text(project_text, encoding="utf-8")
        structural.write_text(before, encoding="utf-8")

        case("run is discoverable from the project (positive control)", discover_run_roots(project) == [run_root.resolve()])
        duplicate_run = workspace / "run-duplicate"
        duplicate_run.mkdir()
        shutil.copyfile(run_root / STATE_NAME, duplicate_run / STATE_NAME)
        try:
            resolve_run_root(argparse.Namespace(run_root=None, project=str(project)))
            ambiguous_history_blocked = False
        except RuntimeError_:
            ambiguous_history_blocked = True
        case("ambiguous run history is never guessed", ambiguous_history_blocked)
        shutil.rmtree(duplicate_run)
        self_test_creative_assessment = workspace / "fixture-assessment.json"
        write_json(self_test_creative_assessment, CREATIVE.low_assessment())
        creative_plan(argparse.Namespace(
            run_root=str(run_root), project=None, input=str(self_test_creative_assessment)
        ))
        # The fixture records the S3 direction work here, with real project-local
        # artifacts, so the ledger the S3 packet delivers is stable for the rest of
        # the fixture. A live project records these events during the S3 session;
        # what matters for policy is that the creative-evidence contract is
        # satisfied before G1 on every continuation path.
        direction_note = project / ".ariadne" / "creative" / "design-direction.md"
        direction_note.parent.mkdir(parents=True, exist_ok=True)
        direction_note.write_text(
            "# Direction note\n\nA speaking line makes sound visible through one typographic gesture.\n",
            encoding="utf-8",
        )
        direction_invocation = project / ".ariadne" / "creative" / "design-direction-invocation.md"
        direction_invocation.write_text(
            "# Design direction work log\n\nFixture record of the S3 direction work.\n",
            encoding="utf-8",
        )
        direction_events = workspace / "direction-events.json"
        write_json(direction_events, {"events": [
            {"type": "skill", "skill": "design-direction", "state": "invoked",
             "evidence_path": str(direction_invocation)},
            {"type": "skill", "skill": "design-direction", "state": "completed",
             "output_path": str(direction_note),
             "result": "Direction selected and recorded for the G1 decision.",
             "usefulness": "useful"},
            {"type": "direction", "id": "direction-a",
             "thesis": "A speaking line makes sound visible through one typographic gesture.",
             "mechanism": "A single line crosses a listening boundary.",
             "experience": "The page answers only while someone speaks.",
             "status": "selected"},
        ]})
        record_creative(argparse.Namespace(
            run_root=str(run_root), project=None, input=str(direction_events)
        ))

        def fixture_skill_evidence(events_name, skill, output_path, result):
            """Record one selected skill's execution exactly as a live session would."""
            invocation = Path(output_path)
            path = workspace / events_name
            write_json(path, {"events": [
                {"type": "skill", "skill": skill, "state": "invoked",
                 "evidence_path": str(invocation)},
                {"type": "skill", "skill": skill, "state": "completed",
                 "output_path": str(output_path), "result": result, "usefulness": "useful"},
            ]})
            return record_creative(argparse.Namespace(
                run_root=str(run_root), project=None, input=str(path)
            ))

        prepare_next(runtime_args(motion="no", assets="no"))
        state = load_state(run_root)
        case("automatic progression selects S3", state["packets"][-1]["stage"] == "S3")
        try:
            prepare_next(runtime_args(stage="S4A"))
            stage_bypass_blocked = False
        except RuntimeError_:
            stage_bypass_blocked = True
        case("explicit stage cannot bypass G1", stage_bypass_blocked)

        _entry, s3_packet = current_packet(state)
        manifest_path = s3_packet / TRANSPORT.MANIFEST_NAME
        manifest_original = read(manifest_path)
        manifest = json.loads(manifest_original)
        canonical = next(source for source in manifest["sources"] if source["kind"] == "canonical")
        canonical["source_sha256"] = "0" * 64
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        try:
            current_packet(state, allow_project_drift=True)
            canonical_drift_blocked = False
        except RuntimeError_:
            canonical_drift_blocked = True
        case("post-stage tolerance still rejects canonical drift", canonical_drift_blocked)
        manifest_path.write_text(manifest_original, encoding="utf-8")

        (project / "DESIGN.md").write_text(
            "# DESIGN\n\n**Status:** draft — awaiting G1\n\n"
            "## Design thesis\n\n"
            "**A speaking line makes sound visible through one typographic gesture.**\n",
            encoding="utf-8",
        )
        pending_intelligence = project_intelligence(
            run_root, state, _entry, s3_packet, json.loads(manifest_original)
        )
        case(
            "a proposed thesis is never reported as human-approved",
            pending_intelligence["approved_direction"] == "not yet approved"
            and pending_intelligence["proposed_direction"].startswith("A speaking line"),
        )

        rejected_design = read(project / "DESIGN.md")
        rejected_reason = "The speaking line is decorative; replace the organising concept."
        rejected_entry = _entry
        restart_direction(runtime_args(reason=rejected_reason))
        state = load_state(run_root)
        retry_entry, retry_packet = current_packet(state, allow_project_drift=True)
        retry_manifest = json.loads(read(retry_packet / TRANSPORT.MANIFEST_NAME))
        restart_source = next(
            (
                source for source in retry_manifest["sources"]
                if source["kind"] == "continuation-restart-context"
            ),
            None,
        )
        restart_path = Path(restart_source["path"]) if restart_source else None
        restart_text = read(restart_path) if restart_path and restart_path.is_file() else ""
        case(
            "rejected direction restart creates a linked same-stage child",
            retry_entry["stage"] == "S3"
            and retry_manifest["retry"] is True
            and retry_manifest["parent_id"] == rejected_entry["id"],
        )
        case(
            "rejected direction and human reason are preserved verbatim",
            rejected_reason in restart_text
            and rejected_design.rstrip() in restart_text
            and restart_text.count("===== BEGIN REJECTED DESIGN.md =====") == 1
            and restart_text.count("===== END REJECTED DESIGN.md =====") == 1,
        )
        case(
            "restart context is delivered with verified provenance",
            restart_source is not None
            and not TRANSPORT.verify_packet(retry_packet)
            and "rejected S3 direction and human restart reason" in read(
                retry_packet / TRANSPORT.PACKET_NAME
            ),
        )
        case(
            "restart keeps G1 unresolved and records the rejection",
            not re.search(r"(?im)^\*\*Status:\*\*.*locked at G1", read(project / "DESIGN.md"))
            and not any(
                row.get("category") == "creative-decision" and row.get("status") == "resolved"
                for row in state["human_interventions"]
            )
            and any(note["kind"] == "rejected-direction" for note in state["notes"]),
        )
        REASONERS.detect = fixture_detect
        try:
            select_reasoner(runtime_args(
                reasoner="claude",
                reason="Continue the rejected-direction retry with the alternate reasoner.",
            ))
            state = load_state(run_root)
            switched_restart_entry, switched_restart_packet = current_packet(
                state, allow_project_drift=True
            )
            switched_restart_manifest = json.loads(
                read(switched_restart_packet / TRANSPORT.MANIFEST_NAME)
            )
            restart_switch_preserved = (
                switched_restart_manifest["provider"] == "claude"
                and switched_restart_manifest["parent_id"] == retry_entry["id"]
                and any(
                    source.get("kind") == "continuation-restart-context"
                    for source in switched_restart_manifest["sources"]
                )
            )
            select_reasoner(runtime_args(
                reasoner="codex", reason="Return the fixture to its default reasoner."
            ))
            state = load_state(run_root)
        finally:
            REASONERS.detect = real_detect
        case(
            "reasoner switch preserves rejected-direction context and restart boundary",
            restart_switch_preserved,
        )

        (project / "DESIGN.md").write_text(
            "# DESIGN\n\n**Status:** locked at G1 on 2026-08-23\n\n"
            "## Design thesis\n\n"
            "**A speaking line makes sound visible through one typographic gesture.**\n\n"
            "**The tension:** archival but immediate.\n\n"
            "## Signature moment\n\n"
            "- **What / where:** A speaking line crosses the listening boundary.\n"
            "- **Why memorable:** Sound becomes a typographic gesture.\n"
            "- **Mobile equivalent:** The line becomes a vertical sound trace.\n\n"
            "## Responsive behaviour\n\n"
            "| Width | Composition |\n|---|---|\n"
            "| 375 | The line becomes a vertical sound trace. |\n"
            "| 1280 | The line crosses the listening boundary. |\n\n"
            "## Asset direction\n\n"
            "| Asset | Exists? | Plan | Blocking? |\n|---|---|---|---|\n"
            "| none | yes | no asset required | no |\n\n"
            "## Anti-patterns for this project\n\n"
            "1. Do not add a waveform visualiser; it is the generic shorthand for sound.\n"
            "2. Do not animate the whole line; the gesture is the boundary crossing only.\n"
            "3. Do not introduce a second accent colour; one gesture carries the meaning.\n\n"
            "## G1 direction check\n\n"
            "| # | Check | Y/N | If no, why not |\n|---|---|---|---|\n"
            "| 1 | Thesis tells you what to do about a hero image | y | |\n"
            "| 2 | No banned mood words | y | |\n"
            "| 3 | Type ratio at least 4x | y | |\n"
            "| 4 | Palette has a stated source | y | |\n"
            "| 5 | Motion has one of the five purposes | y | |\n"
            "| 6 | Signature moment named, with a mobile equivalent | y | |\n"
            "| 7 | Three or more specific rejections | y | |\n"
            "| 8 | All asset dependencies resolved | y | |\n"
            "| 9 | Survives the swap test | y | |\n"
            "| 10 | Closest anti-generic row named, and why it is not that | y | |\n",
            encoding="utf-8",
        )
        (project / "AGENTS.md").write_text(
            "## Current state\n\n| **Stage** | `S3` |\n| **Last gate passed** | `G1` |\n"
            "| **Next prompt** | `prompts/build-kickoff.md` |\n",
            encoding="utf-8",
        )
        # The direction work is recorded with real, project-local artifacts before
        # the human decision, because the approval binds to the evaluated revision.
        approve_gate(argparse.Namespace(
            run_root=str(run_root), project=None, gate="G1", identity="self-test-operator",
            note="Fixture: the human operator locks the direction.", migrate=False,
        ))
        state = load_state(run_root)
        try:
            current_packet(state)
            strict_project_drift = False
        except RuntimeError_:
            strict_project_drift = True
        try:
            current_packet(state, allow_project_drift=True)
            expected_project_drift = True
        except RuntimeError_:
            expected_project_drift = False
        case("new stage outputs do not invalidate delivered inputs", not strict_project_drift and expected_project_drift)
        structural_result(runtime_args(
            status="complete", provider="fixture", model="fixture",
            summary="Direction approved at G1", file=["DESIGN.md", "AGENTS.md"],
        ))
        prepare_next(runtime_args())
        state = load_state(run_root)
        case("G1 approval automatically prepares S4A", state["packets"][-1]["stage"] == "S4A")

        (project / "HANDOFF.md").write_text(filled_handoff(), encoding="utf-8")
        (project / "AGENTS.md").write_text(
            "## Current state\n\n| **Stage** | `S4` |\n| **Last gate passed** | `G1` |\n"
            "| **Next prompt** | `prompts/build-kickoff.md` |\n",
            encoding="utf-8",
        )
        try:
            current_packet(load_state(run_root))
            s4a_strict_drift = False
        except RuntimeError_:
            s4a_strict_drift = True
        try:
            current_packet(load_state(run_root), allow_project_drift=True)
            s4a_expected_drift = True
        except RuntimeError_:
            s4a_expected_drift = False
        case(
            "expected project-state updates remain recordable",
            s4a_strict_drift and s4a_expected_drift,
        )
        structural_result(runtime_args(
            status="complete", provider="fixture", model="fixture",
            summary="Implementation handoff complete", file=["HANDOFF.md", "AGENTS.md"],
        ))
        case("complete implementation handoff passes readiness", not handoff_context_problems(project))
        (project / "HANDOFF.md").write_text(
            filled_handoff().replace("## Implementer discretion", "## Execution notes", 1),
            encoding="utf-8",
        )
        case(
            "missing handoff readiness section is detected",
            any("Implementer discretion" in problem for problem in handoff_context_problems(project)),
        )
        (project / "HANDOFF.md").write_text(
            filled_handoff().replace("system sans, 6x ratio", "<pending typography>", 1),
            encoding="utf-8",
        )
        case(
            "handoff placeholder is detected",
            any("placeholders" in problem for problem in handoff_context_problems(project)),
        )
        (project / "HANDOFF.md").write_text(
            filled_handoff().replace(
                "| none | n/a | n/a |",
                "| motion | 13.1.1 | pending |",
                1,
            ),
            encoding="utf-8",
        )
        case(
            "unapproved handoff dependency is detected",
            any("G2-approved" in problem for problem in handoff_context_problems(project)),
        )
        (project / "HANDOFF.md").write_text(
            filled_handoff().replace(
                "| none | ready | n/a | no |",
                "| hero still | generating | n/a | yes |",
                1,
            ),
            encoding="utf-8",
        )
        case(
            "unresolved critical handoff asset is detected",
            any("critical asset" in problem for problem in handoff_context_problems(project)),
        )
        incomplete = filled_handoff().replace(
            "1. The interaction has a clear response.",
            "1. A different criterion.",
            1,
        )
        (project / "HANDOFF.md").write_text(incomplete, encoding="utf-8")
        case(
            "handoff success-criteria drift is detected",
            any("success criteria verbatim" in problem for problem in handoff_context_problems(project)),
        )
        (project / "HANDOFF.md").write_text(filled_handoff(), encoding="utf-8")
        # AR-202 T1: entering S4B requires evidence that the S4A implementation
        # planning actually ran, so the fixture records it where an S4A session would.
        fixture_skill_evidence(
            "planning-events.json", "implementation-planning", project / "HANDOFF.md",
            "The handoff became the bounded build context.",
        )
        provider_preflight(runtime_args(availability="available", quota="sufficient"))
        state = load_state(run_root)
        case(
            "provider routing is read from HANDOFF.md",
            state["provider_preflight"]["provider"] == "Cursor"
            and state["provider_preflight"]["decision"] == "verified",
        )
        ledger_path = project / ".ariadne" / "creative-operations.json"
        if ledger_path.is_file():
            ledger_path.unlink()
        plan_sources = TRANSPORT.plan_sources

        def failing_plan(*_args, **_kwargs):
            raise RuntimeError_("fixture: the sheet could not be prepared")

        TRANSPORT.plan_sources = failing_plan
        raised = False
        try:
            prepare_next(runtime_args())
        except RuntimeError_ as exc:
            raised = "fixture: the sheet could not be prepared" in str(exc)
        finally:
            TRANSPORT.plan_sources = plan_sources
        case(
            "a record saved before a failed sheet is still sealed",
            raised and ledger_path.is_file()
            and OPERATIONS.LEDGER_RELATIVE.as_posix() in (load_state(run_root).get("record_seals") or {}),
        )
        prepare_next(runtime_args())
        state = load_state(run_root)
        s4b_entry, s4b_packet = current_packet(state)
        s4b_manifest = json.loads(read(s4b_packet / TRANSPORT.MANIFEST_NAME))
        case(
            "cleared preflight prepares a Cursor-labelled S4B packet",
            s4b_entry["stage"] == "S4B" and s4b_manifest["provider"] == "Cursor",
        )
        operations_ledger = OPERATIONS.load_ledger(project)
        case(
            "S4B preparation derives project-specific visual QA without another human task",
            operations_ledger is not None
            and not OPERATIONS.ledger_problems(project, operations_ledger)
            and any(item["id"] == "signature-moment" for item in operations_ledger["requirements"]),
        )
        status_observation = project / "status-observation.txt"
        status_observation.write_text(
            "Observed signature selection remains legible in the fixture.\n",
            encoding="utf-8",
        )
        OPERATIONS.record_visual_evidence(operations_ledger, {
            "id": "status-signature-observed", "requirement_id": "signature-moment",
            "level": "observed", "kind": "interaction", "viewport": 375,
            "observation": "The signature selection remained legible at the narrow fixture width.",
            "evidence_path": str(status_observation),
        })
        status_dimensions = {
            name: {
                "judgement": f"Fixture judgement for {name}.",
                "evidence_ids": ["status-signature-observed"],
            }
            for name in OPERATIONS.REVIEW_DIMENSIONS
        }
        OPERATIONS.record_creative_review(operations_ledger, {
            "id": "status-review-1", "evidence_ids": ["status-signature-observed"],
            "strongest": "The signature selection remains legible.",
            "weakest": "The desktop state is not yet observed.",
            "biggest_risk": "A narrow-only conclusion would overstate the result.",
            "highest_value_improvement": "Observe the desktop state before independent review.",
            "iteration": "yes", "do_not_change": "The approved signature mechanism.",
            "dimensions": status_dimensions,
        })
        saved_operations = OPERATIONS.save_ledger(project, operations_ledger)
        sealed_state = load_state(run_root)
        seal_ledger(
            run_root, sealed_state, OPERATIONS.LEDGER_RELATIVE.as_posix(), saved_operations,
        )
        write_state(run_root, sealed_state)
        status_intelligence = project_intelligence(
            run_root, load_state(run_root), s4b_entry, s4b_packet, s4b_manifest
        )
        case(
            "project status exposes evidence-backed strongest and weakest aspects",
            status_intelligence["creative_quality"]["strongest"]
            == "The signature selection remains legible."
            and status_intelligence["creative_quality"]["weakest"]
            == "The desktop state is not yet observed."
            and status_intelligence["creative_quality"]["iteration"] == "yes",
        )
        sealed_bytes = saved_operations.read_bytes()
        hand_edited = json.loads(sealed_bytes.decode("utf-8"))
        hand_edited["hand_edit"] = "added outside Ariadne"
        saved_operations.write_text(json.dumps(hand_edited), encoding="utf-8")
        edited_health = {
            row["area"]: row for row in project_intelligence(
                run_root, load_state(run_root), s4b_entry, s4b_packet, s4b_manifest
            )["health"]
        }
        saved_operations.write_bytes(sealed_bytes)
        case(
            "status does not call a hand-edited record ready",
            all(
                edited_health[area]["state"] == "attention"
                and "changed outside Ariadne" in edited_health[area]["detail"]
                for area in ("design trace", "creative quality")
            ),
        )
        effort = intervention_summary(state)
        case(
            "human effort separates authority from routine machinery",
            effort["necessary_decisions"] >= 1
            and effort["avoidable_interruptions"] == 0
            and effort["system_maintenance_interruptions"] == 0
            and effort["by_category"]["creative-decision"] >= 1
            and effort["by_category"]["external-provider-launch"] >= 1
            and effort["mechanical_work"] == 0,
        )
        legacy_effort_state = {
            "human_interventions": [{
                "id": "human-1", "classification": "necessary",
                "need": "Decide the G1 creative direction.",
                "reason": "Historical runtime row without the V1.5 category field.",
                "status": "pending",
            }]
        }
        legacy_summary = intervention_summary(legacy_effort_state)
        ensure_intervention(
            legacy_effort_state, "necessary", "Decide the G1 creative direction.",
            "Only the human can approve the creative direction.", "creative-decision",
            status="resolved",
        )
        case(
            "legacy human-effort rows remain classifiable and migrate on update",
            legacy_summary["by_category"]["creative-decision"] == 1
            and legacy_effort_state["human_interventions"][0]["category"]
            == "creative-decision",
        )
        try:
            ensure_intervention(
                state, "routine", "Locate a packet.", "Fixture invalid class.",
                "prompt-discovery",
            )
            bad_intervention_allowed = True
        except RuntimeError_:
            bad_intervention_allowed = False
        case("unknown human intervention class is rejected", not bad_intervention_allowed)
        try:
            ensure_intervention(
                state, "necessary", "Do an unknown thing.", "Fixture invalid category.",
                "unknown-category",
            )
            bad_category_allowed = True
        except RuntimeError_:
            bad_category_allowed = False
        case("unknown human intervention category is rejected", not bad_category_allowed)
        before_return_provider = project_intelligence(
            run_root, state, s4b_entry, s4b_packet, s4b_manifest
        )["provider_evidence"]
        case(
            "provider selection does not imply execution or successful return",
            before_return_provider["selected"]["state"] == "selected"
            and before_return_provider["executed"]["state"] == "not-observed"
            and before_return_provider["returned_successfully"]["state"] == "not-returned",
        )

        transcript_only = s4b_packet / "evidence" / "transcript.md"
        transcript_only.write_text("S4B fixture transcript without a structured return.\n", encoding="utf-8")
        (project / "QA.md").write_text(
            "# QA\n\n## Mechanical\n\n| # | Check | Result | Evidence |\n|---|---|---|---|\n"
            "| 1 | Build | pass | fixture |\n\n## Judgement\n\nPending.\n\n"
            "## Screenshots\n\n| View | Path |\n|---|---|\n| Fixture | none |\n",
            encoding="utf-8",
        )
        case(
            "S4B transcript and QA cannot replace the structured implementation return",
            infer_next_stage(load_state(run_root))[0] is None,
        )
        transcript_only.unlink()

        partial_path = s4b_packet / "evidence" / "return-handoff.md"
        partial_path.write_text(filled_return("blocked", s4b_entry["id"]), encoding="utf-8")
        blocked_advance_result = advance(runtime_args())
        case(
            "blocked worker return stops without an automatic retry",
            blocked_advance_result == 2
            and current_packet(load_state(run_root), allow_project_drift=True)[0]["id"] == s4b_entry["id"],
        )
        partial_path.write_text(filled_return("partial", s4b_entry["id"]), encoding="utf-8")
        (project / "QA.md").write_text(
            "# QA\n\n## Mechanical\n\n| # | Check | Result | Evidence |\n|---|---|---|---|\n"
            "| 1 | Build | pass | fixture |\n\n## Judgement\n\nPending.\n\n"
            "## Screenshots\n\n| View | Path |\n|---|---|\n| Fixture | none |\n",
            encoding="utf-8",
        )
        partial_hash = sha256(partial_path)
        REASONERS.detect = fixture_detect
        try:
            select_reasoner(runtime_args(
                reasoner="claude",
                reason="Use Claude for the next reasoning boundary after the partial build returns.",
            ))
        finally:
            REASONERS.detect = real_detect
        queued_state = load_state(run_root)
        queued_entry, queued_packet = current_packet(queued_state, allow_project_drift=True)
        queued_manifest = json.loads(read(queued_packet / TRANSPORT.MANIFEST_NAME))
        case(
            "reasoner switch cannot rewrite a partial Cursor implementation boundary",
            queued_entry["id"] == s4b_entry["id"]
            and queued_manifest["provider"] == "Cursor"
            and sha256(partial_path) == partial_hash
            and REASONERS.selected(queued_state)["id"] == "claude",
        )
        REASONERS.detect = fixture_detect
        try:
            select_reasoner(runtime_args(
                reasoner="codex", reason="Return the next reasoning boundary to Codex."
            ))
        finally:
            REASONERS.detect = real_detect
        case("partial implementation return blocks review", infer_next_stage(load_state(run_root))[0] is None)
        advance(runtime_args())
        state = load_state(run_root)
        retry_entry, retry_packet = current_packet(state)
        retry_manifest = json.loads(read(retry_packet / TRANSPORT.MANIFEST_NAME))
        case(
            "public advance resumes a partial implementation in a non-overwriting S4B child",
            retry_entry["stage"] == "S4B"
            and retry_manifest["parent_id"] == s4b_entry["id"]
            and retry_manifest["parent_evidence_kind"] == "structured-return-handoff",
        )
        unexpected_return = project / ".ariadne" / "returns" / "wrong-packet.md"
        unexpected_return.parent.mkdir(parents=True, exist_ok=True)
        unexpected_return.write_text(filled_return(task_id="wrong-packet"), encoding="utf-8")
        advance_result = advance(runtime_args())
        case(
            "an unrelated project return cannot be ingested as the current packet",
            advance_result == 2
            and not (retry_packet / "evidence" / "return-handoff.md").exists(),
        )
        unexpected_return.unlink()
        expected_return = Path(retry_manifest["return_target"])
        expected_return.write_text(filled_return(task_id=retry_entry["id"]), encoding="utf-8")
        # AR-202 T1: entering S5 requires evidence that the S4B QA work ran and
        # that the approved requirements carry an implementation trace. The
        # fixture records both of them before the build boundary closes.
        fixture_skill_evidence(
            "qa-events.json", "QA", project / "QA.md",
            "Mechanical QA evidence was recorded for the reviewed revision.",
        )
        fixture_operations = OPERATIONS.load_ledger(project)
        fixture_implementation_events = workspace / "implementation-events.json"
        write_json(fixture_implementation_events, {"events": [
            {
                "type": "implementation", "requirement_id": item["id"], "status": "implemented",
                "summary": f"Fixture recorded the implementation of {item['id']} in the build.",
                "source_path": str(project / "HANDOFF.md"),
            }
            for item in fixture_operations["requirements"]
        ]})
        record_operations(argparse.Namespace(
            run_root=str(run_root), project=None, input=str(fixture_implementation_events)
        ))
        advance(
            runtime_args(
                target="http://127.0.0.1:3000",
                lenses="creative-director (light)",
            )
        )
        state = load_state(run_root)
        external = next(
            (
                item for item in state["human_interventions"]
                if item["need"] in {
                    "Start the selected external implementation worker.",
                    "Start the selected external implementation provider.",
                }
            ),
            {"status": "missing"},
        )
        case("provider return resolves the external human action", external["status"] == "resolved")
        return_record_path = retry_packet / "evidence" / "return-handoff.json"
        case(
            "implementation return produces deterministic machine state",
            return_record_path.is_file()
            and json.loads(read(return_record_path))["metadata"]["status"] == "complete"
            and json.loads(read(return_record_path))["source_sha256"]
            == sha256(retry_packet / "evidence" / "return-handoff.md"),
        )
        telemetry_path = run_root / TELEMETRY_NAME
        telemetry_rows = [
            json.loads(line) for line in read(telemetry_path).splitlines()
        ] if telemetry_path.is_file() else []
        case(
            "worker telemetry records validation and preserves unavailable usage as unknown",
            any(
                row.get("event") == "worker-validation"
                and row.get("usage") == "unknown"
                and row.get("cost") == "unknown"
                for row in telemetry_rows
            ),
        )
        state = load_state(run_root)
        returned_entry, returned_packet = retry_entry, retry_packet
        returned_manifest = retry_manifest
        after_return_provider = project_intelligence(
            run_root, state, returned_entry, returned_packet, returned_manifest
        )["provider_evidence"]
        case(
            "provider return reports execution separately from a successful return",
            after_return_provider["executed"]["state"] == "reported-by-provider-return"
            and after_return_provider["returned_successfully"]["state"] == "reported-complete",
        )
        _s5_entry, s5_packet = current_packet(state)
        s5_manifest = json.loads(read(s5_packet / TRANSPORT.MANIFEST_NAME))
        delivered = [source["label"] for source in s5_manifest["sources"] if source.get("delivered", True)]
        # The evaluation rubric moved under docs/policies during the documentation
        # reorganisation; the label is the source's real path now, and the case was
        # silently red because it still named the bare filename.
        s5_expected_delivery = ["current S5 prompt block", "docs/policies/EVALUATION-RUBRICS.md"]
        case(
            "complete return automatically reaches isolated S5",
            state["packets"][-1]["stage"] == "S5"
            and delivered == s5_expected_delivery,
        )
        REASONERS.detect = fixture_detect
        try:
            select_reasoner(runtime_args(
                reasoner="claude", reason="Run the isolated review with the alternate reasoner."
            ))
            state = load_state(run_root)
            _s5_entry, s5_packet = current_packet(state)
            s5_manifest = json.loads(read(s5_packet / TRANSPORT.MANIFEST_NAME))
            delivered = [
                source["label"] for source in s5_manifest["sources"]
                if source.get("delivered", True)
            ]
            s5_claude_isolated = (
                s5_manifest["provider"] == "claude"
                and delivered == s5_expected_delivery
            )
        finally:
            REASONERS.detect = real_detect
        case("Claude S5 retry preserves independent-review isolation", s5_claude_isolated)
        review_source = workspace / "review.md"
        review_source.write_text(filled_review(), encoding="utf-8")
        ingest_review(runtime_args(input=str(review_source)))
        qa_after_review = read(project / "QA.md")
        case(
            "independent review ingestion preserves mechanics and judgement",
            "| 1 | Build | pass | fixture |" in qa_after_review
            and "**Recommendation:** Present G3" in qa_after_review
            and read(s5_packet / "evidence" / "review-response.md") == filled_review(),
        )
        try:
            ingest_review(runtime_args(input=str(review_source)))
            duplicate_review_blocked = False
        except RuntimeError_:
            duplicate_review_blocked = True
        case("independent review evidence cannot be overwritten", duplicate_review_blocked)
        case("operations log remains readable after full dry run", not operations_log_problems(read(run_root / LOG_NAME)))

        auto_project = workspace / "ordinary-idea"
        auto_run = workspace / "ordinary-idea-ariadne"
        start(
            argparse.Namespace(
                project=str(auto_project), run_root=str(auto_run), run_id="ordinary-idea",
                request="Make a small browser piece where a sentence changes with the time of day.",
                request_file=None, synthetic_validation=True,
            )
        )
        (auto_project / "PROJECT.md").write_text(
            "# PROJECT: Day Sentence\n\n**Mode:** game-experiment · **Status:** locked\n\n"
            "## Goal\n\nMake time feel visible through one changing\n"
            "sentence across a normal day.\n\n"
            "## Success criteria\n\n1. A visitor sees the sentence change across two fixture times.\n\n"
            "## Open questions\n\nNone.\n",
            encoding="utf-8",
        )
        (auto_project / "AGENTS.md").write_text(
            "## Current state\n\n| **Stage** | `S1` |\n| **Last gate passed** | `none` |\n"
            "| **Next prompt** | `prompts/design-direction.md` |\n",
            encoding="utf-8",
        )
        auto_assessment = workspace / "ordinary-idea-assessment.json"
        write_json(auto_assessment, CREATIVE.low_assessment(motion_dependence="high"))
        creative_plan(
            argparse.Namespace(
                run_root=str(auto_run), project=None, input=str(auto_assessment)
            )
        )
        auto_ledger = CREATIVE.load_ledger(auto_project)
        case(
            "creative planning records intake execution without claiming later skills ran",
            auto_ledger is not None
            and next(item for item in auto_ledger["skills"] if item["name"] == "intake")["state"] == "completed"
            and next(item for item in auto_ledger["skills"] if item["name"] == "design-direction")["state"] == "recommended",
        )
        advance(
            argparse.Namespace(
                run_root=str(auto_run), project=None, provider="orchestrator",
                model="fixture", transport_provider=None, references_file=None,
                motion="yes", assets="no", target=None,
                lenses=None, synthetic_validation=True,
            )
        )
        auto_state = load_state(auto_run)
        auto_entry, auto_packet = current_packet(auto_state)
        auto_manifest = json.loads(read(auto_packet / TRANSPORT.MANIFEST_NAME))
        case(
            "public advance records routine outputs and prepares the next work",
            auto_entry["stage"] == "S3"
            and (Path(auto_state["packets"][0]["path"]) / "evidence" / "stage-result.json").is_file(),
        )
        auto_intelligence = project_intelligence(
            auto_run, auto_state, auto_entry, auto_packet, auto_manifest
        )
        case(
            "project briefing derives goal and human-level current work",
            auto_intelligence["goal"] == "Make time feel visible through one changing sentence across a normal day."
            and auto_intelligence["current_work"] == "design direction",
        )
        record_note(
            argparse.Namespace(
                run_root=str(auto_run), project=None, kind="evidence-gap",
                summary="Live sunrise timing is externally unverified; fixture times cover deterministic behaviour.",
                evidence="externally-unverified",
            )
        )
        case(
            "non-blocking evidence gap remains durable without stopping progress",
            load_state(auto_run)["notes"][-1]["evidence_state"] == "externally-unverified"
            and load_state(auto_run)["packets"][-1]["stage"] == "S3",
        )
        case(
            "two project histories remain isolated",
            discover_run_roots(project) == [run_root.resolve()]
            and discover_run_roots(auto_project) == [auto_run.resolve()],
        )

        # --- Authorization refusal resolution (2.3C-R) ----------------------
        # An out-of-scope refusal is an absolute stop; resolve-authorization is
        # the only surface that records the human's decision to re-enter a
        # reconciled boundary, and it verifies the reconciliation against the
        # live repository before it records anything.
        auth_project = workspace / "auth-project"
        auth_project.mkdir()
        subprocess.run(["git", "init"], cwd=auth_project, capture_output=True, text=True)
        (auth_project / "src" / "app").mkdir(parents=True)
        (auth_project / "src" / "app" / "page.tsx").write_text("fixture\n", encoding="utf-8")
        (auth_project / "tooling").mkdir()
        (auth_project / "tooling" / "harness.mjs").write_text("fixture harness\n", encoding="utf-8")
        auth_run = workspace / "auth-run"
        start(argparse.Namespace(
            project=str(auth_project), run_root=str(auth_run), run_id="auth",
            request="Fixture: resolve an out-of-scope refusal.", request_file=None,
            reasoner=None, adopt_existing=True, synthetic_validation=True,
        ))
        (auth_project / "QA.md").write_text("# QA\n", encoding="utf-8")
        (auth_project / "HANDOFF.md").write_text(filled_handoff(), encoding="utf-8")
        # The re-entry runs the same derived post-G1 trace machinery as a live
        # boundary: reuse the fixture project's approved documents and record
        # the project-scoped creative evidence through the real commands.
        for name in ("PROJECT.md", "DESIGN.md", "AGENTS.md"):
            (auth_project / name).write_text(read(project / name), encoding="utf-8")
        auth_assessment = workspace / "auth-assessment.json"
        write_json(auth_assessment, CREATIVE.low_assessment())
        creative_plan(argparse.Namespace(
            run_root=str(auth_run), project=None, input=str(auth_assessment)
        ))
        auth_direction_note = auth_project / ".ariadne" / "creative" / "design-direction.md"
        auth_direction_note.parent.mkdir(parents=True, exist_ok=True)
        auth_direction_note.write_text(
            "# Direction note\n\nA speaking line makes sound visible through one typographic gesture.\n",
            encoding="utf-8",
        )
        auth_direction_invocation = auth_project / ".ariadne" / "creative" / "design-direction-invocation.md"
        auth_direction_invocation.write_text(
            "# Design direction work log\n\nFixture record of the S3 direction work.\n",
            encoding="utf-8",
        )
        auth_direction_events = workspace / "auth-direction-events.json"
        write_json(auth_direction_events, {"events": [
            {"type": "skill", "skill": "design-direction", "state": "invoked",
             "evidence_path": str(auth_direction_invocation)},
            {"type": "skill", "skill": "design-direction", "state": "completed",
             "output_path": str(auth_direction_note),
             "result": "Direction selected and recorded for the G1 decision.",
             "usefulness": "useful"},
            {"type": "direction", "id": "direction-a",
             "thesis": "A speaking line makes sound visible through one typographic gesture.",
             "mechanism": "A single line crosses a listening boundary.",
             "experience": "The page answers only while someone speaks.",
             "status": "selected"},
        ]})
        record_creative(argparse.Namespace(
            run_root=str(auth_run), project=None, input=str(auth_direction_events)
        ))
        auth_packet = auth_run / "auth-S4B"
        (auth_packet / "evidence").mkdir(parents=True)
        auth_validation = auth_packet / "evidence" / "validation.json"
        auth_return_target = (auth_project / ".ariadne" / "returns" / "auth-S4B.md").resolve()
        packet_text = (
            "ARIADNE S4B STAGE PACKET\n"
            f"Write the complete marked return handoff verbatim to: {auth_return_target}\n"
        )
        (auth_packet / TRANSPORT.PACKET_NAME).write_text(packet_text, encoding="utf-8")
        baseline = TRANSPORT.project_git_snapshot(auth_project)
        write_json(auth_packet / TRANSPORT.MANIFEST_NAME, {
            "schema_version": TRANSPORT.SCHEMA_VERSION,
            "packet_id": "auth-S4B",
            "stage": "S4B",
            "project": str(auth_project),
            "packet_file": TRANSPORT.PACKET_NAME,
            "packet_sha256": sha256(auth_packet / TRANSPORT.PACKET_NAME),
            "sources": [],
            "adopt_existing": False,
            "return_target": str(auth_return_target),
            # The blocked attempt's baseline describes the repository before the
            # harness file appeared; recreate that fact honestly.
            "project_baseline": {
                **baseline,
                "entries": [
                    item for item in baseline["entries"]
                    if item["path"] != "tooling/harness.mjs"
                ],
            },
            "worker": {
                "task_id": "auth-S4B",
                "role": "bulk",
                "attempt": 1,
                "repair_limit": 2,
                "scope": [{"path": "src/**"}, {"path": "QA.md"}, {"path": "AGENTS.md"}],
                "contract_sha256": sha256(auth_project / "HANDOFF.md"),
            },
        })
        write_json(auth_validation, {
            "schema_version": TRANSPORT.WORKER_VALIDATION_SCHEMA,
            "kind": "worker-validation",
            "packet_id": "auth-S4B",
            "stage": "S4B",
            "status": "blocked",
            "independent": True,
            "failure_kind": "out-of-scope",
            "commands": [],
            "usage": "unknown",
            "cost": "unknown",
            "scope": {"status": "out-of-scope", "outside": ["tooling/harness.mjs"]},
        })
        auth_state = load_state(auth_run)
        auth_state["packets"] = [{"id": "auth-S4B", "stage": "S4B", "path": str(auth_packet)}]
        auth_state["failures"] = [{
            "class": "AUTHORIZATION_FAILURE",
            "task_id": "auth-S4B",
            "failure_id": "fail-fixture-1",
            "evidence": [str(auth_validation)],
        }]
        auth_state["worker"] = {
            "validation_state": "BLOCKED", "attempt": 1, "repair_limit": 2, "task_id": "auth-S4B",
        }
        write_state(auth_run, auth_state)

        def auth_args(**values) -> argparse.Namespace:
            defaults = dict(
                run_root=str(auth_run), project=None, identity="fixture-owner",
                failure="fail-fixture-1", note="Fixture: the contract was reconciled.",
                migrate=False, stage=None, retry=True, provider=None, worker_role=None,
                escalate=False, references_file=None, motion=None, assets=None,
                target=None, lenses=None, synthetic_validation=True,
            )
            defaults.update(values)
            return argparse.Namespace(**defaults)

        try:
            resolve_authorization(auth_args(failure="fail-wrong"))
            wrong_failure_allowed = True
        except RuntimeError_:
            wrong_failure_allowed = False
        case("resolving a refusal requires naming the exact recorded failure", not wrong_failure_allowed)

        try:
            resolve_authorization(auth_args())
            uncovered_contract_allowed = True
        except RuntimeError_ as exc:
            uncovered_contract_allowed = (
                "does not cover the refused paths" in str(exc) and "tooling/harness.mjs" in str(exc)
            )
        case(
            "a contract that does not cover the refused path is not a reconciliation",
            uncovered_contract_allowed is True,
        )

        (auth_project / "HANDOFF.md").write_text(
            filled_handoff().replace(
                "| AGENTS.md | read / edit | stage state |\n",
                "",
            ),
            encoding="utf-8",
        )
        try:
            resolve_authorization(auth_args())
            unreconciled_allowed = True
        except RuntimeError_ as exc:
            message = str(exc)
            unreconciled_allowed = (
                "AGENTS.md" in message
                and ("not reconciled" in message or "stale or damaged" in message)
            )
        case(
            "a contract its own stage cannot complete is not a reconciliation",
            unreconciled_allowed is True,
        )

        reconciled_handoff = filled_handoff().replace(
            "| src/** | read / edit / create | implementation fixture |",
            "| src/** | read / edit / create | implementation fixture |\n"
            "| tooling/** | read / edit / create | reconciled after the blocked attempt |",
        )
        (auth_project / "HANDOFF.md").write_text(reconciled_handoff, encoding="utf-8")
        resolve_authorization(auth_args())
        resolved_value = load_state(auth_run)["failures"][-1]["resolution"]
        case(
            "a reconciled, fully covered boundary records the identity-bound human authorization",
            resolved_value["identity"] == "fixture-owner"
            and resolved_value["failure_id"] == "fail-fixture-1"
            and resolved_value["contract_sha256"] == sha256(auth_project / "HANDOFF.md")
            and resolved_value["covered_paths"] == ["tooling/harness.mjs"],
        )
        try:
            resolve_authorization(auth_args())
            double_resolution_allowed = True
        except RuntimeError_ as exc:
            double_resolution_allowed = "already" in str(exc)
        case("one refusal cannot be resolved twice", double_resolution_allowed is True)

        (auth_project / "HANDOFF.md").write_text(reconciled_handoff + "\n", encoding="utf-8")
        try:
            prepare_next(auth_args())
            contract_drift_allowed = True
        except RuntimeError_ as exc:
            contract_drift_allowed = "changed after the recorded authorization resolution" in str(exc)
        case("the resolution is bound to the contract revision it authorized", contract_drift_allowed)

        (auth_project / "HANDOFF.md").write_text(reconciled_handoff, encoding="utf-8")
        prepare_next(auth_args())
        consumed_state = load_state(auth_run)
        consumed_entry, consumed_packet = current_packet(consumed_state)
        consumed_resolution = consumed_state["failures"][-1]["resolution"]
        consumed_manifest = json.loads(read(consumed_packet / TRANSPORT.MANIFEST_NAME))
        case(
            "the authorized re-entry prepares a fresh child attempt and spends the resolution",
            consumed_entry["stage"] == "S4B"
            and consumed_manifest["parent_id"] == "auth-S4B"
            and consumed_resolution.get("consumed_by") == consumed_entry["id"]
            and consumed_manifest["worker"]["baseline_refreshed"] == ["HANDOFF.md"],
        )
        case(
            "the re-entered contract verifies with the authorization bound into the packet",
            not TRANSPORT.verify_packet(consumed_packet),
        )

        # Model routing intelligence scenarios
        rec_s1 = recommend_task_routing({
            "task_type": "reasoning",
            "complexity": "low",
            "ambiguity": "low",
            "consequence": "low",
            "reversibility": "high",
        })
        case(
            "routing scenario 1: simple reasoning selects cheap R1 with bounded effort",
            rec_s1["capability_class"] == "R1"
            and rec_s1["model"] == "GPT-5.6 Luna"
            and rec_s1["effort"] in ("low", "medium"),
        )

        rec_s2 = recommend_task_routing({
            "task_type": "reasoning",
            "stage": "S3",
            "complexity": "high",
            "ambiguity": "high",
            "consequence": "high",
            "reversibility": "low",
        })
        case(
            "routing scenario 2: complex architecture selects stronger R1 with high effort",
            rec_s2["capability_class"] == "R1"
            and rec_s2["model"] == "GPT-5.6 Sol"
            and rec_s2["effort"] == "high",
        )

        rec_s3 = recommend_task_routing({
            "task_type": "reasoning",
            "complexity": "novel",
            "ambiguity": "high",
            "consequence": "high",
        })
        case(
            "routing scenario 3: novel high-consequence reasoning selects strongest model",
            rec_s3["capability_class"] == "R1"
            and rec_s3["model"] == "GPT-6 Astra"
            and rec_s3["effort"] in ("high", "xhigh", "max"),
        )

        rec_s4 = recommend_task_routing({
            "task_type": "implementation",
            "stage": "S4B",
        })
        case(
            "routing scenario 4: clear implementation selects R2 not R1",
            rec_s4["capability_class"] == "R2"
            and rec_s4["model"] == "implementation-worker (default implementation model)",
        )

        rec_s5 = recommend_task_routing({
            "task_type": "mechanical",
        })
        case(
            "routing scenario 5: mechanical check selects R6 not R1",
            rec_s5["capability_class"] == "R6",
        )

        rec_s6 = recommend_task_routing({
            "task_type": "reasoning",
            "same_objective": True,
            "context_state": "useful",
        })
        case(
            "routing scenario 6: same objective with useful context recommends continue",
            rec_s6["session"] == "Continue",
        )

        rec_s7 = recommend_task_routing({
            "task_type": "reasoning",
            "stage": "S5",
            "context_state": "independent_required",
        })
        case(
            "routing scenario 7: independent review recommends new session",
            rec_s7["session"] == "New",
        )

        rec_s8 = recommend_task_routing({
            "task_type": "reasoning",
            "context_state": "noisy",
        })
        case(
            "routing scenario 8: context drift and noise recommends new session",
            rec_s8["session"] == "New",
        )

        rec_s9 = recommend_task_routing({
            "task_type": "reasoning",
            "complexity": "high",
            "provider_available": False,
        })
        case(
            "routing scenario 9: provider unavailable falls back without weakening capability",
            rec_s9["capability_class"] == "R1"
            and rec_s9["model"] == "configured reasoning fallback",
        )

        rec_s10 = recommend_task_routing({
            "task_type": "implementation",
            "runtime_model": "Grok",
        })
        case(
            "routing scenario 10: implementation supports runtime model selection",
            rec_s10["capability_class"] == "R2"
            and "Grok" in rec_s10["model"],
        )

        rec_s11 = recommend_task_routing({
            "task_type": "reasoning",
            "complexity": "medium",
            "ambiguity": "medium",
            "consequence": "medium",
        })
        case(
            "routing scenario 11: standard task avoids over-routing to maximum effort",
            rec_s11["effort"] == "medium",
        )

        rec_s12 = recommend_task_routing({
            "task_type": "implementation",
            "escalated": True,
        })
        case(
            "routing scenario 12: unsafe or failing implementation escalates to R1 deep reasoning",
            rec_s12["capability_class"] == "R1"
            and rec_s12["model"] == "GPT-5.6 Sol"
            and rec_s12["effort"] == "high",
        )

        # Decision boundary tests: each pair differs in exactly one dimension,
        # and that single change must flip the routing output.

        # Boundary A: consequence medium -> high flips model from Terra to Sol
        boundary_base_a = {
            "task_type": "reasoning", "complexity": "medium",
            "ambiguity": "low", "consequence": "medium", "reversibility": "medium",
        }
        boundary_flip_a = dict(boundary_base_a, consequence="high")
        rec_ba_base = recommend_task_routing(boundary_base_a)
        rec_ba_flip = recommend_task_routing(boundary_flip_a)
        case(
            "boundary: consequence medium->high flips from cheaper to Sol",
            rec_ba_base["model"] == "GPT-5.6 Terra"
            and rec_ba_flip["model"] == "GPT-5.6 Sol",
        )

        # Boundary B: context_state useful -> noisy flips session Continue -> New
        boundary_base_b = {
            "task_type": "reasoning", "same_objective": True,
            "context_state": "useful",
        }
        boundary_flip_b = dict(boundary_base_b, context_state="noisy")
        rec_bb_base = recommend_task_routing(boundary_base_b)
        rec_bb_flip = recommend_task_routing(boundary_flip_b)
        case(
            "boundary: context_state useful->noisy flips session Continue->New",
            rec_bb_base["session"] == "Continue"
            and rec_bb_flip["session"] == "New",
        )

        # Boundary C: complexity high -> novel flips model from Sol to Astra
        boundary_base_c = {
            "task_type": "reasoning", "complexity": "high",
            "ambiguity": "high", "consequence": "high", "reversibility": "low",
        }
        boundary_flip_c = dict(boundary_base_c, complexity="novel")
        rec_bc_base = recommend_task_routing(boundary_base_c)
        rec_bc_flip = recommend_task_routing(boundary_flip_c)
        case(
            "boundary: complexity high->novel flips model from Sol to Astra",
            rec_bc_base["model"] == "GPT-5.6 Sol"
            and rec_bc_flip["model"] == "GPT-6 Astra",
        )

        # Boundary D: escalated False -> True flips capability R2 -> R1
        boundary_base_d = {"task_type": "implementation", "escalated": False}
        boundary_flip_d = dict(boundary_base_d, escalated=True)
        rec_bd_base = recommend_task_routing(boundary_base_d)
        rec_bd_flip = recommend_task_routing(boundary_flip_d)
        case(
            "boundary: escalated false->true flips capability R2->R1",
            rec_bd_base["capability_class"] == "R2"
            and rec_bd_flip["capability_class"] == "R1",
        )

        # Boundary E: same_objective True -> False flips session Continue -> New
        boundary_base_e = {
            "task_type": "reasoning", "same_objective": True,
            "context_state": "useful",
        }
        boundary_flip_e = dict(boundary_base_e, same_objective=False)
        rec_be_base = recommend_task_routing(boundary_base_e)
        rec_be_flip = recommend_task_routing(boundary_flip_e)
        case(
            "boundary: same_objective true->false flips session Continue->New",
            rec_be_base["session"] == "Continue"
            and rec_be_flip["session"] == "New",
        )

        # Boundary F: reversibility medium -> low flips model from cheaper to Sol
        boundary_base_f = {
            "task_type": "reasoning", "complexity": "medium",
            "ambiguity": "low", "consequence": "medium", "reversibility": "medium",
        }
        boundary_flip_f = dict(boundary_base_f, reversibility="low")
        rec_bf_base = recommend_task_routing(boundary_base_f)
        rec_bf_flip = recommend_task_routing(boundary_flip_f)
        case(
            "boundary: reversibility medium->low flips from cheaper to Sol",
            rec_bf_base["model"] == "GPT-5.6 Terra"
            and rec_bf_flip["model"] == "GPT-5.6 Sol",
        )

        # Cost boundaries: the two gates must not escalate on one elevated signal alone.

        # A. Normal bounded reasoning stays on the cheapest R1 model at low effort.
        rec_cheap = recommend_task_routing({
            "task_type": "reasoning", "complexity": "low",
            "ambiguity": "low", "consequence": "low", "reversibility": "high",
        })
        case(
            "cost: bounded low-stakes reasoning stays on Luna at low effort",
            rec_cheap["model"] == "GPT-5.6 Luna" and rec_cheap["effort"] == "low",
        )

        # B. Moderate complexity reaches Terra, not Sol.
        rec_moderate = recommend_task_routing({
            "task_type": "reasoning", "complexity": "medium",
            "ambiguity": "medium", "consequence": "medium", "reversibility": "medium",
        })
        case(
            "cost: moderate reasoning reaches Terra and not Sol",
            rec_moderate["model"] == "GPT-5.6 Terra"
            and rec_moderate["effort"] == "medium",
        )

        # C. Genuinely exceptional AND high-stakes work is the only route to Astra.
        rec_exceptional = recommend_task_routing({
            "task_type": "reasoning", "complexity": "novel",
            "ambiguity": "high", "consequence": "high", "reversibility": "low",
        })
        case(
            "cost: exceptional high-stakes work reaches Astra at xhigh effort",
            rec_exceptional["model"] == "GPT-6 Astra"
            and rec_exceptional["effort"] == "xhigh",
        )

        # E. Novel but cheap and reversible must NOT buy Astra or maximum effort.
        rec_novel_cheap = recommend_task_routing({
            "task_type": "reasoning", "complexity": "novel",
            "ambiguity": "low", "consequence": "low", "reversibility": "high",
        })
        case(
            "cost: novel but cheap and reversible work does not reach Astra or xhigh",
            rec_novel_cheap["model"] not in ("GPT-6 Astra", "GPT-5.6 Sol")
            and rec_novel_cheap["effort"] in ("low", "medium"),
        )

        # Boundary G: with difficulty held at exceptional, stakes alone decides Astra.
        boundary_base_g = {
            "task_type": "reasoning", "complexity": "novel",
            "ambiguity": "high", "consequence": "medium", "reversibility": "medium",
        }
        boundary_flip_g = dict(boundary_base_g, consequence="high")
        rec_bg_base = recommend_task_routing(boundary_base_g)
        rec_bg_flip = recommend_task_routing(boundary_flip_g)
        case(
            "boundary: exceptional difficulty needs high stakes before Astra is chosen",
            rec_bg_base["model"] == "GPT-5.6 Sol"
            and rec_bg_flip["model"] == "GPT-6 Astra",
        )

        # Boundary H: with stakes held high, difficulty alone decides Terra vs Sol.
        boundary_base_h = {
            "task_type": "reasoning", "complexity": "low",
            "ambiguity": "low", "consequence": "high", "reversibility": "medium",
        }
        boundary_flip_h = dict(boundary_base_h, ambiguity="high")
        rec_bh_base = recommend_task_routing(boundary_base_h)
        rec_bh_flip = recommend_task_routing(boundary_flip_h)
        case(
            "boundary: an isolated high consequence on a trivial task stops at Terra",
            rec_bh_base["model"] == "GPT-5.6 Terra"
            and rec_bh_flip["model"] == "GPT-5.6 Sol",
        )

        # Boundary I: cheap retry damps effort; one step of stakes restores it.
        boundary_base_i = {
            "task_type": "reasoning", "complexity": "high",
            "ambiguity": "low", "consequence": "low", "reversibility": "high",
        }
        boundary_flip_i = dict(boundary_base_i, reversibility="medium")
        rec_bi_base = recommend_task_routing(boundary_base_i)
        rec_bi_flip = recommend_task_routing(boundary_flip_i)
        case(
            "boundary: cheap-retry damping holds effort at medium until stakes rise",
            rec_bi_base["model"] == "GPT-5.6 Terra"
            and rec_bi_base["effort"] == "medium"
            and rec_bi_flip["model"] == "GPT-5.6 Sol"
            and rec_bi_flip["effort"] == "high",
        )

        # A missing middle tier escalates rather than silently under-routing.
        rec_no_terra = recommend_task_routing({
            "task_type": "reasoning", "complexity": "medium",
            "ambiguity": "medium", "consequence": "medium", "reversibility": "medium",
            "terra_available": False,
        })
        case(
            "cost: an unavailable middle tier escalates instead of under-routing",
            rec_no_terra["model"] == "GPT-5.6 Sol",
        )

        # No input combination may produce an effort the target model cannot run.
        effort_supported = {
            "GPT-5.6 Luna": ("low", "medium"),
            "GPT-5.6 Terra": ("low", "medium", "high"),
            "GPT-5.6 Sol": ("low", "medium", "high"),
            "GPT-6 Astra": ("low", "medium", "high", "xhigh", "max"),
        }
        surface = [
            recommend_task_routing({
                "task_type": "reasoning", "complexity": cx, "ambiguity": am,
                "consequence": cq, "reversibility": rv,
                "visual_creative_importance": vi, "context_requirements": cr,
            })
            for cx in ("low", "medium", "high", "novel", "extreme")
            for am in ("low", "medium", "high")
            for cq in ("low", "medium", "high")
            for rv in ("low", "medium", "high")
            for vi in ("low", "high")
            for cr in ("low", "medium", "high")
        ]
        case(
            "cost: no routing combination recommends an unsupported effort level",
            all(
                item["effort"] in effort_supported[item["model"]]
                for item in surface
                if item["model"] in effort_supported
            ),
        )
        # The anti-regression invariant for the two gates: starting from a minimal task,
        # raising exactly one dimension to its most elevated value must never reach the
        # top tier or maximum effort. Restoring any single-signal OR escalation (such as
        # "novel implies Astra") makes this fail.
        single_signal_base = {
            "task_type": "reasoning", "complexity": "low", "ambiguity": "low",
            "consequence": "low", "reversibility": "high",
            "visual_creative_importance": "low", "context_requirements": "low",
        }
        single_signal = [
            recommend_task_routing(dict(single_signal_base, **{key: value}))
            for key, value in (
                ("complexity", "extreme"), ("ambiguity", "high"),
                ("consequence", "high"), ("reversibility", "low"),
                ("visual_creative_importance", "high"), ("context_requirements", "high"),
            )
        ]
        case(
            "cost: no single elevated dimension alone reaches the top model or effort",
            all(
                item["model"] in ("GPT-5.6 Luna", "GPT-5.6 Terra")
                and item["effort"] not in ("xhigh", "max")
                for item in single_signal
            ),
        )
        case(
            "cost: two elevated dimensions are required before Astra is reachable",
            any(item["model"] == "GPT-6 Astra" for item in surface)
            and recommend_task_routing(dict(
                single_signal_base, complexity="extreme", consequence="high",
            ))["model"] == "GPT-6 Astra",
        )

        # Staleness: the model landscape marker classifies where the name came from
        # and never claims verification.
        case(
            "staleness: model landscape evidence distinguishes dated, reported, and n/a",
            rec_s1.get("model_landscape_dated") == MODEL_LANDSCAPE_DATED
            and rec_s1.get("model_landscape_evidence") == "unverified"
            and rec_s5.get("model_landscape_evidence") == "not-applicable"
            and rec_s5.get("model_landscape_dated") is None
            and rec_s10.get("model_landscape_evidence") == "operator-reported"
            and rec_s10.get("model_landscape_dated") is None
            and all(
                item.get("model_landscape_evidence") != "verified" for item in surface
            ),
        )

    print("ARIADNE RUNTIME SELF-TEST\n")
    for name, passed in cases:
        print(("ok    " if passed else "FAIL  ") + name)
    failed = [name for name, passed in cases if not passed]
    print(f"\n{'FAILED' if failed else 'PASS'}  {len(cases) - len(failed)}/{len(cases)}")
    return 1 if failed else 0
