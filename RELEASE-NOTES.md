# Ariadne 2.5.0

Not published yet. This release makes the downloaded product work, understands
ordinary requests better, and is smaller.

**Already on 2.4.0?** Install the 2.5.0 wheel with `pip`, then run
`python -m ariadne update`. `python -m ariadne install` only repairs the version
you already have. Existing projects open and resume where they were, including
one waiting for your approval.

## Fixed

- **The download works.** The 2.4.0 package left its rule files in the wrong
  folder, so most tasks and four project stages stopped with a missing file.
- **The installed command runs everything.** `python -m ariadne` now passes
  commands such as `migrate` and `verify` on to the engine.
- **Plain requests are understood.** Your agent can say what kind of work you
  asked for with `--intent`. On 32 requests written by someone other than the
  author, 30 were typed correctly this way and 23 by the built-in word rules
  alone. None got more permission than the words allowed.
- **A project without a saved git commit** is told so in plain words before work
  starts, and a refused result says why and how to continue.
- **Ordinary formatted documents work after direction approval.** Bold words and
  wrapped lines in the design documents no longer stop the build step.
- **A changed document can be recorded again** with
  `python -m ariadne record-revision --project <project> --file <document> --reason "<why>"`.
- **A hand edit to Ariadne's creative records is noticed** and stops the work
  until the record is restored. This is not tamper-proof against someone who
  also edits Ariadne's run folder.
- **Rejecting a design direction** keeps the motion and asset rules in the retry.
- **Upgrading no longer strands work in progress.** A job sheet handed out
  before the upgrade stays usable; new rules apply from the next sheet.
- **Fewer requests are given permission to change files by mistake**, such as
  "So remove the header?" (a question) or "I want the site live on vercel" (a
  publish wish, which now asks you). Running a deploy or wipe script also asks
  you first.
- **The whole design thesis is protected,** also when it wraps onto a second
  line or the template's guidance is left above it.

## Smaller

- `--help` shows the common commands; `python -m ariadne --help-all` lists every
  work command.
- The one-line-fix job sheet is about a third of its old size.
- Design job sheets no longer carry internal bookkeeping or the full privacy text.
- About 29% less shipped code.

## Removed

- The commands `decide`, `decision-trace` and `decision-runtime`, the decision
  functions of the Python API (`create_decision_batch`, `record_decision`,
  `inspect_decision` and related), and the built-in Decision Runtime. A 2.4 run
  that holds decision records still opens and reports them.
- The verified-intelligence and design-specificity packages.

## Known limits

- **Design quality is not proven.** In one comparison on one brief, pages built
  with Ariadne scored slightly higher, less than the gap between two runs of the
  same setup, at about twice the cost.
- The words are read by rules, so they can be wrong both ways.
- A design record made by 2.4.0 holds only the first line of a wrapped thesis or
  signature moment, so a later change to the other lines of that record is not
  noticed. Records made by 2.5.0 hold all of it.
- **Some requests to wipe or send are not stopped.** These stops are word rules,
  not a lock; read what your agent is about to do. Known examples that are let
  through:
  - a wipe mentioned in the same sentence as a fault: "the site is broken, add a
    script which wipes the database";
  - "the form is broken so delete all files", "get the broken site published";
  - "I want the newsletter sent to the mailing list", "sent out", "pushed to
    GitHub";
  - "fix the delete script and run it", or "run the delete script" on a new line
    with no full stop before it.
- **Some harmless changes are held back.** A request to change something that
  has the word "publish", "deploy" or "ship" is treated as asking to publish, so "fix the publish
  button" stops and asks you first. Saying it without that word goes ahead, for
  example "fix the button at the top of the editor". In the same way, "change
  the label on the delete everything button" asks which files you mean to
  delete.
- Keep the design thesis on one bold line. Direction approval reads only that
  line, and refuses a sentence bolded across two.
- Very vague requests ("is this good?", "deploy it") ask one question.
- A screenshot or other visual record that changed cannot be recorded again;
  take a new one.
- Run on one Windows machine. macOS and Linux were not run. Codex is the default
  agent; Claude Code and OpenCode were checked for where the skill installs, not
  in a live session.
- No first-time-user comprehension test with real people has been done.

---
# Ariadne 2.4.0

