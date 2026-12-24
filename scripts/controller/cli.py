# scripts/ariadne.py, part 'cli': the command line: parser, reports and main.
# Not a module: ariadne.py runs it in its own globals, so names resolve across parts.
from __future__ import annotations


COMMON_COMMANDS = (
    "start", "status", "advance", "discover", "task-plan", "task-start", "task-run", "task-return",
    "task-status", "task-accept", "approve-gate", "verify",
)


def shorten_help(p: argparse.ArgumentParser, sub) -> None:
    """--help shows the commands a person needs; --help-all lists all. All stay callable."""
    every = list(sub._choices_actions)

    class HelpAll(argparse.Action):
        def __call__(self, parser, namespace, values, option_string=None):
            sub._choices_actions[:] = every
            sub.metavar = None
            parser.print_help()
            parser.exit()

    p.add_argument("--help-all", action=HelpAll, nargs=0, help="list every command")
    sub._choices_actions[:] = [action for action in every if action.dest in COMMON_COMMANDS]
    sub.metavar = "command"


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Run an Ariadne project or task. Most people need only these.")
    p.add_argument("--self-test", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--version", action="store_true", help="print the runtime version and engine contract")
    sub = p.add_subparsers(dest="command")

    start_p = sub.add_parser("start", help="start a new Ariadne project and prepare its brief")
    start_p.add_argument("--project", required=True)
    start_p.add_argument("--run-root")
    start_p.add_argument("--run-id")
    start_p.add_argument(
        "--reasoner", choices=list(REASONERS.load_contract()["providers"]),
        help="explicit reasoning provider; Codex is the default",
    )
    request = start_p.add_mutually_exclusive_group(required=True)
    request.add_argument("--request")
    request.add_argument("--request-file")
    start_p.add_argument("--synthetic-validation", action="store_true", help=argparse.SUPPRESS)
    start_p.add_argument(
        "--adopt-existing", action="store_true",
        help="start a non-destructive intake for an existing project",
    )

    def run_selector(command: argparse.ArgumentParser) -> None:
        selection = command.add_mutually_exclusive_group(required=True)
        selection.add_argument("--run-root")
        selection.add_argument("--project")
        command.add_argument(
            "--migrate", action="store_true",
            help=(
                "explicitly upgrade a run state written before the AR-201 engine contract "
                "(the pre-migration file is preserved; no approval is ever created)"
            ),
        )

    discover_p = sub.add_parser("discover", help="find the run that records a project")
    discover_p.add_argument("--project", required=True)
    discover_p.add_argument("--json", action="store_true")

    def task_entry_arguments(target) -> None:
        target.add_argument("--project", required=True)
        target.add_argument("--request")
        target.add_argument("--request-file")
        target.add_argument("--intent", choices=list(TASKS.INTENT_FAMILIES),
                            help="the interpreted intent family; omit to let the frame interpret the request")
        target.add_argument("--action", choices=list(TASKS.ACTION_VOCABULARY),
                            help="the interpreted frame action, when the caller resolved it")
        target.add_argument("--object", help="the interpreted object, when the caller resolved it")
        target.add_argument("--scope", action="append", help="permitted files, directories, or globs; repeatable")
        target.add_argument("--validate", action="append",
                            help="a bounded validation command for the task contract; repeatable")
        target.add_argument("--dependency", action="append",
                            help="a dependency the human already approved; raises G2 accountability, never grants it")
        target.add_argument("--host-capability", action="append",
                            help="declare a host capability, optionally name=unavailable; repeatable")
        target.add_argument("--skill", action="append",
                            help="explicitly request a native skill by id; repeatable")
        target.add_argument("--rendered", choices=list(TASKS.RENDERED_MODES), default="auto",
                            help="rendered-acceptance detection: auto (default), required, or off")
        target.add_argument("--render-route", default="/",
                            help="the route a rendered capture visits (default /)")
        target.add_argument("--render-serve-dir",
                            help="project-relative static directory to serve for rendered captures")
        target.add_argument("--render-action", action="append",
                            help="an interaction to capture, e.g. click:#generate; repeatable")
        target.add_argument("--render-expect", action="append",
                            help="text the captured surface must contain (after declared interactions); repeatable")
        target.add_argument("--skill-catalog", action="append",
                            help="a trusted external skill catalogue to inspect; repeatable, read-only")
        target.add_argument("--approved-external", action="append",
                            help="reuse an approved external skill id already recorded in this run; repeatable")
        target.add_argument("--no-memory", dest="memory", action="store_false",
                            help="do not retrieve relevant project memory into this task's planning")
        target.add_argument("--json", action="store_true")

    task_plan_p = sub.add_parser(
        "task-plan",
        help="interpret a request, choose the workflow, and select skills without writing anything",
    )
    task_entry_arguments(task_plan_p)
    task_plan_p.add_argument("--registry", action="store_true", help="include the native skill registry view")

    task_start_p = sub.add_parser(
        "task-start",
        help="prepare one bounded task packet for an interpreted lightweight task",
    )
    task_entry_arguments(task_start_p)
    task_start_p.add_argument("--run-root")
    task_start_p.add_argument("--run-id")
    task_start_p.add_argument("--provider")
    task_start_p.add_argument("--worker-role", choices=list(TRANSPORT.WORKER_ROLES))
    task_start_p.add_argument("--attempt", type=int, default=1)
    task_start_p.add_argument("--retry", action="store_true")
    task_start_p.add_argument("--synthetic-validation", action="store_true")
    task_start_p.add_argument(
        "--context-reduction", choices=list(EFFICIENCY.CONTEXT_REDUCTION_PROFILES),
        help="context profile for the first packet (default off; adaptive omits unchanged unnamed scope files)",
    )
    task_start_p.add_argument(
        "--model-routing", choices=list(EFFICIENCY.MODEL_ROUTING_PROFILES),
        help="model-evidence mode for this run (default off; shadow records advice without changing a route)",
    )

    task_status_p = sub.add_parser(
        "task-status",
        help="the task briefing: recorded state, attempts, methods, gates, and the safe continuation point",
    )
    run_selector(task_status_p)
    task_status_p.add_argument("--task", help="a recorded task id; defaults to the current task")
    task_status_p.add_argument("--json", action="store_true")

    task_recover_p = sub.add_parser(
        "task-recover",
        help="report the durable T1 recovery view, or safely resume the recorded continuation",
    )
    run_selector(task_recover_p)
    task_recover_p.add_argument("--apply", action="store_true", help="resume the safe continuation")
    task_recover_p.add_argument("--abandon-open", dest="abandon_open", action="store_true",
                                help="declare an open worker execution lost before resuming")
    task_recover_p.add_argument("--timeout", type=int, default=1800)
    task_recover_p.add_argument("--validate-timeout", type=int, default=120)
    task_recover_p.add_argument("--max-attempts", type=int, default=3)
    task_recover_p.add_argument("--adapter")
    task_recover_p.add_argument("--worker-command")
    task_recover_p.add_argument("--review-adapter")
    task_recover_p.add_argument("--no-auto", dest="auto", action="store_false")
    task_recover_p.add_argument("--escalate", action="store_true")
    task_recover_p.add_argument("--provider")
    task_recover_p.add_argument("--worker-role", choices=list(TRANSPORT.WORKER_ROLES))
    task_recover_p.add_argument("--json", action="store_true")

    task_run_p = sub.add_parser(
        "task-run",
        help="select a compatible worker, run the prepared task, and continue the engine lifecycle automatically",
    )
    run_selector(task_run_p)
    task_run_p.add_argument("--adapter", help="a declared worker adapter id; default is automatic selection")
    task_run_p.add_argument("--worker-command", help="a custom local harness command line (prompt arrives on stdin)")
    task_run_p.add_argument("--timeout", type=int, default=1800, help="worker run bound in seconds (30..7200)")
    task_run_p.add_argument("--validate-timeout", type=int, default=120, help="per validation command bound in seconds")
    task_run_p.add_argument("--max-attempts", type=int, default=3, help="total attempts including bounded repairs")
    task_run_p.add_argument("--review-adapter", help="run the required independent review with this harness")
    task_run_p.add_argument("--no-auto", dest="auto", action="store_false", help="stop after the first attempt settles")
    task_run_p.add_argument(
        "--abandon-open", dest="abandon_open", action="store_true",
        help="declare the open worker execution lost, record it as interrupted, and continue",
    )
    task_run_p.add_argument("--escalate", action="store_true")
    task_run_p.add_argument("--provider")
    task_run_p.add_argument("--worker-role", choices=list(TRANSPORT.WORKER_ROLES))
    task_run_p.add_argument("--json", action="store_true")

    task_return_p = sub.add_parser(
        "task-return",
        help="ingest a T1 worker return from any environment, then validate it independently",
    )
    run_selector(task_return_p)
    task_return_p.add_argument("--input", required=True, help="the return handoff file (or a transcript containing one marked block)")
    task_return_p.add_argument("--adapter", help="the worker environment that produced the return, for the execution identity")
    task_return_p.add_argument("--timeout", type=int, default=120)
    task_return_p.add_argument("--no-validate", dest="no_validate", action="store_true")
    task_return_p.add_argument("--json", action="store_true")

    task_validate_p = sub.add_parser(
        "task-validate",
        help="independently rerun the task contract's required checks on the returned attempt",
    )
    run_selector(task_validate_p)
    task_validate_p.add_argument("--timeout", type=int, default=120)
    task_validate_p.add_argument("--json", action="store_true")

    task_render_p = sub.add_parser(
        "task-render",
        help="capture the required browser-rendered acceptance evidence for this task's revision (AR-222 pipeline)",
    )
    run_selector(task_render_p)
    task_render_p.add_argument("--timeout", type=int, default=600, help="browser capture bound in seconds")
    task_render_p.add_argument("--json", action="store_true")

    task_repair_p = sub.add_parser(
        "task-repair",
        help="prepare one bounded repair attempt linked to the failed attempt, inside the repair budget",
    )
    run_selector(task_repair_p)
    task_repair_p.add_argument("--escalate", action="store_true", help="prepare the repair with a stronger worker role")
    task_repair_p.add_argument("--reason")
    task_repair_p.add_argument("--provider")
    task_repair_p.add_argument("--worker-role", choices=list(TRANSPORT.WORKER_ROLES))
    task_repair_p.add_argument("--json", action="store_true")

    task_review_p = sub.add_parser(
        "task-review",
        help="prepare or ingest the required independent review of the validated attempt",
    )
    run_selector(task_review_p)
    task_review_p.add_argument("--run", action="store_true", help="run the review with a declared harness adapter")
    task_review_p.add_argument("--adapter", help="the independent harness adapter for --run")
    task_review_p.add_argument("--input", help="a judgement file containing one marked QA judgement block")
    task_review_p.add_argument("--identity", help="the reviewer identity; required when ingesting a judgement")
    task_review_p.add_argument("--timeout", type=int, default=600)
    task_review_p.add_argument("--no-proof", dest="no_proof", action="store_true")
    task_review_p.add_argument("--json", action="store_true")

    task_verify_p = sub.add_parser(
        "task-verify",
        help="run the engine's Proof Pass for the current task against the original request",
    )
    run_selector(task_verify_p)
    task_verify_p.add_argument("--json", action="store_true")

    task_accept_p = sub.add_parser(
        "task-accept",
        help="record the human acceptance or rejection of a verified task; the engine never synthesises it",
    )
    run_selector(task_accept_p)
    task_accept_p.add_argument("--identity", required=True, help="the human making the decision")
    task_accept_p.add_argument("--outcome", required=True, choices=["accepted", "rejected"])
    task_accept_p.add_argument("--reason")
    task_accept_p.add_argument("--json", action="store_true")

    skills_discover_p = sub.add_parser(
        "skills-discover",
        help="inspect a trusted external skill catalogue through its metadata only; installs nothing",
    )
    skills_discover_p.add_argument("--catalog", action="append", required=True,
                                   help="a trusted catalogue directory; repeatable")
    skills_discover_p.add_argument("--json", action="store_true")

    skills_approve_p = sub.add_parser(
        "skills-approve",
        help="record a human approval binding one external skill id to its exact digest and scope",
    )
    run_selector(skills_approve_p)
    skills_approve_p.add_argument("--catalog", required=True, help="the catalogue the skill was discovered in")
    skills_approve_p.add_argument("--skill", required=True, help="the skill id to approve")
    skills_approve_p.add_argument("--identity", required=True, help="the human granting the approval")
    skills_approve_p.add_argument("--families", help="comma-separated families to authorise (default: the skill's own)")
    skills_approve_p.add_argument("--note")
    skills_approve_p.add_argument("--json", action="store_true")

    skills_install_p = sub.add_parser(
        "skills-install",
        help="install one approved external skill into this run's managed store (copy only; nothing is executed)",
    )
    run_selector(skills_install_p)
    skills_install_p.add_argument("--catalog", required=True)
    skills_install_p.add_argument("--skill", required=True)
    skills_install_p.add_argument("--json", action="store_true")

    skills_status_p = sub.add_parser(
        "skills-status",
        help="the external skill trust board for this run: approvals, installed digests, and stale entries",
    )
    run_selector(skills_status_p)
    skills_status_p.add_argument("--json", action="store_true")

    memory_status_p = sub.add_parser(
        "memory-status",
        help="the project memory board: entries by kind and status, enforcement proposals, and limits",
    )
    run_selector(memory_status_p)
    memory_status_p.add_argument("--json", action="store_true")

    memory_record_p = sub.add_parser(
        "memory-record",
        help="record one durable project fact (a convention, preference, decision, or lesson) with its evidence",
    )
    run_selector(memory_record_p)
    memory_record_p.add_argument("--kind", required=True, choices=list(MEMORY.ENTRY_KINDS))
    memory_record_p.add_argument("--text", required=True)
    memory_record_p.add_argument("--evidence", action="append", required=True,
                                 help="evidence anchor kind=ref[:detail]; repeatable")
    memory_record_p.add_argument("--identity", help="the human recording it, for human-declared facts")
    memory_record_p.add_argument("--family", action="append", help="intent family this fact applies to; repeatable")
    memory_record_p.add_argument("--path", action="append", help="project path this fact concerns; repeatable")
    memory_record_p.add_argument("--json", action="store_true")

    memory_correct_p = sub.add_parser(
        "memory-correct",
        help="correct one memory entry without deleting it: the original is marked and kept",
    )
    run_selector(memory_correct_p)
    memory_correct_p.add_argument("--entry", required=True, help="the memory entry id")
    memory_correct_p.add_argument("--reason", required=True)
    memory_correct_p.add_argument("--text", help="replacement text; a corrected entry supersedes the original")
    memory_correct_p.add_argument("--identity")
    memory_correct_p.add_argument("--json", action="store_true")

    memory_proposals_p = sub.add_parser(
        "memory-proposals",
        help="repeated-failure enforcement proposals: what was proposed, authorized, or implemented",
    )
    run_selector(memory_proposals_p)
    memory_proposals_p.add_argument("--json", action="store_true")

    memory_authorize_p = sub.add_parser(
        "memory-authorize",
        help="authorize one enforcement proposal: a human identity, or a task whose scope already covers it",
    )
    run_selector(memory_authorize_p)
    memory_authorize_p.add_argument("--proposal", required=True)
    memory_authorize_p.add_argument("--identity", help="the human authorising it")
    memory_authorize_p.add_argument("--task", help="authorise via this recorded task's scope instead")
    memory_authorize_p.add_argument("--reason")
    memory_authorize_p.add_argument("--json", action="store_true")

    status_p = sub.add_parser("status", help="show the current project state and next action")
    run_selector(status_p)
    status_p.add_argument("--json", action="store_true")

    reasoner_status_p = sub.add_parser(
        "reasoner-status", help="show selected reasoner and current capability evidence"
    )
    run_selector(reasoner_status_p)
    reasoner_status_p.add_argument("--reasoner", choices=list(REASONERS.load_contract()["providers"]))
    reasoner_status_p.add_argument("--json", action="store_true")

    select_reasoner_p = sub.add_parser(
        "select-reasoner", help="record an explicit provider choice and prepare a safe linked retry when needed"
    )
    run_selector(select_reasoner_p)
    select_reasoner_p.add_argument("--reasoner", required=True, choices=list(REASONERS.load_contract()["providers"]))
    select_reasoner_p.add_argument("--reason", required=True)

    failure_p = sub.add_parser(
        "record-reasoner-failure", help="preserve a reasoner failure and fall back only when no material output exists"
    )
    run_selector(failure_p)
    failure_p.add_argument("--summary", required=True)
    failure_p.add_argument("--evidence", required=True, choices=list(REASONERS.EVIDENCE_CLASSES))

    readiness_p = sub.add_parser(
        "handoff-readiness", help="check implementation context before provider launch"
    )
    run_selector(readiness_p)
    readiness_p.add_argument("--json", action="store_true")

    preflight_p = sub.add_parser("preflight", help="record provider/model/effort readiness before external work")
    run_selector(preflight_p)
    preflight_p.add_argument("--provider")
    preflight_p.add_argument("--model")
    preflight_p.add_argument("--effort", choices=["low", "medium", "high", "xhigh", "max"])
    preflight_p.add_argument("--workload", choices=["small", "medium", "large"])
    preflight_p.add_argument("--availability", default="unknown", choices=["available", "limited", "unavailable", "unknown"])
    preflight_p.add_argument("--quota", default="unknown", choices=["sufficient", "insufficient", "unknown"])
    preflight_p.add_argument("--fallback")

    route_p = sub.add_parser(
        "route",
        help="recommend capability class, concrete model, effort, session strategy, and rationale",
    )
    route_p.add_argument(
        "--task-type",
        choices=["reasoning", "implementation", "mechanical", "reading", "browser", "generative"],
    )
    route_p.add_argument("--stage", choices=list(TRANSPORT.STAGES) + ["S0", "S4_browser"])
    route_p.add_argument("--complexity", choices=["low", "medium", "high", "novel"], default="medium")
    route_p.add_argument("--ambiguity", choices=["low", "medium", "high"], default="medium")
    route_p.add_argument("--consequence", choices=["low", "medium", "high"], default="medium")
    route_p.add_argument("--reversibility", choices=["high", "medium", "low"], default="medium")
    route_p.add_argument("--visual-importance", choices=["low", "high"], default="low")
    route_p.add_argument(
        "--context-requirements", choices=["low", "medium", "high"], default="medium"
    )
    route_p.add_argument(
        "--context-state",
        choices=["useful", "stale", "noisy", "independent_required"],
        default="useful",
    )
    route_p.add_argument("--same-objective", action="store_true", default=True)
    route_p.add_argument("--new-objective", dest="same_objective", action="store_false")
    route_p.add_argument("--provider-available", choices=["yes", "no"], default="yes")
    route_p.add_argument("--quota-sufficient", choices=["yes", "no"], default="yes")
    route_p.add_argument("--runtime-model")
    route_p.add_argument("--escalated", action="store_true")
    route_p.add_argument("--json", action="store_true")

    result_p = sub.add_parser("record-result", help="record structurally verified same-session outputs")
    run_selector(result_p)
    result_p.add_argument("--status", required=True, choices=["complete", "partial", "blocked"])
    result_p.add_argument("--provider", required=True)
    result_p.add_argument("--model", required=True)
    result_p.add_argument("--summary", required=True)
    result_p.add_argument("--file", action="append", required=True)

    transcript_p = sub.add_parser("record-transcript", help="preserve a provider transcript without manual path handling")
    run_selector(transcript_p)
    transcript_p.add_argument("--input", required=True)

    return_p = sub.add_parser("ingest-return", help="validate and store an external implementation return handoff")
    run_selector(return_p)
    return_p.add_argument("--input", required=True)
    return_p.add_argument(
        "--execution",
        help=(
            "the engine-created implementer execution this return belongs to; omit to use the open "
            "execution for this boundary (a caller-chosen id is refused)"
        ),
    )

    validate_worker_p = sub.add_parser(
        "validate-worker", help="independently validate the current implementation result before review"
    )
    run_selector(validate_worker_p)
    validate_worker_p.add_argument("--timeout", type=int, default=120)

    review_p = sub.add_parser("ingest-review", help="preserve and apply a marked independent-review judgement")
    run_selector(review_p)
    review_p.add_argument("--input", required=True)
    review_p.add_argument(
        "--reviewer-identity",
        help=(
            "who performed the review, recorded verbatim; required, and it must not be the "
            "implementation worker's recorded identity"
        ),
    )
    review_p.add_argument(
        "--kind", choices=list(CONTRACTS.REVIEW_KINDS),
        help="review lens: experience (default) or technical; each requires its own evidence set",
    )
    review_p.add_argument(
        "--execution",
        help=(
            "a reviewer execution the engine already created; it must be a reviewer execution for "
            "this task, never the implementing execution"
        ),
    )

    approve_p = sub.add_parser(
        "approve-gate", help="record a human gate decision as an engine approval bound to the current revision"
    )
    run_selector(approve_p)
    approve_p.add_argument("--gate", required=True, choices=["G1", "G2", "G3", "g1", "g2", "g3"])
    approve_p.add_argument("--identity", required=True, help="who granted the gate, recorded verbatim")
    approve_p.add_argument("--note", help="optional reason or context for the record")

    acceptance_p = sub.add_parser(
        "record-acceptance", help="record the human acceptance outcome after independent review"
    )
    run_selector(acceptance_p)
    acceptance_p.add_argument("--outcome", required=True, choices=["accepted", "rejected"])

    creative_plan_p = sub.add_parser(
        "creative-plan", help="select project-specific skills and research depth from a structured assessment"
    )
    run_selector(creative_plan_p)
    creative_plan_p.add_argument("--input", required=True)

    creative_record_p = sub.add_parser(
        "record-creative", help="record skill execution, source inspection, and downstream design use"
    )
    run_selector(creative_record_p)
    creative_record_p.add_argument("--input", required=True)

    creative_check_p = sub.add_parser(
        "creative-check", help="check creative claims against execution and source artifacts"
    )
    run_selector(creative_check_p)
    creative_check_p.add_argument("--json", action="store_true")

    operations_plan_p = sub.add_parser(
        "operations-plan", help="derive post-G1 implementation and project-specific visual-QA targets"
    )
    run_selector(operations_plan_p)

    operations_record_p = sub.add_parser(
        "record-operations", help="record implementation, rendered evidence, drift, review, or social provenance"
    )
    run_selector(operations_record_p)
    operations_record_p.add_argument("--input", required=True)

    operations_check_p = sub.add_parser(
        "operations-check", help="check post-G1 claims against implementation and rendered evidence"
    )
    run_selector(operations_check_p)
    operations_check_p.add_argument(
        "--require",
        choices=["plan", "implementation", "visual", "review", "social", "social-learning"],
        default="plan",
    )
    operations_check_p.add_argument("--json", action="store_true")

    record_revision_p = sub.add_parser(
        "record-revision",
        help="re-record stale evidence for one changed document without granting a gate",
    )
    run_selector(record_revision_p)
    record_revision_p.add_argument(
        "--file", required=True, help="the changed document, relative to the project or absolute"
    )
    record_revision_p.add_argument("--reason", required=True, help="why the document changed")

    intervention_p = sub.add_parser(
        "record-intervention", help="classify a human interruption in the run operations record"
    )
    run_selector(intervention_p)
    intervention_p.add_argument("--classification", required=True, choices=list(OPERATIONS.INTERVENTION_CLASSES))
    intervention_p.add_argument(
        "--category",
        choices=list(HUMAN_INTERVENTION_CATEGORIES),
        default="unclassified",
    )
    intervention_p.add_argument("--status", required=True, choices=["pending", "resolved", "observed", "prevented"])
    intervention_p.add_argument("--need", required=True)
    intervention_p.add_argument("--reason", required=True)
    intervention_p.add_argument("--evidence")

    note_p = sub.add_parser("record-note", help="add a durable project decision, risk, or evidence note")
    run_selector(note_p)
    note_p.add_argument(
        "--kind",
        required=True,
        choices=["decision", "rejected-direction", "risk", "lesson", "evidence-gap", "recovery"],
    )
    note_p.add_argument("--summary", required=True)
    note_p.add_argument(
        "--evidence",
        required=True,
        choices=["verified", "reasonably-assumed", "externally-unverified", "blocked"],
    )

    restart_p = sub.add_parser(
        "restart-direction",
        help="preserve a rejected pre-G1 direction and prepare its linked S3 child",
    )
    run_selector(restart_p)
    restart_p.add_argument("--reason", required=True)
    restart_p.add_argument("--synthetic-validation", action="store_true", help=argparse.SUPPRESS)

    resolve_p = sub.add_parser(
        "resolve-authorization",
        help="record the human decision that resolves one blocked worker boundary",
    )
    run_selector(resolve_p)
    resolve_p.add_argument("--identity", required=True, help="the human identity making this decision")
    resolve_p.add_argument("--failure", required=True, help="the exact recorded failure id being resolved")
    resolve_p.add_argument("--note", help="the human's reason, recorded verbatim")

    advance_p = sub.add_parser(
        "advance", help="record obvious same-session outputs and continue routine work"
    )
    run_selector(advance_p)
    advance_p.add_argument("--provider", default="orchestrator")
    advance_p.add_argument("--model", default="not recorded")
    advance_p.add_argument("--transport-provider", help="provider or worker environment label")
    advance_p.add_argument("--references-file")
    advance_p.add_argument("--motion", choices=["yes", "no"])
    advance_p.add_argument("--assets", choices=["yes", "no"])
    advance_p.add_argument("--target")
    advance_p.add_argument("--lenses")
    advance_p.add_argument("--synthetic-validation", action="store_true", help=argparse.SUPPRESS)

    next_p = sub.add_parser("prepare-next", help="discover and prepare the next valid project boundary")
    run_selector(next_p)
    next_p.add_argument("--stage", choices=list(TRANSPORT.STAGES))
    next_p.add_argument("--retry", action="store_true")
    next_p.add_argument("--provider", help="provider or worker environment label")
    next_p.add_argument("--worker-role", choices=list(TRANSPORT.WORKER_ROLES))
    next_p.add_argument(
        "--escalate", action="store_true",
        help="prepare a stronger worker role at the same bounded implementation boundary",
    )
    next_p.add_argument("--references-file")
    next_p.add_argument("--motion", choices=["yes", "no"])
    next_p.add_argument("--assets", choices=["yes", "no"])
    next_p.add_argument("--target")
    next_p.add_argument("--lenses")
    next_p.add_argument("--synthetic-validation", action="store_true", help=argparse.SUPPRESS)

    executions_p = sub.add_parser(
        "execution-status",
        help="show engine-created executions, the last characterisation, route and context decision, and failures",
    )
    run_selector(executions_p)
    executions_p.add_argument("--json", action="store_true")

    events_p = sub.add_parser(
        "engine-events",
        help="print the canonical append-only engine event log with its integrity check",
    )
    run_selector(events_p)
    events_p.add_argument("--limit", type=int, default=50)
    events_p.add_argument("--json", action="store_true")

    host_status_p = sub.add_parser(
        "host-status",
        help="versioned read-only host projection of task, execution, verification, recovery, authority and resources",
    )
    run_selector(host_status_p)
    host_status_p.add_argument("--json", action="store_true")

    host_events_p = sub.add_parser(
        "host-events",
        help="read one durable event page after a host cursor (read-only; unknown cursors are refused)",
    )
    run_selector(host_events_p)
    host_events_p.add_argument("--cursor", help="the JSON cursor object returned by host-status or a prior page")
    host_events_p.add_argument("--limit", type=int, default=100)
    host_events_p.add_argument("--json", action="store_true")

    recover_p = sub.add_parser(
        "recover",
        help="inspect a divergence and, where a safe action exists, apply it through the engine boundary",
    )
    run_selector(recover_p)
    recover_p.add_argument("--apply", choices=list(CONTRACTS.RECOVERY_ACTIONS))
    recover_p.add_argument("--target")
    recover_p.add_argument("--identity", help="operator identity recorded on the recovery")
    recover_p.add_argument("--reason", help="why the recovery is safe for this divergence")
    recover_p.add_argument("--json", action="store_true")

    migrate_p = sub.add_parser(
        "migrate",
        help="explicitly migrate a v1-era run state to the v2 engine contract (dry run by default)",
    )
    migrate_selection = migrate_p.add_mutually_exclusive_group(required=True)
    migrate_selection.add_argument("--run-root")
    migrate_selection.add_argument("--project")
    migrate_action = migrate_p.add_mutually_exclusive_group()
    migrate_action.add_argument("--dry-run", action="store_true", help="show the plan without writing (the default)")
    migrate_action.add_argument("--apply", action="store_true", help="apply the migration after writing a backup")
    migrate_action.add_argument("--rollback", action="store_true", help="restore the preserved pre-migration state")

    capabilities_p = sub.add_parser(
        "capabilities",
        help="declare, probe and inspect capability evidence (a declaration is never a verification)",
    )
    run_selector(capabilities_p)
    capabilities_p.add_argument("--input", help="JSON declaring capability declarations and deterministic probes")
    capabilities_p.add_argument("--family", help="filter the registry view to one adapter family")
    capabilities_p.add_argument("--adapter", help="filter the registry view to one adapter")
    capabilities_p.add_argument("--json", action="store_true")

    adapter_conformance_p = sub.add_parser(
        "adapter-conformance",
        help="report the shared worker-adapter conformance matrix (declared vs live-observed)",
    )
    adapter_conformance_p.add_argument("--json", action="store_true")

    verify_p = sub.add_parser(
        "verify",
        help="Proof Pass: verify work against its request (request + work in, receipt out)",
    )
    run_selector(verify_p)
    verify_p.add_argument("--input", help="legacy JSON claim path (kept for compatibility)")
    verify_p.add_argument("--status", action="store_true", help="legacy status view (kept for compatibility)")
    verify_p.add_argument("--subject", help="legacy: limit the status view to one subject")
    verify_p.add_argument("--dependency", action="append", help="legacy: name=value dependency fingerprint")
    verify_p.add_argument("--against", help="task/spec file or inline request text to verify against")
    verify_p.add_argument("--task", help="inline original request text")
    verify_p.add_argument("--task-id", help="task identity for zero-arg lineage")
    verify_p.add_argument("--work-root", help="work directory the digest binds")
    verify_p.add_argument("--work-digest", help="explicit hex work digest (16-64 chars)")
    verify_p.add_argument("--claims", help="worker completion claims file or inline text")
    verify_p.add_argument("--json", action="store_true")

    proof_p = sub.add_parser(
        "proof",
        help="show one Proof Receipt by id (human-readable by default, --json for machines)",
    )
    run_selector(proof_p)
    proof_p.add_argument("proof_id", nargs="?", help="proof id VP-NNNN")
    proof_p.add_argument("--proof", help="proof id VP-NNNN (flag form)")
    proof_p.add_argument("--json", action="store_true")

    compare_p = sub.add_parser(
        "compare",
        help="compare two Proof Receipts with lineage safety",
    )
    run_selector(compare_p)
    compare_p.add_argument("proofs", nargs="*", help="two proof ids VP-... VP-...")
    compare_p.add_argument("--before", help="earlier proof id")
    compare_p.add_argument("--after", help="later proof id")
    compare_p.add_argument("--proof-a", help="earlier proof id (alias)")
    compare_p.add_argument("--proof-b", help="later proof id (alias)")
    compare_p.add_argument("--json", action="store_true")

    provenance_p = sub.add_parser(
        "provenance",
        help="inspect engine-bound execution provenance and record provider observations",
    )
    run_selector(provenance_p)
    provenance_p.add_argument("--execution", help="the engine-created execution to inspect")
    provenance_p.add_argument("--task-id", help="limit the list view to one task")
    provenance_p.add_argument("--provider-source", help="engine-side observer recording a provider observation")
    provenance_p.add_argument("--provider-name")
    provenance_p.add_argument("--provider-model")
    provenance_p.add_argument("--provider-request-id")
    provenance_p.add_argument("--provider-run-id")
    provenance_p.add_argument("--json", action="store_true")

    design_plan_p = sub.add_parser(
        "design-plan",
        help="characterise a task for design intelligence and select the pipeline and evidence it needs",
    )
    run_selector(design_plan_p)
    design_plan_p.add_argument("--stage", help="the boundary to characterise (defaults to the current packet)")
    design_plan_p.add_argument("--request", help="the task request text to characterise")
    design_plan_p.add_argument("--input", help="optional JSON declaring characteristics and adapter fixtures")
    design_plan_p.add_argument(
        "--evidence-policy", choices=["declared", "observed", "strict"],
        help="how much capability evidence this route requires (default: declared)",
    )
    design_plan_p.add_argument("--json", action="store_true")

    design_record_p = sub.add_parser(
        "record-design",
        help="record reference, component, direction, requirement, rendered-evidence and critique events",
    )
    run_selector(design_record_p)
    design_record_p.add_argument("--input", required=True, help="JSON file with one event or an events list")

    design_check_p = sub.add_parser(
        "design-check", help="check whether design evidence is traceable and current",
    )
    run_selector(design_check_p)
    design_check_p.add_argument("--json", action="store_true")

    design_report_p = sub.add_parser(
        "design-report", help="print deterministic design-intelligence measurements",
    )
    run_selector(design_report_p)
    design_report_p.add_argument("--json", action="store_true")

    design_references_p = sub.add_parser(
        "design-references", help="show the design evidence recorded in a run",
    )
    run_selector(design_references_p)
    design_references_p.add_argument("--json", action="store_true")

    design_reference_capability_p = sub.add_parser(
        "design-reference-capability",
        help="report which design-reference sources are available",
    )
    design_reference_capability_p.add_argument("--json", action="store_true")

    design_implementation_plan_p = sub.add_parser(
        "design-implementation-plan",
        help="show the implementation plans a run compiled from an approved direction",
    )
    run_selector(design_implementation_plan_p)
    design_implementation_plan_p.add_argument("--json", action="store_true")
    design_implementation_plan_p.add_argument("--task", help="restrict to one task id")

    design_component_inventory_p = sub.add_parser(
        "design-component-inventory",
        help="show what the project already provides and how each primitive will be obtained",
    )
    run_selector(design_component_inventory_p)
    design_component_inventory_p.add_argument("--json", action="store_true")
    design_component_inventory_p.add_argument("--task", help="restrict to one task id")

    design_implementation_trace_p = sub.add_parser(
        "design-implementation-trace",
        help="print the chain from requirement to changed file, gaps included",
    )
    run_selector(design_implementation_trace_p)
    design_implementation_trace_p.add_argument("--json", action="store_true")
    design_implementation_trace_p.add_argument("--plan", help="the implementation plan id")

    design_approve_p = sub.add_parser(
        "approve-design-direction",
        help="record the human approval of one engine design-direction record (gate G1D)",
    )
    run_selector(design_approve_p)
    design_approve_p.add_argument("--direction", help="the design-direction record id (defaults to the active one)")
    design_approve_p.add_argument("--identity", required=True, help="who approved it, recorded verbatim")
    design_approve_p.add_argument("--note", help="optional reason or context for the record")

    economics_p = sub.add_parser(
        "economics",
        help="show task-level harness economics and set the efficiency flags (AR-204)",
    )
    run_selector(economics_p)
    economics_p.add_argument("--task-id", help="report one task's tree, cost and verified completion cost")
    economics_p.add_argument("--price-profile", help="a registered price profile id (never invented)")
    economics_p.add_argument("--skills", action="store_true",
                             help="include measured skill selection/execution effectiveness")
    economics_p.add_argument("--json", action="store_true")
    for _name, _values in EFFICIENCY.SETTING_VALUES.items():
        economics_p.add_argument(
            f"--{_name.replace('_', '-')}", choices=list(_values),
            help=f"set the {_name} efficiency setting (default {EFFICIENCY.DEFAULT_FLAGS[_name]})",
        )

    intelligence_p = sub.add_parser(
        "intelligence",
        help="read-only 2.4B view over measurement, model evidence, context and skill intelligence",
    )
    run_selector(intelligence_p)
    intelligence_p.add_argument("--task", help="report one task's measured attempts")
    intelligence_p.add_argument("--json", action="store_true")

    model_evidence_p = sub.add_parser(
        "model-evidence",
        help="show the observed model-performance registry and its qualification limits",
    )
    run_selector(model_evidence_p)
    model_evidence_p.add_argument("--json", action="store_true")

    route_evidence_p = sub.add_parser(
        "route-evidence",
        help="show evidence-based advice for the latest routing decision (shadow; changes nothing)",
    )
    run_selector(route_evidence_p)
    route_evidence_p.add_argument("--json", action="store_true")

    model_promote_p = sub.add_parser(
        "model-promote",
        help="record a human promotion of one benchmark-qualified model record; execution stays advisory",
    )
    run_selector(model_promote_p)
    model_promote_p.add_argument("--record", required=True, help="the registry_record_id to promote")
    model_promote_p.add_argument("--identity", required=True, help="the human making the decision")
    model_promote_p.add_argument("--reason")
    model_promote_p.add_argument("--family", help="narrow the promotion to one task family")
    model_promote_p.add_argument("--json", action="store_true")

    continuation_p = sub.add_parser(
        "continuation",
        help="build or print a revision-bound continuation projection for a task",
    )
    run_selector(continuation_p)
    continuation_p.add_argument("--task", help="a recorded task id; defaults to the current task")
    continuation_p.add_argument("--build", action="store_true", help="build and record a fresh projection")
    continuation_p.add_argument("--revision", help="the current repository head (defaults to the project HEAD)")
    continuation_p.add_argument("--json", action="store_true")

    skill_proposals_p = sub.add_parser(
        "skills-proposals",
        help="generate, record, list or authorize skill-improvement proposals; never applies them",
    )
    run_selector(skill_proposals_p)
    skill_proposals_p.add_argument("--record", action="store_true", help="record new candidates")
    skill_proposals_p.add_argument("--authorize", help="a proposal id to authorize for reviewed implementation")
    skill_proposals_p.add_argument("--identity", help="the human authorizing the proposal")
    skill_proposals_p.add_argument("--reason")
    skill_proposals_p.add_argument("--json", action="store_true")

    request_map_p = sub.add_parser(
        "request-map",
        help="render the actual request structure of a prepared packet (offline, redacted)",
    )
    request_map_p.add_argument("--packet", required=True, help="path to a prepared packet.txt")
    request_map_p.add_argument("--provider")
    request_map_p.add_argument("--model")
    request_map_p.add_argument("--prompt-profile", choices=list(PROMPTING.PROMPT_PROFILES), default="legacy")
    request_map_p.add_argument("--json", action="store_true")

    tool_packs_p = sub.add_parser(
        "tool-packs",
        help="show measured tool-schema economics and the deterministic capability-pack selection",
    )
    tool_packs_p.add_argument("--stage", choices=list(TRANSPORT.STAGES))
    tool_packs_p.add_argument("--skill", action="append", help="a selected skill (repeatable)")
    tool_packs_p.add_argument("--capability", action="append", help="a required capability (repeatable)")
    tool_packs_p.add_argument("--json", action="store_true")
    shorten_help(p, sub)
    return p


def economics_command(args: argparse.Namespace) -> int:
    """Print task-level economics, or configure the efficiency flags (AR-204)."""
    run_root, state = resolve_and_load(args)
    flags = {
        name: str(getattr(args, name.replace("-", "_"), "") or "")
        for name in EFFICIENCY.SETTING_VALUES
    }
    flags = {name: value for name, value in flags.items() if value}
    if flags:
        record = ENGINE_API.set_efficiency(state, **flags)
        emit_event(
            run_root, "efficiency_configured", state=state,
            digest=str(record.get("digest", "")),
            settings={name: record.get(name, "") for name in sorted(flags)},
        )
        state["updated_at"] = now()
        write_state(run_root, state)
    task_id = str(getattr(args, "task_id", "") or "")
    profile_id = str(getattr(args, "price_profile", "") or "")
    if task_id:
        payload = {
            "efficiency": ENGINE_API.efficiency_report(state),
            "task": ENGINE_API.task_economics(state, task_id, profile_id=profile_id),
        }
    else:
        payload = {
            "efficiency": ENGINE_API.efficiency_report(state),
            "economics": ENGINE_API.economics_report(state, profile_id=profile_id),
        }
    if getattr(args, "skills", False) or getattr(args, "task_id", ""):
        payload["skill_effectiveness"] = ECONOMICS.skill_effectiveness(state)
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, sort_keys=True, default=str))
        return 0
    print(EFFICIENCY.describe(state))
    if task_id:
        cost = payload["task"]["cost"]
        verified = payload["task"]["verified_completion"]
        print(f"Task {task_id}: {cost['executions']} execution(s), {cost['failed_executions']} failed, "
              f"{cost['decision_batches']} decision batch(es)")
        print(f"  measured totals: {json.dumps(cost['totals'], sort_keys=True)}")
        print(f"  monetary: {cost['monetary'].get('monetary')} "
              f"({cost['monetary'].get('reason', cost['monetary'].get('basis', ''))})")
        print(f"  verified completion: {verified['verified']} ({verified['cost_label']})")
        if "skill_effectiveness" in payload:
            _print_skill_effectiveness(payload["skill_effectiveness"])
        return 0
    if getattr(args, "skills", False):
        _print_skill_effectiveness(payload["skill_effectiveness"])
    context = payload["economics"]["context"]
    print(f"Context decisions {context['decisions']}: {context['sources_included']} included, "
          f"{context['sources_omitted']} omitted, cache {context['cache']['hits']} hit(s)")
    summary = payload["economics"]["summary"]
    print(f"Executions {summary['executions']} "
          f"({summary['executions_with_measured_usage']} with measured usage)")
    return 0


