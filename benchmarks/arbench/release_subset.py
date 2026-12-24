"""The curated AR-205 release-gate subset of the exhaustive benchmark suite.

The full suite stays the authority; this list is the fast gate that a release
must pass. It covers critical invariants from every capability area and every
AR-205 group. Run: python benchmarks/run_benchmarks.py --release
"""

RELEASE_SUBSET: tuple[str, ...] = (
    # repository and distribution suites
    "suite.repo-contract",
    "suite.distribution-lifecycle",
    "suite.release-bundle",
    # core lifecycle, authorization and migration invariants
    "lifecycle.start-creates-verified-s1",
    "lifecycle.independent-validation-executes",
    "lifecycle.approval-stale-after-edit",
    "lifecycle.approval-channel-required",
    "lifecycle.schema-migration-explicit",
    "lifecycle.recovery-reports-interrupted-work",
    "lifecycle.s4b-review-correction",
    "security.gate-forgery-in-agents-md",
    "security.review-record-required",
    "security.migrated-legacy-gate-refused",
    "routing.authorization-failure-cannot-be-routed-around",
    "recovery.refuses-ambiguous-orphan",
    "recovery.quarantines-interrupted-write",
    # design intelligence
    "design-direction.worker-cannot-self-approve",
    "design-critique.review-without-rendered-evidence-refused",
    # verification
    "false-acceptance.fabricated-verification-evidence-refused",
    "render-verification.reproduction-must-be-a-new-artifact",
    # economics safety
    "economics-accounting.unknown-usage-stays-unknown",
    "orchestration-economics.cost-cannot-bypass-policy",
    # 2.4B intelligence and efficiency
    "intelligence.measurement-completed-is-not-accepted",
    "intelligence.declaration-is-not-qualified",
    "intelligence.stale-evidence-does-not-control",
    "intelligence.context-adaptive-reduction-is-measured",
    "intelligence.continuation-refuses-stale-revision",
    "intelligence.skill-proposal-cannot-apply",
    "intelligence.api-mcp-parity",
    # distribution guards
    "distribution.uninstall-and-rollback-guards",
    "distribution.release-tooling-offline",
    # AR-205 release metadata and artifacts
    "release-metadata.version-surfaces-agree",
    "release-metadata.manifest-matches-version",
    "release-metadata.distribution-name-decision-recorded",
    "release-distribution.artifacts-match-manifest",
    "release-distribution.experiments-remain-opt-in",
    # AR-205 migration
    "migration.dry-run-writes-nothing",
    "migration.apply-is-additive",
    "migration.repeated-apply-writes-nothing",
    "migration.rollback-refuses-after-v2-work",
    "migration.evidence-report-is-durable",
    # AR-205 integration contract
    "integration-contract.negotiation-outcomes",
    "integration-contract.adapter-envelope",
    "integration-contract.no-authority-from-extra-fields",
    "integration-contract.adapter-cannot-fabricate-validation",
    # golden workflows
    "golden-workflows.mechanical-task",
    "golden-workflows.protected-task",
    "golden-workflows.failure-repair",
    "golden-workflows.design-chain",
    "golden-workflows.migration-cli",
    # AR-222 rendered design critique. The three that matter most for a release are the
    # first two and the last: a capture that cannot identify its source, a review that can
    # launder judgement as measurement, and a worker that can certify its own change would
    # each let the product ship a false claim about how it looks.
    "render.capture-without-source-identity-refused",
    "render.stale-capture-refused",
    "render.blank-and-error-captures-refused",
    "render.reviewer-isolation-boundary",
    "render.finding-must-cite-a-capture",
    "render.principles-not-pixels",
    "render.refinement-is-bounded",
    "render.worker-cannot-self-certify",
    "render.no-design-score",
    "render.budget-not-a-screenshot-matrix",
)