Ariadne 2.4.0 is the stable release of Ariadne 2.4 — execution reliability,
intelligence and efficiency, design verification, creative proof and host
integration. It is promoted from the fully verified 2.4.0 candidate without a
behavior change after the complete release gate passed on the release commit
and the built artifacts were checked against their manifest. Install from the
immutable stable wheel below, run `python -m ariadne doctor`, and verify work
with `ariadne verify` from the installed release.

This release adds no dependency and no second workflow engine. Adaptive routing
remains shadow-only, human gates remain explicit, and every new surface reports
what it did not establish.

## Design Verification & Integration (Phase C)

2.4C closes the evidence gaps that kept 2.4B PARTIAL. It does not add a second
workflow engine or a new product surface.

- **Command Code headless repair.** Command Code 1.88.5 withholds edit/write
  tools from headless sessions unless they are enabled explicitly; the adapter
  preset now passes `--tools-all`. The engine's independent validation and scope
  check remain the boundary, so this restores the declared worker capability
  rather than widening what a task may change.
- **Live intelligence comparison.** Six bounded workloads were run through two
  authenticated harnesses (Command Code and OpenCode) plus a matched adaptive
  context comparison. Results record observed versions, identity provenance,
  validation, repairs, proof, duration and packet bytes. Token and cost fields
  stay `UNKNOWN` where no provider reported them. No model ranking is claimed
  from this sample and no route was promoted.
- **Rendered design verification.** Declared viewport matrices, real browser
  captures, interaction assertions, deterministic contrast/focus/target/dialog/
  form checks, dependency-free screenshot comparison and an independent rendered
  review. A disposable surface produced 15 defects before correction and 0 after,
  with fresh evidence and a second review.
- **Creative proof binding.** A creative Proof Receipt now binds the current S5
  packet, the engine-created reviewer execution, its independence level, the
  reviewed revision and the review evidence digest. Stale, failed, substituted
  and non-independent reviews are refused. G3 remains human-owned.
- **Host contract.** `ariadne-host-1` provides one read-only task/execution/
  verification/recovery/authority/resource projection through CLI, API and MCP,
  with a resumable durable event cursor. Protocol 2 remains compatible with
  protocol 1. An external consumer fixture proves restart recovery and read-only
  authority; Juno integration is not claimed until Juno consumes it.

What remains unproven:

- The live comparison is one trial per cell on one Windows machine; it is not a
  model-quality ranking and does not establish token or cost savings.
- Static screenshots do not establish WCAG conformance, screen-reader order or
  keyboard traversal over time.
- The host contract is qualified by a fixture, not by an external host product.
- Rollback restores the older runtime's checks: a 2.3 runtime displays a schema-2
  receipt verbatim but does not evaluate its creative-review binding or
  re-verify its digest at task acceptance.
- Publication is an immutable GitHub release; Ariadne performs no deployment.

## Intelligence & Efficiency (Phase B)

> **Included in 2.4.0.** Phase B was qualified as a release candidate and is
> included in the stable release unchanged. Its evidence and limitations are
> recorded below.

2.4B adds evidence to the execution system without replacing its deterministic
policy. A completed attempt now produces a versioned measurement row with
per-field provenance; model performance is recorded and advised in shadow;
context decisions are revision-bound and byte-measured; a resumed task gets a
structured continuation instead of conversation history; and skill selection is
reported as association, never as proof of usefulness.

What this phase proved:

- **Measurement separates facts from claims.** `OBSERVED`, `REPORTED`,
  `DECLARED` and `UNKNOWN` are distinct; a pending human decision is not
  `accepted`, and an unreported token count is not zero. The projection
  supersedes an earlier row instead of rewriting it.
- **Model evidence cannot promote itself.** A declaration is `DECLARED`, a few
  attempts are `DIRECTLY_OBSERVED`, and only a current record with the declared
  sample gate can be qualified. A model identity that was not observed cannot
  qualify. Stale, small-sample, unpromoted and independent-review-conflicting
  evidence are all refused by test.
- **The existing route keeps control.** `model_routing` defaults to `off`;
  `shadow` records advice; `apply_qualified` additionally requires a recorded
  human promotion, a benchmark-qualified record, at least eight samples and a
  degraded or unavailable baseline. No route was changed in this pass.
