# CHANGELOG

How this system has changed, and why.

**Every retrospective that changes an Ariadne file logs it here.** A retrospective that changes nothing was not a retrospective ([WORKFLOW.md](docs/policies/WORKFLOW.md) S6).

**Name the cause, not just the change.** "Added a check for X" is useless in six months. "Added a check for X because a font licence was discovered at S5 and cost a day" tells you whether the rule still earns its place.

Write the lesson, not the client ([PRIVACY-POLICY.md](docs/policies/PRIVACY-POLICY.md)).

---
## 2.5.0 - 2026-12-28 - LOCAL CANDIDATE, NOT PUBLISHED

Six faults found by running the downloaded 2.4.0 product, and four more found by
a with/without comparison on a design brief.

**Fixed.**
- The installed runtime carries its policies where it reads them, and the
  installed launcher forwards the runtime commands it does not own (see 2.4.1).
- Plain requests are typed by the agent with `--intent`; the word rules are the
  fallback. Cause: a fix request read as a feature skipped root-cause work.
- A project with no git commit is told so before work starts; a refused return
  says why and how to continue.
- Design documents with bold marks or wrapped lines no longer stop the build
  step. Cause: approved text was cleaned and then searched in the raw file.
- `record-revision` re-records a deliberately changed document, and a hand edit
  to the creative records stops the work, including worker validation. Cause: a
  builder rewrote a file fingerprint by hand and was reported as validated. The
  seal lives in the run folder; it is not tamper-proof against someone who edits
  that too.
- Design job sheets carry the worker's privacy rules and a short view of the
  records instead of raw bookkeeping. The build sheet adds two finish checks at
  390 and 1440.
- A job sheet handed out before an upgrade stays usable. Cause: the sheet
  recorded fingerprints of Ariadne's own rule files, so any release that edited
  one marked earlier sheets as damaged and stopped the project.
- Found by the release review: some questions and publish wishes were given
  permission to change files; `record-revision` could carry a changed signature
  moment and re-record other documents; `status` called a hand-edited record
  ready; `python -m ariadne --help-all` did not exist.
- A design thesis was recorded as its first line only, so a change to a wrapped
  line, or to a thesis under the template's guidance, went unnoticed. A wrapped
  signature moment recorded by 2.4.0 could not be re-recorded at all.
- Running a deploy or wipe script ("run the wipe script") was read as a check.
  It now asks first.
- Found by a second review: a broken thing mentioned in another part of a
  sentence could switch off the publish and wipe stops (narrowed, not closed); publish wishes "in production" or
  "sent to users" were not stopped; the Codex skill description file could not
  be read because of an unescaped quote; the host notes and guides claimed live
  checks and removed features.
- The release files come out the same whatever line endings the checkout has.
  Cause: two builds of one commit gave different checksums, and a Windows-made
  checksum list cannot be checked with `sha256sum -c` on Mac or Linux.
- The bundled capability list was rechecked on 2026-12-25.

**Taken out again.** An attempt to let "fix the publish button" through without
asking also let real wipe requests through ("do it" on a second line after a
wipe script), and a related change did the same for "a script which wipes the
database". The attempt is gone and the second change is narrowed. A last review
found that the new "how about", run-a-script and "published at" rules could each
drop an older stop; they now only add stops. Compared on 320,000 written and
generated requests, no stop from before those changes is missing now. The price:
"fix the publish button" asks first.

**Known and not fixed.** Older gaps remain: some requests to wipe or send are
still let through. The release notes list them.

**Removed.** The bounded Decision Runtime and decision records: the `decide`,
`decision-trace` and `decision-runtime` commands, and the decision functions of
the Python API, including `create_decision_batch`, `record_decision` and
`inspect_decision`. A 2.4 run state that holds decision records still opens and
still reports them. Also removed: the verified-intelligence and design-specificity
packages and the internal design notes.

**Changed.**
- `--help` shows the commands most people need; `--help-all` lists every command.
- A task that changes nothing on screen gets a much shorter job sheet.
- A declared `--intent` decides the kind of work, never the permission. A wish to
  delete everything, to publish or to send stops for the person.
- `python scripts/checks.py` is the everyday check; `--full` runs everything.
- The skill file and README are shorter; the README says what Ariadne is for and
  makes no claim that it improves design.

## 2.4.1 - 2026-12-24 - UNPUBLISHED CANDIDATE

Fixes the installed 2.4.0 product without adding a dependency or changing the
workflow surface.

- **The installed runtime now carries canonical policies where the runtime
  reads them.** 2.4.0 packed policies at the bundle root while stage transport
  read `docs/policies/...`, leaving S2, S3, S4B and T1 commands without their
  required policy files. Every canonical policy now ships under
  `docs/policies/`; root `ROUTER.md` and `WORKFLOW.md` stay as compatibility
  copies for the shipped 2.4.0 launcher.
- **The installed launcher now forwards runtime commands it does not own.**
  `python -m ariadne migrate`, `verify` and other controller commands now reach
  the active runtime controller instead of failing at the launcher.
- **`restart-direction` now preserves motion and asset policies.** It compared
  bare file names with repo-relative manifest paths, so the linked S3 retry
  silently omitted `DESIGN-MOTION.md` and `DESIGN-ASSETS.md`.
- **The Claude reasoner skill names the real policy paths.** Its Locate and
  verify step now checks `docs/policies/ROUTER.md` and
  `docs/policies/WORKFLOW.md`.
- **Documentation and tests.** Migration commands in the guide now use
  `python -m ariadne migrate`; a new installed-product test proves a bounded
  task reaches an ACCEPTED proof receipt, a lying return is refused, every
  creative stage S1-S5 prepares, restart-direction keeps motion and assets, and
  documented commands and flags exist in the installed product.

---
## 2.4.0 - 2026-11-12 - PUBLIC RELEASE

Ariadne 2.4.0 promotes the fully verified 2.4.0 candidate to the stable release.
No feature was added and no behavior changed during qualification: the release
commit differs from the candidate in version metadata, release documents, and
two release-engineering corrections. The gate now runs the 2.4 suites and
mutation harnesses themselves, and the release builder normalises checkout line
endings before hashing and packing, so an LF tree and a CRLF Windows checkout
produce byte-for-byte identical artifacts.

What the release contains:

- **Execution reliability.** Linked review corrections with fresh validation and
  a new independent review, durable recovery that refuses to guess, revision
  fingerprints, and qualified CLI adapters (2.4A/2.4A-R).
- **Intelligence and efficiency.** Versioned measurement with per-field
  provenance, an evidence registry with human-only promotion, shadow routing,
  context reduction, continuation compaction and skill telemetry (2.4B).
- **Design verification.** Declared viewport matrices, real Chromium capture,
  interaction assertions, deterministic accessibility checks, honest pixel
  comparison and independent rendered review (2.4C).
- **Creative proof.** Proof schema 2 binds the current S5 review, reviewer
  execution, independence, reviewed revision and evidence digest; stale,
  failed, substituted or non-independent reviews are refused; G3 remains human
  (2.4C).
- **Host integration.** `ariadne-host-1` exposes one read-only projection through
  CLI, API, MCP and consumer protocol 2, with durable event cursors and protocol
  1 compatibility (2.4C).

Qualification on the release commit: engine core 586/586; full benchmark 346
pass, 0 fail, 0 error, 5 observed, 2 skip; release benchmark 97/97; release
tests 99/99; 2.4A reliability 21/21; 2.4A adapters 2/6 with four declared live
opt-in skips; 2.4B 27/27; 2.4C 33/33; rendered critique 92/92; distribution
55/55; wheel installation 14/14; the 2.4A, 2.4B and 2.4C mutation harnesses
killed every valid mutant; repository checks pass. The gate now runs those
suites and mutation harnesses rather than only the pre-2.4 engine suites.
Artifacts build identically from a clean LF tree and a clean CRLF checkout.

Qualification also found and closed one upgrade regression: a second `verify`
on a run that already carried an active contract named a producer string as the
retired contract's successor, so the operation failed on a project written by
2.3. The next contract is now created first and named as the successor, and a
release test covers that path.

Known limits are unchanged from the candidate: adaptive routing is shadow-only
and no model ranking, token saving or cost reduction is claimed; static checks
do not establish WCAG conformance; the host contract is fixture-qualified, not
Juno integration; macOS and Linux were not natively executed; local run state
is not cryptographically attested; human approvals remain explicit and no
general-purpose OS sandbox is claimed.

---
## 2.4.0rc1 - 2026-11-12 - PHASE C DESIGN VERIFICATION & INTEGRATION (NOT PUBLISHED)

**Close the evidence gaps; do not widen the feature surface.** 2.4C qualifies
the 2.4B intelligence changes with a bounded live comparison, makes rendered
design verification real and revisable, binds the independent S5 review into the
creative Proof Receipt, and exposes one stable read-only host contract.

What changed:

- **Live intelligence qualification.** A bounded evaluation runs the same six
  workloads through Command Code and OpenCode, records observed versions and
  identities, validation, repairs, proof and context bytes, and reports
  `UNKNOWN` where no provider supplied usage. It does not rank models from one
  run and does not promote a route.
- **Command Code headless repair.** Command Code 1.88.5 withholds edit tools from
  headless runs unless they are enabled explicitly; the preset now passes
  `--tools-all`. The engine's independent validation and scope check remain the
  boundary.
- **Declared viewport matrices and responsive verification.** A project can
  declare narrow/mobile/tablet/desktop/wide viewports and a supported range. The
  engine refuses an incomplete responsive claim, records the matrix in the
  capture plan, and never lets one viewport answer a query for another.
- **Rendered accessibility checks.** Computed text/background contrast, visible
  focus, target size, accessible names, dialog focus containment, form-error
  association and reduced motion are measured per capture. The report names what
  it did not establish; a passing audit is not WCAG conformance.
- **Interaction assertions and visual regression.** Capture targets can declare
  deterministic post-interaction assertions; a failure is recorded, not skipped.
  A dependency-free PNG comparator measures changed pixels, ratio and bounding
  box; a changed render requires review and never yields a quality score.
- **Qualitative design review without fake precision.** A rendered critique can
  record factual failures, bounded subjective recommendations, screens reviewed
  and a "technically correct but visually weak" note. No numeric taste score is
  accepted.
- **Creative proof binding.** Proof Receipt schema 2 binds the current S5 packet,
  reviewer execution, independence level, reviewed revision, judgement digest
  and correction lineage. A stale, failed, substituted or non-independent review
  is refused. G3 remains a human decision.
- **Stable host contract.** `ariadne-host-1` exposes task, execution,
  verification, recovery, authority and resource state through CLI, API and MCP,
  with resumable durable events and a read-only authority boundary. Protocol 2
  accepts protocol 1.
- **Real rendered qualification.** A disposable surface produced 15 deterministic
  defects before correction, 0 after, with fresh interaction/accessibility
  evidence, a visual comparison and an independent rendered review.
- **Qualification report.** Recorded in the 2.4C qualification report.

No dependency, paid API, tag, push or publication was added. Version metadata
remains `2.4.0rc1`; publication is a separate human decision.

---
## 2.4.0rc1 - 2026-11-11 - PHASE B INTELLIGENCE & EFFICIENCY (NOT PUBLISHED)

**Measure what the task actually consumed, then spend only what it earns.**
2.4B adds an evidence loop around the existing deterministic engine. It does not
add a second router, a second verification path or a new agent framework.

What changed:

- **A versioned measurement record per task attempt.** Every field carries
  `OBSERVED`, `REPORTED`, `DECLARED` or `UNKNOWN` provenance. An updated record
  supersedes the earlier row rather than rewriting it. A completed attempt is
  never counted as accepted without the recorded human decision, and an
  unreported token count is never rendered as zero.
- **An evidence-backed model registry** (`model_evidence.py`) with declared,
  directly observed, production-qualified, benchmark-qualified, unavailable and
  stale levels. Sample size, freshness, measurement period and evidence
  references are explicit. A declaration cannot qualify a capability, an
  unobserved provider/model identity cannot qualify one, and a small sample
  cannot produce a model ranking.
- **Shadow routing advice and a narrow fallback.** The existing router keeps
  control. Evidence can advise an alternative when a baseline is degraded or
  unavailable; it cannot reorder adapters without `model_routing=apply_qualified`,
  a benchmark-qualified record, at least eight samples, and a recorded human
  promotion. Independent review excludes the implementer regardless of evidence.
- **Revision-bound context decisions and measured bytes.** A context decision now
  records the revision and packet digest it describes; a stale decision is
  refused. `context_reduction=adaptive` omits an unchanged optional scope file
  that the request does not name while keeping it readable in place; the task
  contract, request, mandatory methods and required policy are never omitted.
