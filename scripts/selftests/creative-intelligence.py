# Self-test of scripts/creative-intelligence.py, moved out of the shipped file. It runs in that module's
# globals (see its self_test), so every name below resolves exactly as it did there.
# ruff: noqa: F821


@contextlib.contextmanager
def self_test_workspace():
    path = ROOT / "validation" / f"creative-intelligence-self-test-{uuid.uuid4().hex}"
    path.mkdir()
    try:
        yield path
    finally:
        if path.exists():
            shutil.rmtree(path)


def self_test() -> int:
    cases = []

    def case(name: str, passed: bool) -> None:
        cases.append((name, bool(passed)))

    replace_attempts = []

    def transient_replace(_source: Path, _target: Path) -> None:
        replace_attempts.append(True)
        if len(replace_attempts) < 3:
            raise PermissionError("fixture sharing violation")

    replace_with_retry(
        Path("fixture-source"), Path("fixture-target"), attempts=3,
        replace=transient_replace, sleep=lambda _seconds: None,
    )
    case("atomic evidence write retries transient sharing violations", len(replace_attempts) == 3)
    try:
        replace_with_retry(
            Path("fixture-source"), Path("fixture-target"), attempts=2,
            replace=lambda _source, _target: (_ for _ in ()).throw(
                PermissionError("fixture persistent denial")
            ),
            sleep=lambda _seconds: None,
        )
        persistent_replace_failed = False
    except PermissionError:
        persistent_replace_failed = True
    case("atomic evidence write exposes persistent denial", persistent_replace_failed)

    with self_test_workspace() as workspace:
        project = workspace / "project"
        project.mkdir()
        (project / "PROJECT.md").write_text("# PROJECT\n\n## Goal\n\nA fixture goal.\n", encoding="utf-8")
        packet_dir = workspace / "packet"
        packet_dir.mkdir()
        packet = packet_dir / "manifest.json"
        packet.write_text(json.dumps({
            "project": str(project.resolve()),
            "packet_id": "fixture-S1",
            "packet_sha256": "fixture-sha256",
        }) + "\n", encoding="utf-8")

        local_capture = project / "capture.txt"
        local_capture.write_text("project-local evidence\n", encoding="utf-8")
        case(
            "project-local evidence is accepted (positive control)",
            evidence_record(local_capture, project)["sha256"] == digest(local_capture),
        )
        outside_capture = workspace / "outside.txt"
        outside_capture.write_text("outside evidence\n", encoding="utf-8")
        try:
            evidence_record(outside_capture, project)
            outside_blocked = False
        except CreativeError:
            outside_blocked = True
        case("outside-project evidence is rejected", outside_blocked)
        secret_capture = project / "service-token.txt"
        secret_capture.write_text("not-a-real-secret\n", encoding="utf-8")
        try:
            evidence_record(secret_capture, project)
            secret_blocked = False
        except CreativeError:
            secret_blocked = True
        case("sensitive project files are rejected as evidence", secret_blocked)

        minimal = create_ledger(project, low_assessment())
        case("minimal project chooses minimal research", minimal["research_depth"] == "minimal")
        case(
            "minimal project skips unnecessary reference and component work",
            _skill_by_name(minimal, "reference-analysis")["state"] == "skipped"
            and _skill_by_name(minimal, "component-research")["state"] == "skipped"
            and _skill_by_name(minimal, "visual-qa")["state"] == "skipped"
            and _skill_by_name(minimal, "social-strategy")["state"] == "skipped",
        )
        canonical_registry_path = globals()["CAPABILITY_REGISTRY"]
        raw_registry = json.loads(canonical_registry_path.read_text(encoding="utf-8"))
        canonical_registry = load_capability_registry()
        case(
            "canonical capability registry validates (positive control)",
            canonical_registry.get("schema_version") == 1
            and isinstance(canonical_registry.get("entries"), list)
            and len(canonical_registry["entries"]) == len(raw_registry.get("entries", []))
            and len(canonical_registry["entries"]) >= 5,
        )
        fresh_registry = dict(raw_registry)
        # The canonical checked_on date is a real fact and ages past the
        # reverify window; the self-test validates the same entries with the
        # date relative to the current clock, as every fixture should.
        fresh_registry["checked_on"] = datetime.now().astimezone().date().isoformat()
        fresh_registry_path = workspace / "capability-registry-fresh.json"
        fresh_registry_path.write_text(
            json.dumps(fresh_registry, indent=2) + "\n", encoding="utf-8"
        )
        registry = load_capability_registry(fresh_registry_path)
        case(
            "freshly dated capability registry is within its freshness window",
            not registry["stale"],
        )

        def planned_action(**need_overrides):
            need = {
                "id": "cap-1",
                "capability": "source-owned-component-starting-points",
                "reason": "The fixture needs a bounded source-owned component comparison.",
                "necessary": True,
                "existing_solution": None,
                "native_solution": None,
                "project_local_solution": None,
                "approved_dependency": None,
                "excluded_candidates": [],
            }
            need.update(need_overrides)
            value = low_assessment()
            value["capability_needs"] = [need]
            normalised = validate_assessment(value)
            return capability_plan(normalised, registry)[0]

        case(
            "existing project capability wins before external research",
            planned_action(existing_solution={
                "name": "Existing project primitive", "suitable": True,
                "reason": "It already meets the fixture behaviour.",
            })["action"] == "existing-project",
        )
        case(
            "native platform capability wins before a registry candidate",
            planned_action(native_solution={
                "name": "Native dialog", "suitable": True,
                "reason": "The platform supplies the required semantics.",
            })["action"] == "native-platform",
        )
        case(
            "small project-local solution wins before dependency research",
            planned_action(project_local_solution={
                "name": "Project-local primitive", "suitable": True,
                "reason": "The behaviour is small and project-specific.",
            })["action"] == "project-local",
        )
        case(
            "already-approved dependency wins before new registry research",
            planned_action(approved_dependency={
                "name": "Existing approved dependency", "suitable": True,
                "reason": "Human G2 already approved it for this project.",
            })["action"] == "approved-dependency",
        )
        case(
            "one current registry match becomes a candidate, not an install",
            planned_action()["action"] == "registered-candidate"
            and planned_action()["install_authority"] == "none — human G2 required",
        )
        competing = planned_action(capability="accessible-unstyled-primitives")
        case(
            "competing registered capabilities require comparison",
            competing["action"] == "compare-registered" and len(competing["candidates"]) >= 3,
        )
        case(
            "missing capability triggers bounded discovery",
            planned_action(capability="nonexistent-fixture-capability")["action"]
            == "bounded-external-discovery",
        )
        case(
            "project-specific design conflict excludes a registry candidate",
            planned_action(excluded_candidates=[{
                "id": "shadcn-ui", "reason": "Generated conventions conflict with the locked visual language."
            }])["action"] == "bounded-external-discovery",
        )
        case(
            "unnecessary capability skips dependency work",
            planned_action(necessary=False)["action"] == "skip-unnecessary",
        )
        stale_registry = dict(registry)
        stale_registry["stale"] = True
        stale_assessment = low_assessment()
        stale_assessment["capability_needs"] = [{
            "id": "cap-stale", "capability": "source-owned-component-starting-points",
            "reason": "The fixture needs a current comparison.", "necessary": True,
        }]
        case(
            "stale registry cannot select a candidate",
            capability_plan(validate_assessment(stale_assessment), stale_registry)[0]["action"]
            == "bounded-external-discovery",
        )
        integrated_assessment = low_assessment()
        integrated_assessment["capability_needs"] = [{
            "id": "cap-integrated", "capability": "source-owned-component-starting-points",
            "reason": "The project requires a source-owned component comparison.",
            "necessary": True,
        }]
        original_registry_path = globals()["CAPABILITY_REGISTRY"]
        try:
            globals()["CAPABILITY_REGISTRY"] = fresh_registry_path
            integrated = create_ledger(project, integrated_assessment)
        finally:
            globals()["CAPABILITY_REGISTRY"] = original_registry_path
        case(
            "declared unresolved capability activates component research",
            _skill_by_name(integrated, "component-research")["selected"]
            and integrated["capability_plan"][0]["action"] == "registered-candidate",
        )
        social_assessment = low_assessment()
        social_assessment["social_request"] = {
            "value": True,
            "request": "Create a social strategy for this project.",
        }
        social_ledger = create_ledger(project, social_assessment)
        case(
            "social strategy activates only from an explicit request",
            _skill_by_name(social_ledger, "social-strategy")["state"] == "recommended",
        )
        try:
            missing_social_request = low_assessment()
            missing_social_request["social_request"] = {"value": True, "request": ""}
            create_ledger(project, missing_social_request)
            unsupported_social_activation = True
        except CreativeError:
            unsupported_social_activation = False
        case("social strategy cannot self-activate without request evidence", not unsupported_social_activation)
        late_social = create_ledger(project, low_assessment())
        activate_optional_skill(late_social, {
            "skill": "social-strategy",
            "explicit_request": "Help me launch this finished project on social.",
        })
        case(
            "explicit later request can activate previously skipped social work",
            _skill_by_name(late_social, "social-strategy")["state"] == "recommended"
            and _skill_by_name(late_social, "social-strategy")["selected"],
        )
        try:
            missing_late_request = create_ledger(project, low_assessment())
            activate_optional_skill(missing_late_request, {
                "skill": "social-strategy", "explicit_request": "",
            })
            late_without_request = True
        except CreativeError:
            late_without_request = False
        case("late social activation cannot invent a user request", not late_without_request)

        reference_assessment = low_assessment(visual_dependence="high", reference_sensitivity="high", generic_risk="high")
        reference_assessment["alternatives_helpful"] = {
            "value": True, "reason": "Two mechanisms need comparison before committing."
        }
        reference_assessment["research_questions"] = [{
            "id": "rq-reference",
            "question": "Which archival interfaces use sequence rather than cards?",
            "reason": "The project needs a non-generic organising mechanism.",
            "strategy": "Inspect three live institutional collections at desktop and mobile widths.",
            "kind": "reference",
            "blocking": False,
        }]
        ledger = create_ledger(project, reference_assessment)
        case("reference-sensitive project selects mandatory reference analysis", _skill_by_name(ledger, "reference-analysis")["mandatory"])
        case("novel reference-sensitive project chooses deep research", ledger["research_depth"] == "deep")

        record_skill_event(ledger, {"skill": "reference-analysis", "state": "invoked", "evidence_path": str(packet)})
        try:
            record_skill_event(create_ledger(project, reference_assessment), {
                "skill": "reference-analysis", "state": "completed", "output_path": str(project / "PROJECT.md")
            })
            impossible_completion = False
        except CreativeError:
            impossible_completion = True
        case("skill cannot be completed without invocation", impossible_completion)

        for index in range(1, 4):
            capture = project / f"reference-{index}.html"
            capture.write_text(f"<html><title>Reference {index}</title><main>Observed mechanism {index}</main></html>", encoding="utf-8")
            record_reference(ledger, {
                "id": f"ref-{index}", "source": f"https://example.test/reference-{index}",
                "state": "inspected", "inspection": "visual", "evidence_path": str(capture),
                "observations": [f"The live fixture exposes hierarchy {index}."],
                "mechanisms": [f"Mechanism {index}"], "why_it_matters": "It tests a distinct hierarchy.",
                "borrow": f"Borrow mechanism {index}.", "reject": f"Do not copy surface {index}.",
            })
        try:
            record_reference(ledger, {
                "id": "ref-no-proof", "source": "https://example.test/no-proof", "state": "inspected",
                "inspection": "visual", "observations": ["invented"], "mechanisms": [],
                "why_it_matters": "x", "borrow": "x", "reject": "x",
            })
            proof_required = False
        except CreativeError:
            proof_required = True
        case("inspection cannot be recorded without an evidence artifact", proof_required)

        record_reference(ledger, {
            "id": "ref-blocked", "source": "https://example.test/blocked", "state": "inaccessible",
            "blocker": "The fixture returned 403 Forbidden.",
        })
        case("inaccessible source records blocker without observations", next(item for item in ledger["references"] if item["id"] == "ref-blocked").get("observations") is None)
        try:
            record_reference(ledger, {
                "id": "ref-fake-blocked", "source": "https://example.test/fake", "state": "inaccessible",
                "blocker": "403", "observations": ["not observable"],
            })
            inaccessible_observation_blocked = False
        except CreativeError:
            inaccessible_observation_blocked = True
        case("inaccessible source cannot acquire fabricated observations", inaccessible_observation_blocked)

        record_reference(ledger, {"id": "ref-unused", "source": "https://example.test/unused", "state": "found"})
        case("found reference can remain explicitly unused", next(item for item in ledger["references"] if item["id"] == "ref-unused")["used_by"] == [])
        record_conflict(ledger, {
            "reference_ids": ["ref-1", "ref-2"],
            "implication": "Keep the archive hierarchy but reject the second source's image-led pacing.",
        })
        case("conflicting references retain a design implication", len(ledger["conflicts"]) == 1)

        design = project / "DESIGN.md"
        design.write_text(
            "# DESIGN\n\n**Status:** draft\n\n## Design thesis\n\n"
            "**A numbered archive leaf lets one stitch connect each memory to the next.**\n\n"
            "**The tension:** archival but immediate\n\n## Visual references\n\n"
            "| Reference | Mechanism taken (max 2 each) |\n|---|---|\n"
            "| https://example.test/reference-1 | Numbered hierarchy |\n"
            "| https://example.test/reference-2 | Sequential pacing |\n"
            "| https://example.test/reference-3 | Hard editorial edges |\n\n"
            "## Signature moment\n\n- **What / where:** A stitch crosses each memory.\n"
            "- **Why memorable:** It turns connection into structure.\n"
            "- **Mobile equivalent:** The stitch becomes one continuous vertical rule.\n\n"
            "## Anti-patterns for this project\n\n1. No card grid.\n2. No generic hero.\n3. No decorative fade.\n\n"
            "## G1 direction check\n\n| # | Check | Y/N | If no, why not |\n|---|---|---|---|\n"
            + "".join(f"| {i} | Fixture check {i} | Y | |\n" for i in range(1, 11)),
            encoding="utf-8",
        )
        for index in range(1, 4):
            record_decision(ledger, {
                "id": f"decision-{index}", "decision": f"Use mechanism {index}",
                "principle": "Translate the reference into the archive subject.", "basis": "reference",
                "claim_status": "SUPPORTED",
                "reference_ids": [f"ref-{index}"], "artifact_path": str(design),
                "artifact_anchor": f"https://example.test/reference-{index}", "status": "proposed", "gate": "pending",
            })
        record_skill_event(ledger, {
            "skill": "reference-analysis", "state": "completed", "output_path": str(design),
            "result": "Three sources inspected and synthesised.", "usefulness": "useful",
        })
        record_skill_event(ledger, {
            "skill": "reference-analysis", "state": "used", "downstream_path": str(design),
            "decision_ids": ["decision-1", "decision-2", "decision-3"],
        })
        record_direction(ledger, {
            "id": "direction-archive", "thesis": "A numbered archive leaf lets one stitch connect each memory.",
            "mechanism": "numbered sequence", "experience": "editorial trail",
        })
        record_direction(ledger, {
            "id": "direction-map", "thesis": "A place index reveals each memory as a changing coordinate.",
            "mechanism": "spatial index", "experience": "map exploration",
        })
        case("genuinely different alternatives pass the mechanism test", not design_quality_problems(project, ledger))
        try:
            record_direction(ledger, {
                "id": "generic", "thesis": "A clean modern premium experience.",
                "mechanism": "cards", "experience": "scroll",
            })
            generic_rejected = False
        except CreativeError:
            generic_rejected = True
        case("generic direction is rejected", generic_rejected)
        case("reference to design trace passes with inspected sources", not claim_problems(project, ledger))

        technical = low_assessment(technical_uncertainty="high", interaction_complexity="high")
        technical["research_questions"] = [{
            "id": "rq-tech", "question": "Can the interaction use a platform API without a package?",
            "reason": "A dependency should not be proposed if the browser already supplies the mechanism.",
            "strategy": "Compare the platform documentation with one maintained alternative.",
            "kind": "technical", "blocking": True,
        }]
        technical_ledger = create_ledger(project, technical)
        case(
            "technical project selects research and component comparison",
            _skill_by_name(technical_ledger, "technical-research")["selected"]
            and _skill_by_name(technical_ledger, "component-research")["selected"],
        )
        platform_doc = project / "platform-doc.html"
        platform_doc.write_text(
            "<html><title>Platform observer fixture</title><main>Observer support and behaviour.</main></html>",
            encoding="utf-8",
        )
        package_doc = project / "package-doc.html"
        package_doc.write_text(
            "<html><title>Package fixture</title><main>Package compatibility and licence.</main></html>",
            encoding="utf-8",
        )
        for reference_id, source, capture in (
            ("ref-platform", "https://platform.example.test/observer", platform_doc),
            ("ref-package", "https://registry.example.test/motion", package_doc),
        ):
            record_reference(technical_ledger, {
                "id": reference_id, "source": source, "state": "inspected",
                "inspection": "content", "evidence_path": str(capture),
                "observations": ["The fixture exposes the capability fields needed for comparison."],
                "mechanisms": [], "why_it_matters": "The dependency decision needs inspected evidence.",
                "borrow": "Use the verified capability boundary.", "reject": "Do not infer unrecorded features.",
            })
        technical_output = project / "technical-decision.md"
        technical_output.write_text(
            "# Technical decision\n\nUse the platform observer; no motion package is necessary.\n",
            encoding="utf-8",
        )
        record_resource(technical_ledger, {
            "id": "resource-platform-observer", "name": "Platform observer", "category": "browser-api",
            "provides": "Active-section observation without a package.",
            "appropriate_because": "The project only needs threshold-based section activation.",
            "compatibility": "Compatible with the fixture target described by the inspected platform record.",
            "license": "N/A — browser platform capability.",
            "implementation_cost": "One observer and deterministic fallback logic.",
            "alternatives": [{"name": "scroll listener", "reason": "More manual work and event-frequency risk."}],
            "necessary": True, "decision": "use", "source_reference_ids": ["ref-platform"],
            "claim_status": "SUPPORTED",
            "artifact_path": str(technical_output), "artifact_anchor": "Use the platform observer",
        })
        record_resource(technical_ledger, {
            "id": "resource-motion-package", "name": "Motion package", "category": "library",
            "provides": "A general component animation runtime.",
            "appropriate_because": "It was compared because the interaction includes motion.",
            "compatibility": "No compatibility advantage over the platform observer was established.",
            "license": "Fixture source records a permissive package licence.",
            "implementation_cost": "Adds installation, bundle, and maintenance cost.",
            "alternatives": [{"name": "Platform observer", "reason": "Supplies the bounded behaviour without a dependency."}],
            "necessary": False, "decision": "do-not-use", "source_reference_ids": ["ref-package"],
            "claim_status": "SUPPORTED",
            "artifact_path": str(technical_output), "artifact_anchor": "no motion package is necessary",
        })
        case(
            "technical resource decision records compatibility cost and alternatives",
            not ledger_problems(project, technical_ledger)
            and all(item.get("alternatives") for item in technical_ledger["resources"]),
        )
        case(
            "dependency decision distinguishes selected platform capability from rejected package",
            summary(technical_ledger)["resources"] == {"evaluated": 2, "selected": 1}
            and {item["decision"] for item in technical_ledger["resources"]} == {"use", "do-not-use"},
        )
        weak_resource_ledger = json.loads(json.dumps(technical_ledger))
        weak_resource_ledger["resources"][0]["claim_status"] = "ASSUMPTION"
        case(
            "assumption cannot justify a selected resource",
            any("lacks sufficient evidence" in item for item in ledger_problems(project, weak_resource_ledger)),
        )
        missing_status_ledger = json.loads(json.dumps(ledger))
        missing_status_ledger["decisions"][0].pop("claim_status")
        case(
            "current evidence schema rejects a missing decision claim status",
            any("invalid claim status" in item for item in ledger_problems(project, missing_status_ledger)),
        )
        legacy_ledger = json.loads(json.dumps(ledger))
        legacy_ledger["schema_version"] = 1
        for item in legacy_ledger["decisions"]:
            item.pop("claim_status", None)
        case(
            "legacy evidence remains readable without fabricated classifications",
            not ledger_problems(project, legacy_ledger),
        )
        try:
            record_resource(technical_ledger, {
                "id": "resource-unproved", "name": "Unproved package", "category": "library",
                "provides": "Unknown capability.", "appropriate_because": "It was familiar.",
                "compatibility": "Claimed only.", "license": "Claimed only.",
                "implementation_cost": "Unknown.",
                "alternatives": [{"name": "none", "reason": "No comparison ran."}],
                "necessary": False, "decision": "defer", "source_reference_ids": ["missing-reference"],
                "claim_status": "ASSUMPTION",
                "artifact_path": str(technical_output), "artifact_anchor": "Technical decision",
            })
            unproved_resource_blocked = False
        except CreativeError:
            unproved_resource_blocked = True
        case("resource claim cannot cite an uninspected source", unproved_resource_blocked)

        save_ledger(project, ledger)
        reloaded = load_ledger(project)
        case("fresh task can reload creative state", reloaded is not None and reloaded["decisions"][0]["id"] == "decision-1")
        case("project resumption preserves research and design provenance", not ledger_problems(project, reloaded))
        tampered = json.loads(json.dumps(reloaded))
        tampered_skill = _skill_by_name(tampered, "reference-analysis")
        tampered_skill["history"] = [tampered_skill["history"][0], *tampered_skill["history"][2:]]
        case(
            "hand-edited skill history cannot bypass the invocation boundary",
            any("recommended -> completed" in item for item in ledger_problems(project, tampered)),
        )
        saved_design = design.read_text(encoding="utf-8")
        design.write_text(saved_design + "\nchanged after evidence\n", encoding="utf-8")
        case("changed downstream artifact makes evidence stale", any("changed" in item for item in ledger_problems(project, reloaded)))
        design.write_text(saved_design, encoding="utf-8")

        untracked = create_ledger(project, low_assessment())
        fake_design = project / "DESIGN.md"
        fake_design.write_text(saved_design.replace("https://example.test/reference-1", "https://unsupported.test/reference"), encoding="utf-8")
        case("design cannot prove an inspection by assertion alone", any("uninspected" in item for item in claim_problems(project, untracked)))

    print("CREATIVE INTELLIGENCE SELF-TEST\n")
    for name, passed in cases:
        print(("ok    " if passed else "FAIL  ") + name)
    failed = [name for name, passed in cases if not passed]
    print(f"\n{'FAILED' if failed else 'PASS'}  {len(cases) - len(failed)}/{len(cases)}")
    return 1 if failed else 0