- **Context reduction is measured, not asserted.** On two identical six-file
  fixtures, `context_reduction=adaptive` produced a **63,812 → 35,591 byte**
  packet (**−28,221 bytes, −44.2%**) while retaining the contract, request and
  mandatory methods. This is a file-size result, not a token or provider-cache
  claim.
- **Stale context and stale continuations are refused.** A context decision now
  carries its revision and packet digest; a continuation carries the validated
  revision and refuses a different one.
- **Skill proposals cannot rewrite trust.** Recurring unmet or unused methods
  produce a proposal with evidence, risk and a validation procedure; automatic
  registry application raises a contract refusal.
- **The read-only intelligence report is identical through CLI, API and MCP.**
  MCP still cannot set a reviewer, an approval or an acceptance.

What this candidate refuses to claim:

- no model-quality ranking, provider price, quota, token or cache saving;
- no claim that a skill caused an accepted outcome;
- no claim that the 44.2% fixture reduction generalises to every repository or
  to provider tokens;
- no live efficiency gain from model routing. The two bounded live samples
  (Command Code 1.88.5, OpenCode v2.2.5) both validated and produced an ACCEPTED
  `VP-0001`, but neither supplied token usage, so provider efficiency stays
  `UNKNOWN`;
- no new stable release. This is a candidate qualification.

Detailed evidence is recorded in the 2.4B qualification reports.

## Execution Reliability (Phase A)

> **Included in 2.4.0.** Phase A was qualified as a release candidate and is
> included in the stable release unchanged. The gates, budgets and recovery
> boundaries below remain in force.

2.4A makes the existing execution system survive real work: a failed review can
now become a linked, bounded correction that is freshly validated and freshly
reviewed; an interrupted task can report what is durable, what was interrupted,
what is safe to resume and what still needs a human; and the CLI adapters are
measured against one conformance contract instead of declared by name.

What this phase proved:

- A T1 task completed the full
  `implement -> validate -> review -> repair -> revalidate -> re-review -> proof`
  path, including two sequential review corrections and an independently
  validated correction after a failed review.
- A creative S4B/S5 run completed the same post-review correction path
  deterministically: failed review -> corrective S4B -> fresh validation ->
  second S5 review -> G3 acceptance. The new benchmark case is
  `lifecycle.s4b-review-correction`.
- Real process interruptions were exercised during worker execution and during
  validation. Recovery identified the interrupted operation, refused to guess
  that a lost worker succeeded, and safely resumed from durable evidence.
- Command Code (DeepSeek V4.1 Flash), OpenCode (DeepSeek V4.1 Flash) and Codex
  (GPT-6.1 Terra) each ran a real isolated bug-fix task with the permitted file
  changed, independent validation passed and an ACCEPTED Proof Receipt produced.
  A live Command Code timeout was classified honestly and recovered into a
  second validated attempt.
- The focused reliability suite, adapter suite (structural), engine core and
  2.3 suites are green. The full deterministic benchmark has **338 passes, 0
  failures, 0 errors, 5 observed and 2 declared skips**. The seven cases that
  were red in the original candidate were pre-existing documentation/path drift;
  a clean 2.3.0 worktree reproduced all seven, and the hardening branch closed
  them at their causes rather than converting them to skips.
- The hardening pass added a 17-mutation lifecycle harness: every valid mutant
  was killed, with digest-verified restoration. It found and fixed a real
  acceptance defect: a proof receipt edited in run state kept its old digest and
  was accepted because acceptance never re-verified the receipt's contents.
- The creative S4B/S5 correction path was exercised with live external workers,
  not only the deterministic benchmark: Command Code 1.88.5 (DeepSeek V4.1 Flash)
  implemented and corrected a disposable project; an independent OpenCode 2.2.5
  / GitHub Copilot session found a real input-validation defect; the linked
  correction was freshly validated; a new independent session passed the
  corrected revision; and the engine issued an ACCEPTED `VP-0001` receipt bound
  to the corrected validation. No G3 was recorded; acceptance correctly refused
  at the human gate. See the 2.4 release-hardening report.

What this phase still refuses to claim:

- no bug-free, perfectly secure or sandboxed guarantee;
- the creative S5 gate is the G3 approval plus the passed independent review;
  the 2.4A-R receipt did not bind the S5 review, and the 2.4C binding closes
  that gap for current receipts while version 1 receipts remain readable as
  history;
