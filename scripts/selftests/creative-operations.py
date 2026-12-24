# Self-test of scripts/creative-operations.py, moved out of the shipped file. It runs in that module's
# globals (see its self_test), so every name below resolves exactly as it did there.
# ruff: noqa: F821


@contextlib.contextmanager
def self_test_workspace():
    path = ROOT / "validation" / f"creative-operations-self-test-{uuid.uuid4().hex}"
    path.mkdir()
    try:
        yield path
    finally:
        if path.exists():
            shutil.rmtree(path)


def fixture_project(root: Path) -> Path:
    project = root / "project"
    project.mkdir(parents=True)
    (project / "PROJECT.md").write_text("# PROJECT\n\n## Goal\n\nMake the archive legible.\n", encoding="utf-8")
    (project / "DESIGN.md").write_text(
        "# DESIGN\n\n**Status:** locked at G1 on 2026-08-23\n\n"
        "## Design thesis\n\n**A red thread makes every archive fragment part of one remembered route.**\n\n"
        "## Signature moment\n\n- **What / where:** A red thread crosses the archive boundary.\n"
        "- **Why memorable:** The connection becomes physical.\n"
        "- **Mobile equivalent:** The thread becomes a vertical reading rail.\n\n"
        "## Interaction principles\n\nSelecting a fragment tightens the thread and exposes its source.\n\n"
        "## Responsive behaviour\n\n| Width | Composition |\n|---|---|\n"
        "| 375 | The thread becomes a vertical reading rail. |\n"
        "| 1280 | The title crosses into the archive index. |\n",
        encoding="utf-8",
    )
    (project / "HANDOFF.md").write_text(
        "# HANDOFF\n\n## Decisions that are fixed\n\n| Decision | Value |\n|---|---|\n"
        "| Typography | editorial serif, 8x scale |\n| Palette | warm paper, red thread |\n"
        "| Grid | eight columns with one boundary break |\n| Motion | continuity, 360ms |\n",
        encoding="utf-8",
    )
    (project / "AGENTS.md").write_text(
        "# AGENTS\n\n| **Last gate passed** | G1 |\n", encoding="utf-8"
    )
    return project


