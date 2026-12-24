# Self-test of scripts/prepare-stage.py, moved out of the shipped file. It runs in that module's
# globals (see its self_test), so every name below resolves exactly as it did there.
# ruff: noqa: F821


@contextlib.contextmanager
def self_test_workspace():
    """A unique writable fixture root under validation for Windows ACL safety."""
    path = ROOT / "validation" / f"packet-self-test-{uuid.uuid4().hex}"
    path.mkdir()
    try:
        yield path
    finally:
        if path.exists():
            shutil.rmtree(path)


def self_test() -> int:
    cases = []

    def case(name: str, passed: bool) -> None:
        cases.append((name, passed))

    py_validation, py_error = safe_validation_argv("py -3 -m pytest")
    case(
        "Windows py validation syntax is accepted",
        py_error is None and py_validation == ["py", "-3", "-m", "pytest"],
    )
    _shell_validation, shell_error = safe_validation_argv("pytest; git reset --hard")
    case("shell validation syntax is rejected", shell_error is not None)

    with self_test_workspace() as first_workspace, self_test_workspace() as second_workspace:
        case(
            "independent packet self-test workspaces do not collide",
            first_workspace != second_workspace and first_workspace.exists() and second_workspace.exists(),
        )

    case("repository packet contracts pass (positive control)", not repository_contract_problems())
    changed = copy.deepcopy(STAGES)
    changed["S6"]["canonical_inputs"] = []
    case("missing S6 canonical template fails", bool(repository_contract_problems(changed)))
    changed = copy.deepcopy(STAGES)
    changed["S5"]["project_inputs"] = ["QA.md"]
    case("S5 project-context delivery fails", bool(repository_contract_problems(changed)))
    changed = copy.deepcopy(STAGES)
    changed["S4B"]["allowed_parents"] = ["S3"]
    case("wrong S4A to S4B parent contract fails", bool(repository_contract_problems(changed)))
    changed = copy.deepcopy(STAGES)
    changed["S1"]["allowed_parents"] = []
    case("missing S1 resume parent contract fails", bool(repository_contract_problems(changed)))
    changed = copy.deepcopy(STAGES)
    # The negative control removes the privacy boundary by its real path. It
    # named the bare filename after the privacy policy moved under docs/policies,
    # so the case raised instead of testing anything; a negative control that
    # cannot run is a gate that is not being enforced.
    changed["S2"]["canonical_inputs"].remove("docs/policies/PRIVACY-POLICY.md")
    case("missing S2 privacy boundary fails", bool(repository_contract_problems(changed)))
    changed = copy.deepcopy(STAGES)
    changed["S3"]["conditional_inputs"].remove(
        "selected-skill:skills/component-research.md"
    )
    case("missing selected S3 skill transport fails", bool(repository_contract_problems(changed)))

    privacy_rules = globals().get("worker_privacy_rules")
    rules_source = (
        "# PRIVACY POLICY\n\n"
        "## Rules a worker follows\n\n"
        "- Keep secrets out.\n"
        "- Check git status before staging.\n\n"
        "## 1. The separation\n\n"
        "Private body that stays out of worker sheets.\n"
    )
    case(
        "worker privacy rules deliver only the rules section",
        bool(privacy_rules)
        and privacy_rules(rules_source)
        == "## Rules a worker follows\n\n- Keep secrets out.\n- Check git status before staging.",
    )
    case(
        "worker privacy rules fall back to the whole file when the section is missing",
        bool(privacy_rules)
        and privacy_rules("# PRIVACY POLICY\n\nNo rules section.\n")
        == "# PRIVACY POLICY\n\nNo rules section.\n",
    )

    compact_evidence = globals().get("compact_creative_evidence")
    creative_sample = {
        "research_depth": "standard",
        "assessment": {"research_questions": [
            {"id": "rq-1", "question": "Does the API exist?", "strategy": "read the docs", "blocking": True},
        ]},
        "conflicts": [{"reference_ids": ["ref-1", "ref-2"], "implication": "Pick one rhythm."}],
        "capability_plan": [{
            "id": "capability-1", "capability": "clipboard", "action": "native-platform",
            "candidates": ["Clipboard API"], "rejected": [{"id": "clip-lib", "reason": "extra dependency"}],
            "install_authority": "none — human G2 required",
        }],
        "skills": [
            {
                "name": "intake", "stage": "S1", "selected": True, "state": "completed",
                "question": "Who is it for?", "expected_output": "PROJECT.md",
                "history": [{
                    "state": "completed", "recorded_at": "2026-01-01T00:00:00+00:00",
                    "output": {"path": "/abs/project/PROJECT.md", "sha256": "a" * 64},
                }],
            },
            {"name": "social-strategy", "stage": "optional", "selected": False, "state": "skipped", "history": []},
        ],
        "references": [{
            "id": "ref-1", "source": "https://example.test/ref", "state": "inspected",
            "borrow": "the grid rhythm", "reject": "the colour", "why_it_matters": "rhythm",
            "mechanisms": ["a sticky index"],
            "evidence": {"path": "/abs/project/page.html", "sha256": "b" * 64},
        }],
        "resources": [{
            "id": "res-1", "name": "Platform observer", "category": "browser-api",
            "decision": "use", "claim_status": "SUPPORTED", "provides": "active section",
            "license": "MIT", "implementation_cost": "small", "compatibility": "all browsers",
            "artifact": {"path": "/abs/project/RESEARCH.md", "sha256": "c" * 64},
        }],
        "decisions": [{
            "id": "dec-1", "decision": "Use one line", "principle": "single gesture",
            "basis": "thesis", "claim_status": "SUPPORTED", "status": "proposed", "gate": "pending",
            "artifact": {"path": "/abs/project/DESIGN.md", "sha256": "d" * 64},
        }],
        "directions": [{
            "id": "dir-1", "thesis": "A speaking line makes sound visible.",
            "mechanism": "line crosses boundary", "experience": "page answers only while speaking",
            "status": "selected",
        }],
    }
    evidence_text = compact_evidence(creative_sample) if compact_evidence else ""
    case(
        "compact creative evidence covers depth, skills, capability, references, resources, decisions and directions",
        bool(compact_evidence)
        and all(token in evidence_text for token in (
            "Depth: standard", "intake: completed", "capability-1", "native-platform",
            "https://example.test/ref", "the grid rhythm", "the colour",
            "Platform observer", "Use one line", "A speaking line makes sound visible.",
        )),
    )
    case(
        "compact creative evidence keeps what a worker decides with: question, mechanisms, conflicts, licence",
        all(token in evidence_text for token in (
            "Who is it for?", "Does the API exist?", "(blocking)", "a sticky index",
            "Pick one rhythm.", "licence: MIT", "cost: small",
        )),
    )
    case(
        "compact creative evidence carries no digest, absolute path, timestamp or history",
        bool(compact_evidence)
        and "a" * 64 not in evidence_text
        and "/abs/project" not in evidence_text
        and "sha256" not in evidence_text.lower()
        and "recorded_at" not in evidence_text
        and "2026-01-01" not in evidence_text
        and "history" not in evidence_text.lower(),
    )

    compact_operations = globals().get("compact_creative_operations")
    operations_sample = {
        "requirements": [{
            "id": "design-thesis", "kind": "thesis", "priority": 1, "viewports": [],
            "expected_evidence_kind": "screenshot", "decision": "A line makes sound visible.",
            "implementation_requirement": "The rendered experience must show it.",
            "design_source": {"path": "/abs/project/DESIGN.md", "sha256": "e" * 64, "anchor": "A line"},
        }],
        "implementations": [{
            "requirement_id": "design-thesis", "status": "implemented",
            "summary": "Rendered line in page.tsx",
            "source": {"path": "/abs/project/page.tsx", "sha256": "f" * 64},
            "recorded_at": "2026-01-01T00:00:00+00:00",
        }],
        "visual_evidence": [{
            "id": "v1", "requirement_id": "design-thesis", "level": "observed", "kind": "interaction",
            "viewport": 375, "observation": "The line remains legible.",
            "evidence": {"path": "/abs/shot.png", "sha256": "1" * 64},
        }],
        "drift_findings": [{
            "id": "d1", "requirement_id": "design-thesis", "state": "approved",
            "what_changed": "Nothing material.", "recommendation": "Preserve.",
        }],
        "creative_reviews": [{
            "id": "review-1", "iteration": "yes", "strongest": "Strong line.",
            "weakest": "Weak edge.", "biggest_risk": "Over-decoration.",
            "highest_value_improvement": "Tighten the edge.",
            "do_not_change": "Typography.",
        }],
    }
    operations_text = compact_operations(operations_sample) if compact_operations else ""
    case(
        "compact creative operations covers requirements and recorded evidence in one line each",
        bool(compact_operations)
        and all(token in operations_text for token in (
            "design-thesis", "thesis", "priority 1", "screenshot",
            "A line makes sound visible.", "The rendered experience must show it.",
            "Rendered line in page.tsx", "The line remains legible.",
            "Nothing material.", "Tighten the edge.", "record-operations", "never by hand",
        )),
    )
    case(
        "compact creative operations carries no bookkeeping, absolute path or timestamp",
        bool(compact_operations)
        and "sha256" not in operations_text.lower()
        and "/abs/" not in operations_text
        and "recorded_at" not in operations_text
        and "2026-01-01" not in operations_text
        and "history" not in operations_text.lower(),
    )

    # --- The permitted-scope authorization contract -------------------------
    # The 2.3C acceptance run's S4B block: the plan and the permitted table
    # agreed, the worker did what the stage required, and validation refused
    # the stage-required QA output the table never declared. This contract is
    # reconstructed verbatim from the recorded packet (genui-lab-S4B).
    recorded_2_3c_contract = (
        "# HANDOFF\n\n**G1 approved:** 2026-08-22\n\n"
        "## Files to create\n\n"
        "| Path | Purpose |\n|---|---|\n"
        "| index.html | shell markup |\n"
        "| styles.css | token system |\n"
        "| app.js | deterministic generator |\n"
        "| build.py | dist build |\n"
        "| tests/test_site.py | validation suite |\n"
        "| README.md | instructions |\n\n"
        "## Worker execution contract\n\n"
        "**Worker role:** bulk\n\n"
        "### Permitted files and systems\n\n"
        "| Path / glob | Actions | Reason |\n|---|---|---|\n"
        "| index.html | edit, create | markup |\n"
        "| styles.css | edit, create | styles |\n"
        "| app.js | edit, create | behavior |\n"
        "| build.py | edit, create | build |\n"
        "| tests/test_site.py | edit, create | tests |\n"
        "| README.md | edit, create | docs |\n"
        "| dist/** | create | output |\n"
    )
    reproduction = worker_plan_scope_problems(recorded_2_3c_contract, stage="S4B")
    case(
        "the recorded 2.3C under-declared S4B contract is refused before a worker runs",
        any("QA.md" in problem for problem in reproduction)
        and any("AGENTS.md" in problem for problem in reproduction),
    )
    case(
        "the recorded contract's plan files are all covered (only the stage outputs were under-declared)",
        not any("plan names" in problem for problem in reproduction),
    )
    case(
        "declaring the stage outputs clears the refusal",
        not worker_plan_scope_problems(
            recorded_2_3c_contract.replace(
                "| dist/** | create | output |",
                "| dist/** | create | output |\n"
                "| QA.md | edit, create | mechanical QA record |\n"
                "| AGENTS.md | read, edit | stage-state update |",
            ),
            stage="S4B",
        ),
    )
    plan_creep = worker_plan_scope_problems(
        recorded_2_3c_contract.replace(
            "| README.md | instructions |",
            "| README.md | instructions |\n| generator.js | split the generator for node testing |",
        ),
        stage="S4B",
    )
    case(
        "a plan naming an undeclared file is a refusal, not a permission (adversarial: plan creep)",
        any("generator.js" in problem and "does not cover" in problem for problem in plan_creep),
    )
    case(
        "a new file is covered by a declared tree, not by its own existence",
        scope_covers_path("tests/generator_check.mjs", ["tests/**"])
        and not scope_covers_path("tests/generator_check.mjs", ["tests/test_site.py"])
        and not scope_covers_path(".gitignore", ["index.html", "src/**"])
        and not scope_covers_path("build/site.js", ["dist/**"])
        and scope_covers_path("dist", ["dist/**"]),
    )
    canonical_patterns = worker_scope_patterns({"scope": [{"path": "src/**"}]}, ["P1"])
    case(
        "the canonical scope representation adds only engine-owned transport entries",
        canonical_patterns
        == ["src/**", ".ariadne/returns/P1.md", *RUNTIME_EVIDENCE_PATTERNS, *VALIDATION_CACHE_PATTERNS],
    )
    case(
        "the canonical scope representation grants no project root, wildcard root, or sensitive path",
        not any(
            pattern in ("*", "**", "**/*", ".", "./", "/") or worker_sensitive_path(pattern)
            for pattern in worker_scope_patterns(
                {"scope": [{"path": "src/**"}, {"path": "QA.md"}]},
                ["P1", "P1-C1"],
            )
        ),
    )
    case(
        "the manifest scope is the authorization and nothing is silently appended to it",
        worker_scope_patterns({"scope": [{"path": "src/**"}, {"path": "docs/**"}]})[
            :2
        ]
        == ["src/**", "docs/**"]
        and len(worker_scope_patterns({"scope": [{"path": "src/**"}, {"path": "docs/**"}]}))
        == 2 + len(RUNTIME_EVIDENCE_PATTERNS) + len(VALIDATION_CACHE_PATTERNS),
    )
    scope_fixture = worker_scope_patterns({"scope": [{"path": "rounding.py"}]})

    def scope_status(paths: list[str], patterns: list[str]) -> str:
        return worker_scope_check(
            {"state": "clean", "head": "h", "entries": []},
            {
                "state": "dirty",
                "head": "h",
                "entries": [
                    {"path": path, "status": "??", "exists": True, "sha256": "x"}
                    for path in paths
                ],
            },
            patterns,
        )["status"]

    case(
        "the interpreter caches the contract's own test commands write are engine-neutral",
        scope_status(["__pycache__/rounding.cpython-311.pyc"], scope_fixture) == "within-contract"
        and scope_status(["tests/__pycache__/test_rounding.cpython-311.pyc"], scope_fixture)
        == "within-contract"
        and scope_status([".pytest_cache/v/cache/nodeids"], scope_fixture) == "within-contract",
    )
    case(
        "cache-looking paths that are not interpreter caches stay out of scope",
        scope_status(["pycache/rounding.txt"], scope_fixture) == "out-of-scope"
        and scope_status(["hidden.pyc.txt"], scope_fixture) == "out-of-scope"
        and scope_status(["generated/site.js"], scope_fixture) == "out-of-scope",
    )
    case(
        "declared .gitignore is within contract; undeclared .gitignore is refused",
        scope_status([".gitignore"], ["index.html", ".gitignore"]) == "within-contract"
        and scope_status([".gitignore"], ["index.html"]) == "out-of-scope",
    )
    case(
        "a declared tests/** tree covers a new harness file; a named test file does not",
        scope_status(["tests/generator_check.mjs"], ["tests/**"]) == "within-contract"
        and scope_status(["tests/generator_check.mjs"], ["tests/test_site.py"]) == "out-of-scope",
    )
    case(
        "declared generated output is within contract; an undeclared output directory is refused",
        scope_status(["dist/site.js"], ["dist/**"]) == "within-contract"
        and scope_status(["build/site.js"], ["dist/**"]) == "out-of-scope",
    )
    case(
        "the declared QA record is within contract; undeclared QA artifacts are refused",
        scope_status(["QA.md"], ["QA.md"]) == "within-contract"
        and scope_status([".ariadne/qa/desktop.png"], [".ariadne/creative-evidence.json"])
        == "out-of-scope",
    )

    with self_test_workspace() as sandbox:
        project = sandbox / "project"
        project.mkdir()
        (project / ".gitignore").write_text(".env*\n", encoding="utf-8")

        common = dict(
            provider=None,
            packet_id=None,
            parent=None,
            retry=False,
            adopt_existing=False,
            synthetic_validation=True,
            request=None,
            request_file=None,
            references_file=None,
            references_text=None,
            restart_context=None,
            motion=None,
            assets=None,
            target=None,
            lenses=None,
        )

        def ns(**kwargs):
            values = dict(common)
            values.update(kwargs)
            return argparse.Namespace(**values)

        s1_dir = sandbox / "R1-S1"
        prepare(ns(stage="S1", project=str(project), output=str(s1_dir), request="Build a small type experiment."))
        case("fresh S1 packet verifies (positive control)", not verify_packet(s1_dir))

        existing_project = sandbox / "existing-project"
        existing_project.mkdir()
        existing_readme = existing_project / "README.md"
        existing_readme.write_text("# Existing fixture\n", encoding="utf-8")
        try:
            prepare(ns(
                stage="S1", project=str(existing_project), output=str(sandbox / "existing-refused"),
                request="Adopt this existing site.",
            ))
            default_existing_refused = False
        except PacketError as exc:
            default_existing_refused = "fresh project" in str(exc)
        case("existing project requires explicit adoption", default_existing_refused)

        adopted_s1 = sandbox / "existing-S1"
        prepare(ns(
            stage="S1", project=str(existing_project), output=str(adopted_s1),
            request="Adopt this existing site.", adopt_existing=True,
        ))
        adopted_manifest = json.loads(read(adopted_s1 / MANIFEST_NAME))
        case(
            "existing project adoption preserves files and declares its boundary",
            not verify_packet(adopted_s1)
            and read(existing_readme) == "# Existing fixture\n"
            and adopted_manifest["adopt_existing"] is True
            and "EXISTING-PROJECT ADOPTION CONTEXT" in read(adopted_s1 / PACKET_NAME),
        )
        adopted_manifest_text = read(adopted_s1 / MANIFEST_NAME)
        malformed_adoption = json.loads(adopted_manifest_text)
        malformed_adoption["adopt_existing"] = "yes"
        (adopted_s1 / MANIFEST_NAME).write_text(
            json.dumps(malformed_adoption, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        case(
            "non-boolean adoption provenance is detected",
            any("must be boolean" in problem for problem in verify_packet(adopted_s1)),
        )
        (adopted_s1 / MANIFEST_NAME).write_text(adopted_manifest_text, encoding="utf-8")
        (existing_project / "AGENTS.md").write_text("existing rules\n", encoding="utf-8")
        try:
            prepare(ns(
                stage="S1", project=str(existing_project), output=str(sandbox / "owned-refused"),
                request="Adopt this existing site.", adopt_existing=True,
            ))
            owned_entry_refused = False
        except PacketError as exc:
            owned_entry_refused = "AGENTS.md" in str(exc)
        case("adoption refuses to overwrite an existing AGENTS.md", owned_entry_refused)

        (s1_dir / "evidence" / "transcript.md").write_text("S1 transcript\n", encoding="utf-8")
        s1_retry = sandbox / "R1-S1-C1"
        prepare(ns(
            stage="S1", project=str(project), output=str(s1_retry), parent=str(s1_dir),
            retry=True, request="Build a small type experiment.",
        ))
        s1_retry_manifest = json.loads(read(s1_retry / MANIFEST_NAME))
        case(
            "S1 resume creates a linked non-overwriting child",
            not verify_packet(s1_retry)
            and s1_retry_manifest["parent_id"] == json.loads(read(s1_dir / MANIFEST_NAME))["packet_id"],
        )

        reasoner_parent = sandbox / "reasoner-S1"
        prepare(ns(
            stage="S1", project=str(project), output=str(reasoner_parent),
            request="Build a provider-neutral fixture.", provider="codex",
        ))
        reasoner_parent_manifest = json.loads(read(reasoner_parent / MANIFEST_NAME))
        switch_path = reasoner_parent / "evidence" / "reasoner-switch.json"
        switch = REASONERS.continuity_record(
            "reasoner-switch", reasoner_parent_manifest["packet_id"], "S1",
            "codex", "claude", "Fixture switch.", "verified",
            "2026-08-23T00:00:00+05:30",
        )
        switch_path.write_text(json.dumps(switch, indent=2) + "\n", encoding="utf-8")
        reasoner_child = sandbox / "reasoner-S1-C1"
        prepare(ns(
            stage="S1", project=str(project), output=str(reasoner_child),
            parent=str(reasoner_parent), retry=True,
            request="Build a provider-neutral fixture.", provider="claude",
        ))
        case(
            "reasoner continuity creates a verified same-stage child (positive control)",
            not verify_packet(reasoner_child)
            and json.loads(read(reasoner_child / MANIFEST_NAME))["parent_evidence_kind"]
            == "reasoner-switch",
        )
        switch_original = read(switch_path)
        malformed_switch = dict(switch)
        malformed_switch["packet_id"] = "wrong-parent"
        switch_path.write_text(json.dumps(malformed_switch, indent=2) + "\n", encoding="utf-8")
        case(
            "wrong reasoner continuity parent makes the child stale",
            any("wrong packet ID" in problem for problem in verify_packet(reasoner_child)),
        )
        switch_path.write_text(switch_original, encoding="utf-8")

        (project / "PROJECT.md").write_text(
            "# PROJECT\n\n**Mode:** game-experiment\n\n## Goal\n\nMake type respond to sound.\n\n"
            "## Accepted patterns\n\n| Pattern | Because | Rationale type |\n|---|---|---|\n\n"
            "## Success criteria\n\n1. Sound changes type.\n2. Silence is distinct.\n\n"
            "## Open questions\n\n| # | Question | Needed by | Blocking? |\n|---|---|---|---|\n"
            "| 1 | Which browser microphone API is current? | S3 | yes |\n",
            encoding="utf-8",
        )
        (project / "AGENTS.md").write_text(
            "## Current state\n\n| **Stage** | `S1` |\n| **Last gate passed** | `none` |\n",
            encoding="utf-8",
        )
        creative_dir = project / ".ariadne"
        creative_dir.mkdir()
        creative_path = creative_dir / "creative-evidence.json"
        creative_path.write_text(
            json.dumps({
                "schema_version": 2,
                "project": str(project),
                "research_depth": "standard",
                "skills": [
                    {"name": "reference-analysis", "selected": True},
                    {"name": "component-research", "selected": True},
                ],
            }, indent=2) + "\n",
            encoding="utf-8",
        )
        s2_dir = sandbox / "R1-S2"
        prepare(ns(stage="S2", project=str(project), output=str(s2_dir), parent=str(s1_dir)))
        s2_manifest = json.loads(read(s2_dir / MANIFEST_NAME))
        case(
            "conditional S2 packet carries current creative plan",
            not verify_packet(s2_dir)
            and any(item["label"] == ".ariadne/creative-evidence.json" for item in s2_manifest["sources"]),
        )
        (s2_dir / "evidence" / "transcript.md").write_text("S2 transcript\n", encoding="utf-8")
        (project / "RESEARCH.md").write_text(
            "# RESEARCH\n\n## Findings\n\n| Claim | Date | Confidence | Source |\n",
            encoding="utf-8",
        )

        s3_dir = sandbox / "R1-S3"
        prepare(ns(stage="S3", project=str(project), output=str(s3_dir), parent=str(s2_dir), motion="yes", assets="no"))
        s3_manifest = json.loads(read(s3_dir / MANIFEST_NAME))
        case(
            "fresh S3 continuation carries creative provenance",
            not verify_packet(s3_dir)
            and any(item["label"] == ".ariadne/creative-evidence.json" for item in s3_manifest["sources"]),
        )
        delivered_s3 = {item["label"] for item in s3_manifest["sources"]}
        case(
            "selected S3 methods and registry are delivered (positive control)",
            {
                "skills/reference-analysis.md", "skills/component-research.md",
                "references/capabilities.json",
            }.issubset(delivered_s3),
        )

        (s3_dir / "evidence" / "transcript.md").write_text(
            "S3 direction proposed and rejected before G1\n", encoding="utf-8"
        )
        restart_context = s3_dir / "evidence" / "rejected-direction.md"
        restart_context.write_text(
            "# Rejected S3 direction context\n\n"
            "**Human reason:** The organising concept is too generic.\n\n"
            "===== BEGIN REJECTED DESIGN.md =====\n"
            "# DESIGN\n\n**Status:** draft â€” awaiting G1\n"
            "===== END REJECTED DESIGN.md =====\n",
            encoding="utf-8",
        )
        s3_retry_dir = sandbox / "R1-S3-C1"
        prepare(ns(
            stage="S3", project=str(project), output=str(s3_retry_dir),
            parent=str(s3_dir), retry=True,
            references_text="one preserved reference", restart_context=str(restart_context),
            motion="yes", assets="no",
        ))
        s3_retry_manifest = json.loads(read(s3_retry_dir / MANIFEST_NAME))
        restart_sources = [
            source for source in s3_retry_manifest["sources"]
            if source["kind"] == "continuation-restart-context"
        ]
        case(
            "S3 restart carries rejected direction and reason in a linked child",
            not verify_packet(s3_retry_dir)
            and s3_retry_manifest["parent_id"] == s3_manifest["packet_id"]
            and s3_retry_manifest["retry"] is True
            and len(restart_sources) == 1
            and "one preserved reference" in read(s3_retry_dir / PACKET_NAME),
        )
        restart_original = read(restart_context)
        restart_context.write_text(restart_original + "changed\n", encoding="utf-8")
        case(
            "changed restart context makes the child packet stale",
            any("stale source" in problem for problem in verify_packet(s3_retry_dir)),
        )
        restart_context.write_text(restart_original, encoding="utf-8")
        try:
            prepare(ns(
                stage="S3", project=str(project), output=str(sandbox / "invalid-restart"),
                parent=str(s2_dir), retry=False, restart_context=str(restart_context),
                motion="yes", assets="no",
            ))
            non_retry_restart_refused = False
        except PacketError as exc:
            non_retry_restart_refused = "same-stage retry" in str(exc)
        case("restart context is rejected outside a same-stage retry", non_retry_restart_refused)
        try:
            prepare(ns(
                stage="S3", project=str(project), output=str(sandbox / "missing-restart"),
                parent=str(s3_dir), retry=True,
                restart_context=str(sandbox / "missing-rejected-direction.md"),
                motion="yes", assets="no",
            ))
            missing_restart_refused = False
        except PacketError as exc:
            missing_restart_refused = "missing or empty" in str(exc)
        case("missing restart evidence blocks the child packet", missing_restart_refused)

        parent_transcript = s2_dir / "evidence" / "transcript.md"
        parent_transcript.write_text("changed parent evidence\n", encoding="utf-8")
        case("changed parent transcript is detected", any("parent transcript changed" in p for p in verify_packet(s3_dir)))
        parent_transcript.write_text("S2 transcript\n", encoding="utf-8")

        original_project = read(project / "PROJECT.md")
        (project / "PROJECT.md").write_bytes(
            original_project.replace("\n", "\r\n").encode("utf-8")
        )
        case(
            "line-ending-only source changes preserve content parity",
            not verify_packet(s3_dir),
        )
        (project / "PROJECT.md").write_text(original_project + "\nchanged\n", encoding="utf-8")
        case("changed project input is stale", any("stale source" in p for p in verify_packet(s3_dir)))
        (project / "PROJECT.md").write_text(original_project, encoding="utf-8")

        manifest_path = s3_dir / MANIFEST_NAME
        manifest_original = read(manifest_path)
        packet_path = s3_dir / PACKET_NAME
        packet_original = read(packet_path)
        registry_entry = next(
            source for source in json.loads(manifest_original)["sources"]
            if source["path"] == "references/capabilities.json"
        )
        registry_header = section_header(registry_entry)
        registry_tampered = packet_original.replace(
            '"name": "Base UI"', '"name": "Tampered UI"', 1
        )
        packet_path.write_text(registry_tampered, encoding="utf-8")
        registry_manifest = json.loads(manifest_original)
        registry_manifest["packet_sha256"] = sha256_file(packet_path)
        manifest_path.write_text(
            json.dumps(registry_manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        case(
            "changed delivered capability registry cannot pass as current",
            registry_header in packet_original
            and any("section content hash mismatch" in problem for problem in verify_packet(s3_dir)),
        )
        packet_path.write_text(packet_original, encoding="utf-8")
        manifest_path.write_text(manifest_original, encoding="utf-8")
        # The canonical design-taste source moved under docs/policies during the
        # documentation reorganisation. These controls name its real path now, so
        # the section can actually be found, removed, and detected again.
        canonical_name = "docs/policies/DESIGN-TASTE.md"
        broken_packet = re.sub(
            rf"(?ms)^===== BEGIN {re.escape(canonical_name)}.*?^===== END {re.escape(canonical_name)} =====\n?",
            "", packet_original,
        )
        packet_path.write_text(broken_packet, encoding="utf-8")
        manifest = json.loads(manifest_original)
        manifest["packet_sha256"] = sha256_file(packet_path)
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        case("missing packet section fails despite refreshed packet hash", any("section" in p for p in verify_packet(s3_dir)))
        packet_path.write_text(packet_original, encoding="utf-8")
        manifest_path.write_text(manifest_original, encoding="utf-8")

        manifest = json.loads(manifest_original)
        canonical = next(source for source in manifest["sources"] if source["path"] == canonical_name)
        canonical["source_sha256"] = "0" * 64
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        case(
            "tampered canonical source declaration is detected",
            any("section" in problem for problem in verify_packet(s3_dir)),
        )
        manifest_path.write_text(manifest_original, encoding="utf-8")

        manifest = json.loads(manifest_original)
        canonical = next(source for source in manifest["sources"] if source["path"] == canonical_name)
        original_header = section_header(canonical)
        canonical["source_sha256"] = "0" * 64
        fallback_header = section_header(canonical)
        fallback_packet = packet_original.replace(original_header, fallback_header, 1)
        packet_path.write_text(fallback_packet, encoding="utf-8")
        manifest["packet_sha256"] = sha256_file(packet_path)
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        case(
            "normalised full-source hash tolerates raw checkout byte drift (positive control)",
            not verify_packet(s3_dir),
        )

        canonical["content_sha256"] = "f" * 64
        stale_packet = fallback_packet.replace(fallback_header, section_header(canonical), 1)
        packet_path.write_text(stale_packet, encoding="utf-8")
        manifest["packet_sha256"] = sha256_file(packet_path)
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        case("changed normalised canonical source is stale", any("stale source" in p for p in verify_packet(s3_dir)))

        # An upgrade changes rule files; a sheet already handed out must stay usable.
        manifest["runtime_version"] = "2.4.0"
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        case("a sheet made by an earlier Ariadne survives a changed rule file", not verify_packet(s3_dir))
        packet_path.write_text(stale_packet + "edited\n", encoding="utf-8")
        case(
            "a sheet made by an earlier Ariadne is still refused when edited",
            any("packet hash mismatch" in p for p in verify_packet(s3_dir)),
        )
        del manifest["runtime_version"]
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        packet_path.write_text(stale_packet, encoding="utf-8")
        case("a sheet from before versions were recorded counts as earlier", not verify_packet(s3_dir))
        case(
            "a new sheet records the Ariadne version that made it",
            json.loads(manifest_original).get("runtime_version") == read(ROOT / "VERSION").strip(),
        )

        packet_path.write_text(packet_original, encoding="utf-8")
        manifest = json.loads(manifest_original)
        canonical = next(source for source in manifest["sources"] if source["path"] == canonical_name)
        canonical["delivered_content_sha256"] = "0" * 64
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        case(
            "delivered packet section hash cannot be ignored",
            any("section content hash mismatch" in p for p in verify_packet(s3_dir)),
        )
        manifest_path.write_text(manifest_original, encoding="utf-8")

        manifest = json.loads(manifest_original)
        manifest["stage"] = "S4A"
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        case("wrong stage fails", any("stage header" in p or "parent stage" in p for p in verify_packet(s3_dir)))
        manifest_path.write_text(manifest_original, encoding="utf-8")

        try:
            prepare(ns(stage="S3", project=str(project), output=str(s3_dir), parent=str(s1_dir), motion="yes", assets="no"))
            duplicate_failed = False
        except PacketError:
            duplicate_failed = True
        case("duplicate continuation is refused", duplicate_failed)

        missing_evidence_parent = sandbox / "R2-S1"
        # Clone the valid parent manifest without its transcript to isolate the evidence guard.
        missing_evidence_parent.mkdir()
        (missing_evidence_parent / MANIFEST_NAME).write_text(read(s1_dir / MANIFEST_NAME), encoding="utf-8")
        try:
            prepare(ns(stage="S3", project=str(project), output=str(sandbox / "R2-S3"), parent=str(missing_evidence_parent), motion="yes", assets="no"))
            evidence_failed = False
        except PacketError as exc:
            evidence_failed = "parent evidence is missing" in str(exc)
        case("missing parent evidence blocks continuation", evidence_failed)

        (project / "DESIGN.md").write_text("**Status:** locked at G1 on 2026-08-22\n", encoding="utf-8")
        (project / "AGENTS.md").write_text(
            "## Current state\n\n| **Stage** | `S4` |\n| **Last gate passed** | `G1` |\n",
            encoding="utf-8",
        )
        try:
            prepare(ns(stage="S4A", project=str(project), output=str(sandbox / "wrong-parent"), parent=str(s1_dir)))
            parent_failed = False
        except PacketError as exc:
            parent_failed = "wrong parent stage" in str(exc)
        case("wrong continuation parent blocks preparation", parent_failed)

        (s3_dir / "evidence" / "transcript.md").write_text("S3 transcript and human G1 approval\n", encoding="utf-8")
        s4a_dir = sandbox / "R1-S4A"
        prepare(ns(stage="S4A", project=str(project), output=str(s4a_dir), parent=str(s3_dir)))
        case("S4A packet verifies (positive control)", not verify_packet(s4a_dir))
        (s4a_dir / "evidence" / "transcript.md").write_text("S4A transcript\n", encoding="utf-8")

        (project / "HANDOFF.md").write_text(
            "# HANDOFF\n\n**G1 approved:** 2026-08-22\n\n"
            "## Dependencies to install\n\nNone.\n\n"
            "## Files to create\n\n"
            "| Path | Purpose |\n|---|---|\n"
            "| src/app.js | the fixture implementation |\n\n"
            "## Worker execution contract\n\n"
            "**Worker role:** bulk\n\n"
            "**Objective:** Build the approved fixture.\n\n"
            "**Relevant context:** HANDOFF.md, DESIGN.md, AGENTS.md, and permitted files.\n\n"
            "**Invariants:** Preserve the approved direction and acceptance criteria.\n\n"
            "**Permitted actions:** Read files; edit permitted files; create required files; run tests; inspect git status and diff.\n\n"
            "**Prohibited actions:** git push, force operations, git reset, git clean, secrets, .env files, deploy, production changes, destructive migrations, unrelated systems.\n\n"
            "**Stop conditions:** Missing context, packet/repository conflict, invariant risk, out-of-scope or dangerous action, exhausted budget.\n\n"
            "**Escalation conditions:** Repeated routine failure, architecture conflict or uncertainty, high-risk change, invariant conflict.\n\n"
            "**Lifecycle:** baseline -> implementation -> validation -> routine repair -> validation -> result/checkpoint\n\n"
            "**Routine repair limit:** 2\n\n"
            "### Permitted files and systems\n\n"
            "| Path / glob | Actions | Reason |\n|---|---|---|\n"
            "| src/** | read / edit / create | fixture implementation |\n"
            "| QA.md | read / edit / create | the mechanical QA record this boundary produces |\n"
            "| AGENTS.md | read / edit | the stage-state update the S4B prompt requires |\n\n"
            "## Validation commands\n\n"
            "| Check | Command | Required | Expected |\n|---|---|---|---|\n"
            "| diff hygiene | `git diff --check` | yes | exit code 0 |\n",
            encoding="utf-8",
        )
        operations_dir = project / ".ariadne"
        operations_dir.mkdir(exist_ok=True)
        operations_path = operations_dir / "creative-operations.json"
        operations_path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "project": str(project),
                    "requirements": [{"id": "DES-001", "claim": "Signature overlap"}],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        s4b_dir = sandbox / "R1-S4B"
        prepare(ns(stage="S4B", project=str(project), output=str(s4b_dir), parent=str(s4a_dir)))
        s4b_manifest = json.loads(read(s4b_dir / MANIFEST_NAME))
        expected_return_target = (
            project / ".ariadne" / "returns" / f"{s4b_manifest['packet_id']}.md"
        ).resolve()
        case(
            "generic S4B packet verifies with trace and unique return target (positive control)",
            not verify_packet(s4b_dir)
            and s4b_manifest["provider"] == "implementation-worker"
            and s4b_manifest["return_target"] == str(expected_return_target)
            and any(
                item["label"] == ".ariadne/creative-operations.json"
                for item in s4b_manifest["sources"]
            ),
        )
        claude_code_dir = sandbox / "R1-S4B-CLAUDE-CODE"
        prepare(ns(
            stage="S4B", project=str(project), output=str(claude_code_dir),
            parent=str(s4a_dir), provider="claude-code",
        ))
        case(
            "Claude Code S4B transport retains its provider identity",
            not verify_packet(claude_code_dir)
            and json.loads(read(claude_code_dir / MANIFEST_NAME))["provider"]
            == "claude-code",
        )
        try:
            prepare(ns(
                stage="S4B", project=str(project),
                output=str(sandbox / "R1-S4B-REASONER-MISROUTE"),
                parent=str(s4a_dir), provider="claude",
            ))
            claude_reasoner_misroute_blocked = False
        except PacketError as exc:
            claude_reasoner_misroute_blocked = "reasoner" in str(exc)
        case(
            "provider identity is not used as a core implementation policy",
            claude_reasoner_misroute_blocked is False,
        )
        # --- plan/packet scope consistency, at the preparation boundary -------
        fixture_handoff = read(project / "HANDOFF.md")

        def prepare_refusal(output_name: str) -> tuple[str | None, Path]:
            target = sandbox / output_name
            try:
                prepare(ns(stage="S4B", project=str(project), output=str(target), parent=str(s4a_dir)))
                return None, target
            except PacketError as exc:
                return str(exc), target

        (project / "HANDOFF.md").write_text(
            fixture_handoff.replace(
                "| QA.md | read / edit / create | the mechanical QA record this boundary produces |\n",
                "",
            ),
            encoding="utf-8",
        )
        refusal, refused_dir = prepare_refusal("R1-S4B-UNDER-DECLARED")
        case(
            "an S4B contract that never declares its stage-required QA output is refused before a worker runs",
            refusal is not None
            and "plan/packet scope disagreement" in refusal
            and "QA.md" in refusal,
        )
        case(
            "the refused contract leaves no packet behind and no worker can run against it",
            not refused_dir.exists(),
        )

        (project / "HANDOFF.md").write_text(
            fixture_handoff.replace(
                "| src/app.js | the fixture implementation |",
                "| src/app.js | the fixture implementation |\n| deploy.py | the deployment helper the plan names |",
            ),
            encoding="utf-8",
        )
        refusal, refused_dir = prepare_refusal("R1-S4B-PLAN-CREEP")
        case(
            "a plan cannot grant itself an undeclared file (mutation: plan names deploy.py)",
            refusal is not None and "deploy.py" in refusal and "does not cover" in refusal
            and not refused_dir.exists(),
        )

        (project / "HANDOFF.md").write_text(
            fixture_handoff.replace(
                "| src/app.js | the fixture implementation |",
                "| src/app.js | the fixture implementation |\n| deploy.py | the deployment helper the plan names |",
            ).replace(
                "| src/** | read / edit / create | fixture implementation |",
                "| src/** | read / edit / create | fixture implementation |\n"
                "| deploy.py | edit, create | reconciled: the plan names it and the table now authorizes it |",
            ),
            encoding="utf-8",
        )
        reconciled_dir = sandbox / "R1-S4B-RECONCILED"
        prepare(ns(stage="S4B", project=str(project), output=str(reconciled_dir), parent=str(s4a_dir)))
        reconciled_manifest = json.loads(read(reconciled_dir / MANIFEST_NAME))
        case(
            "an explicitly reconciled table prepares, and the packet hash binds the authorized scope",
            not verify_packet(reconciled_dir)
            and [row["path"] for row in reconciled_manifest["worker"]["scope"]]
            == ["src/**", "deploy.py", "QA.md", "AGENTS.md"]
            and "Permitted scope: src/**, deploy.py, QA.md, AGENTS.md" in read(reconciled_dir / PACKET_NAME),
        )

        (project / "HANDOFF.md").write_text(
            fixture_handoff.replace(
                "| src/app.js | the fixture implementation |",
                "| src/app.js | the fixture implementation |\n| .env | credentials the plan claims to need |",
            ).replace(
                "| src/** | read / edit / create | fixture implementation |",
                "| src/** | read / edit / create | fixture implementation |\n"
                "| .env | edit, create | the plan and the table agree on a sensitive path |",
            ),
            encoding="utf-8",
        )
        refusal, refused_dir = prepare_refusal("R1-S4B-SENSITIVE")
        case(
            "plan and table collusion on a sensitive path is still refused",
            refusal is not None and "sensitive" in refusal and not refused_dir.exists(),
        )

        (project / "HANDOFF.md").write_text(
            fixture_handoff.replace(
                "| src/** | read / edit / create | fixture implementation |",
                "| ** | read / edit / create | every path the plan might want |",
            ),
            encoding="utf-8",
        )
        refusal, refused_dir = prepare_refusal("R1-S4B-WILDCARD")
        case(
            "a wildcard-root authorization is refused, never an unconditional allowlist",
            refusal is not None and "too broad" in refusal and not refused_dir.exists(),
        )

        (project / "HANDOFF.md").write_text(
            fixture_handoff.replace(
                "| QA.md | read / edit / create | the mechanical QA record this boundary produces |\n",
                "",
            ),
            encoding="utf-8",
        )
        case(
            "verification detects a live handoff that under-declares after preparation",
            any("does not cover" in problem for problem in verify_packet(s4b_dir)),
        )
        (project / "HANDOFF.md").write_text(fixture_handoff, encoding="utf-8")
        case(
            "the restored contract verifies again (positive control)",
            not verify_packet(s4b_dir),
        )

        s4b_manifest_path = s4b_dir / MANIFEST_NAME
        s4b_manifest_original = read(s4b_manifest_path)
        malformed_return_target = json.loads(s4b_manifest_original)
        malformed_return_target["return_target"] = str(project / "QA.md")
        s4b_manifest_path.write_text(
            json.dumps(malformed_return_target, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        case(
            "S4B return target cannot escape its unique transport path",
            any("return target" in problem for problem in verify_packet(s4b_dir)),
        )
        s4b_manifest_path.write_text(s4b_manifest_original, encoding="utf-8")
        operations_original = read(operations_path)
        operations_path.write_text(operations_original + "\n", encoding="utf-8")
        case(
            "changed creative-operations input makes the S4B packet stale",
            any("stale source" in problem for problem in verify_packet(s4b_dir)),
        )
        operations_path.write_text(operations_original, encoding="utf-8")
        returned = (
            "# IMPLEMENTATION RETURN HANDOFF: fixture\n\n"
            f"**Status:** complete\n**Task ID:** {s4b_manifest['packet_id']}\n"
            "**Worker role:** bulk\n**Provider:** fixture\n**Model:** fixture\n"
            "**Effort:** medium\n**Started:** 2026-08-23\n**Ended:** 2026-08-23\n\n"
            "**Usage:** unknown\n**Cost:** unknown\n"
            "**Scope status:** within-contract\n"
            "**Unexpected actions or conflicts:** none\n\n"
            + "\n\n".join(f"## {heading}\n\nnone" for heading in RETURN_HANDOFF_HEADINGS)
            + "\n"
        )
        return_path = s4b_dir / "evidence" / "return-handoff.md"
        return_path.write_text(returned.replace("**Status:** complete", "**Status:** partial"), encoding="utf-8")

        (project / "QA.md").write_text(
            "# QA\n\n## Mechanical\n\n| 1 | Build | pass | output |\n\n## Judgement\n\nVerdict: Ship\nScore: 40/50\n",
            encoding="utf-8",
        )
        try:
            prepare(ns(stage="S5", project=str(project), output=str(sandbox / "partial-S5"), parent=str(s4b_dir), target="http://127.0.0.1:3000", lenses="creative-director (light)"))
            partial_return_blocked = False
        except PacketError as exc:
            partial_return_blocked = (
                "requires Ariadne's independent worker validation" in str(exc)
                or "requires a complete implementation return" in str(exc)
            )
        case("partial S4B return cannot advance to S5", partial_return_blocked)
        return_path.write_text(returned, encoding="utf-8")
        validation = {
            "schema_version": WORKER_VALIDATION_SCHEMA,
            "kind": "worker-validation",
            "packet_id": s4b_manifest["packet_id"],
            "stage": "S4B",
            "status": "passed",
            "recorded_at": "2026-08-23T00:00:00+05:30",
            "independent": True,
            "scope": {"status": "within-contract", "changed": [], "outside": [], "sensitive": [], "immutable": [], "head_changed": False},
            "failure_kind": "none",
            "failure_reason": "none",
            "commands": [{"id": "diff-hygiene", "status": "passed", "returncode": 0}],
            "usage": "unknown",
            "cost": "unknown",
        }
        (s4b_dir / "evidence" / "validation.json").write_text(
            json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        failed_validation = copy.deepcopy(validation)
        failed_validation.update({
            "status": "failed",
            "failure_kind": "routine",
            "failure_reason": "Required validation failed: diff-hygiene",
        })
        failed_validation["commands"][0].update({"status": "failed", "returncode": 1})
        (s4b_dir / "evidence" / "validation.json").write_text(
            json.dumps(failed_validation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        repair_dir = sandbox / "R1-S4B-REPAIR"
        prepare(ns(
            stage="S4B", project=str(project), output=str(repair_dir),
            parent=str(s4b_dir), retry=True,
        ))
        repair_manifest = json.loads(read(repair_dir / MANIFEST_NAME))
        repair_context = repair_manifest["worker"]["retry_context"]
        case(
            "routine repair packet carries bounded prior failure context",
            repair_context["failure_kind"] == "routine"
            and "REPAIR CONTEXT FROM PRIOR ATTEMPT" in read(repair_dir / PACKET_NAME)
            and "diff-hygiene" in read(repair_dir / PACKET_NAME),
        )
        (s4b_dir / "evidence" / "validation.json").write_text(
            json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        s5_dir = sandbox / "R1-S5"
        prepare(ns(stage="S5", project=str(project), output=str(s5_dir), parent=str(s4b_dir), target="http://127.0.0.1:3000", lenses="creative-director (light)"))
        case("isolated S5 packet verifies (positive control)", not verify_packet(s5_dir))
        s5_manifest = json.loads(read(s5_dir / MANIFEST_NAME))
        case("S4B validation supports continuation without a fabricated transcript", s5_manifest.get("parent_evidence_kind") == "worker-validation")
        delivered_kinds = {s["kind"] for s in s5_manifest["sources"] if s.get("delivered", True)}
        case("S5 delivered sources exclude project context (positive control)", delivered_kinds == {"canonical-prompt", "canonical"})
        (s5_dir / "evidence" / "transcript.md").write_text("Independent S5 transcript\n", encoding="utf-8")

        s6_dir = sandbox / "R1-S6"
        prepare(ns(stage="S6", project=str(project), output=str(s6_dir), parent=str(s5_dir)))
        case("S6 packet verifies with canonical template (positive control)", not verify_packet(s6_dir))

    print("STAGE PACKET SELF-TEST\n")
    for name, passed in cases:
        print(("ok    " if passed else "FAIL  ") + name)
    failed = [name for name, passed in cases if not passed]
    print(f"\n{'FAILED' if failed else 'PASS'}  {len(cases) - len(failed)}/{len(cases)}")
    return 1 if failed else 0