- Codex and OpenAI direct were quota-blocked during the live hardening review;
  the review used the strongest available authenticated distinct provider;
- Claude Code is installed but unauthenticated here; Cursor is absent;
- macOS and Linux were not executed;
- `python -m pytest` validation depends on the ambient interpreter; a contract
  that names `python` must ensure the test runner is importable;
- local run-state files are not cryptographically attested;
- an open worker execution is never presumed dead; the operator must declare it
  lost, and an orphan whose effect cannot be established is reported rather
  than adopted automatically.

The detailed architecture, budgets, recovery invariants, conformance matrix and
migration notes are in the 2.4 execution-reliability report.
The host and limitation matrix is in
[docs/HOSTS-AND-LIMITS.md](docs/HOSTS-AND-LIMITS.md).

---

# Ariadne 2.3.0

Ariadne 2.3.0 is the stable release of Ariadne 2.3 — Universal Entry,
End-to-End Execution, Portable Intelligence, published unchanged in behavior
from the fully verified candidate after the complete release gate passed on
the tagged commit and the built artifacts were checked against their manifest.
Install from the immutable stable wheel below, run `python -m ariadne doctor`,
and verify work with `ariadne verify` from the installed release.

What 2.3 turns the engine into:

- **Universal task entry.** A request no longer has to be a project.
  `$ariadne` interprets it, discovers the real project state, and selects a
  bounded task pipeline or the creative project pipeline (AR-225).
- **End-to-end execution.** `ariadne.py task-run` selects a worker adapter from
  measured facts, launches it (a discovered CLI harness — Codex, Claude Code,
  Cursor, OpenCode — the invoking session, or a custom local command), ingests
  the structured return through the same strict path an S4B handoff uses,
  reruns the contract's required checks independently, repairs inside the
  existing budget, and finishes with a Proof Receipt (AR-230). A harness that
  cannot authenticate is refused as a provider failure; it is never counted as
  a pass.
- **Portable intelligence and a trust boundary.** Evidence-anchored cross-task
  memory inside the existing run state, metadata-first external skills with
  digest-pinned human approvals and a load-time instruction trust scan, and
  rendered (browser) acceptance for UI tasks through the real AR-222 capture
  pipeline (AR-231).
- **The 2.3C-R closure.** S4B permitted scope is checked against the handoff's
  own plan before a worker runs; an authorization refusal is resolved only by a
  recorded, identity-bound human decision that verifies the reconciled contract
  covers everything the attempt needs; the design workflow's capture events can
  use the engine's own Chromium pipeline with byte-for-byte re-production
  verification; and the original generative-UI acceptance run completed through
  S5 with its review in a fresh isolated external session. See
  [CHANGELOG.md](CHANGELOG.md).

Verification for this release: the complete release gate is green on the
tagged commit — engine core 585/585, Decision Runtime 510/510, all mutation
suites caught every seeded fault, the AR-225/AR-230/AR-23C suites, the AR-220/
AR-221/AR-222 design suites plus their mutation and adversarial runs, release
tests 97/97, distribution lifecycle 55/55, runtime-bundle checks 21/21, the
release benchmark subset 89/89, and wheel installation 14/14. All twelve gate
checks executed with nothing skipped, and the seven published artifacts are
verified against the release manifest. The wheel, runtime bundle, descriptor,
release notes and checksums build reproducibly from the tagged source commit.

What this release refuses to claim: identical to 2.2 — no bug-free code, no
certified correctness, no full sandbox, and no native macOS/Linux verification
(see [docs/HOSTS-AND-LIMITS.md](docs/HOSTS-AND-LIMITS.md) for the platform
matrix and the reproducible verification procedure), plus the explicitly
recorded 2.3C-R limitations (project-level Proof Pass TEST wiring; the design
capture bridge requires a working browser and reproduces only what the
environment reproduces). The original generative-UI acceptance run closed its
review stage, but its project acceptance remains PARTIAL at the human G3
boundary: two requirements wait on engine TEST records the current lifecycle
cannot re-record, and the gate remains the human's to close. Worker adapters
beyond the invoking session are declared here rather than verified: executable
discovery is proven, and live execution requires a host that is installed and
authenticated; the full matrix is in
[docs/HOSTS-AND-LIMITS.md](docs/HOSTS-AND-LIMITS.md).