def formatted_fixture_project(root: Path) -> Path:
    """Ordinary formatted markdown: bold, inline code, and wrapped values."""
    project = root / "formatted-project"
    project.mkdir(parents=True)
    (project / "PROJECT.md").write_text("# PROJECT\n\n## Goal\n\nMake the archive legible.\n", encoding="utf-8")
    (project / "DESIGN.md").write_text(
        "# DESIGN\n\n**Status:** locked at G1 on 2026-08-23\n\n"
        "## Design thesis\n\n**A red thread makes every archive fragment part of one remembered route.**\n\n"
        "## Signature moment\n\n"
        "- **What / where:** A **red thread** crosses the archive boundary and\n"
        "  keeps going through the index column.\n"
        "- **Why memorable:** The connection becomes physical.\n"
        "- **Mobile equivalent:** The thread becomes a vertical reading rail\n"
        "  along the narrow margin.\n\n"
        "## Interaction principles\n\n"
        "Selecting a fragment **tightens the thread** and reveals its `source` as a\n"
        "second line in the margin.\n\n"
        "## Responsive behaviour\n\n| Width | Composition |\n|---|---|\n"
        "| 375 | The thread becomes a vertical reading rail. |\n"
        "| 1280 | The title crosses into the archive index. |\n",
        encoding="utf-8",
    )
    (project / "HANDOFF.md").write_text(
        "# HANDOFF\n\n## Decisions that are fixed\n\n| Decision | Value |\n|---|---|\n"
        "| Typography | **editorial serif**, 8x scale |\n| Palette | warm paper, red thread |\n"
        "| Grid | eight columns with one boundary break |\n| Motion | continuity, 360ms |\n",
        encoding="utf-8",
    )
    (project / "AGENTS.md").write_text(
        "# AGENTS\n\n| **Last gate passed** | G1 |\n", encoding="utf-8"
    )
    return project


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
    case("atomic operations write retries transient sharing violations", len(replace_attempts) == 3)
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
    case("atomic operations write exposes persistent denial", persistent_replace_failed)

    with self_test_workspace() as workspace:
        case("creative operations method contracts pass (positive control)", not repository_contract_problems())
        social_contract = (ROOT / "skills" / "social-strategy.md").read_text(encoding="utf-8")
        case(
            "social skill cannot lose explicit activation",
            bool(repository_contract_problems({"social": social_contract.replace("explicitly asks", "might benefit", 1)})),
        )
        visual_contract = (ROOT / "skills" / "visual-qa.md").read_text(encoding="utf-8")
        case(
            "visual QA skill cannot collapse rendered evidence into source inference",
            bool(repository_contract_problems({"visual": visual_contract.replace("code-suggests", "source-reviewed", 1)})),
        )
        project = fixture_project(workspace)
        local_capture = project / "local-evidence.txt"
        local_capture.write_text("project-local observation\n", encoding="utf-8")
        case(
            "project-local operations evidence is accepted (positive control)",
            evidence_record(local_capture, project=project)["sha256"] == digest(local_capture),
        )
        outside_capture = workspace / "outside-operations.txt"
        outside_capture.write_text("outside observation\n", encoding="utf-8")
        try:
            evidence_record(outside_capture, project=project)
            outside_evidence_blocked = False
        except OperationsError:
            outside_evidence_blocked = True
        case("outside-project operations evidence is rejected", outside_evidence_blocked)
        secret_capture = project / "deployment-secret.pem"
        secret_capture.write_text("not-a-real-secret\n", encoding="utf-8")
        try:
            evidence_record(secret_capture, project=project)
            secret_evidence_blocked = False
        except OperationsError:
            secret_evidence_blocked = True
        case("sensitive project files cannot become operations evidence", secret_evidence_blocked)
        ledger = create_ledger(project)
        ids = {item["id"] for item in ledger["requirements"]}
        case("approved documents derive thesis and signature requirements", {"design-thesis", "signature-moment"} <= ids)
        case("visual QA plan starts with thesis-critical work", ledger["visual_qa_plan"]["targets"][0]["priority"] == 1)
        case("visual QA plan carries narrow and desktop signature checks", by_id(ledger["requirements"], "signature-moment", "requirements")["viewports"] == [375, 1280])
        case("fresh trace passes (positive control)", not ledger_problems(project, ledger))
        save_ledger(project, ledger)
        case("plan readiness does not imply rendered readiness", not project_problems(project, "plan") and bool(project_problems(project, "visual")))
        record_visual_evidence(ledger, {
            "id": "visual-thesis-unverified", "requirement_id": "design-thesis",
            "level": "unverified", "kind": "screenshot", "viewport": 375,
            "observation": "The fixture could not render the narrow thesis state.",
            "blocker": "The visual environment was unavailable for this negative control.",
        })
        save_ledger(project, ledger)
        case(
            "unverified evidence cannot satisfy an observed visual target",
            "visual result is not observed: design-thesis at 375px"
            in project_problems(project, "visual"),
        )

        # Formatted markdown: bold marks, inline code, and wrapped label values.
        formatted = formatted_fixture_project(workspace)
        try:
            formatted_ledger = create_ledger(formatted)
            formatted_error = ""
        except OperationsError as exc:
            formatted_ledger = {"requirements": []}
            formatted_error = str(exc)

        def formatted_requirement(value: str) -> dict:
            return next(
                (item for item in formatted_ledger["requirements"] if item.get("id") == value),
                {},
            )

        formatted_signature = formatted_requirement("signature-moment")
        case(
            "formatted markdown with bold and wrapped values derives a clean trace",
            not formatted_error
            and bool(formatted_ledger["requirements"])
            and not ledger_problems(formatted, formatted_ledger),
        )
        case(
            "wrapped What/where keeps the first-line decision as anchor and the full value in the requirement",
            formatted_signature.get("decision") == "A red thread crosses the archive boundary and"
            and formatted_signature.get("design_source", {}).get("anchor")
            == formatted_signature.get("decision")
            and "keeps going through the index column."
            in formatted_signature.get("implementation_requirement", "")
            and "along the narrow margin"
            in formatted_signature.get("implementation_requirement", ""),
        )
        case(
            "bold inside a fixed decision cell is matched through cleaned markdown",
            formatted_requirement("fixed-typography").get("decision") == "editorial serif, 8x scale",
        )
        case(
            "wrapped interaction principles with bold and code are cleaned and anchored",
            formatted_requirement("interaction-principles").get("decision")
            == "Selecting a fragment tightens the thread and reveals its source as a second line in the margin.",
        )
        exact_md = formatted / "exact.md"
        exact_md.write_text("**bold** text in markdown\n", encoding="utf-8")
        exact_txt = formatted / "exact.txt"
        exact_txt.write_text("**bold** text in plain text\n", encoding="utf-8")
        try:
            markdown_anchor_allowed = (
                evidence_record(exact_md, "bold text", formatted)["anchor"] == "bold text"
            )
        except OperationsError:
            markdown_anchor_allowed = False
        case("markdown anchor is present through cleaned text", markdown_anchor_allowed)
        try:
            evidence_record(exact_txt, "bold text", formatted)
            non_markdown_anchor_allowed = True
        except OperationsError:
            non_markdown_anchor_allowed = False
        case("non-markdown source anchors stay exact", not non_markdown_anchor_allowed)
        case(
            "artifact problems applies the same markdown anchor rule",
            artifact_problems({
                "path": str(exact_md), "sha256": digest(exact_md), "anchor": "bold text",
            }, "fixture") == [],
        )

        # 2.3C-R: a deliberately reconciled contract re-anchors its trace instead
        # of replacing it, and nothing else may masquerade as a re-anchoring.
        reconciled = fixture_project(workspace / "reconciled")
        reconciled_ledger = create_ledger(reconciled)
        (reconciled / "HANDOFF.md").write_text(
            (reconciled / "HANDOFF.md").read_text(encoding="utf-8").replace(
                "| Motion | continuity, 360ms |",
                "| Motion | continuity, 360ms |\n"
                "| Permitted files | tooling/** reconciled between boundaries |",
            ),
            encoding="utf-8",
        )
        case(
            "a reconciled contract makes the trace anchors stale before anything mistakes them for wrong",
            any(
                "artifact changed after evidence was recorded" in problem
                for problem in ledger_problems(reconciled, reconciled_ledger)
            ),
        )
        apply_event(reconciled, reconciled_ledger, {
            "type": "rederive-requirements", "reason": "the permitted-files table was reconciled",
        })
        case(
            "re-anchoring follows the reconciliation, keeps identities, and records history",
            not ledger_problems(reconciled, reconciled_ledger)
            and {row["requirement_id"] for row in reconciled_ledger["requirement_revisions"]}
            == {"fixed-typography", "fixed-palette", "fixed-grid", "fixed-motion"}
            and all(row.get("reason") for row in reconciled_ledger["requirement_revisions"]),
        )
        try:
            apply_event(reconciled, reconciled_ledger, {"type": "rederive-requirements", "reason": ""})
            reasonless_reanchor_blocked = False
        except OperationsError:
            reasonless_reanchor_blocked = True
        case("re-anchoring without the reconciliation reason is refused", reasonless_reanchor_blocked)
        (reconciled / "DESIGN.md").write_text(
            (reconciled / "DESIGN.md").read_text(encoding="utf-8").replace(
                "A red thread makes every archive fragment part of one remembered route.",
                "A different thesis entirely.",
            ),
            encoding="utf-8",
        )
        try:
            apply_event(reconciled, reconciled_ledger, {
                "type": "rederive-requirements", "reason": "a new thesis",
            })
            changed_decision_reanchor_blocked = False
        except OperationsError:
            changed_decision_reanchor_blocked = True
        case(
            "a changed requirement set cannot masquerade as a re-anchoring",
            changed_decision_reanchor_blocked,
        )

        # record-revision must not quietly carry a changed approved decision, and
        # re-records only the document it was given.
        def revision_refused(name: str, old: str, new: str) -> bool:
            changed = formatted_fixture_project(workspace / name)
            changed_ledger = create_ledger(changed)
            design = changed / "DESIGN.md"
            design.write_text(design.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
            try:
                revise_artifact(changed, changed_ledger, design, "fixture edit")
            except OperationsError:
                return True
            return False

        case(
            "a changed mobile equivalent cannot be re-recorded",
            revision_refused("mobile", "along the narrow margin.", "hidden behind a menu."),
        )
        case(
            "a changed second line of the signature cannot be re-recorded",
            revision_refused("wrapped", "keeps going through the index column.", "stops at the header."),
        )
        scoped = fixture_project(workspace / "scoped")
        scoped_ledger = create_ledger(scoped)
        for name, old, new in (
            ("DESIGN.md", "The connection becomes physical.", "The link becomes physical."),
            ("HANDOFF.md", "| Motion | continuity, 360ms |", "| Motion | continuity, 360ms |\n\nA later note."),
        ):
            document = scoped / name
            document.write_text(document.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
        revise_artifact(scoped, scoped_ledger, scoped / "DESIGN.md", "a wording fix")
        stale = ledger_problems(scoped, scoped_ledger)
        case(
            "re-recording one document leaves another changed document reported",
            bool(stale) and all("fixed-" in problem for problem in stale),
        )

        # 2.3D: the review loop's focused implementation iteration changes a
        # mapped file; that is a re-anchoring of the same decision, not a
        # replacement of the trace, and the two must never be confusable.
        iterated = fixture_project(workspace / "iterated")
        (iterated / "styles.css").write_text(
            ":root { --motion: 360ms; }\n@media (prefers-reduced-motion: reduce) { * { animation: none; } }\n",
            encoding="utf-8",
        )
        iterated_ledger = create_ledger(iterated)
        record_implementation(iterated_ledger, {
            "requirement_id": "fixed-motion", "status": "implemented",
            "summary": "The rule-draw collapses under reduced motion.",
            "source_path": str(iterated / "styles.css"),
            "source_anchor": "prefers-reduced-motion",
        })
        save_ledger(iterated, iterated_ledger)
        (iterated / "styles.css").write_text(
            (iterated / "styles.css").read_text(encoding="utf-8")
            + ".chip:hover { background: var(--paper); }\n",
            encoding="utf-8",
        )
        case(
            "a focused iteration makes the implementation anchor stale before anything mistakes it for wrong",
            any(
                "artifact changed after evidence was recorded" in problem
                for problem in ledger_problems(iterated, iterated_ledger)
            ),
        )
        try:
            apply_event(iterated, iterated_ledger, {
                "type": "implementation-revision", "requirement_id": "fixed-motion", "reason": "",
            })
            reasonless_implementation_reanchor = False
        except OperationsError:
            reasonless_implementation_reanchor = True
        case(
            "re-anchoring an implementation without the correction reason is refused",
            reasonless_implementation_reanchor,
        )
        apply_event(iterated, iterated_ledger, {
            "type": "implementation-revision", "requirement_id": "fixed-motion",
            "reason": "the focused iteration corrected the chip hover surface",
        })
        save_ledger(iterated, iterated_ledger)
        case(
            "re-anchoring follows the focused iteration, keeps the decision, and records history",
            not ledger_problems(iterated, iterated_ledger)
            and [row["requirement_id"] for row in iterated_ledger["implementation_revisions"]]
            == ["fixed-motion"]
            and iterated_ledger["implementation_revisions"][0]["reason"]
            and iterated_ledger["implementation_revisions"][0]["previous"]
            != iterated_ledger["implementation_revisions"][0]["current"],
        )
        try:
            apply_event(iterated, iterated_ledger, {
                "type": "implementation-revision", "requirement_id": "fixed-motion",
                "reason": "a second re-anchor of an unchanged file",
            })
            unchanged_implementation_reanchor = False
        except OperationsError:
            unchanged_implementation_reanchor = True
        case(
            "re-anchoring an unchanged implementation is refused",
            unchanged_implementation_reanchor,
        )
        try:
            apply_event(iterated, iterated_ledger, {
                "type": "implementation-revision", "requirement_id": "no-such-requirement",
                "reason": "x",
            })
            unknown_implementation_reanchor = False
        except OperationsError:
            unknown_implementation_reanchor = True
        case(
            "re-anchoring a requirement with no implementation mapping is refused",
            unknown_implementation_reanchor,
        )

        unlocked = fixture_project(workspace / "unlocked")
        (unlocked / "DESIGN.md").write_text((unlocked / "DESIGN.md").read_text(encoding="utf-8").replace("locked at G1", "draft"), encoding="utf-8")
        try:
            create_ledger(unlocked)
            unlocked_blocked = False
        except OperationsError:
            unlocked_blocked = True
        case("trace cannot promote an unapproved direction", unlocked_blocked)

        source = project / "app.tsx"
        source.write_text("export const signature = 'red thread';\n", encoding="utf-8")
        partial_source = project / "partial.html"
        partial_source.write_text("<main>Archive thesis placeholder.</main>\n", encoding="utf-8")
        record_implementation(ledger, {
            "requirement_id": "design-thesis", "status": "partial",
            "summary": "The archive is visible, but the approved connection is not complete.",
            "source_path": str(partial_source), "source_anchor": "Archive thesis",
        })
        save_ledger(project, ledger)
        case(
            "partial implementation cannot satisfy implementation readiness",
            "implementation is not complete: design-thesis (partial)"
            in project_problems(project, "implementation"),
        )
        record_implementation(ledger, {
            "requirement_id": "signature-moment", "status": "implemented",
            "summary": "The thread crosses the archive boundary.",
            "source_path": str(source), "source_anchor": "red thread",
        })
        case(
            "implementation maps to an approved requirement",
            summary(ledger)["implemented"] == 1,
        )

        screenshot = project / "signature-375.txt"
        screenshot.write_text("Rendered 375px capture: vertical red reading rail.\n", encoding="utf-8")
        record_visual_evidence(ledger, {
            "id": "visual-signature-rendered", "requirement_id": "signature-moment",
            "level": "rendered", "kind": "screenshot", "viewport": 375,
            "observation": "The narrow composition contains the vertical reading rail.",
            "evidence_path": str(screenshot),
        })
        browser = project / "interaction.txt"
        browser.write_text("Browser interaction: selecting a fragment tightened the thread.\n", encoding="utf-8")
        record_visual_evidence(ledger, {
            "id": "visual-signature-observed", "requirement_id": "signature-moment",
            "level": "observed", "kind": "interaction", "viewport": 375,
            "observation": "Selection tightened the thread without losing the reading rail.",
            "evidence_path": str(browser),
        })
        verification = project / "measurement.txt"
        verification.write_text("Measured rail boundary at 375px.\n", encoding="utf-8")
        record_visual_evidence(ledger, {
            "id": "visual-signature-verified", "requirement_id": "signature-moment",
            "level": "verified", "kind": "measurement", "viewport": 375,
            "observation": "The rail remains inside the intended boundary.",
            "evidence_path": str(verification), "prior_evidence_ids": ["visual-signature-observed"],
            "verification": "Measured the rendered boundary after exercising the state.",
        })
        case("verified evidence requires and accepts an observed positive control", summary(ledger)["observed"] == 2)
        try:
            record_visual_evidence(ledger, {
                "id": "visual-fake-verified", "requirement_id": "design-thesis",
                "level": "verified", "kind": "measurement", "observation": "Claim only.",
                "evidence_path": str(verification), "verification": "Claimed.",
            })
            fake_verified_blocked = False
        except OperationsError:
            fake_verified_blocked = True
        case("verified evidence cannot skip rendered or observed evidence", fake_verified_blocked)

        record_drift(ledger, {
            "id": "drift-signature", "requirement_id": "signature-moment", "state": "approved",
            "evidence_ids": ["visual-signature-observed"], "what_changed": "Nothing material.",
            "why_it_matters": "The signature remains recognisable.", "recommendation": "Preserve it.",
        })
        case("drift classification cites observed evidence", len(ledger["drift_findings"]) == 1)
        save_ledger(project, ledger)
        case(
            "missing drift classification remains explicit",
            "drift classification is missing: design-thesis"
            in project_problems(project, "visual"),
        )

        dimensions = {
            name: {"judgement": f"Fixture judgement for {name}.", "evidence_ids": ["visual-signature-observed"]}
            for name in REVIEW_DIMENSIONS
        }
        record_creative_review(ledger, {
            "id": "review-1", "evidence_ids": ["visual-signature-observed"],
            "strongest": "The thread remains memorable.", "weakest": "The desktop title is not yet evidenced.",
            "biggest_risk": "The device could become decoration.",
            "highest_value_improvement": "Inspect the desktop boundary before changing surface polish.",
            "iteration": "conditional", "do_not_change": "Typography and palette.", "dimensions": dimensions,
        })
        save_ledger(project, ledger)
        case("creative review produces one actionable priority", ledger["creative_reviews"][0]["highest_value_improvement"].startswith("Inspect"))
        case(
            "conditional creative review remains a human decision",
            "creative review needs a human creative decision" in project_problems(project, "review"),
        )
        try:
            record_creative_review(ledger, {
                "id": "review-unlinked", "evidence_ids": ["visual-signature-observed"],
                "strongest": "The thread remains memorable.", "weakest": "The tablet state remains weak.",
                "biggest_risk": "The correction could broaden.",
                "highest_value_improvement": "Correct only the tablet boundary.",
                "iteration": "yes", "do_not_change": "Typography and palette.", "dimensions": dimensions,
            })
            unlinked_review_allowed = True
        except OperationsError:
            unlinked_review_allowed = False
        case("follow-up creative review cannot lose its parent", not unlinked_review_allowed)
        record_creative_review(ledger, {
            "id": "review-2", "parent_review_id": "review-1",
            "evidence_ids": ["visual-signature-observed"],
            "strongest": "The thread remains memorable.", "weakest": "The tablet state remains weak.",
            "biggest_risk": "Another correction could become an open loop.",
            "highest_value_improvement": "Correct only the tablet boundary.",
            "iteration": "yes", "do_not_change": "Typography and palette.", "dimensions": dimensions,
        })
        save_ledger(project, ledger)
        case(
            "creative iteration budget has a fixed stop",
            "creative iteration budget is exhausted; a human must decide whether to continue"
            in project_problems(project, "review"),
        )
        record_creative_review(ledger, {
            "id": "review-3", "parent_review_id": "review-2",
            "evidence_ids": ["visual-signature-observed"],
            "strongest": "The thread remains memorable.", "weakest": "No material weakness remains in the observed state.",
            "biggest_risk": "Unobserved widths remain an evidence gap.",
            "highest_value_improvement": "Preserve the corrected tablet boundary.",
            "iteration": "no", "do_not_change": "Typography and palette.", "dimensions": dimensions,
        })
        save_ledger(project, ledger)
        case(
            "latest linked review can close the internal iteration loop",
            not any("creative review" in problem or "iteration budget" in problem for problem in project_problems(project, "review")),
        )
        case("partial evidence cannot claim the full visual plan", bool(project_problems(project, "visual")))
        try:
            empty_review = create_ledger(project)
            record_creative_review(empty_review, {
                "id": "review-no-render", "evidence_ids": [], "strongest": "x", "weakest": "x",
                "biggest_risk": "x", "highest_value_improvement": "x", "iteration": "no",
                "dimensions": dimensions,
            })
            assertion_review_blocked = False
        except OperationsError:
            assertion_review_blocked = True
        case("creative review cannot prove itself without rendered evidence", assertion_review_blocked)

        social_artifact = project / "SOCIAL-STRATEGY.md"
        social_artifact.write_text("# Social strategy\n\nShow the archive thread before explaining the project.\n", encoding="utf-8")
        creative_dir = project / ".ariadne"
        creative_dir.mkdir(exist_ok=True)
        source_capture = project / "platform-source.html"
        source_capture.write_text("Official platform format guidance.\n", encoding="utf-8")
        write_json(creative_dir / "creative-evidence.json", {
            "references": [{"id": "social-source", "state": "inspected", "source": "https://platform.example.test", "evidence": evidence_record(source_capture, project=project)}]
        })
        social_event = {
            "id": "social-1", "activated_by": "Create a social strategy for this project.",
            "audience": "People interested in public-memory archives.",
            "platforms": [{"name": "LinkedIn", "why": "The project has a concrete process story."}],
            "recommendations": [{"recommendation": "Lead with the visible thread mechanism.",
                "reason": "It gives the audience a project-specific hook.", "platform": "LinkedIn",
                "checked_on": "2026-08-23", "evidence_class": "documented",
                "source_reference_ids": ["social-source"]}],
            "content_concepts": [
                {"platform": "LinkedIn", "concept": "Reveal the red thread", "format": "image carousel", "hook": "The archive was not a grid problem.", "cta": "Ask what makes an archive feel connected."},
                {"platform": "LinkedIn", "concept": "Show the failed index", "format": "process post", "hook": "The first index was legible and forgettable.", "cta": "None — end on the design lesson."},
                {"platform": "LinkedIn", "concept": "Explain the evidence chain", "format": "annotated still", "hook": "Every fragment needed a visible reason to belong.", "cta": "Invite archive designers to compare approaches."},
            ],
            "timing": "Test one post per week; no universal best-time claim is available.",
            "sequence": ["visual teaser", "process note"], "measurement": ["saves", "qualified replies"],
            "iteration": "Compare saves and qualified replies after three posts; change one variable at a time.",
            "example_post": "The archive only became legible when one red thread stopped being decoration and started carrying provenance.",
            "voice_basis": "project-context", "draft_status": "rough-draft", "artifact_path": str(social_artifact),
        }
        record_social_strategy(project, ledger, social_event)
        case("optional social strategy uses inspected current evidence", summary(ledger)["social_strategies"] == 1)

        revised_artifact = project / "SOCIAL-STRATEGY-REVISION.md"
        revised_artifact.write_text(
            "# Social strategy revision\n\nLead with the failed index before revealing the red thread.\n",
            encoding="utf-8",
        )
        revised_event = json.loads(json.dumps(social_event))
        revised_event.update({
            "id": "social-2",
            "revises": "social-1",
            "artifact_path": str(revised_artifact),
            "example_post": "The first archive index was legible and forgettable. The red thread changed what each fragment meant.",
        })
        record_social_strategy(project, ledger, revised_event)
        case(
            "social strategy revision retains its explicit parent (positive control)",
            summary(ledger)["social_strategies"] == 2
            and ledger["social_strategies"][-1]["revises"] == "social-1",
        )
        unknown_parent_event = json.loads(json.dumps(social_event))
        unknown_parent_event.update({
            "id": "social-bad-parent",
            "revises": "social-missing",
            "artifact_path": str(revised_artifact),
        })
        try:
            record_social_strategy(project, ledger, unknown_parent_event)
            unknown_parent_blocked = False
        except OperationsError:
            unknown_parent_blocked = True
        case("social strategy revision cannot name an unknown parent", unknown_parent_blocked)
        try:
            record_social_strategy(project, ledger, {
                "id": "social-generic", "activated_by": "Promote this.", "audience": "designers",
                "platforms": [{"name": "X", "why": "A visual process audience exists."}],
                "recommendations": [{"platform": "X", "recommendation": "Post it.", "reason": "Test.", "evidence_class": "speculative", "source_reference_ids": []}],
                "content_concepts": [
                    {"platform": "X", "concept": str(index), "format": "still", "hook": "hook", "cta": "none"}
                    for index in range(3)
                ],
                "timing": "Test.", "sequence": ["one"], "measurement": ["replies"],
                "iteration": "Review after the test.",
                "example_post": "I'm excited to share this journey.", "voice_basis": "project-context",
                "draft_status": "rough-draft", "artifact_path": str(social_artifact),
            })
            generic_copy_blocked = False
        except OperationsError:
            generic_copy_blocked = True
        case("generic AI social opener is rejected", generic_copy_blocked)

        try:
            record_social_strategy(project, ledger, {
                "id": "social-thin", "activated_by": "Create a social strategy.",
                "audience": "archive designers", "platforms": [{"name": "LinkedIn", "why": "process fit"}],
                "recommendations": [{"platform": "LinkedIn", "recommendation": "Show the thread.",
                    "reason": "It is specific.", "evidence_class": "inferred", "source_reference_ids": []}],
                "content_concepts": [], "timing": "Test weekly.", "sequence": ["launch"],
                "measurement": ["saves"], "iteration": "Review after three posts.",
                "example_post": "The red thread carries provenance.", "voice_basis": "project-context",
                "draft_status": "rough-draft", "artifact_path": str(social_artifact),
            })
            thin_strategy_blocked = False
        except OperationsError:
            thin_strategy_blocked = True
        case("social strategy cannot omit project-specific content concepts", thin_strategy_blocked)

        saved = json.loads(json.dumps(ledger))
        source.write_text("changed after mapping\n", encoding="utf-8")
        case("changed implementation evidence becomes stale", any("changed" in item for item in ledger_problems(project, saved)))

    print("CREATIVE OPERATIONS SELF-TEST\n")
    for name, passed in cases:
        print(("ok    " if passed else "FAIL  ") + name)
    failed = [name for name, passed in cases if not passed]
    print(f"\n{'FAILED' if failed else 'PASS'}  {len(cases) - len(failed)}/{len(cases)}")
    return 1 if failed else 0