- **Structured continuation.** A new projection preserves the objective, scope,
  validated revision, modified files, lifecycle, validation rows, latest
  failures, unresolved review findings, human decisions and evidence references.
  It refuses a different revision and states that it is not an authorization.
- **Skill intelligence and proposals.** Per-skill selection, invocation,
  completion and association are reported separately. Recurring unmet or unused
  methods produce a recorded proposal with evidence, risk and validation
  procedure; automatic registry rewrite is refused by construction.
- **One read-only report through CLI, API and MCP.** `intelligence` exposes the
  same measurement, routing, context and skill view through all three surfaces;
  MCP remains unable to mint authority.
- **A reproducible evaluation suite.** `benchmarks/workloads/2.4b-intelligence.json`
  defines 28 bounded workloads (27 deterministic, 1 live), and
  `scripts/evaluate-intelligence.py` runs them, compares shared cases against a
  baseline worktree, and measures a real context before/after.

Measured in this pass:

- context packet **63,812 → 35,591 bytes** on an identical six-file fixture
  (**−28,221 bytes, −44.2%**), with the contract and mandatory methods retained;
  this is a deterministic file-size measurement, not a token or billing claim;
- full benchmark **346 pass, 0 fail, 0 error, 5 observed, 2 skip** (baseline at
  the same SHA: 338/0/0/5/2; the eight new cases are additional, not converted);
- release subset **97/97**, engine core **586/586**, 2.4A reliability **21/21**,
  2.3B/2.3C/2.3D green, release **98/98**, distribution **55/55**, wheel install
  **14/14**, repository checks **PASS**;
- 2.4B suite **27/27**; 2.4B mutation suite **12/12 valid, 12/12 killed**, with
  digest-verified restoration;
- two bounded live tasks (Command Code 1.88.5 and OpenCode v2.2.5) both
  validated with `VP-0001` ACCEPTED. No token or cost figure was supplied, so
  provider efficiency remains `UNKNOWN`.

What 2.4B deliberately does **not** claim: that a model is better than another,
that context bytes equal provider tokens, that a skill was useful because a task
passed, or that model routing improved a live outcome. The routing path is
implemented and measured in shadow; a live efficiency gain requires the
promotion procedure recorded in the 2.4 model-routing evaluation.

---
## 2.4.0rc1 — 2026-11-11 · PHASE A RELEASE CANDIDATE (NOT PUBLISHED)

**Execution reliability.** 2.4A is not a new intelligence feature. It closes the
places where a real task could reach a corrected revision and then lose the
evidence, the review, or the recovery path. The central lesson: a lifecycle that
can only move forward cannot repair real work, and a recovery path that guesses
is worse than one that stops.

What changed:

- **Review-directed correction is a first-class linked attempt (T1 and S4B).**
  A failed review of the current validated attempt can now prepare a correction
  that names its parent attempt, the authorizing review, the finding it must
  address, and its own budget. The correction starts with an empty validation
  record, executes the actual change, receives a fresh revision-bound engine
  validation, and requires a new independent review. The previous review is
  preserved in history and retired from the current gate slot; the previous
  attempt, return and validation bytes are never overwritten. The S4B/S5 path
  gained the same transition (`S5 -> S4B`), a review-finding retry context, and a
  bounded correction count, so a corrected creative revision can revalidate and
  be reviewed again before G3.
- **Evidence freshness is enforced at every gate.** A T1 validation now carries
  an implementation fingerprint as well as its own digest. Review ingestion,
  Proof Pass and human acceptance refuse a validation that no longer describes
  the live tree. A review is bound to the attempt and the validation digest it
  saw; a proof receipt is bound to the attempt, review and validation; a stale
  receipt or a receipt id absent from the durable receipt store cannot be used
  to accept work. A failed correction never falls back to an earlier pass.
- **Interrupted execution recovers from durable evidence.** Task operations
  (launch, execute, collect/ingest return, validate, persist evidence, review,
  repair, proof, accept) are recorded before their side effects. A recorded
  validation can be finalized without rerunning the checks; a return already on
  disk can be reconciled without duplicating the attempt; a lock whose owning
  process is gone is broken safely; a partial contract preparation is preserved
  as an orphan and the correction is prepared afresh. `task-recover` reports the
  last durable state, interrupted operation, last verified revision, safe
  continuation and the human action still needed. Repeated resume is idempotent.
- **A real timeout now kills the harness's process tree.** A CLI worker's child
  process could previously survive the timeout and edit the repository after
  Ariadne had recorded the attempt as lost. The timeout path now terminates the
  process group/tree before the failure is recorded, and the adapter
  conformance suite proves it with a child-process marker.
- **Shared adapter conformance and live qualification.** `adapter-conformance`
  separates structural declarations from observed checks across discovery,
  version, authentication, argument compatibility, working directory, prompt
  delivery, edit permission, structured return, cancellation, timeout, nonzero
  exit, interrupted-session recovery, scope enforcement and independent
  validation. Command Code (DeepSeek V4.1 Flash), OpenCode (DeepSeek V4.1 Flash)
  and Codex (GPT-6.1 Terra) each completed a real isolated task live; each
  changed only the permitted file, passed Ariadne's independent validation and
  produced a Proof Receipt. A live Command Code timeout was classified honestly
  and recovered into a second, validated attempt.
- **Observability is the durable record, not a progress message.**
  `task-status --json` now reports the selected worker and why, the active
  attempt and operation, validation freshness, review findings and blockers,
  corrective counts, current revision, next action, human-gate status and the
  recovery view. The same derivation is exposed through the Python API and a
  read-only MCP `task_status` tool.

Verified by the focused suite `scripts/test-ar24a.py` (21/21), the new
17-mutation lifecycle harness (`17/17` valid mutants killed, no survivors), the
two new acceptance regressions, the adapter conformance suite (structural), the
new benchmark case `lifecycle.s4b-review-correction`, the existing engine core
and 2.3 suites, and the full deterministic benchmark: **338 pass, 0 fail, 0
error, 5 observed, 2 skip**. The seven cases that were red in the 2.4A baseline
were closed at their causes: the missing validation template, the gitignored
run-record dependency, five stale root-document paths, and the S3 conditional
source that silently delivered nothing after the documentation move. A clean
v2.3.0 worktree at `853d827` reproduced all seven before the correction.

The creative S4B/S5 correction path was then exercised with live external
workers, not only the deterministic benchmark: Command Code 1.88.5 (DeepSeek
V4.1 Flash) implemented and corrected the disposable project; an independent
OpenCode 2.2.5 / GitHub Copilot session found a real input-validation defect
and a material-depth issue; the linked correction was freshly validated; a new
independent session passed the corrected revision; and the engine issued an
ACCEPTED `VP-0001` receipt bound to the corrected validation. No G3 was
recorded and acceptance correctly refused at the human gate. The detailed
evidence and the remaining boundaries are recorded in the 2.4 release-hardening report.

Known limits recorded rather than hidden: the creative S5 gate is the G3
approval plus the passed review, and `verify` does not bind the S5 review into
the VP receipt; Codex and OpenAI direct were quota-blocked during the live
review; Claude Code remains declared/unauthenticated here; Cursor is absent;
macOS and Linux were not executed; `python -m pytest` validation depends on the
ambient interpreter; and local run-state files are still not cryptographically
attested.

---
## 2.3.0 — 2026-10-16 · PUBLIC RELEASE

Ariadne now takes the task as it arrives. A request no longer has to be a
project: the engine interprets it, discovers the real state of the work, and
either opens a bounded task pipeline or the creative project pipeline — then
carries the task through execution, validation and proof instead of stopping
at a prepared packet.

What a user can see:

- **Universal entry.** `$ariadne` reads the request in ordinary language,
  discovers what exists, and routes to a bounded task or a creative project,
  selecting the native skills the work needs (AR-225).
- **End-to-end execution.** `ariadne.py task-run` selects a worker adapter
  from measured facts, ingests the structured return through the strict
  handoff path, reruns the contract's checks independently, repairs inside
  budget, and closes with a Proof Receipt (AR-230).
- **Portable intelligence with a boundary.** Evidence-anchored memory inside
  the run state, metadata-first external skills with digest-pinned human
  approvals and a load-time instruction scan, and rendered acceptance for T1
  UI tasks through the real browser pipeline (AR-231).
- **The closure pass.** S4B scope is checked against the plan before a worker
  runs, an authorization refusal is resolvable only by a recorded human
  decision, and the design workflow's captures can use the engine's own
  Chromium pipeline with byte-for-byte re-production verification (2.3C-R).

Verified by the complete release gate on the tagged commit: twelve gate
checks, none skipped; engine core 585/585; Decision Runtime 510/510; every
mutation suite caught its seeded faults; release tests 97/97; distribution
lifecycle 55/55; runtime bundle 21/21; release benchmarks 89/89; wheel install
14/14; and the seven published artifacts verified against the manifest.

Stated plainly, what stays open: the recorded generative-UI acceptance run is
PARTIAL at the human G3 boundary; a corrected revision after a review cannot
re-record S4B validation, and a second review cannot be ingested, in the
current lifecycle; native macOS and Linux acceptance was not executed; worker
adapters other than the invoking session need a host that is installed and
authenticated; and the design capture bridge needs a working browser. The
full matrix is in [HOSTS-AND-LIMITS.md](docs/HOSTS-AND-LIMITS.md).

---
## 2.3 development (AR-230) — RELEASE CANDIDATE 2.3.0

2.3 is prepared as release candidate **2.3.0** on the
`v2/2.3b-end-to-end-execution` branch. Publication (tag, push, release) required
explicit human authorization per [RELEASING.md](RELEASING.md); the authorization
was granted for 2.3.0, and the release is published as recorded above.

### End-to-end task execution: selection is not doing the work

**The lesson.** AR-225 could prepare a bounded T1 packet and then stopped: a
person still had to open a worker session, paste the packet, and hand the result
back by hand. A system that selects the right process and then waits is a
planner, not an agent, and the gap is exactly where unverified ad-hoc edits
re-enter. AR-230 connects the prepared boundary to real execution without
building a second engine.

- **`ariadne_engine/task_execution.py`** declares worker adapters (a discovered
  CLI harness, the invoking session, a human-driven session, or a custom local
  command), selects one from measured facts, and records the preflight. It owns
  the durable task record — objective, scope, contract hash, baseline revision,
  attempts, returns, validation, review, proof and acceptance — and the
  skill-evidence ledger that separates a worker's report from an engine
  observation.
- **`ariadne.py task-run`** runs the lifecycle: select and preflight, launch the
  adapter, ingest the structured return through the same strict path an S4B
  handoff uses (schema, task identity, contract hash, execution revision,
  repository scope, method report), rerun the contract's required checks
  independently, prepare and run bounded repairs inside the existing budget,
  hand off to the required review, and finish with Proof Pass. A harness that
  cannot authenticate is recorded as a provider failure, never a pass.
- **`ariadne.py task-return` / `task-validate` / `task-repair` / `task-review` /
  `task-verify` / `task-accept` / `task-status`** are the operator and
  invoking-session surface for the same lifecycle, including resuming after an
  interruption (`--abandon-open` records a lost worker truthfully) and the
  human acceptance decision, which the engine records but never mints.
- **Follow-up tasks attach.** A settled request against a recorded project
  becomes a new bounded task inside the same run — its own identity, contract
  and evidence — instead of a refusal or a second history. An open attempt or a
  mid-flight creative boundary is refused by name.
- The `Methods applied` section in the return handoff makes the selected skills
  influence the work: a T1 return that never reports a selected method is
  refused, a reported method is `invoked` (worker-reported), and only an
  observable evidence output makes it `completed`.

The suite `scripts/test-ar23b.py` drives the real CLI over temporary git
projects: worker execution and validation, attachment, resume, interruption
recovery, stale returns, contract tampering, out-of-scope changes, bounded
repair and its limit, reviewer independence, honest blockers, the skill ledger,
creative-workflow compatibility, and parallel-run state safety.

---

## 2.3 development (AR-231) — RELEASE CANDIDATE 2.3.0

Shipped in release candidate **2.3.0** and published as the stable release
recorded above. The 2.3C acceptance-run blockers below were closed by the
2.3C-R release closure in the same candidate.

### Universal skills, persistent intelligence, and the trust boundary

**The lesson.** 2.3A could interpret any request and 2.3B could execute it with a
real worker, but three gaps kept the system from being *portable and extensible*:
a UI task could pass text validation while the rendered surface was broken; every
task re-derived project knowledge that had already been learned; and there was no
safe way to extend Ariadne with outside skills. All three are closed by extending
the systems that already own those responsibilities.