# Ariadne 2.2.0

Ariadne 2.2.0 is the stable release of Ariadne 2.2 — Proof & Grounding,
promoted unchanged in behavior from the 2.2.0rc1 candidate after remote
verification of the candidate artifacts. Install from the immutable
stable wheel below, run `python -m ariadne doctor`, and verify work with
`ariadne verify` from the installed release.

Three releases tell the story of this engine:

```text
2.0
Execution Intelligence

2.1
Native bounded Decision Runtime

2.2
Grounding + independent proof
```

What 2.2 establishes as product surface: Grounded Design Intelligence
with real design and reference acquisition, the Design Specificity
Grammar with anti-unexamined-default reasoning, content before layout
with concept exploration ahead of convergence, project identity
precedence with Minimal Creative Interruption, rendered independent
critique with bounded refinement, the Proof Pass with its
Claim-Evidence Gap, requirement-level verification across PROVEN,
PARTIAL, UNPROVEN, FAILED, CONTRADICTED and NEEDS_HUMAN, selective
evidence invalidation with re-verification, Proof Receipts carrying
proof history and comparison, Verified Intelligence evaluation and
promotion, the CLI with its stable Python API and MCP, plus a thin
ChatGPT-facing integration contract.

What this release refuses to claim: bug-free code, certified
correctness, universal 100% accuracy, or a full sandbox. A receipt
records what was evaluated against which requirements using which
evidence, and nothing beyond that.

Measured runtime truth, scoped to the reviewed reference runtime rather
than to models in general: REVIEW_ESCALATION is ACTIVE at accuracy 1.000
with ECE 0.053; ROUTE_FAMILY is ACTIVE at accuracy 1.000 with ECE 0.031;
FAILURE_CLASSIFICATION remains EVALUATED at accuracy 0.314;
EVIDENCE_RELEVANCE remains EVALUATED at accuracy 0.339. For every
promoted profile, authorization_effect stays none: promotion opens
decision eligibility and never action authority.

The candidate notes follow below.

# Ariadne 2.2.0rc1

Ariadne 2.2.0rc1 is the release candidate for Ariadne 2.2 — Proof and
Grounding. It turns the completed 2.2 engine into a coherent public
product: Proof Pass verification, Proof Receipts with history and
comparison, a stable CLI, Python API and MCP surface, an agent-neutral
worker handoff, CI integration, and the design workflow with its
Specificity Grammar intact.

Workers produce. Ariadne determines what is actually proven. A receipt
states what was evaluated against which requirements using which evidence;
it never claims bug-free, perfect or guaranteed. Install from the
immutable candidate wheel below, run `python -m ariadne doctor`, and use
`ariadne verify` from the packaged install. The stage packets are written
so that a first-time-user can follow them on Windows, macOS and Linux,
and comprehension guidance with the Codex skill location is documented in
`INSTALL.md` and `QUICKSTART.md`.

The 2.1.0 notes follow below.

# Ariadne 2.1.0

Ariadne 2.1.0 ships Ariadne's native bounded Decision Runtime: an on-device inference
engine that answers Ariadne's own Decision Plane questions, isolated in a sidecar
process. It is a feature release on top of 2.0, and every 2.0 behaviour is preserved.

The 2.0 notes follow below.

Install from the GitHub release artifacts. PyPI publication stays deferred because the
`ariadne` distribution name belongs to an unrelated GraphQL server; this release is
delivered as an immutable wheel and runtime bundle.

## The Decision Runtime, in one paragraph

When a requirement needs a bounded judgement, Ariadne now has somewhere local to ask. The
runtime answers one projected state and many independent questions in a single inference,
over closed answer spaces the question declared, and it refuses rather than guesses. It
observes before it influences: the authoritative answer is decided, judged and recorded
first, and the runtime's prediction is stored beside it as evidence that provably could
not have changed it. A probability is only labelled calibrated when a measured profile
matches the decision definition, question version, question schema, runtime identity,
implementation, concrete model revision and risk class exactly. Promotion to an
authoritative role is scoped, ordered and reversible. The default posture is shadow, and
nothing is promoted by default.