def _print_skill_effectiveness(view: dict) -> None:
    """The measured skill-selection board, one line per task and per skill."""
    totals = dict(view.get("totals") or {})
    print(
        f"Skill effectiveness: {totals.get('tasks', 0)} task(s), "
        f"{totals.get('selected_skills', 0)} skill selection(s) "
        f"({totals.get('selected_per_task', 0)}/task), {totals.get('minimal_tasks', 0)} task(s) "
        "needed no additional skill"
    )
    for task in view.get("tasks") or ():
        print(
            f"  - {task['task_id']} [{task['intent'] or 'unclassified'}] selected "
            f"{', '.join(task['selected']) or 'none'}; invoked {len(task['invoked'])}, "
            f"completed {len(task['completed'])}, unmet {len(task['unmet'])}; repairs {task['repairs']}; "
            f"provider cost {task['provider_cost']}"
        )
    for skill_id, row in (view.get("per_skill") or {}).items():
        print(
            f"    {skill_id}: selected {row['selected']}, invoked {row['invoked']}, "
            f"completed {row['completed']}, unmet {row['unmet']}, review findings "
            f"{row['review_findings']}, cost {row['provider_cost']}"
        )
    print("  unknown measurements stay UNKNOWN: " + ", ".join(view.get("unknowns") or ()))