- **riadne_engine/external_skills.py** (new): metadata-first discovery of
  explicitly trusted catalogues, digest-pinned human approvals, a copy-only
  install store, a load-time instruction trust scan, and a merged registry that
  still refuses unapproved entries at selection. Nothing is executed during
  discovery; nothing is installed without a matching approval digest; a native id
  is never shadowed.
- **riadne_engine/memory.py** (new): derived cross-task memory inside the
  existing run state. Evidence-anchored entries, occurrence counting for genuine
  repeats, revision-staleness for implementation-shaped facts, bounded retrieval
  emitted as data (never instructions), correction that keeps history, and the
  mistake-to-enforcement proposals (a repeated failure becomes a proposed
  regression test; implementation still requires a human or a covering task).
- **riadne_engine/tasks.py / 	ask_execution.py**: UI tasks now detect a
  browser-rendered acceptance obligation and carry it into the contract; the new
  
ender-pending lifecycle state refuses to call an unrendered implementation
  visually verified, and a failed *rendered* acceptance enters the same bounded
  repair budget a failed validation does.
- **riadne.py task-render**: the engine's own AR-222 capture step for T1 UI
  tasks — real Chromium via the existing rendered-critique pipeline, captures
  bound to the implementation revision, recorder evidence mapped into the
  acceptance ledger, and honest blocking (recorded, not faked) when no browser is
  available.
- **riadne.py skills-* and memory-***: the operator surface for the trust
  boundary and the memory store; economics --skills reports measured
  skill-level effectiveness with unknowns left UNKNOWN.
- **stronger: creative-plan** may now be recorded once, late, with the lateness
  flagged inside the ledger (found by the 2.3C acceptance run, where advancing
  past the brief dead-ended the run); creative-ledger artifact digests are
  checked latest-per-path and decisions by anchor presence, so a stage document
  can be refined without rewriting history.
- **scripts/test-ar23c.py** (new, 22 cases): the suite for the above, including
  adversarial poisoned skill descriptions and instructions, poisoned memory,
  stale digests, and a live browser case that fails a staged interaction defect,
  repairs it inside the budget, and recaptures fresh evidence.

### 2.3C acceptance-run blockers (historical — closed by 2.3C-R below)

1. The full generative-UI website run reached S4B with the site built,
   browser-verified, captured and critiqued, but its independent worker
   validation classified the boundary **out-of-scope**: the packet's recorded
   permitted-files contract under-declared files the handoff's own plan named.
   Blocked results cannot enter routine repair, and escalation needs a provider
   this environment does not have. Proof Pass over the original request therefore
   reports PARTIAL with TEST evidence outstanding.
2. No third-party CLI harness could be executed live (claude and gemini are
   installed but unauthenticated; codex/cursor/opencode are absent). Harness
   discovery and failure classification are verified live; a genuine external
   execution remains environment-blocked.

### 2.3C-R release closure: fix the producer, not the validator

**The lesson.** Every one of the four unresolved areas had the same shape one
layer down: a stage gate demanding evidence the pipeline could not produce, and a
contract producer whose disagreements with its own stage nobody checked. The
cheap move each time was to relax the gate; the correct move was to fix the
producer — and every fix surfaced a further latent gap that only real execution
could reveal. The freed-up acceptance run, driven end to end this time, is the
proof the closure holds.

- **The S4B permitted scope is checked against the plan before a worker runs.**
  Preparation now cross-checks the handoff's own `Files to create` declarations
  and the stage's required outputs (`QA.md`, `AGENTS.md` — both obligations of the
  canonical S4B prompt) against the permitted-files table; disagreement is an
  explicit refusal naming the paths, and `verify` re-runs the same check against
  the live handoff. `worker_scope_patterns()` is the one canonical,
  authorization-aware scope representation every runtime check now interprets —
  including the creative validate-worker path, which previously re-derived its
  patterns from the mutable handoff file. The recorded 2.3C contract is carried
  verbatim in the self-test as a permanent regression.
- **An authorization refusal now has a resolution surface, and only a human can
  use it.** Routing still never continues around a refusal; blocked results still
  never enter routine repair. `ariadne.py resolve-authorization` records the
  human's decision, identity-bound, after verifying for itself that the
  reconciled contract is internally consistent, covers every refused path, and
  covers the repository's current deviation from the attempt's baseline. One
  resolution buys exactly one new attempt (`advance`); the contract revision is
  bound by hash; a same-stage retry re-points its baseline's contract-document
  entries at the reconciled facts (the reconciliation edit is the authorization
  change, not worker tampering) and records which entries were refreshed.
- **The design workflow can reach the browser pipeline it already owned.**
  AR-222 shipped a real Chromium capture pipeline wired only to the task flow,
  and the design workflow's own capture events could reach no browser at all
  (fixture, declared-observer ceiling, or a stub), so the S5 observation gate —
  which requires rendered requirements closed as `verified` — was unreachable
  for any real project. `ChromiumCaptureAdapter` exposes the same pipeline to
  `record-design`'s capture and verification events: byte-for-byte reproduction
  across independent sessions is the contract (canonicalised artifacts, caret
  hidden, ephemeral ports recorded as the logical route), the rendered-verify
  handler now actually passes the re-produced artifact, captures carry manifest
  provenance bound to the render-source digest, and measurements carry
  deterministic computed-style samples. Nothing starts a browser implicitly.
- **The live Codex run found and fixed two more integration defects.** The
  authenticated Codex CLI (the first third-party harness this project has ever
  executed for real) rejected the engine's historical `--full-auto` invocation
  — the preset now uses `codex exec --sandbox workspace-write -` — and the first
  genuinely bare (no `.gitignore`) Python repository exposed that the
  interpreter's own caches, written by the contract's own declared test
  commands, were classified as out-of-scope work; `VALIDATION_CACHE_PATTERNS`
  now treats them as engine-neutral. Both defects had been invisible because
  every previous fixture happened to paper over them.
- **The original acceptance project resumes and completes through S5.**
  Attempt 2 (`genui-lab-S4B-C1`) validated within-contract at the reconciled
  contract with attempt 1 and its evidence preserved; the six approved design
  requirements were closed `verified` over engine captures that each reproduced
  byte-for-byte in an independent execution; the mechanical evidence was
  re-run on the revision; and the S5 review ran in a fresh, isolated external
  Codex session with no build context. The review returned an honest
  "Ship with fixes" (34/50, 28/40) with its own declared limitation that its
  sandbox could not run a browser. Proof Pass VP-0004 stands at `NOT_ACCEPTED`
  with the two project requirements `PARTIAL`: the engine has no wiring yet that
  records its own S4B validation reruns as project-level TEST acceptance
  evidence, so the receipt is conservative and the human G3 decision remains —
  exactly where an acceptance boundary belongs.
- **One recorded sun-set lesson.** A control that cannot run is not a control:
  `check.py --self-test` had been silently dead since the documentation
  reorganisation renamed the privacy policy's path inside its mutation source;
  it now fails loudly if the source goes missing again.

### 2.3C-R final acceptance pass: the receipt accounts for the engine's own tests

**The lesson.** A gate that omits a fact and a gate that rejects a fact look
identical from outside: both say nothing. The closure's largest recorded gap —
`PARTIAL / TEST outstanding` over a project whose checks the engine itself had
rerun and passed — was not a missing check but a missing *sentence*: nothing
carried the rerun from the packet to the acceptance ledger, and nothing could
even say it had been left out. This pass wires the sentence end to end, then
uses the freed-up run to prove the wiring and to close the review loop the
machine can actually carry.

- **The engine's validation reruns reach the acceptance ledger.** A worker
  validation record now carries `validated_revision`, a fingerprint of the
  exact implementation bytes the recorded commands ran against (evidence
  ledgers, derived build output, caches and the governance documents Ariadne's
  own commands rewrite afterwards are excluded — anything else moves it). At
  Proof Pass, `integrations.from_worker_validation` maps a genuine, current
  record into `TEST` evidence bound to the validator execution, the packet, the
  executed commands and their exit codes, and refuses failed, blocked,
  unevidenced, foreign-project and stale records *by name*. The pass revision
  binds the implementation, so a source change moves the digest and earlier
  observations go stale at the next pass instead of silently staying current.
  The mapper records observations and never verdicts: what a passing check is
  worth stays the requirement's own declared evidence policy, and the
  anti-cheat controls in `scripts/test-ar23d.py` prove TEST alone promotes
  nothing.
- **The receipt says what it did with each recorded result.** `validation_mapping`
  (recorded / replayed / refused-with-reason) rides on the receipt, merged
  before the digest so the receipt still binds its own contents; on the
  generative-UI run, `VP-0005` now names both recorded validations and why it
  refused them instead of staying silent.
- **Independence stops overstating.** `DISTINCT_PROVIDER` was granted whenever
  reviewer and implementer carried different non-empty labels — including
  requested and declared ones, which are the operator's expectation and the
  worker's own prose. The contract defines the level as a *provider-observed*
  difference; two executions on the same provider with different labels now
  stay `DISTINCT_RUNTIME`, equal provider observations stay there too, and only
  the provider-observed channel raises the level.
- **Captures can reach the states the decisions were made for.** `emulate_media`
  exercises reduced motion through the browser's own emulation (the creative
  review's recorded highest-value improvement), `fill` reaches states only
  reachable through the interface's own input (the unknown-prompt fallback),
  and both are bounded at the descriptor boundary like every other verb. The
  focus audit no longer probes with a bare programmatic `focus()` — which never
  matches `:focus-visible` and so reported correctly-styled controls as ringless
  — it declares keyboard intent where the engine supports it.