## What is genuinely new in 2.1

- **A native bounded engine.** A reference implementation, pure standard library, with
  weights derived from Ariadne's own declared decision vocabularies. No model download,
  no network, no training, no third-party runtime component and no ML dependency. It is
  installed as a data directory, so a runtime can be replaced without replacing a
  program.
- **A sidecar isolation boundary.** The engine runs in a separate process speaking a
  four-method JSON-lines protocol, so a wedged or crashing runtime cannot take an Ariadne
  process with it. Its stderr is drained continuously, its timeouts are real deadlines,
  and closing a session is final.
- **A real abstention.** Four structured reasons - `NO_LOCAL_MODEL`,
  `BELOW_MIN_CONFIDENCE`, `UNSUPPORTED_PRIMITIVE`, `ANSWER_SPACE_MISMATCH` - and **no
  default confidence threshold anywhere**. Thresholds are supplied only where a
  `PROVEN` calibration profile matches the decision definition, question schema and
  wording, question version, runtime, implementation, concrete model revision and risk
  class. With no such profile, nothing is invented and the answer stands ungated.
- **Calibration as a measured claim.** `PROVEN` requires a dataset at or above the
  floor; a profile speaks only for the risk classes it declares; a moving alias satisfies
  nothing; and the runtime cannot declare its own probabilities calibrated.
- **Abstention wired into the real path.** `decisions.batch.evaluate` resolves the
  effective policy from the run's own calibration state and sends it with the request,
  which is what makes `BELOW_MIN_CONFIDENCE` reachable in production rather than only in
  a unit test. A caller may state a stricter threshold and may never state a looser one.
  The refusal keeps the answer, probability, threshold and profile it was judged on, and
  enters the existing escalation ladder with no new ladder.
- **Shadow mode with a check, not a promise.** Shadow records are structurally incapable
  of carrying an execution effect, an isolation check surfaces a record that claims
  otherwise, and ground truth must name its source before it is stored.
- **Scoped, ordered, reversible adoption.** `UNTESTED -> SHADOW -> EVALUATED -> ELIGIBLE
  -> ACTIVE`, with every transition requiring a reason, an evaluation identity and a
  calibration profile, and with scope (risk class, reversibility, verification
  availability, languages) checked per call rather than trusted from a record.
- **Identity-bound metrics.** Evaluation metrics are only compared across runs whose
  experiment identity matches exactly. Otherwise the gate refuses rather than printing a
  delta across two different experiments.
- **One canonical runtime identity.** Ariadne records `ariadne-decision-runtime` as the
  canonical Decision Runtime provenance identity: the value that appears in a decision
  record and that a calibration profile must match. Historical values such as
  `local_bounded` and `local-bounded-runtime` are normalised to it *only* when read in
  that provenance or calibration context, so project state written during 2.1
  development keeps working without being rewritten. Their original meanings are
  unchanged and are not aliases of each other: `local_bounded` remains the runtime-kind
  enum alongside `external_bounded`, and `local-bounded-runtime` remains the provider
  registry identifier. Normalisation reconciles names in one context and nothing else: a
  different implementation, model revision, decision definition or risk class still
  refuses to match.
- **`ariadne doctor` speaks about the Decision Runtime.** It reports capability,
  installation, manifest integrity, version, the concrete model revision, device, and one
  bounded smoke question, all in-process and in about a tenth of a millisecond. An absent
  runtime is reported as optional and never makes the product unhealthy; a runtime that
  is installed and genuinely not working is named precisely, without a traceback.
  Calibration is reported separately, so a healthy runtime with no measured profile reads
  as *healthy and ungated* rather than *calibrated*, and a readable manifest with no
  pinned digests reads as *undescribed* rather than *verified*.

## What 2.1 does not do

Stated plainly, because a release note that oversells is worse than none.

- The reference engine is **rule-derived, not trained**. It is strong on enumerated
  structure and weak on prose, and it says so in its own docstrings.
- The installed runtime's probabilities are **uncalibrated**. No profile ships with it,
  so on a fresh installation no threshold applies and every answer is answered.
- **Nothing is promoted to `ACTIVE` by default.** Shadow is the shipped posture.
- `MultiSelectDecision` is **deliberately unsupported** and takes the normal fallback
  and escalation path.