def intelligence_command(args: argparse.Namespace) -> int:
    """One read-only view over measurement, model evidence, context and skills."""
    _run_root, state = resolve_and_load(args)
    task_id = str(getattr(args, "task", "") or "")
    payload = ENGINE_API.intelligence_report(state, task_id=task_id)
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, sort_keys=True, default=str))
        return 0
    print(MEASUREMENT.describe(state))
    print()
    print("Context")
    context = payload["context"]["totals"]
    print(
        f"  decisions {context['decisions']}, {context['included']} included, {context['omitted']} omitted, "
        f"{context['included_bytes']} included byte(s), {context['omitted_bytes']} omitted byte(s), "
        f"cache {context['cache_hits']} hit(s) / {context['cache_misses']} miss(es)"
    )
    print()
    print("Model evidence")
    model = payload["routing"]
    print(
        f"  {model['counts']['records']} observed record(s), {model['counts']['qualified']} qualified, "
        f"{model['counts']['stale']} stale; declared capabilities are listed separately"
    )
    for row in model["records"][:8]:
        print(
            f"  - {row['adapter']} / {row['provider']}:{row['model']} [{row['capability']}/{row['task_family']}] "
            f"{row['qualification']} n={row['sample_size']} validated={row['validated']} "
            f"failed={row['failed_validation']} ({row['freshness']})"
        )
    print()
    print("Skills")
    skills = payload["skills"]["totals"]
    print(
        f"  {skills['selected_skills']} selection(s) across {skills['tasks']} task(s); "
        f"{len(payload['skill_proposals'].get('proposals') or [])} proposal(s) recorded"
    )
    print(f"Efficiency: {EFFICIENCY.describe(state)}")
    return 0