- **The acceptance project ran the loop the machine can carry.** Two focused
  iterations answered two rounds of independent review: the example-chip hover
  defect found by real browser interaction (ink-on-ink), the reduced-motion and
  1920 states left unexercised, a missing-resource 404, and the focus-audit
  false negative — each fixed at the source, re-captured, re-produced
  byte-for-byte by the engine, and re-recorded through the operations ledger
  (a new bounded `implementation-revision` re-anchor keeps a corrected
  implementation's trace honest without replacing its history). Two further
  fresh isolated Codex engagements reviewed the corrected revisions from
  supplied code plus revision-bound engine captures and said plainly what they
  verified firsthand (no live browser in their sandbox). Their remaining asks
  are direction questions — fallback variation, wide-screen composition, prompt
  copy, card consequences, proof strip — which belong to the human G3
  conversation, not to a silent drift of locked decisions. `VP-0005` states
  `NOT_ACCEPTED` with both requirements `PARTIAL` and each refusal named: the
  pre-wiring validation cannot be proven against the corrected revision, and
  the current lifecycle cannot re-record one after a review (recorded in
  HOSTS-AND-LIMITS). Nothing was invented to change that outcome.

## 2.3 development (AR-225) — NOT RELEASED

`VERSION` remains **2.2.0** until release readiness is established. AR-225 is
development work on the `v2/2.3a-universal-entry` branch and no release is claimed.

### Universal task entry: a request no longer has to be a project

**The lesson.** Every route into Ariadne assumed a creative project: five modes, a
design thesis, a direction gate. That assumption was wrong for most of what people
actually ask a coding agent to do. "Fix the failing export" was forced to become a
project brief or was abandoned to an unreviewed ad-hoc edit — the two worst options,
and the second is how verified work stops being verified.

AR-225 adds the entry boundary: `$ariadne` interprets the request, discovers the
real project state, and selects one of two workflows.

- **`ariadne_engine/tasks.py`** builds the interpretation frame (action, object,
  read-only, design obligation), the workflow family, and the plan. It reuses the
  existing characterisation and the simple/standard/complex path planner; it does
  not replace them.
- **`ariadne_engine/skills.py`** is the native engineering skill registry —
  root-cause investigation, blast-radius analysis, behaviour-focused tests,
  architecture evaluation, adversarial review, performance investigation,
  anti-slop, and engineering reflection — with deterministic selection, reasons,
  exclusions, capability gaps, and selected-only document loading.
- **`T1`** is the lightweight task boundary: `ariadne.py task-plan` is read-only
  planning; `ariadne.py task-start` prepares one bounded worker packet with the
  same contract shape an S4B packet has. The stage transitions table gained
  `(None, T1)` and `(T1, T1)` and nothing else.
- **The creative workflow is unchanged.** A request that arrives as a project still
  routes through ROUTER.md, Design Intelligence, and G1.

Authority is untouched: a plan names gates, never grants one; a selected skill is
a method, not a permission; dependencies still stop at G2; deployment still stops
at G4; acceptance is still the human G3 decision.

Two latent transport self-test defects were repaired on the way, because they made
negative controls unrunnable: the S2 privacy control removed a filename that had
moved under `docs/policies/`, and three canonical-source controls looked for
`DESIGN-TASTE.md` at its pre-reorganisation path. A control that cannot run is not
a control.

---

## 2.2 development (AR-220) — NOT RELEASED

`VERSION` remains **2.1.0**. The release gate ties `VERSION` to the release-notes
heading and to install URLs for a published artifact, so bumping it would require
writing install instructions for a release that must not exist. AR-220 is
development work on the `v2/2.2-grounded-design-intelligence` branch and no release
is claimed. The alpha becomes `2.2.0a1` when a release candidate is actually cut.

### Grounded Design Intelligence: design from inspected evidence

**The lesson.** Ariadne could already record that it *looked* at something — the
AR-202D reference lifecycle, adapters under declared capabilities, digests on every
retrieval. What it could not do was say *which kind of evidence* it was holding, or
answer "why did you choose this design?". Every reference looked equally trustworthy,
so "we consulted three references" carried no information about whether any of them
were worth citing.

What AR-220 adds is the classification that gives a reference record meaning:
source kind, evidence level, access mode, freshness. A curated analysis of a real
design system and that vendor's own design system are now different records, not the
same record with a different title.

**The reference/evidence substrate:**

- `DesignReference` extends the existing AR-202D reference record rather than
  introducing a second store for "things a design looked at". The lifecycle still
  governs how evidence was reached; AR-220 adds what it *is*.
- `ReferenceSet` is a first-class collection with roles, counter-references, a
  deterministic diversity verdict and an enforced research budget.
- `getdesign.md` has a real adapter — search, fetch, normalize — behind one module,
  with every site-specific assumption recorded in
  `docs/v2/2.2/03-GETDESIGN-MD-AUDIT.md`.
- A live public `getdesign.md` reference was retrieved and normalized once, then
  frozen as a fixture. No regression test touches the network.
- Local `DESIGN.md` parsing, project-first discovery, MCP and CLI adapter
  boundaries, and a grounded design-direction compiler that cites its evidence.

**What the audit changed.** The site's Terms of Service prohibit automated scraping,
so the adapter performs *targeted single-file retrieval only* and refuses to run
without an operator-supplied fetch capability. The raw `DESIGN.md` files are read from
the maintainers' public MIT-licensed repository — the path the maintainers publish
for agents — rather than from the catalog, whose own download is sign-in gated. getdesign.md's
entry pages say outright that they are independent analysis and not official design
systems, which is why `source_kind` is a constant in that adapter and not a parameter.

**Defects found by the adversarial review, all fixed:**

- The retrieval allowlist was inverted and refused the provider's own host.
- `sh -c` / `python -c` were missing from the refused interpreter flags.
- Inverse-palette tokens (`inverse-canvas: #ffffff`) were counted toward a dark
  system's base surface, reporting near-black tools as `light-dominant`.
- `surface=website` and `source-kind` are uniform for *any* single-provider set, so
  letting them decide diversity reported every such set as too homogeneous.
- The counter-reference was chosen by a dimension heuristic and picked a *positive*
  exemplar, turning the direction's "do not become" clause into a description of what
  it emulated. It is now the reference the counter-search actually retrieved.
- Offline prioritisation ran after truncation, so the counter search retrieved
  nothing and the slice built a direction with no counter-reference.
- A transport error propagated out of acquisition instead of degrading.
- `contracts.digest_fields` is approval-subject-only and rejected design-reference
  payloads; normalised records use a canonical-JSON digest instead.

**The rules, enforced rather than asserted:**

> References are evidence, not authority.
> Observed is not recommended. Recommended is not approved.
> MCP and CLI are transports, not trust.
> getdesign.md is a useful curated source, and never the last word.
> Project identity comes before external inspiration.

AR-220 stops at approved-ready direction evidence. It performs no UI implementation,
no rendered capture and no reference-aware critique; that is AR-221.

---
## 2.2 development (AR-221) — NOT RELEASED

`VERSION` remains **2.1.0**. AR-221 is development work on the
`v2/2.2-grounded-design-execution` branch, branched from the frozen AR-220 commit
`daec30c`, and no release is claimed.

### Grounded Design Execution: implement from an approved direction

**The lesson.** AR-220 could say *why a direction says what it says*. It could not say
*why a file changed*, and the gap between those two is where a design system quietly
becomes somebody else's brand. Nothing in the engine forced an implementation to
consult a reference — a worker could read one and simply produce the thing it had read.
So this phase adds the link that was missing, and makes every material decision name
its basis:

```text
Accent colour     → PROJECT_IDENTITY   → src/styles/tokens.css
Dense navigation  → APPROVED_DIRECTION → supported by 4 inspected references
Rounded glass     → FORBIDDEN          → the counter-reference's own anti-pattern
```

Four refusals do the load-bearing work:

- **No approval, no plan.** A candidate direction has nothing to consume, and
  "implementation needs something to consume" is not an approval. The binding is to the
  direction's *current* fingerprint, so an edit after approval invalidates the plan
  rather than silently surviving it. There is no fixture bypass: the vertical slice
  calls the same `design.approve_direction` an operator calls.
- **The evidence set must be the one the direction was built from.** Implementing
  against a different set is a different design, not a variant of the same one.
- **A reference principle cannot outrank a human decision.** Precedence is explicit
  (requirement 100 > project identity 80 > approved direction 60 > engineering 55 >
  implementation reference 30 > reference principle 20), contradictions are *suppressed
  and recorded*, and a final pass removes anything still outranked, so precedence
  cannot be decided by the sequence constraints were typed in.
- **Accessibility is a floor, not a competitor.** It has no precedence number because
  it is not competing. Every reference-sourced constraint sharing a surface with a floor
  is suppressed, in any category — keyed on the constraint's *origin* rather than on
  category matching, because a reference-sourced layout claim and an accessibility
  floor share no category and would otherwise never meet.

**Reuse before generation.** A model asked to "build a panel" will write a new panel,
and the result is a repository with two panels, one of them missing the fix for last
month's bug. So the component inventory runs first and reads the repository rather than
asking: CSS variables, every component file and its exports, primitive families,
layout and motion utilities, any declared registry. External registries are last and
never a default, and there is no code path in this layer that installs, downloads or
resolves anything.

**Three findings worth naming, because each was a rule that looked implemented and was
not:**

- Materiality read *removed* lines as well as added ones, so the edit the counter-
  reference *asked for* — deleting the glass card — was reported as an unauthorised
  `brand_color` decision. Categories now come from what a change introduced, and what
  it removed is recorded separately as the evidence an AVOID treatment produced.
- The accessibility-regression check computed its set difference over diff lines *and*
  included the removed lines in the "after" set, so nothing could ever be lost. It
  silently passed everything until a real change exercised it.
- The clone detector scanned the plan's own detectors over the whole file while
  scanning structural patterns line by line, so a regression test asserting
  `backdrop-filter` is absent — the test that *defends* the prohibition — was flagged as
  the violation. Two strategies inside one function is how a detector starts flagging
  its own test on one input shape and not another.

**Context economics, measured.** 22 308 of 111 885 reference bytes reached the worker,
with the other four sources named and the reason for each omission recorded. The
packet's own interpretation field states that a reduction in transported bytes is a
reduction — not a measured quality improvement, and not costed, because neither was
measured.

**Where it stops.** `MECHANICALLY_VALIDATED` is the ceiling, and every run stores
`visual_acceptance: NOT_CLAIMED` with its reason. There is no `ACCEPTED` status, and
the validator refuses a rendered-acceptance claim that names no independent rendered
check. Source code can prove that code exists; only a render can prove what it looks
like, and building that is AR-222.

---
## 2.1.0 — 2026-10-02 · PUBLIC RELEASE

Ariadne now has somewhere local to ask a bounded question. The native Decision Runtime
answers Ariadne's own Decision Plane questions over closed answer spaces the question
declared, on device, in a sidecar process.

What a user can see:

- **Bounded decisions run locally.** Failure classification, review escalation, evidence
  relevance and route family are answered by an on-device engine with no network, no
  model download and no third-party runtime component.
- **Batched per projected state.** One state and many independent questions cost one
  bounded inference, with the projection-derived cache deciding what is worth
  recomputing.
- **Structured abstention.** Four named refusal reasons instead of a quiet low score, and
  no universal confidence threshold anywhere - Ariadne has no threshold it did not earn.
- **Evidence-backed thresholds.** A threshold applies only where a PROVEN calibration
  profile matches the decision definition, question version, question schema, runtime
  identity, implementation, concrete model revision and risk class exactly.
- **Shadow evaluation.** The runtime's prediction is recorded beside the decision and
  provably cannot change it; `ariadne doctor` reports the runtime and treats its absence
  as optional.
- **Scoped and reversible promotion.** `UNTESTED -> SHADOW -> EVALUATED -> ELIGIBLE ->
  ACTIVE`, every transition requiring a reason and an evaluation, suspension immediate.
- **Safe fallback.** A runtime that is absent, slow or broken never changes what Ariadne
  does; the 2.0 path runs unchanged.

Honest limits, kept in the release notes rather than smoothed over: no calibration profile
ships by default, the reference engine is rule-derived rather than trained, and abstention
is a policy threshold rather than truth detection. A real-world shadow run found that the
failure classifier does not discriminate real build output today; the record is in
`docs/v2/2.1/15-RC-REAL-WORLD-EVALUATION.md`.

Additive for users: a 2.0 caller with no runtime configured gets a byte-identical result
plus one inert `shadow` key.

---
## 2.0.0 — 2026-09-25 · PUBLIC RELEASE

Ariadne v2 makes the orchestration core, the Decision Plane and the recorded
evidence chain a stable public release. The launcher, runtime and documentation
carry one version and the artifacts are built from the tagged commit, while the
release gate refuses to call a build ready if a version surface, an artifact
hash, a migration rule or an experimental default disagrees with what the
release claims. Version `2.0.0`, Python `>=3.10`; the `2.0.0rc1` candidate
identifier is superseded and no candidate artifact is reused.

Explicit migration arrives with `ariadne migrate --dry-run|--apply|--rollback`.
It is additive: the pre-migration state is preserved, no approval is created,
document gate mirrors stay mirrors, and rollback refuses once v2-only work
exists rather than discarding it. A versioned, provider-neutral consumer
contract and deterministic fixtures make the integration boundary testable
without a consumer application or a paid provider.

The AR-204 behavior-sensitive optimizations remain experimental and off by
default, because no live provider-quality comparison was executed. A genuine
retry defect was found and fixed while verifying the failure/repair workflow: an
escalated attempt at the same boundary flagged the previous attempt's
engine-written return file as out-of-scope.

## 1.6.7 — 2026-09-07 · PUBLIC RELEASE RECOVERY

Ariadne 1.6.7 publicly releases the completed worker-orchestration improvements
developed for 1.6.6. It adds formal model/provider-neutral worker contracts,
bounded implementation and repair, independent validation, explicit
`IMPLEMENTED` → `VALIDATED` → `REVIEWED` → `ACCEPTED` states, safety and scope
boundaries, provider-neutral escalation roles, and lightweight implementation
telemetry for inexpensive, high-volume workers.

This release supersedes the unavailable public 1.6.6 release identifier; the
validated worker architecture is unchanged.

## 1.6.6 — 2026-09-07 · BOUNDED WORKER IMPLEMENTATION

Cheap implementation workers now receive a repo-grounded contract instead of
being asked to rediscover Ariadne's architecture. S4B packets record a worker
role, bounded scope, invariants, permitted and prohibited actions, explicit
acceptance checks, safe validation commands, stop conditions and escalation
conditions.

The runtime now separates `IMPLEMENTED`, `VALIDATED`, `REVIEWED` and `ACCEPTED`,
independently validates worker results, allows only bounded routine repair, and
stops cleanly for repeated failure, repository conflict, invariant risk or
out-of-scope changes. Worker/provider/model identity is transport metadata, so
the implementation layer can be replaced without changing the task definition.

Each worker run appends lightweight telemetry for timing, attempts, validation,
changed files, escalation and outcome. Provider usage and cost remain `unknown`
when they are not exposed. Command Code GOAT is supported as a first manual or
semi-manual worker environment, without a provider-specific core integration.

## 1.6.5 — 2026-09-06 · RELEASE SURFACE CORRECTION

This is a corrective release with no product or workflow changes.

It republishes the validated 1.6.4 product under normal three-part semantic
versioning with the complete release asset surface, including
`ariadne-release.json`, which the existing updater requires to discover and
authenticate releases.

The earlier immutable 1.6.4 release remains unchanged.


## 1.6.4 — 2026-09-06 · CANONICAL WRITING RELEASE

This release makes the writing architecture and executable writing workflow
available under normal three-part semantic versioning so immutable Ariadne
1.6.3 installations can discover it through the existing updater.

It carries the writing policy, genre-specific guidance, draft/review/revise
packet flow, human-draft transformation handling, independent-review boundary,
evidence discipline and corrected runtime packaging. The earlier 1.6.3.1 and
1.6.3.2 four-part releases remain historical and unchanged.

## 1.6.3.2 — 2026-09-06 · RUNTIME PACKAGING CORRECTION

The 1.6.3.1 private release omitted `WRITING-POLICY.md` from the runtime
allowlist even though the bundled writing skill references it. This patch adds
that top-level policy to fresh runtime artifacts. The existing 1.6.3.1 release
and its history remain unchanged.

## 1.6.3.1 — 2026-09-06 · WRITING ARCHITECTURE AND EXECUTION

The existing writing path now records a writing intent before selecting a
method: CREATIVE, ACADEMIC, SCIENTIFIC, HUMAN-DRAFT TRANSFORMATION or SOCIAL.
The new writing policy keeps genre-specific quality criteria and the existing
Evidence Ladder together without creating another router or workflow stage.

Human-draft transformation now has an explicit provenance contract covering
the original draft, intervention level, preserved voice, material changes and
remaining uncertainty. Independent editorial review has general, creative,
academic, scientific and transformation lenses. A small twelve-case benchmark
catches routing, evidence, transformation and review-contract regressions.

SOCIAL remains owned by its existing system and does not impose its platform,
hook or anti-voice rules on general writing. The architecture was validated by
structural and packet-level tests; live provider equivalence and independent
reviewer-session separation remain outside those guarantees.

## 1.6.3 — 2026-09-06 · SOCIAL CREATIVE CONTRACT PATCH

The social strategy contract now requires a deliberate creative choice before
drafting. Contract v3 records two to four distinct angles with project
evidence, audience value, driver, platform fit and risk, then requires a
selected angle, selection rationale and a reason to exist. Each post concept
also records a 1–5 hook score, and scores below 4 fail the drafting gate.

Contract v2 remains readable and valid without the v3 angle and hook fields.
The implementation adds no semantic-similarity subsystem, detector-evasion
logic or changes to unrelated writing behavior.

## 1.6.2 — 2026-09-06 · MODEL ROUTING COST PATCH

An adversarial review of the 1.6.1 routing aid found that `R1` model selection
escalated on any single elevated signal, because the three selection predicates
were overlapping disjunctions with nothing able to de-escalate. A task labelled
`novel` reached the highest-cost model and maximum effort even when it was
low-consequence, fully reversible and unambiguous -- directly contradicting the
stated rule that the cheapest model which can reliably solve the task should
win.

The cause was treating one operator label as sufficient evidence of required
capability. Model and effort are now decided by two orthogonal gates, difficulty
and stakes, and escalation requires both. A hard problem that is cheap to check
and cheap to undo is better retried on a smaller model than escalated; an easy
problem with serious downside needs verification rather than a larger model.
Escalation for genuinely difficult and genuinely consequential work is
unchanged.

The same review found the recommendation reported a constant as its evidence
class, under a key that already carries two different validated vocabularies
elsewhere in Ariadne. That field is renamed and now classifies where the model
name actually came from, and can never report verification that did not happen.

These tier boundaries are argued, not measured. They are recorded here as a
defensible default that an operator is expected to override, not as a
calibrated result.

## 1.6.1 — 2026-09-05 · CONTINUATION BOUNDARY PATCH

The 1.6.0 adversarial acceptance review reproduced a continuation defect at
the implementation boundary: a transcript and `QA.md` could allow S4B to infer
independent review even when the required structured implementation return was
absent. The runtime now blocks until that packet-specific return exists and is
complete. A negative test proves that transcript-plus-QA cannot substitute for
the return, and the positive complete-return path remains covered.

The same review found that public installation guidance used a moving source
branch despite an immutable release wheel being available, and that release
notes still described the published version as unpublished. Public entry docs
now install the exact release wheel, the README states the installed
update/rollback/uninstall and preservation contract, and the existing
distribution checker rejects moving-source installs, lifecycle omissions and
lost evidence limits. Two stale product-document labels were corrected without
changing policy, workflow or mode behaviour.

---

## 1.6.0 — 2026-09-05 · EVIDENCE, CAPABILITY AND SESSION HARDENING

Fresh standalone sessions exposed a repeated delivery defect: a stage could
name a canonical input without actually transporting it. Stage packets now
carry the exact selected inputs, source hashes, parent identity and continuation
boundary required by S1-S6. Missing or stale input blocks locally; it cannot
produce a misleading forward transition. S4A now hands off explicitly to S4B,
S5 preserves G3 before G4, and S6 receives a paste-ready independent judgement
without leaking implementation context into the review.

Creative evidence now separates claim status — observed, supported, inferred,
hypothesis and assumption — from source confidence. A small dated capability
registry extends the existing library policy after existing, native,
project-local and already-approved solutions have been considered. It records
candidate provenance, licence, side effects and design-authority risk, but never
authorises installation; every exact dependency set still requires human G2.

Provider transport now preserves honest identity: Claude Code has its own S4B
label, and an unknown provider is not silently called Cursor. S4B completion no
longer claims downstream independent-review or human-gate work. The isolated
S5 frontend lens judges rendered behaviour available within its session and
does not infer hidden source structure.

External repositories, documentation and tool output now have a guarded
data/instruction/authorisation boundary. They may provide evidence, but cannot
grant a gate, install a package, execute a command, expand scope or disclose
project data. Deterministic negative tests cover authority drift and the public
package metadata now points to the actual `master` changelog branch.

The final Windows release run exposed a short sharing violation while replacing
a creative-operations ledger. Both project-local creative ledgers now use the
same bounded atomic-replace retry as the main runtime, unique temporary names
and explicit persistent-denial tests.

The release requires Python 3.10 or newer because the runtime uses Python 3.10
syntax. Routing, workflow order, gate semantics, canonical ownership, design
policy, project-state schema and human approval authority are unchanged. Live
Cursor/Claude execution and native macOS/Linux installation remain unverified.

## 1.5.3 — 2026-08-23 · PUBLIC NAME: ARIADNE

Before its first public release, Builder OS was renamed **Ariadne**: the thread
that makes a difficult creative-production maze navigable. The public product,
Python module, command, managed Codex skill, runtime paths, release artefacts
and repository URLs now use one name. Canonical workflow and gate semantics are
unchanged.

The public README now installs directly from the GitHub default branch, leads
with the first-use path, and no longer links internal readiness or validation
reports as user documentation. Local validation-run directories are ignored;
deterministic source checks remain maintained and public. Historical validation
records were not rewritten or added to this change.

---

## 1.5.3 — 2026-08-23 · ENVIRONMENT AND DISTRIBUTION

V1.5.2 installed a self-contained product, but a fresh user was still routed to
the older `.codex/skills` location unless `.agents` already existed, `doctor`
did not show optional Claude or global-instruction state, and there was no safe
way to opt into general Codex working defaults. The aggregate Windows suite
also exposed a real transient sharing violation while atomically replacing run
state.

Fresh installs now use Codex's documented `.agents/skills` user location while
recognised older Builder OS-managed locations continue in place. A concise
generic baseline can be explicitly installed into the Codex home. Its separate
ownership marker records the canonical source, version and hash; existing
`AGENTS.md`, `AGENTS.override.md`, edited managed instructions, project files
and unrelated configuration are never overwritten. Update and rollback refresh
only an unchanged managed copy, and uninstall removes only owned unchanged
content. Deterministic positive and negative controls cover every branch.

The dependency-free launcher retries bounded Windows sharing violations for
atomic JSON replacement and still exposes persistent denial. `doctor` now
reports Python, runtime, skill, Codex, optional Claude, optional baseline and
project health without inspecting credentials. Release generation adds
versioned release notes and one `SHA256SUMS.txt` inventory covering the runtime,
wheel, descriptor and notes, while retaining source-commit provenance and the
existing clean-tree boundary. The descriptor carries the current publication
state, and the builder cannot emit a publish transition while the licence
boundary is unresolved.

The exact installed-product compatibility fixture now runs in an isolated
system temporary directory because Windows repeatedly held its repository-local
project directory open during cleanup and discarded an otherwise completed
result. V1.5.2 -> V1.5.3 -> V1.5.2 now completes 9/9 without leaving fixture
state behind, including opt-in baseline installation and safe removal when the
rollback runtime predates that feature.

The public licence was not silently selected. After inspection of the
dependency-free first-party source and asset boundary, the human owner approved
Apache-2.0. The canonical licence, package metadata, runtime bundle and launcher
wheel now carry that decision, with deterministic drift and omission guards.
Public naming and the final tag, push and GitHub Release remain human-owned.

**Scope:** no change to `ROUTER.md`, `WORKFLOW.md`, prompts, modes, canonical
design/research/QA/evaluation policy, templates, provider neutrality, gate
semantics, S5 isolation, human approval authority or project-state schema. No
push, tag, release, deployment, provider sign-in or live external task occurred.

---

## 1.5.2 — 2026-08-23 · SOCIAL INTELLIGENCE AND DISTRIBUTION

The earlier optional social method could record a small strategy, but its
project story and visuals were not artifact-backed, voice matching could be
asserted without writing examples, and no durable event connected a planned
post to user-supplied results and a bounded next test. A project that skipped
social work during intake also could not activate the method later without
rewriting evidence history.

V1.5.2 extends the existing content-strategist owner and project-local creative
operations ledger. Contract-version 2 strategies now record research depth,
project evidence, real or explicitly missing visuals, selected and rejected
platforms, current SOURCE -> FINDING -> DECISION trace, optional project-specific
pillars, three to six complete post treatments, voice evidence and falsifiable
hypotheses. Recommendations distinguish documented, observed, researched,
inferred and speculative claims; time-sensitive evidence expires rather than
silently becoming current knowledge.

New `social-result` records accept only artifact-backed, user-provided metrics
or qualitative signals. `social-learning` connects plan, result, bounded
interpretation and one-variable next test in project-local
`CONTENT-LEARNINGS.md`. One result remains inconclusive, a rule needs three
distinct posts, corrections preserve the old result, and dependent learning is
made stale. Five realistic fixture archetypes and negative controls cover weak
assets, late activation, inaccessible or outdated sources, unsupported voice,
generic copy, performance promises, invented metrics and fresh-task recovery.

No platform account, publishing API, scheduler, analytics integration,
database, workflow stage, gate or provider-specific project format was added.
Codex remains the default reasoner; Claude remains optional and externally
unverified. Cursor/Grok implementation routing, S5 isolation and V1.5 human
authority are unchanged.

---

## 1.5.1 — 2026-08-23 · OPTIONAL CLAUDE REASONER

V1.5 had one verified reasoning path and provider-neutral project documents,
but no durable way to select, switch or recover a second reasoning provider.
V1.5.1 adds an adapter-owned reasoner capability contract with Codex as the
unchanged default and Claude as explicit opt-in. Claude is not a dependency,
is not installed by normal setup, and remains execution-unverified on the
validation machine because its CLI is absent.

Reasoning packets for S1, S2, S3, S4A, S5 and S6 now inherit the recorded
reasoner. S4B remains controlled by the existing implementation handoff and
provider preflight. A pre-output provider switch creates an immutable linked
same-stage child; a post-output switch waits for the next reasoning boundary.
Failures become parent evidence. Codex fallback occurs only when no material
current-stage output exists; otherwise the controller preserves the partial
work and stops for human judgement. Rejected-direction context, S5 isolation,
partial implementation returns and both switch directions have deterministic
positive and negative controls.

An optional thin Claude user skill operates the same controller and generated
packets without copying policy or creating project `CLAUDE.md`. `builderos
enable-claude` feature-detects the CLI and installs only that managed skill;
`disable-claude` removes it. Normal install, Codex skill, project files, gates,
canonical handoffs and Cursor/Grok implementation routing remain unchanged.

**Scope:** no change to `ROUTER.md`, `WORKFLOW.md`, modes, prompts, canonical
design/research/QA/evaluation policies, templates, S5 isolation, human approval
authority or project-state schema. No Claude command, authentication, live
session, provider install, remote push or deployment was performed.

---

## 1.5.0 — 2026-08-23 · REAL-PROJECT CREATIVE PRODUCTION

Builder OS could already install, transport verified stage context and preserve
human gates, but real-project operation still hid two practical weaknesses:
human interruptions were counted without separating routine machinery from
creative authority, and a rejected pre-G1 direction required the operator to
reconstruct the reason and continuation context manually.

V1.5 makes the human-intervention budget operational with explicit categories
for setup, file movement, prompt discovery, routine confirmation, creative
decisions, external-provider launches and review decisions. Project status now
reports mechanical work separately from creative authority and external
actions. It also reports the latest evidenced creative-review strengths,
weaknesses, priority and iteration state without turning internal review into a
gate approval.

The creative-operations ledger now requires complete implementation mappings,
observed positive controls for verified visual evidence, explicit drift for
every approved requirement, linked review iterations, do-not-change boundaries
and a fixed two-iteration stop. Five realistic fixtures exercise minimal work,
ambitious provider limits, non-destructive adoption, conflicting references and
explicit social activation, including non-success branches.

A new `restart-direction` runtime path preserves the rejected `DESIGN.md` and
the human's reason verbatim, records complete S3 execution without approving
G1, and creates a non-overwriting same-stage child. The child carries the exact
previous reference and conditional design inputs plus hashed restart evidence;
missing, changed or out-of-boundary restart context fails deterministically.

The executable-skill checker now requires explicit trigger, input, output and
done/stop contracts for every selected method. Runtime and packet controls cover
skill drift, partial implementation, unobserved visual claims, missing drift,
review parentage, iteration limits and restart provenance with positive and
mutation controls.

**Scope:** `ROUTER.md`, `WORKFLOW.md`, modes, prompts, canonical design/research/
QA/evaluation policies, templates, provider neutrality, gate semantics and S5
isolation are unchanged. Tightening internal creative-review readiness into a
hard S5 prerequisite was explicitly rejected for V1.5: readiness remains a
strong warning/recommendation unless the existing workflow already requires
more. A stricter boundary is only a later candidate after real-project evidence,
not an approved change. Cursor was unavailable. No dependency install, remote
push, deployment, credential access or historical validation rewrite occurred.

---

## 1.4.0 — 2026-08-23 · INSTALLABLE USER-LOCAL PRODUCT

Builder OS previously had a capable runtime and managed Codex entry skill, but
a new user still needed the source checkout and a maintainer-only skill script.
That made the logical workflow usable while leaving distribution, repair and
first run as manual operator work.

V1.4 adds a dependency-free Python launcher and deterministic wheel. The wheel
carries a generated runtime bundle whose files and source commit are recorded in
one release manifest; it is an immutable transport copy of the existing
canonical sources, not a new policy owner. Installation chooses a platform-
appropriate user-local directory, verifies every hash, atomically activates a
version, and installs the managed `$builderos` skill with an exact runtime
pointer. No canonical file is copied into a project.

The launcher now provides one authoritative `VERSION`, idempotent install and
repair, HTTPS/checksum updates, retained-version rollback, plain-language
diagnostics, compatibility checks and project-preserving uninstall. Update and
skill swaps restore the previous valid state when activation is interrupted.
Unsafe archive paths, corrupted files, unmanaged skill directories, unknown
skill files and incompatible launcher/project schemas are rejected.

A realistic offline stranger test builds the wheel, installs it into a clean
Python environment, activates its embedded runtime, starts an ordinary-language
project without the checkout, diagnoses the installation and uninstalls while
preserving project source and history. Deterministic lifecycle tests cover
Windows/macOS/Linux path selection plus install, repair, update, rollback,
network, permission, checksum, traversal and compatibility failures.

The README and short install/update/troubleshooting guides now lead with the
user experience. The old checkout skill installer remains available only for
maintainers. Public publication is deliberately withheld: the repository has no
approved public licence and release creation needs explicit human authority.

**Scope:** routing, workflow gates, policies, modes, templates, provider
neutrality, independent-review isolation and human approval authority are
unchanged. No remote push, deployment, project rewrite or historical-evidence
edit occurred.

---

## 1.3.0-rc.1 — 2026-08-23 · CREATIVE OPERATIONS WITH RENDERED EVIDENCE

V1.2 could prove research inspection and trace it into a locked design, but it
did not carry that design through implementation and rendered behaviour. A
technically complete build could therefore preserve the files while losing the
thesis, responsive transformation or signature interaction. Operator effort
also still mixed necessary human authority with avoidable return handling.

New projects now gain one post-G1 project-local creative-operations ledger. It
derives testable requirements from approved project documents, hashes their
source anchors, maps them to implementation, generates a thesis-first visual-QA
plan and records source inference, rendered evidence, observed interaction,
verification and environmental blockers separately. Drift is independently
classified as approved, allowed, drift or unknown.

An internal creative-review method judges ten project-quality dimensions from
recorded evidence and produces one highest-value improvement plus a do-not-
change boundary. It cannot change the locked direction, approve G3 or enter the
isolated S5 packet. The S4B contract and provider adapters now deliver the
operations plan and canonical visual-QA method.

Every S4B packet also names a unique project-local structured-return target.
The manifest verifier rejects missing, duplicated, stale, escaped or wrong-ID
targets; retries cannot overwrite earlier evidence. The controller ingests only
the current packet's return, while manual ingestion remains a recovery path.
Runtime state separately classifies necessary, valuable, avoidable,
unacceptable and prevented human interventions.

An optional social-strategy skill and template activate only on an explicit
request. Documented platform advice needs a dated inspected source; inferred
and speculative recommendations remain labelled. The method requires three
project-specific concepts, timing as a test, measurement and revision lineage,
rejects common generic AI openers, and never posts or authenticates.

The isolated Signal Atlas fixture was actually rendered and interacted with at
1280px, 768px and 375px. It preserved the approved signature at wide and narrow
widths, exposed a real tablet drift, and kept reduced-motion behaviour
unverified because the available browser could not emulate it. A LinkedIn-only
social strategy used two inspected current help pages and the observed drift;
no platform result was fabricated.

**Scope:** `ROUTER.md`, `WORKFLOW.md`, modes, gates, canonical design/research/
QA/evaluation policies, human authority and S5 isolation are unchanged. Limited
subagents and provider automation are recommendations only. Cursor was
unavailable; no provider automation, dependency install, remote push,
deployment, credential access or historical-evidence rewrite occurred.

---

## 1.2.0-rc.1 — 2026-08-23 · CREATIVE INTELLIGENCE WITH OBSERVED EVIDENCE

V1.1 could reliably route, transport, resume and preserve stage evidence, but it
could not durably distinguish a recommended creative method from one that ran,
or a supplied URL from a reference that was actually inspected and used. A
well-worded `DESIGN.md` could therefore assert its own research history.

New projects now receive one project-local creative evidence ledger after S1.
A reasoned assessment chooses minimal, standard or deep research and selects
only relevant capabilities. Each selected method records why it was chosen,
the question it answers, its inputs, expected output, whether it is mandatory,
and strict recommended → invoked → completed → used evidence. Skips, failures,
and not-useful outputs remain explicit.

Reference records distinguish found, inspected and inaccessible sources.
Inspection needs a non-empty hashed retrieval/visual artefact, concrete
observations, at most two transferable mechanisms, and explicit borrow/reject
decisions. Downstream design decisions must cite inspected records and exact
anchors in hashed project artifacts. Resource comparisons additionally retain
capability, fit, compatibility, licence, cost, alternatives, necessity and the
resulting decision without installing or approving anything.

S2 and S3 packets carry this ledger when present; legacy runs remain readable,
and isolated S5 receives none of it. Pre-G1 checks reject generic thesis words,
missing signature/mobile behaviour, incomplete ten-question checks, cosmetic
alternatives, uninspected reference claims, stale artifacts, hand-edited skill
histories, and unsupported resource claims. Provider status separately reports
selection, observed/reported execution, and successful return.

A realistic Living Margins fixture loaded and visually or interactively
inspected three live references, preserved captures, synthesised a conflict,
compared two materially different directions, traced three decisions and
stopped at human G1. A separate minimal fixture chose no extra research and was
rediscovered from only its project path in a fresh process. Synthetic controls
cover technical resource selection, inaccessible and unused sources, conflicts,
generic direction rejection, continuation and stale evidence.

**Scope:** `ROUTER.md`, `WORKFLOW.md`, modes, canonical design/QA/research/
evaluation policies, templates, gate authority and S5 isolation are unchanged.
No dependency was installed; no provider was executed; no gate was granted; no
credential, remote, deployment, production state or historical evidence was
changed.

---

## 1.1.0-rc.1 — 2026-08-23 · PRODUCT INTELLIGENCE AND SAFE ADOPTION

The V1 runtime made canonical delivery reliable, but a real returning operator
still received a thin stage-oriented status, an implementer could be handed an
under-specified `HANDOFF.md`, partial external work required knowledge of a
low-level retry command, concurrent self-tests collided, and existing projects
could not enter the product at all.

Builder OS now derives a calm project briefing and health map from canonical
project documents, packet lineage, provider preflight, structured returns, QA,
and append-only evidence notes. It reports the complete goal, approved direction,
current work, attention items, and the next human decision without becoming a
second policy owner. Durable notes distinguish verified, reasonably assumed,
externally unverified, and blocked facts.

The S4 boundary now fails closed on missing outcome/acceptance criteria, content
readiness, implementer discretion, thesis drift, success-criteria drift,
unapproved dependencies, unresolved critical assets, incomplete provider routing,
or a missing return contract. The existing `HANDOFF.md` template and S4A prompt
own those missing transport fields; the underlying design, QA, routing, and gate
policies are unchanged. Structured returns also gain a deterministic JSON view
for re-entry while preserving the provider's Markdown report.

The public `advance` command now records obvious same-session output, prepares
routine continuation, and automatically creates a non-overwriting S4B child when
an external return is partial or blocked. Complete returns remain the positive
control and reach isolated S5 only when mechanical QA exists. Provider preflight
recommends the recorded fallback or a bounded split instead of only naming a
failure.

Existing repositories can opt into `start --adopt-existing`. Adoption inspects
the live project read-only during S1, preserves every existing file and current
behaviour, records its provenance, and refuses to overwrite `PROJECT.md` or
`AGENTS.md`. Ordinary start still refuses a non-empty directory. The entry skill
and operator guides expose this as an optional migration path, not a silent mode.

Independent runtime, packet, and installer self-tests now use unique
Windows-compatible workspaces, closing a reproduced concurrent-suite collision.
The realistic Memory Atlas journey reached S2 and S3 without manual packet work,
then stopped correctly at human G1. A genuinely fresh Codex task rediscovered the
run and reported the full status with zero prompt, packet, hash, transcript, or
run-path lookup. A current Test B Cursor S4B packet verifies against this release;
Cursor was not opened and complete live provider return remains unverified.

**Scope:** `ROUTER.md`, `WORKFLOW.md`, modes, canonical design/QA/research/
evaluation/privacy policies, human gate authority, provider-neutral capability
routing, historical evidence, production state, and remotes are unchanged. No
dependency was installed, no credential was accessed, and nothing was pushed or
deployed.

---

## 1.0.0 — 2026-08-23 · CALM RUNTIME AND RECOVERABLE PROVIDER HANDOFFS

Test B established that Builder OS's standalone delivery contracts could be
correct while the product remained tiring to operate. The user still had to
find prompts, construct and verify continuations, track evidence paths, re-enter
provider routing, discover provider limits mid-build, carry state back from an
external builder, and paste an independent judgement into `QA.md`. Test B also
proved that a fresh Cursor/Grok implementation session could consume the S4B
handoff and begin work; provider quota ended the run before a complete return.
That evidence is preserved as a provider limitation, not rewritten as success.

Builder OS now has a thin runtime controller and a repo-scoped Codex entry skill.
The controller starts or discovers a project run, refuses ambiguous histories,
selects the next valid boundary from project state, delegates packet provenance
to `prepare-stage.py`, records structural or verbatim evidence honestly, and
writes a human-readable operations log. An explicit stage argument can only
confirm the inferred next stage or request a same-stage retry; it cannot bypass
G1 or another gate.

S4A's canonical `HANDOFF.md` now records capability, provider, model, effort,
workload, split, and reason. Runtime preflight reads that record and handles
verified, reasonably-assumed, human-check-required, blocked, and internally
retained work without inventing availability or quota. A canonical structured
return contract carries completed work, files, decisions, deviations,
dependencies, tests, evidence, gaps, and the exact resume point. Complete
returns can reach isolated review; partial/blocked returns create a new S4B
child and preserve the earlier attempt.

Independent S5 responses now have a deterministic ingestion boundary. Builder
OS preserves the raw response byte-for-byte, validates the marked judgement,
and replaces only the judgement region of `QA.md`. Missing markers,
placeholders, missing independence attestation, invalid recommendations, and
duplicate ingestion fail closed. Reviewer scores, verdicts, findings, and
evidence limitations are never paraphrased.

The managed personal skill installer records the canonical checkout, detects
drift, and refuses to overwrite an unmanaged skill. Operator documentation now
starts with `$builderos`; stage commands remain documented only as recovery
tools. The runtime dry run covers S1 -> S3 -> G1 -> S4A -> provider preflight ->
S4B partial retry -> complete return -> isolated S5 -> review ingestion.

**Canonical ownership and gates:** `ROUTER.md`, `WORKFLOW.md`, modes, design/QA/
research/evaluation policies, and human gate authority are unchanged. Generated
packets, state, logs, and installed skill copies are transport/runtime artifacts,
not new policy owners. No remote push, deployment, credential access, production
action, or historical-evidence rewrite occurred.

---

## 0.3.6 — 2026-08-22 · V1 STAGE TRANSPORT AND CONTINUATION HARDENING

The A3R1 exercise proved that correct standalone delivery contracts were still
painful to operate: the operator manually found canonical inputs, concatenated
multi-file packets, created continuation records, chose evidence paths, preserved
parent hashes, and rebuilt S5 isolation by hand. That repeated work is now owned
by `scripts/prepare-stage.py`, a transport helper rather than an orchestrator or
policy system.

The helper prepares S1, conditional S2, S3, S4A, S4B, isolated S5, and S6. Every
generated continuation has an explicit parent, source commit, per-source SHA-256,
conditional-input decisions, an expected transcript path, and a machine-readable
manifest. Preparation refuses existing output directories, packets inside the
project, real project packets inside Builder OS, wrong or same-stage parents
without an explicit retry, and parents whose transcript is missing. Verification
fails when a canonical or project input, parent manifest, parent transcript,
packet section, stage, or S5 delivery set has drifted.

Two deterministic stage-input gaps were closed. Conditional S2 had an adapter
delivery row and canonical policy/template but no pasteable entry point; the new
`prompts/research.md` executes the existing conditional stage without changing
its policy or adding a gate. S6 produced `RETROSPECTIVE.md` but neither its prompt
nor adapter delivered `templates/RETROSPECTIVE.md`; both now do. Canonical policy
and template ownership is unchanged.

`scripts/check.py` now checks nine standalone prompt contracts, five chained
prompt transitions, the packet transport map, S4A→S4B parent order, S5 isolation,
and S6 template delivery. Its self-test adds positive controls and negative
mutations. The packet helper's own 20-case self-test covers a synthetic
S1→S2→S3→S4A→Cursor-labelled S4B→S5→S6 chain plus stale sources, changed parent
evidence, missing sections, wrong stage/parent, missing evidence, duplicate
continuations, and forbidden S5 context.

Operator documentation now describes generated transport and removes stale
machine-specific setup claims. Cursor has a concrete validation handover, but was
not opened or run; packet generation proves readiness to test, not provider
behaviour. No remote push, deployment, production action, credential access,
gate approval, validation-evidence rewrite, routing change, or workflow-gate
change occurred.

---

## 0.3.5 — 2026-08-21 · STANDALONE STAGE DELIVERY-CONTRACT REPAIR

A3 exposed the first deterministic standalone-input defect at S1. The bounded
S0-S6 delivery audit performed before resuming A3R1 found the same root cause at
later boundaries: several pasted stage prompts named canonical Builder OS files
that a fresh project session was never instructed or equipped to receive. Some
blocked paths could also print the next stage, and S5 could proceed directly to
G4 without first presenting the combined mechanical and independent evidence at
human-only G3.

The affected prompts now declare **REQUIRED INPUTS** and an in-fence **IF MISSING**
contract. A missing input stops in the same stage, names the gap, forbids partial
outputs, and emits a same-stage retry rather than a forward transition. Provider
adapter matrices now deliver the existing canonical skill, policy, rubric, and
template files transiently to the sessions that consume them. They are not copied
into project repositories and their ownership is unchanged.

S4A now explicitly hands off to S4B. S4B distinguishes an already-connected
feature-branch preview from push, merge, connection, and production actions using
the existing `WORKFLOW.md` rules. S5 emits a paste-ready independent judgement
block for `QA.md`, presents G3 first, and permits a G4 request only after explicit
human G3 approval. S6 consumes those persisted findings from `QA.md`. Content
drafting and weekly review now declare voice, pillars, and current learnings as
continuity inputs instead of relying on conversation history.

`scripts/check.py` guards all eight affected prompt boundaries and both adapter
matrices. Its self-test includes repository and harmless-change positive controls
plus negative mutations for an out-of-fence manifest, missing blocked behaviour,
forward transition while blocked, missing canonical QA delivery, reversed G3/G4
order, missing QA judgement persistence, adapter omissions, and missing content
continuity.

**Scope:** no routing rule, workflow rule, mode, skill, canonical design/QA/
research/evaluation policy, template, validation protocol, or validation run was
changed. A3R1 was not resumed and A4 was not created.

---

## 0.3.4 — 2026-08-21 · A3 DETERMINISTIC S1 INPUT-CONTRACT REPAIR

A3 exposed a deterministic defect before S1 could write its first document. The
standalone test project correctly contained only `.git` and `.gitignore`, while
`prompts/project-start.md` required the session to generate root `AGENTS.md` from
`templates/AGENTS.md`. The pasted prompt neither contained that template nor gave
the standalone session a path or mechanism to reach the Builder OS repository.
Codex stopped rather than inventing the missing contract; no project document was
created and S3 was not started.

The S1 fenced prompt now carries an exact **non-canonical transport mirror** of
`templates/AGENTS.md`. The template remains the sole canonical owner. The mirror's
nested Markdown code fences use tildes so they cannot close the outer pasted prompt;
otherwise the transported contract is exact. This preserves the standalone-project
model without adding an initializer, attachment step, or test-only exception.

`scripts/check.py` now compares the mirror against the canonical template's
deterministic transport form. Its self-test includes three positive controls and
four negative cases: canonical-only drift, prompt-only drift, a mirror outside the
S1 fence, and a missing mirror. A paired canonical-and-mirror update must pass, so
the guard cannot succeed by discarding its inputs or hard-coding today's content.

**Scope:** `templates/AGENTS.md`, routing, stages, setup scripts, and every unrelated
frozen-core file are unchanged. A3 remains stopped at S1; this repair has not been
used to resume it or start A4.

---

## 0.3.3 — 2026-08-21 · V1 CANDIDATE · CORE FROZEN

The three runtime items from the certification audit. **No core changes.** No new modes, skills, roles, policies, or documents.

### Project AGENTS.md is now the runtime state file

`templates/AGENTS.md` rewritten around the `AGENTS.md` open standard — stewarded by the Agentic AI Foundation, auto-discovered by Codex, Cursor and 20+ other tools. It ships into a project repo where Builder OS is absent, so it carries compact reminders rather than pointers.

**It is canonical for exactly two things: `Current state` and `Do not change`.** Everything else mirrors `PROJECT.md` and `DESIGN.md`. The file states its own non-canonical status, and the direction of change is one-way: edit the canonical document first, then update the runtime. A decision that exists only in `AGENTS.md` is a decision nobody recorded.

### Current state is persisted, in one place

Stage · last gate passed · next stage · next prompt · updated date. **No new document, no state machine, no database — plain text in the file every tool already reads.**

Ownership is explicit, because a gate an agent records for itself is not a gate:

| Who | When |
|---|---|
| S1 session | generates the file |
| **You** | **at G1 and G3** |
| S4 session | both ends |
| S6 session | closes it out |
| S5 reviewer | **never** — it would leak the build context the review exists to withhold |

### Generation wired at the earliest reliable point

Traced the prompts: `PROJECT.md` and the routing decision exist at the end of S1; the thesis does not exist until S3; commands do not until S4. So the file is generated at **S1** with the direction section explicitly pending, then updated as the project moves. **No fake or mostly-empty file is ever written**, and S3 deliberately writes nothing — it emits a block for you to paste on approval, so a rejected direction never claims a gate it did not pass.

### Checks

`check.py` gained a structural guard: required state fields, well-formed stage and gate identifiers, an explicit non-canonical declaration, and detection of canonical policy blocks pasted in wholesale. **All three paths negative-tested.**

**That negative test found a real defect in my own guard.** The patch script that wrote the checker interpreted `\b` as an escape, so two regexes contained literal backspace bytes (`0x08`) and could never match — the malformed-identifier check silently passed everything. Repaired at byte level and re-tested. *A check that cannot fail is worse than no check, and this one nearly shipped that way for the second time in this project's history.*

### Simulated — requires Codex/Cursor

Seven state transitions traced against the written prompts: **7 pass, 0 fail, 1 documented caveat.** Between G3 and the retrospective the stage still reads S5, because the reviewer is forbidden from touching project records. Recorded as expected behaviour rather than given its own mechanism. Full trace in [tests/validation-protocol.md](tests/validation-protocol.md).

**This is not provider validation.** It proves the state mechanism is internally unambiguous, not that any tool honours it.

### Deliberately not built

A Builder OS skill — it would duplicate the `AGENTS.md` standard and work in one vendor's product instead of twenty-five. Cross-product automation — nothing drives Codex and Cursor from one controller. `.builder-os/` context packets — the four required documents plus the runtime file already are the packet. Router split · frame changes · print mode · QA reorganisation · new scripts.

### Status

**V1 CANDIDATE. Core frozen.** The next change must come from Test A, Test B, or a real project — not another audit.

---

## 0.3.1 — 2026-08-21 · READY FOR V1 VALIDATION

Four structural blockers from the V1 readiness review, closed. **No redesign.** No new modes, skills, roles, or frameworks.

### P0.1 — Stage entry gap closed

v0.3 had entry points for **2 of 7 stages**. S3 — design direction, the stage the whole system exists to protect — had none. You were expected to know to open `skills/design-direction.md`, read `templates/DESIGN.md`, and compose your own prompt.

Added [prompts/design-direction.md](prompts/design-direction.md), [prompts/build-kickoff.md](prompts/build-kickoff.md), [prompts/retrospective.md](prompts/retrospective.md). Each stage now **ends by naming the next entry point**, and [WORKFLOW.md](docs/policies/WORKFLOW.md) carries an entry-point column so a future gap is visible in the stage table itself.

*Cause: the readiness review traced the first 30 minutes literally and found design thinking beginning at minute 30 with no support. The predicted failure was pasting DESIGN-TASTE into a chat and skipping reference analysis, the thesis test, and G1 — the three mechanisms that prevent generic output.*

### P0.2 — Router regression suite restored

[tests/router-cases.md](tests/router-cases.md): **42 cases across 8 categories**, each citing the rule that justifies it, with an append-only result log.

`check.py` now guards its structure — categories present as headings, rules canonical, modes not deleted, run history intact.

**The guard was vacuous on first write and a negative test caught it.** The category check matched substrings anywhere in the file, so a renamed heading passed; and the rule-ID regex was too narrow to match a deliberately malformed ID, so a fabricated rule reference was reported valid. Both fixed, then re-tested: the guard now fails on both.

*Cause: v0.2 deleted `validation/` for having no consumer. Right about dry-run narratives, wrong about executable test cases — their consumer is every future router change.*

### P0.3 — Learning loop closed

**A retrospective no longer edits Builder OS.** It produces proposals; you approve them.

Four qualification tests (recurs · evidence · names a specific rule · survives the deletion test) and a change-proposal format in [templates/RETROSPECTIVE.md](templates/RETROSPECTIVE.md); approval, regression and freeze thresholds in this file. Deletions are proposable and explicitly encouraged. **No new document.**

*Cause: the loop was "edit the file and log it" — an instruction, not a loop. Nothing distinguished a system-level lesson from a project annoyance, which is the mechanism that produced 71 files.*

### P0.4 — Three safety ambiguities resolved

Worktrees: creation Green, **two agents on one branch Amber**. Preview deploys: Green once connected, **connecting the repo is itself Amber** — an external-account action. Analytics: **instrumentation is Amber, pasted numbers are Green** — one word, two actions, now named separately.

### Not done, deliberately

No visual regression · no project-level automation script · no product-app validation · no adapter verification beyond one provider · no template trimming. Each is deferred pending evidence, per the thresholds above.

### Status

**READY FOR V1 VALIDATION.** Structural work is complete and mechanically verified. **Zero real projects have run through this system.** The three tests in [tests/validation-protocol.md](tests/validation-protocol.md) are what earn v1.0.0 — nothing before them is evidence about real work.

---

## 0.3.0 — 2026-08-21

**The router now routes on intent, not keywords.** The v0.2.1 stress test failed 4 of 8; the failures were not eight bugs but four structural causes, and patching phrases would have produced a longer keyword table with the same defect.

### Why the old model failed

| Cause | Consequence |
|---|---|
| Signals were **nouns**; modes are **workflows** | "portfolio" appears in create-the-site, create-something-for-it, and review-it. One noun, three workflows, no way to separate them. |
| Artifact presence was an **override**, not an input | An existing thing can be a `subject`, a `source`, or a `reference`. Collapsing all three forced builds into reviews. |
| Confidence counted **keyword tidiness** | One matching keyword = HIGH by construction. This is the mechanism that manufactured confidently-wrong routes. |
| "Mode" was the router's **only vocabulary** | Restart had nowhere to attach, so nothing routed to it. Accepted-patterns had no way to express intent, so it reached for quantity as a proxy. |

**Root cause: the router computed an answer without ever representing the question.**

### The new model

`message → FRAME (10 slots) → routing rules → mode + confidence → ask / assume / proceed`

Two slots carry the redesign. **`ARTIFACT` holds a role** (subject / source / reference) rather than a boolean, which dissolves the build-vs-review confusion with no keyword list. **`OBJECT` can be `UNRESOLVED`**, which forces LOW confidence mechanically — closing the confidently-wrong failure mode by construction rather than by vigilance.

### Rules, now with canonical IDs

`R-ACT-1` action priority · `R-REF-1` references modify, never select · `R-REF-2` replication routes to CREATE, originality is a design conversation · `R-XFM-1` transformation routes by target · `R-DEST-1` destination is not object · `R-INT-1` restart is an interrupt · `R-PAT-1` accepted patterns by intentionality · `R-CONF-1` confidence from unresolved · `R-ASK-1` fewest highest-impact questions.

Referenced by ID elsewhere instead of paraphrased. `scripts/check.py` verifies every ID is defined and no reference dangles — it does **not** check that a rule still means what a referencing file assumes. Only reading catches that.

### Removed

The §3.1 signal table · tie-break 1 (artifact→audit-review) · tie-break 3 ("offering the two candidates", which never fit a five-way blank) · signal-count confidence · **the numeric cap on accepted patterns** · the per-mode `Signals:` keyword lists in all five mode files.

### Accepted patterns — cap replaced by intentionality

The "maximum three" cap blocked a deliberate request for a glassmorphic card dashboard, and its count was undefined at the boundary. Removed entirely. A pattern is accepted when the reason is conceptual, narrative, functional, historical, medium-specific, or interaction-based — not preference. **Multiple are allowed.**

Not a loophole: accepting the *pattern* does not accept the *execution*. The reviewer still rejects it when the claimed rationale is not visible in the result — a stronger check than a count, which only ever measured how many rules you broke and never whether you meant it.

*Cause: "SaaS dashboard, 17 cards, glassmorphism" — the escape hatch built to stop the system fighting the user just moved the fight from one pattern to four.*

### Found by the new adversarial matrix

Two gaps the redesign itself introduced, caught before shipping:

- **`EXTEND` re-derived a mode.** Adding a leaderboard to a game would have classified it as a product app. EXTEND now inherits the current project's mode; only a real scope change re-routes.
- **`ANALYZE` with no subject had no destination.** "Which CMS should I use?" fell through. It is now a research question, not a project — audit-review needs something concrete to judge.

### Stale references repaired

Precedence moved section 8 → 12 and mode-switching 3.4 → 3.6; four files still pointed at the old numbers. Converted to rule IDs where an ID exists, which is what the IDs are for.

### Known limits

1. **Still never used on a real project.** The matrix tests the written rules, not a running agent.
2. **I wrote the router and I ran its tests.** That violates the independence rule this system enforces everywhere else. The mitigation is that every result quotes the rule it came from, so the reasoning is checkable rather than trusted.
3. **The frame is a reasoning protocol, not a parser.** It works if the agent fills the slots honestly. An agent that writes a confident `OBJECT` where the request was vague defeats R-DEST-1 — the same class of failure as a dishonest scorecard.

---

## 0.2.1 — 2026-08-21

Router stress test run against the eight cases in section "Week 3" below. **3 PASS, 4 FAIL, 1 FRICTION.** Fixes applied to what was authorised; the routing failures are recorded here undecided.

### Fixed

- **game-experiment input/display defaults.** Question 2 had a default of "keyboard and mouse, desktop-first" and the assumptions table said "desktop-first". For an installation or a phone piece every one of those is wrong, and the router batches questions *with defaults* so "all defaults" silently produced a desktop build. Question 2 now has **no default**, and installations route here explicitly rather than needing a sixth mode.
  *Cause: stress case 6, "make this into an interactive installation". Confirmed by inspection — the three physical projects in this workspace are all web tech (Capacitor, kiosk browser), so the gap was the defaults, not a missing mode.*
- **Secret protection documented as portable and manual** ([QA-POLICY.md](docs/policies/QA-POLICY.md) section 9). Hooks in `.git/hooks` do not survive a clone, so the hook lives in a committed `.githooks/` directory and `core.hooksPath` is set per clone. `templates/AGENTS.md` now carries a **status line stating whether it is installed**, because nothing installs it automatically and an agent must not assume a net exists.
- **Scorecard leftovers from 0.2.0.** `skills/design-direction.md` still instructed a self-scored G1 with a "below 35" threshold, directly contradicting the 0.2.0 change; `templates/DESIGN.md` still carried a `Scorecard: <n>/50` field directly above a section reading "not scored". Also a stale section reference.
  *Cause: found while trimming DESIGN.md. The duplicate-sentence checker cannot catch a contradiction between two differently-worded rules — only a human reading can.*

### Known failures, not yet fixed

1. **Tie-break 1 is too aggressive** ([ROUTER.md](docs/policies/ROUTER.md) 3.2). "An existing artifact is supplied → Audit/review, unless the request says rebuild or redesign." The exception list is missing `like`, `inspired by`, `in the style of`, `into`, and `based on`. Causes 2 of 8 failures: "build something like Burocratik" and "make this into an installation" both route to critique instead of build.
2. **Accepted-pattern counting is undefined** ([ROUTER.md](docs/policies/ROUTER.md) 10). "SaaS dashboard with 17 cards and glassmorphism" is either 3 acceptances (proceeds) or 4 (router halts) depending on how rows are counted. At the boundary the escape hatch re-creates the fight it was built to end.
3. **"portfolio" does not distinguish container from contents.** "Something cool for my portfolio" scores one clean signal → High confidence → builds a website, when it probably meant a piece to put in one.
4. **Nothing routes to the restart procedure.** Section 11 is complete but no signal fires on "scrap the direction"; you only reach it by knowing it exists.

---

## 0.2.0 — 2026-08-21

Restructured after an independent audit of v0.1.0. **71 files to 49.** No rule was lost; several got one home instead of four.

### Behaviour changes

- **Scorecard moved out of the author's session.** Self-scoring a direction you just wrote clusters at 4 and measures nothing. Scoring now happens at S5 by a Reviewer with no build context, and **every score below 4 must cite a specific comparison** that does it better. G1 uses a qualitative 10-question check instead.
  *Cause: the audit could find no mechanism preventing a generous 44/50 every time, which invalidated the primary quality claim.*
- **Added accepted patterns** ([ROUTER.md](docs/policies/ROUTER.md) §10). A blocking anti-generic pattern can be chosen deliberately — declared in `PROJECT.md` before it is built, with a reason, maximum three. It drops to a Note and stays visible.
  *Cause: stress-testing "build a SaaS dashboard with 17 cards and glassmorphism" showed the system would block a build the user explicitly asked for. The rules assumed genericness always came from the tool.*
- **Added direction restart** ([ROUTER.md](docs/policies/ROUTER.md) §11): what survives, what dies, and a requirement to write down why the old direction failed before writing the new one.
  *Cause: the most common creative event had no defined path, so the default was quietly patching a dead direction.*
- **Required document set cut to four** — `PROJECT`, `DESIGN`, `HANDOFF`, `QA`. Everything else is conditional with a stated trigger.
  *Cause: `TASKS.md` and `ASSETS.md` on a two-day experiment are ceremony.*

### Structural changes

| Change | From | To | Cause |
|---|---|---|---|
| Roles | 12 | 5 | Accessibility, performance, and portfolio "roles" were already review lenses. **A lens is not an agent.** |
| Review lenses | 9 | 5 | Conversion pulled toward the SaaS patterns the system rejects; accessibility and performance moved to mechanical QA |
| Modes | 7 | 5 | `benchmark` had no routing behaviour — it is a maintenance activity, now in this file. Client and portfolio differed by a flag, not a mode. |
| Skills | 16 | 5 | Nine were checklists or restatements wearing a skill header. Kept only files containing a method you could not derive from a policy. |
| Reference files | 4 | 2 | Two had zero inbound links |
| Automation | none | `scripts/check.py` | The link checker had already caught 7 real bugs during construction — demonstrated benefit, not speculative |

### Deleted

`examples/` (4) and `validation/` (4) — 8,871 words consumed by no workflow stage. `AGENT-ROLES.md` and `AUTONOMY-POLICY.md` folded into `WORKFLOW.md`. Nine skills folded into the policy documents that already owned their rules. `modes/benchmark.md` folded into this file.

### Split

`DESIGN-TASTE.md` into three, so a motion task loads ~900 words instead of 2,652: [DESIGN-TASTE.md](docs/policies/DESIGN-TASTE.md), [DESIGN-MOTION.md](docs/policies/DESIGN-MOTION.md), [DESIGN-ASSETS.md](docs/policies/DESIGN-ASSETS.md).

### Known weaknesses carried forward

1. **Never used on a real project.** Every claim about whether this helps is untested.
2. **Anchored scoring is better, not proven.** Requiring a cited comparison should stop score inflation; whether it does is unmeasured.
3. **Four budget rows are unverified**, including both prices the recommended ₹2,649 configuration depends on.
4. **The Low-confidence router path is still untested** — the v0.1.0 dry runs were all clear cases.
5. **No mode covers installations or physical computing.** `game-experiment` is the least-wrong fit and its defaults (DOM-first, desktop, keyboard) are all wrong for one.

---

## 0.1.0 — 2026-08-21

Initial system. 71 files. Validated by dry run only.

Superseded the same day, after an audit found: **49 verbatim duplicated sentences** across files, 2 orphan files, 8,871 words with no consumer, and a self-scored quality mechanism with no anchor.

**The lesson worth keeping:** building to a file-count specification produced scaffolding that served the specification rather than the user. The audit's most useful question was not "is this correct?" but **"who reads this, and what decision does it change?"** Eleven files could not answer it.

---

## Validation status

**READY FOR V1 VALIDATION** — not v1.0.0.

Three real-world tests are defined in [tests/validation-protocol.md](tests/validation-protocol.md).
**None have been run.** Builder OS does not earn the v1.0.0 tag until at least Test A and Test B
are complete, because nothing before that point is evidence about real work.

Before day 1: `corepack enable` (pnpm is not installed) · confirm the Cursor India and ChatGPT
prices **at checkout** and date them in [BUDGET-POLICY.md](docs/policies/BUDGET-POLICY.md) · record your baseline
honestly — how long did your last comparable project take, and what would you have shipped?

---

## The change process

**A retrospective proposes. Tanishk approves. Only then does a file change.** Nothing else may
mutate Builder OS — not a build session, not a review, not a good idea mid-project.

| Step | Who | Output |
|---|---|---|
| Observation | Anyone, during work | A line in the project's `RETROSPECTIVE.md` |
| Lesson candidate | Strategist at S6 | Passes all four qualification tests, or is dropped |
| Change proposal | Strategist | The block in [templates/RETROSPECTIVE.md](templates/RETROSPECTIVE.md) 4b |
| **Approval** | **Tanishk. Always.** | approve · defer · reject |
| Change | Strategist | One file, exactly as the proposal quoted it |
| **Regression** | Deterministic | `python scripts/check.py` · plus [tests/router-cases.md](tests/router-cases.md) if routing was touched |
| Log | Strategist | An entry below, naming the **cause** |

**If a regression check fails, revert.** The system is text; rollback is free and should be used
rather than debated.

**Rejected and deferred proposals are not logged here** — they stay in the project's retrospective.
This file records what changed, not what was considered.

### Additions require evidence

After V1 the burden inverts: the default answer to any addition is no.

| To add | Evidence required |
|---|---|
| A new **mode** | Multiple real projects routed badly, *and* a genuinely distinct workflow — different documents, questions, gates, QA. Not just different subject matter. |
| A new **skill** | A method you could not derive from an existing policy, needed on two projects. A checklist belongs in a policy. |
| A new **policy** | The same decision made badly twice for lack of a stated rule. |
| A new **script** | The manual version ran three times and caught something at least once. |
| A new **role** | **Unique authority** — something it can approve or reject that no existing role can. A review lens is not a role. |
| A new **document** | A named consumer, a stage, and a decision it changes. If it cannot answer all three, it is a section of an existing file. |

---

## How to log a change

```markdown
## 0.x.y — YYYY-MM-DD

### Changed
- <what> in <file> — because <what happened, on which project>
```

Log removals too — a deleted rule is as informative as an added one. If a retrospective changed nothing, write that with the reason: a run of "nothing changed" entries means either the system is stable or the retrospectives are not honest, and it is worth knowing which.
