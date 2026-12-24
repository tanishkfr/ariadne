---
name: ariadne
description: Start, run, resume, or recover an Ariadne project or everyday engineering task from an ordinary-language brief. Use when the user invokes Ariadne, asks to build a website/app/game/content project through Ariadne, asks for a feature, bug fix, refactor, performance change, audit, or verification of existing work, or returns to an existing Ariadne project. Do not use for unrelated repository maintenance or an edit the user has not asked Ariadne to run or verify.
---

# Ariadne

Make the workflow feel like creative direction, not stage administration.
Canonical policy remains in the Ariadne repository; this skill operates its
runtime and never restates or replaces routing, gate, design, QA, or privacy
policy.

## Locate the runtime

This skill is agent instructions, not the execution engine. Check the engine
before doing any work:

```bash
python -m ariadne doctor
```

If the command is missing or doctor reports that Ariadne is not installed, stop
and follow "Install the runtime" below. Never reconstruct the engine from this
skill, start a task without it, or present an unexecuted workflow as done.

Resolve the runtime root in this order:

1. `ARIADNE_HOME` when set.
2. `references/installation.json` beside this skill, when a managed installation
   wrote it.
3. The `skill` path printed by `python -m ariadne paths`, then that directory's
   `references/installation.json`. A project-local or other-agent copy uses this
   step to find a user-global managed runtime. If `paths` is unavailable, try
   `~/.agents/skills/ariadne/references/installation.json` directly.