def model_evidence_command(args: argparse.Namespace) -> int:
    """Print the model-performance registry and whether it may control a route."""
    _run_root, state = resolve_and_load(args)
    view = ENGINE_API.model_evidence_report(state)
    if getattr(args, "json", False):
        print(json.dumps(view, indent=2, sort_keys=True, default=str))
        return 0
    print(f"Model evidence ({view['as_of']}; policy {view['apply_policy']})")
    print(f"  {view['counts']['records']} observed record(s), {view['counts']['qualified']} qualified, "
          f"{view['counts']['stale']} stale")
    for row in view["records"]:
        print(
            f"  - {row['adapter']} / {row['provider']}:{row['model']} [{row['capability']}/{row['task_family']}] "
            f"{row['qualification']} n={row['sample_size']} validated={row['validated']} "
            f"accepted={row['accepted']} failed={row['failed_validation']} freshness={row['freshness']}"
        )
        for limitation in row.get("limitations") or ():
            print(f"      limitation: {limitation}")
    declared = view.get("declared") or []
    if declared:
        print(f"  {len(declared)} declared capability row(s), none of them qualified by declaration")
    print("  unknowns: " + "; ".join(view.get("unknowns") or ()))
    return 0


def route_evidence_command(args: argparse.Namespace) -> int:
    """Shadow routing advice for the latest decision. Changes nothing."""
    _run_root, state = resolve_and_load(args)
    decisions = [item for item in state.get("routing_decisions") or [] if isinstance(item, dict)]
    if not decisions:
        raise RuntimeError_("no routing decision is recorded for this run")
    decision = decisions[-1]
    task = TASKX.current_task(state) or {}
    selections = [item for item in state.get("adapter_selections") or [] if isinstance(item, dict)]
    baseline_adapter = str(((selections[-1] if selections else {}).get("chosen") or {}).get("id", ""))
    advice = ROUTING.evidence_advice(
        state,
        decision=decision,
        task_family=str(task.get("intent", "") or "any"),
        baseline_adapter=baseline_adapter,
    )
    if getattr(args, "json", False):
        print(json.dumps(advice, indent=2, sort_keys=True, default=str))
    else:
        print(advice.get("explanation") or advice.get("reason", ""))
        print(f"Controls execution: {advice.get('controls_execution')} (shadow only)")
    return 0