- Abstention is a **policy threshold, not truth detection**. Ariadne does not know when
  a bounded decision is wrong. It knows when a measured profile says the evidence is
  too weak for this decision, this question and this exact model revision.

## No calibration profile ships by default

A threshold only exists when measurement has earned one, and Ariadne has not measured
the reference engine's probabilities, so a fresh install answers every bounded question
ungated. Confidence-gated abstention activates the moment an operator evaluates a
question family and marks the resulting profile proven - not before, and never by
default.

## Verification

    scripts/test-decision-runtime.py            510 functional checks
    scripts/test-decision-runtime-mutations.py  38/38 protections load-bearing
    scripts/test-engine-core.py                 578/578, unchanged from 2.0
    scripts/test-decision-mutations.py          9/9, unchanged from 2.0
    scripts/test-release.py                     97/97
    scripts/test-distribution.py                55/55
    benchmarks --release                        79/79, 0 fail, 0 error

All of these run from `scripts/release-check.py`. Through 2.0 the gate could be declared
green on a tree whose engine had never been executed.

An adversarial review against twelve attack classes found two critical and seven high
defects, all of which passed the functional suite: a timeout that was not a deadline, an
undrained stderr pipe, a profile retirement that never reached the state, a
self-declared confidence kind forwarded verbatim, a latched model revision, an
evaluation gate that passed when a candidate stopped reporting a metric, a comparison of
reports that carried no identity, a calibration measured on LOW risk relabelling a
PROTECTED decision, an unguarded manifest path, and a second moving-alias list. All are
fixed, and each has a check that fails against the pre-fix behaviour.

A later pass added the `doctor` integration and then audited it, which surfaced four
more: the doctor could not reach the installed engine, reaching it wrote bytecode into an
installation that is immutable by contract, it launched a sidecar on every invocation,
and its manifest check validated nothing. The release-candidate pass then hardened the
document resolver a release gate resolves names with, which had been first-match-wins
with no containment check.

## Real-world evaluation

The Decision Runtime was run in shadow mode over a real project before this release, in
shadow throughout, through the four real integration entry points. Nineteen real bounded
decisions across all four decision families: no authority leaked, nothing crashed, no
shadow record carried an execution effect, and every probability stayed a provider
probability.

Two findings from it are worth stating plainly. The failure classifier returned the same
answer at the same confidence for ten genuinely different real failures, which is its
documented weakness with prose meeting it in practice; and no reviewed ground truth
exists for any of the run, so **no accuracy figure is claimed and no calibration profile
was created**. The full record is in the 2.1 real-world evaluation report.

## Migration

Additive. A 2.0 caller with no runtime configured produces a byte-identical result plus
one extra inert key, `shadow`, which always reports `execution_effect: "none"`. There is
no new required argument anywhere, no migration step, and no `--decision-provider` flag
to configure, because there is no provider choice to make: Ariadne finds a Decision
Runtime or it does not.

---

# Ariadne 2.0.0

Ariadne 2.0.0 is the first stable release of the v2 execution engine. It turns
the runtime into an executable orchestration core with recorded evidence, and it
adds bounded Decision Intelligence as a normal way to answer closed questions
without calling a generative model.

Install from the GitHub release artifacts. PyPI publication stays deferred
because the `ariadne` distribution name belongs to an unrelated GraphQL server;
this release is delivered as an immutable wheel and runtime bundle.

## Highlights

### Adaptive execution

A task is characterised before work begins, and context, routing and recovery
are traced decisions with explicit policies and recorded inputs. Each stage
transports only the sources it declared, and the decision layer may omit a
source only when the transport marked it removable.

### Decision Intelligence

The Decision Plane classifies every unresolved requirement as deterministic,
bounded, generative, human or unresolved. Deterministic facts are answered by
code first. Bounded questions use a declared option set and a minimal state
projection, are batched with independent siblings, and are cached only against a
concrete provider model version. Ambiguity escalates instead of resolving into a
confident guess, and a protected action is refused under every confidence.

### Verification hardening

Execution identity, provider observation and measured usage are separate
records. A verification binds its revision and its evidence level, stale
evidence cannot close a gate, and capability evidence advances only from
`DECLARED` through `OBSERVED` and `EXERCISED` to `VERIFIED`. Review independence
is enforced at the engine level, so an implementer cannot certify their own work.