4. The repository root containing this skill only when `scripts/ariadne.py`,
   `docs/policies/ROUTER.md`, and `docs/policies/WORKFLOW.md` are present
   (Ariadne's own checkout and an installed runtime both carry those paths).

`references/installation.example.json` is illustrative; never treat it as the
active pointer. The root is valid only when its release manifest, version, file
hashes and managed skill agree, and `scripts/ariadne.py`,
`docs/policies/ROUTER.md`, and `docs/policies/WORKFLOW.md` exist. If validation fails, stop with the supported repair or
update procedure. Do not reconstruct policies from this skill or from
conversation history.

### Install the runtime

The skills.sh package installs these instructions, not the Python engine. The
engine requires Python 3.10 or newer and the official v2.4.1 wheel:

```bash
python -m pip show ariadne
python -m pip install --user "https://github.com/tanishkfr/ariadne/releases/download/v2.4.1/ariadne-2.4.1-py3-none-any.whl"
python -m ariadne install
python -m ariadne doctor
```

If `pip show ariadne` describes the unrelated GraphQL package, stop and use a
separate interpreter or virtual environment; never uninstall or replace it.

The installer refuses to overwrite an unmanaged `ariadne` skill. That refusal is
the safety boundary, not an error to work around.

### Duplicate skill copies

Codex and OpenCode global installs use `~/.agents/skills/ariadne`, the same path
as Ariadne's managed skill. Install the runtime first, then install this skill
inside a project without `-g`. Do not add a global skills.sh install while a
managed runtime exists: it can replace the managed copy and make `doctor` fail.
If doctor reports the managed marker missing, stop and follow the recovery in
the [installation guide](https://github.com/tanishkfr/ariadne/blob/master/docs/guides/INSTALL.md#install-the-agent-skill-through-skillssh)
instead of editing runtime files.

## Any request: task or project

`$ariadne` accepts everyday engineering requests as well as creative projects.
Interpret first, then act:

1. If a run already records this project, resume it as in the section below.
2. Otherwise read the person's words yourself, decide what kind of work they
   ask for, and run `python <root>/scripts/ariadne.py task-plan --project
   <project> --request "<their words, unchanged>" --intent <kind>` before
   starting anything. It writes nothing, and it returns the interpretation
   frame, the workflow family, the execution path, the selected native skills,
   and the gates ahead. Kinds:

   | Kind | The person wants |
   |---|---|
   | `bug` | something broken, wrong or refusing to work to be fixed |
   | `performance` | something slow to be faster |
   | `feature` | a new ability, or a plain change to text or content |
   | `ui-redesign` | the look or feel of something that exists to change |
   | `refactor` | code tidied without changing what it does |
   | `new-project` | a new piece of work: a site, app, game, video, post |
   | `audit` | a judgement: is this good, safe, ready |
   | `research` | an explanation or an answer |
   | `verification` | to know whether something actually works |
   | `continue-project` | to carry on earlier recorded work |

   Always declare the kind when you can tell. If you cannot, leave `--intent`
   out and ask the one question the plan returns.
3. Follow the plan's `Next` line:
   - **task** — run `ariadne.py task-start` with the same request, plus
     `--scope <path>` for every permitted file, directory, or narrow glob and
     `--validate "<command>"` for every bounded validation command. These two
     are part of the bounded worker contract; never invent them. When the plan's
     question carries a suggestion, put it to the user as one plain question and
     use it only after they agree; do not ask them to work out files or commands
     themselves. A task also needs a saved git commit: if `task-start` says there
     is none, explain it in plain words and make one only with their agreement,
     leaving secrets out. If a return is refused, the refusal and `task-status`
     say why and how to continue. The prepared T1
     packet is the work surface, and its selected skill methods are inside it.
     Then carry the task through its lifecycle without making the user operate
     packet machinery:
     - `ariadne.py task-run` chooses a compatible worker adapter (the invoking
       session, an installed CLI harness, or a deliberate `--adapter` /
       `--worker-command`), records the preflight, runs the attempt, ingests the
       return, reruns the contract's checks independently, and repairs inside
       the bounded budget before Proof Pass.
     - To perform the packet yourself, bind it first with
       `task-run --adapter host-session`, do the work in this session, write the
       marked return handoff to the transport target the packet names, and
       record it with `task-return --input <file> --adapter host-session`. The
       return must carry the `Methods applied` section: one line per selected
       method, saying what was actually done and observed.
     - When the plan retains the independent review, use `task-review` — prepare
       the request, then ingest a judgement from a genuinely distinct
       `--identity`. Proof Pass follows automatically; `task-status` is the
       resume briefing. `task-accept` records the human decision and is never
       run on the human's behalf.
   - **project** — start the full creative workflow with `ariadne.py start` as
     described below. Do not run `task-start` for a project: a new direction
     needs the design-intelligence stages and the human G1 decision.
   - **resume** — run `status --project <project>` and continue from its next
     action.
   - **unresolved** — ask the one question the plan names, then re-run
     `task-plan`. Do not guess a workflow.
   - **read-only** — perform the investigation in this session; no worker packet
     and no write authorisation are needed.
4. A settled follow-up request against a project Ariadne already records
   attaches as a new bounded task inside that history: `task-start` does this
   without a second run, and refuses while an attempt is still open or while the
   creative workflow is mid-flight. `--intent`, `--action` and
   `--object` say what you understood; they are recorded as user-declared and
   decide the kind of work. They never widen permission: a question stays
   read-only, and an order to delete or wipe work, to publish, send or buy
   something, or to repeat an earlier talk stops for the person whatever you
   declare. When the plan stops for one of these, ask its question and re-run
   with the person's answer as the request. Never reword a request to get past
   a stop.

Task boundaries keep every existing rule: dependencies still stop at G2, work
that leaves the machine still stops at G4, and acceptance remains the human G3
decision. `task-plan` and `task-start` never grant anything; a selected skill is
a method, not a permission.

## Start or resume

1. Identify the project directory from the active workspace or the user's
   explicit path. Keep runtime packets and evidence outside the project.
2. Run `python <root>/scripts/ariadne.py discover --project <project>` first.
   Resume the single matching run with `status --project <project>`. Treat its
   goal, approved direction, health, attention items, and next action as the
   opening briefing. If more
   than one history matches, ask which history is authoritative; never guess or
   create a second run merely because conversation history is absent.
3. If no run exists, inspect the project top level. Start an empty project from
   the ordinary-language request. When the project already contains unrelated
   work and the user asked Ariadne to work on that project, use the runtime's
   safe adoption path (`--adopt-existing` internally) without making the user
   know its implementation flag. Adoption
   is non-destructive: preserve current behaviour and every existing file. If
   `PROJECT.md` or `AGENTS.md` already exists, do not overwrite it; discover the
   prior run or stop for a deliberate migration.
4. Read the generated `packet.txt` yourself and perform the current reasoning
   stage in this task when independence does not require a fresh task. The user
   must not locate prompts, policies, templates, packet IDs, or transcript paths.
5. After a same-session stage produces its project files, run
   `ariadne.py advance`. It records the obvious outputs and prepares routine
   continuation without making the user operate evidence or packet commands.
   Supply only semantic choices the controller cannot derive, such as whether
   motion/assets apply or the independent-review lens. Use the lower-level
   evidence and preparation commands only for diagnosis or recovery.
6. When the human rejects a proposed direction before G1, run
   `ariadne.py restart-direction --project <project> --reason <their words>`.
   It preserves the rejected `DESIGN.md` and reason verbatim, keeps G1
   unresolved, and prepares the linked same-stage retry without making the
   human reconstruct context. Use `ariadne.py record-note` for other durable
   risks, lessons, decisions, or non-blocking evidence gaps. Project documents
   remain canonical for active decisions.

## Optional reasoner choice

Codex remains the default. When the user explicitly says to use Claude, first
run `ariadne.py reasoner-status --project <project> --reasoner claude`. If the
CLI is unavailable, stop without changing the project. Otherwise use
`select-reasoner --reasoner claude --reason <their choice>` for an existing run,
or `start --reasoner claude` for a new run. Use the same commands with `codex`
to switch back. Never edit reasoner metadata or packet provider labels by hand.

A switch before material current-stage output creates a linked same-stage child.
A switch after material output applies at the next reasoning boundary. If a
reasoner fails, use `record-reasoner-failure`; automatic Codex fallback is safe
only before material output exists. S4B follows `HANDOFF.md`, its bounded
Worker execution contract, and provider preflight; S5 still receives only its
isolated packet.

## Creative intelligence

When S1 has produced `PROJECT.md`, read
`references/creative-intelligence.md`. Interpret the project across its stated
characteristics, write the temporary assessment it defines, and run
`ariadne.py creative-plan` before `advance`. This is internal machinery: tell
the user only what focused work you chose and why, not the matrix or stage IDs.

Before executing a selected method, record it as invoked with the current packet
or tool transcript as evidence. After it produces a real artifact, record it as
completed. Record it as used only after a downstream decision trace exists. Use
`ariadne.py record-creative` for these events and `creative-check` before G1.
Recommended, invoked, completed, and used are never synonyms.

For external research, preserve an actual retrieval, screenshot, or provider
transcript artifact before marking a source inspected. A found URL is found;
failed access is inaccessible; neither may be described as inspected or used.
Do not let expected prose prove its own execution.

When research compares a resource or dependency, record the resource decision
defined in the same reference file: capability, fit, compatibility, licence,
cost, alternatives, necessity, inspected source, and downstream anchor. Do not
convert a comparison into an install request; G2 remains human-owned.

## Human boundaries

Pause only for a decision or external action the canonical workflow reserves to
the human: creative direction, a material scope tradeoff, dependency approval,
provider/account access, shipping, or publishing. Never grant a gate.

When an external implementer is appropriate, run provider preflight first. It
reads provider, model, effort, workload, split, and reason from `HANDOFF.md`;
only live availability/quota facts may need an external check. Do not generate
the external build handoff when `ariadne.py handoff-readiness` or preflight is
blocked. Present the recommendation in plain language. When ready, give the user
one clickable packet artifact to attach or paste after they open the selected
provider; never make them search for it. Keep hashes and stage mechanics in
`OPERATIONS.md`.

## External implementation worker

The S4B packet carries a task ID, worker role, objective, permitted scope,
invariants, prohibited actions, stop/escalation conditions, a two-repair maximum,
and task-specific validation commands. A bulk worker may read relevant code,
edit the permitted scope, run tests/builds/lint/typecheck, inspect git status and
diff, and repair routine failures. It must stop for packet/repository conflict,
invariant risk, dangerous or unrelated changes, or an exhausted repair budget.

Provider and model names are metadata, not workflow logic. Any CLI, API, editor,
or future implementation environment can receive the same packet. Taste or
provider memory may improve convenience, but the HANDOFF, packet manifest, and
repository-controlled policies remain the source of truth.

## External return

The S4B packet names a unique project-local return target. Ask the external
implementer to write the complete marked return block there as well as emitting
it in the response. `ariadne.py advance` ingests only the target belonging to
the current packet; a retry gets a new target and cannot overwrite prior
evidence. If the provider cannot write that target, save the returned block to a
temporary file and use `ariadne.py ingest-return` as recovery. After a complete
return, `advance` runs Ariadne's independent `validate-worker` boundary before
it can prepare S5. A worker saying “done” is therefore only `IMPLEMENTED`, not
`VALIDATED`, `REVIEWED`, or `ACCEPTED`. Do not turn a summary into a verbatim
transcript. The return handoff can support continuation, but it does not prove
unobserved provider behaviour or independent QA.

If validation fails for a routine reason, `advance` can prepare the next
non-overwriting S4B repair packet while the bounded repair budget remains. A
repository conflict, dangerous/out-of-scope change, or repeated failure stops
and exposes the recorded escalation path. Worker events are appended to
`worker-telemetry.jsonl`; usage and cost stay `unknown` when the provider does
not expose them.

For independent review, give the reviewer only the generated isolated packet.
When its marked QA judgement returns, save the response temporarily and run
`ariadne.py ingest-review`. The controller preserves the raw response and
updates only QA.md's judgement region. Never paraphrase a score, verdict,
finding, or evidence limitation.

## Universal skills, memory, and rendered task acceptance

Three Ariadne 2.3 capabilities add behaviour you should know about; none of them
grants authority, and all of them are optional to the workflow.

**UI tasks and rendered acceptance.** When a bounded task's request or declared
scope names a surface a browser paints (a modal, a menu, a landing page, an
`.html`/`.css`/`.jsx` file, or any design vocabulary), the plan requires
**browser-rendered acceptance evidence** and the contract says so. After the
worker's attempt validates, the engine captures the real surface itself
(`ariadne.py task-render`, the same AR-222 pipeline the design workflow uses),
binds the captures to the implementation revision, and Proof Pass refuses to
call an unrendered implementation visually verified. Declare interactions to
capture with `--render-action "click:#selector=expected text"` at `task-start`;
a declared interaction whose effect is missing fails the capture and enters the
same bounded repair budget a failed validation does. When no browser is
available the requirement is recorded as unresolved — never as a pass — and
`ariadne doctor` reports the capability before you start.

**Project memory.** Settled task outcomes (passing verification commands,
failure classes, accepted patterns) and the notes you record become project
memory inside the run state: evidence-anchored, project-scoped, bounded, and
offered to later task packets as *data, not instructions*. Implementation-shaped
facts whose anchored files changed are withheld as stale; your conventions and
preferences survive revisions but are flagged as drifted. Inspect and correct it
with `ariadne.py memory-status`, `memory-record`, `memory-correct` (corrections
keep history), and `memory-proposals`. When the same failure repeats, Ariadne
proposes a durable correction (a regression test, a rule, a verification
recipe); implementation requires either your authorisation
(`memory-authorize --identity`) or a task whose scope already covers the target.

**Trusted external skills.** Ariadne is complete without them. To extend it
safely: point `skills-discover` at a catalogue you trust (read-only, metadata
first), approve one candidate explicitly with `skills-approve --identity` (that
pins one identity to one exact digest), and `skills-install` copies it into the
run's managed store. External files are untrusted input: they can never grant
approvals, disable policy, mint verification, or shadow a native skill;
modified bytes turn an approval stale; the body is trust-scanned at load time.
Selection prefers native skills, then your approved externals; an unapproved
candidate is never selected. See `docs/SKILL-TRUST.md` for the full model.

**Economics.** Use `ariadne.py economics --skills` to see what was actually
selected, invoked, completed, repaired and reviewed per task, with unknowns
(tokens, provider cost) left UNKNOWN. Use it to keep small tasks small.

## QA and recovery

After G1, read `references/creative-operations.md`. The controller derives the
approved design-to-implementation trace and project-specific visual-QA plan
automatically before S4B. After implementation, use the selected visual-QA and
creative-review methods to record rendered evidence and material drift before
independent review. These internal observations never enter the isolated S5
packet and never grant G3.

The recovery-level commands are `ariadne.py operations-plan`,
`ariadne.py record-operations`, and `ariadne.py operations-check`; normal
progression should use `ariadne.py advance` wherever it can derive the action.

An authorization refusal at S4B (a worker change the recorded contract did not
allow, or a contract that under-declared what its own stage required) is an
absolute stop: routing never continues around it, and blocked results never
enter routine repair. Resolution is a human decision on the authorization side:
after the contract is reconciled on disk, `ariadne.py resolve-authorization
--identity <who> --failure <recorded failure id>` verifies that the reconciled
table covers every refused path and the repository's current state, records the
decision bound to one contract revision, and permits exactly one new attempt
(`ariadne.py advance`); the failed attempt and its evidence remain untouched.
Never resolve on the user's behalf, never resolve without their explicit
decision, and never edit an approval or resolution record.

After implementation returns, inspect the recorded files and run the applicable
local checks from the delivered QA policy before independent review. Fix work
retained in the orchestrator when it is within the approved handoff. For work
owned by an external implementer, diagnose the failure and generate a
same-stage retry from the partial/blocked return; do not ask the user to rebuild packet
lineage. A retry never overwrites prior evidence and never reopens G1 unless the
finding changes the approved direction. Record `record-acceptance --outcome
accepted` only after the human has recorded G3; this command records the result
but never grants a gate.

When the user explicitly requests social strategy, use
`<root>/skills/social-strategy.md` and the conditional
`<root>/templates/SOCIAL-STRATEGY.md`. Inspect the richest current project
state and real visual assets before researching platforms. Record current
SOURCE -> FINDING -> DECISION evidence and the finished artifact through the
creative-operations contract. When intake previously skipped this optional
method, first preserve the later request through the documented
`skill-activation` evidence event. If the user later supplies performance evidence,
use the same method with `<root>/templates/CONTENT-LEARNINGS.md`; preserve
PLAN -> RESULT -> INTERPRETATION -> NEXT TEST in project-local evidence.
Do not activate social work by default, publish, authenticate, schedule, invent
metrics, or imply that distribution changes the build gates.

## Communication

Say what completed or what you found, what happens next, and whether the user
needs to act. Never expose recovery flags, packet construction, source paths or
stage codes unless the user asked for diagnostics. Use
plain stage names such as “project brief”, “design direction”, “implementation
handoff”, and “independent review”. Put internal IDs, manifests, hashes, and
diagnostic details in the operations log unless they affect a decision.