def model_promote_command(args: argparse.Namespace) -> int:
    """Record a human promotion of one benchmark-qualified model record."""
    run_root, state = resolve_and_load(args)
    record = ENGINE_API.promote_model_record(
        state,
        registry_record_id=str(args.record),
        identity=str(args.identity),
        reason=str(args.reason or ""),
        task_family=str(args.family or ""),
    )
    state["updated_at"] = now()
    write_state(run_root, state)
    if getattr(args, "json", False):
        print(json.dumps(record, indent=2, sort_keys=True, default=str))
    else:
        print(
            f"Recorded model promotion {record['promotion_id']} for {record['model']} "
            f"({record['capability']}/{record['task_family']}), scope {record['scope']}"
        )
    return 0


def continuation_command(args: argparse.Namespace) -> int:
    """Build or print a revision-bound continuation projection for a task."""
    run_root, state = resolve_and_load(args)
    task_id = str(getattr(args, "task", "") or "")
    if getattr(args, "build", False):
        revision = str(getattr(args, "revision", "") or "")
        if not revision:
            revision = str(TRANSPORT.project_git_snapshot(Path(state["project"])).get("head", ""))
        record = ENGINE_API.build_continuation(state, task_id=task_id, current_revision=revision)
        state["updated_at"] = now()
        write_state(run_root, state)
    else:
        record = ENGINE_API.continuation_report(state, task_id=task_id)
        if not record:
            raise RuntimeError_("no continuation has been built for this task; run with --build")
    if getattr(args, "json", False):
        print(json.dumps(record, indent=2, sort_keys=True, default=str))
    else:
        print(CONTINUATION.render(record), end="")
    return 0