### Design Intelligence

Design provenance is recorded rather than described: requirements, reference
findings, component candidates, an approved direction, rendered evidence with
capture parameters, an independent critique and bounded refinements. Source
inspection cannot close a rendered-quality requirement.

### Context economics

Task-level usage, context attribution and verified-completion cost are derived
from records, and unknown values stay unknown. Byte or turn reductions are never
presented as a quality or cost saving, because no live provider comparison was
executed.

### Standalone API

A versioned, provider-neutral consumer contract and a stability-classified
Python surface let another application drive the engine. The contract is
verified against Ariadne's own side with deterministic fixtures; it is
contract-verified, not a live editor integration.

### Migration and release safety

`ariadne migrate --dry-run` inventories a v1-era run and states its plan without
writing. `ariadne migrate --apply` is additive, preserves the original bytes and
creates no approval, review, validation or capability record. The release gate
refuses to call a build ready while a version surface, an artifact hash, a
migration rule or an experimental default disagrees with what the release claims.

## Compatibility and breaking notes

- A run state written before the engine contract marker is refused until it is
  migrated explicitly. Read-only inspection of project documents and legacy
  ledgers continues to work.
- Fresh installs register the managed skill under `~/.agents/skills/ariadne`;
  an earlier Ariadne-managed skill under a legacy Codex path is reused in place.
- The Python distribution and import name is still `ariadne`, shared on paper
  with the unrelated GraphQL project. The two cannot share one Python
  environment.
- No new environment variable is required, and the declared exit codes are
  unchanged: `0` success, `1` stopped or refused, `2` paused or needs-human.

## Migration

The migration path is explicit and reversible where it can be honest. It is
described in full in `MIGRATING-v1-to-v2.md`:

```bash
python -m ariadne migrate --dry-run --project <project>
python -m ariadne migrate --apply --project <project>
python -m ariadne migrate --rollback --project <project>
```

Rollback restores the preserved bytes while the migrated state is unchanged, and
refuses after further v2 work instead of discarding records.

## Experimental features

Seven behavior-sensitive settings from the harness-economics work remain
experimental and off (or at their legacy default) until a measured
quality comparison exists: `prompt_profile`, `tool_loading`, `compaction`,
`context_reduction`, `history_format`, `routing_economics` and `packet_order`.
The evidence-preserving `output_externalization` default is unchanged. The
release gate fails if any of these defaults moves. Details are in
`docs/v2/AR-205/09-EXPERIMENTAL-FEATURES.md`.

## Known limitations

- No live decision provider or model-quality comparison was executed, so no
  calibration, threshold or provider-quality claim is made. Structural counters
  are not money.
- The Jev-shaped decision-provider boundary is present but unexercised. It is an
  example of a possible provider, not a dependency or an identity.
- Boreal compatibility was inspected read-only and is contract-verified only;
  no live Boreal runtime verification was performed.
- Ariadne does not sandbox the operating system, does not cryptographically
  attest local run-state files, and cannot prove an observation a provider never
  reported.
- Prompt injection from external text remains possible inside a model's own
  authority; the engine limits the blast radius rather than eliminating it.
- Release artifacts are authenticated by digest and by an embedded manifest, not
  by a maintainer signing key.
- Migration rollback is unavailable once a migrated run contains v2-only work;
  the preserved pre-migration bytes remain for manual recovery.
- Artifact signing is not implemented. Clean-install verification was performed
  on Windows; macOS and Linux share the same Python entry point but were not
  executed in this release run.

## Platforms and installation

Install with `python -m pip install --user` and the release wheel URL, then run
`python -m ariadne doctor`. The launcher is a single dependency-free Python
entry point used on Windows, macOS and Linux, and the installed runtime stays
offline. The stage packets are written so that a first-time-user can follow them,
and the platform names, comprehension guidance and Codex skill location are
documented in `INSTALL.md` and `QUICKSTART.md`.

## Evidence limits

This release was verified with deterministic offline tests: the repository
contract, engine-core checks, the full benchmark, the release suite, a clean
wheel installation, and the migration and decision-mutation checks. It makes no
claim about model output quality, provider equivalence, sandboxing or live
integration with any consumer application. See `TRUST.md` for the exact
boundaries.