def skills_proposals_command(args: argparse.Namespace) -> int:
    """Generate, record, list or authorize skill-improvement proposals."""
    run_root, state = resolve_and_load(args)
    if str(getattr(args, "authorize", "") or ""):
        record = ENGINE_API.authorize_skill_proposal(
            state, str(args.authorize), identity=str(args.identity or ""), reason=str(args.reason or ""),
        )
        state["updated_at"] = now()
        write_state(run_root, state)
        print(f"Authorized proposal {record['proposal_id']} to be implemented and reviewed; registry unchanged")
        return 0
    payload = ENGINE_API.generate_skill_proposals(state, record=bool(getattr(args, "record", False)))
    if getattr(args, "record", False):
        state["updated_at"] = now()
        write_state(run_root, state)
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, sort_keys=True, default=str))
        return 0
    print(f"Skill proposals: {len(payload['candidates'])} candidate(s), {len(payload['stored'])} stored")
    if payload["written"]:
        print(f"  recorded {len(payload['written'])} new proposal(s)")
    for row in payload["stored"] or payload["candidates"]:
        print(f"  - {row['proposal_id']} [{row['kind']}] {row['skill_id']}: {row['suggested_change']}")
        print(f"    status: {row.get('status', 'PROPOSED')}; authority: {row.get('authority', 'none')}")
    return 0


def request_map_command(args: argparse.Namespace) -> int:
    """Render the actual request structure of a prepared packet (offline)."""
    packet = Path(str(getattr(args, "packet", "") or "")).resolve()
    if not packet.is_file():
        raise RuntimeError_(f"no packet file to map: {packet}")
    payload = ENGINE_API.inspect_request(
        packet=packet,
        provider=str(getattr(args, "provider", "") or ""),
        model=str(getattr(args, "model", "") or ""),
        profile=str(getattr(args, "prompt_profile", "") or "legacy"),
    )
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, sort_keys=True, default=str))
        return 0
    mapping = payload["harness_map"]
    print(f"Prompt profile {payload['prompt_profile']}"
          + (f" (removed {payload['profile_removed_bytes']} bytes)" if payload["profile_removed_bytes"] else ""))
    print(f"{'SECTION'.ljust(46)} {'BUCKET'.ljust(16)} {'BYTES'.rjust(8)}  STABILITY")
    for section in mapping["sections"]:
        label = str(section["label"])[:44]
        print(f"{label.ljust(46)} {str(section['bucket']).ljust(16)} "
              f"{int(section['bytes']):8d}  {section['stability']}"
              + (f"  volatile={','.join(section['volatile'])}" if section["volatile"] else ""))
    prefix = mapping["stable_prefix"]
    print(f"stable prefix {prefix['stable_prefix_bytes']} bytes "
          f"(digest {prefix['stable_prefix_digest'][:12]}), volatile {prefix['volatile_bytes']} bytes")
    return 0


def tool_packs_command(args: argparse.Namespace) -> int:
    """Show measured tool-schema economics and the deterministic pack selection."""
    payload = ENGINE_API.inspect_tool_packs(
        root=ROOT,
        stage=str(getattr(args, "stage", "") or ""),
        selected_skills=[item for item in (getattr(args, "skill", None) or [])],
        required_capabilities=[item for item in (getattr(args, "capability", None) or [])],
    )
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, sort_keys=True, default=str))
        return 0
    sizes = payload["sizes"]
    for pack_id, entry in sizes["packs"].items():
        marker = "core " if entry["always_loaded"] else "     "
        print(f"{marker}{pack_id.ljust(14)} {entry['bytes']:8d} bytes  {entry['members']} member(s)")
    print(f"deferrable {sizes['deferrable_bytes']} bytes; core {sizes['core_bytes']} bytes")
    selection = payload["selection"]
    print(f"selected for {selection['stage'] or '(no stage)'}: {', '.join(selection['packs'])}")
    for pack_id, reason in selection["reasons"].items():
        print(f"  {pack_id}: {reason}")
    return 0


def main() -> int:
    args = parser().parse_args()
    try:
        if args.self_test:
            return self_test()
        if args.version:
            print(f"Ariadne {runtime_version()}")
            print(f"runtime schema {RUNTIME_SCHEMA}; engine contract {CONTRACTS.ENGINE_CONTRACT}")
            return 0
        commands = {
            "start": ENGINE_API.start_run,
            "discover": discover,
            "task-plan": task_plan_command,
            "task-start": task_start_command,
            "task-status": task_status_command,
            "task-recover": task_recover_command,
            "task-run": task_run_command,
            "task-return": task_return_command,
            "task-validate": task_validate_command,
            "task-render": task_render_command,
            "task-repair": task_repair_command,
            "task-review": task_review_command,
            "task-verify": task_verify_command,
            "task-accept": task_accept_command,
            "intelligence": intelligence_command,
            "model-evidence": model_evidence_command,
            "route-evidence": route_evidence_command,
            "model-promote": model_promote_command,
            "continuation": continuation_command,
            "skills-proposals": skills_proposals_command,
            "skills-discover": skills_discover_command,
            "skills-approve": skills_approve_command,
            "skills-install": skills_install_command,
            "skills-status": skills_status_command,
            "memory-status": memory_status_command,
            "memory-record": memory_record_command,
            "memory-correct": memory_correct_command,
            "memory-proposals": memory_proposals_command,
            "memory-authorize": memory_authorize_command,
            "status": ENGINE_API.status,
            "reasoner-status": reasoner_status,
            "select-reasoner": select_reasoner,
            "record-reasoner-failure": record_reasoner_failure,
            "handoff-readiness": handoff_readiness_command,
            "preflight": provider_preflight,
            "route": route_command,
            "record-result": ENGINE_API.record_result,
            "record-transcript": record_transcript,
            "ingest-return": ENGINE_API.ingest_return,
            "validate-worker": ENGINE_API.validate_worker,
            "ingest-review": ENGINE_API.ingest_review,
            "record-acceptance": ENGINE_API.record_acceptance,
            "approve-gate": ENGINE_API.approve_gate,
            "creative-plan": creative_plan,
            "record-creative": record_creative,
            "creative-check": creative_check,
            "operations-plan": operations_plan,
            "record-operations": record_operations,
            "operations-check": operations_check,
            "record-revision": record_revision,
            "record-intervention": record_intervention,
            "record-note": record_note,
            "restart-direction": restart_direction,
            "resolve-authorization": resolve_authorization,
            "advance": advance,
            "prepare-next": ENGINE_API.prepare_next,
            "execution-status": execution_status_command,
            "engine-events": engine_events_command,
            "host-status": host_status_command,
            "host-events": host_events_command,
            "recover": recover_command,
            "migrate": migrate_command,
            "capabilities": capabilities_command,
            "adapter-conformance": adapter_conformance_command,
            "verify": proof_verify_command,
            "proof": proof_show_command,
            "compare": proof_compare_command,
            "verify-legacy": verify_command,
            "provenance": provenance_command,
            "design-plan": design_plan_command,
            "record-design": record_design,
            "design-check": design_check_command,
            "design-report": design_report_command,
            "design-references": design_references_command,
            "design-reference-capability": design_reference_capability_command,
            "design-implementation-plan": design_implementation_plan_command,
            "design-component-inventory": design_component_inventory_command,
            "design-implementation-trace": design_implementation_trace_command,
            "approve-design-direction": approve_design_direction,
            "economics": economics_command,
            "request-map": request_map_command,
            "tool-packs": tool_packs_command,
        }
        if args.command in commands:
            entry = commands[args.command]
            if entry is ENGINE_API.start_run or getattr(entry, "__module__", "") == ENGINE_API.__name__:
                result = entry(args=args)
                text = ENGINE_API.format_result(result)
                if text:
                    sys.stdout.write(text)
                return result.exit_code
            return entry(args)
        parser().print_help()
        return 0
    except (RuntimeError_, *ENGINE_ERRORS, TRANSPORT.PacketError, CREATIVE.CreativeError, OPERATIONS.OperationsError) as exc:
        print(f"STOPPED: {exc}")
        return 1
