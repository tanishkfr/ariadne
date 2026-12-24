---
name: ariadne
description: Start, run, resume, or recover an Ariadne project or everyday engineering task from an ordinary-language request, and check that work reported as done really is. Use when the user invokes Ariadne, asks to build a website, app, game or content project through Ariadne, asks for a feature, bug fix, refactor, performance change, audit or verification through Ariadne, or returns to an existing Ariadne project. Do not use for unrelated repository maintenance or an edit the user has not asked Ariadne to run or verify.
---

# Ariadne

Ariadne does not take "done" on trust: it reruns the checks itself, rejects
changes outside the agreed files, and stops for the person at the decisions that
are theirs. Your job is to run it without making the person learn its stages.

## Before anything

This skill is agent instructions, not the Python engine. Check the engine:

```bash
python -m ariadne doctor
```

If that command is missing or says Ariadne is not installed, stop and install
it (below). Never imitate the engine by hand or report a step you did not run.

Find the runtime folder, `<root>`, in this order:

1. `ARIADNE_HOME`, when set.
2. `ariadne_root` in `references/installation.json` beside this skill.
3. Run `python -m ariadne paths`, take its `skill` folder and read that folder's
   `references/installation.json` (this is how a project copy finds a runtime
   installed for the user). The default is `~/.agents/skills/ariadne`.
4. The repository holding this skill, only if it has `scripts/ariadne.py`,
   `docs/policies/ROUTER.md` and `docs/policies/WORKFLOW.md`.

The same three files must exist in `<root>`. If they do not, stop and say what
is broken. `references/installation.example.json` is only an example.

### Install

Needs Python 3.10 or newer.

```bash
python -m pip show ariadne
python -m pip install --user "https://github.com/tanishkfr/ariadne/releases/download/v2.5.0/ariadne-2.5.0-py3-none-any.whl"
python -m ariadne install
python -m ariadne doctor
```

If `pip show ariadne` describes an unrelated GraphQL library, use a separate
Python environment; never uninstall it. The installer will not overwrite a
skill it does not manage. Install a project copy of this skill without `-g`:
a global copy can replace the managed one.

## A request

1. If Ariadne already records this project, resume it (next section).
2. Otherwise decide what kind of work the words ask for, and plan it. Planning
   writes nothing:

   ```bash
   python <root>/scripts/ariadne.py task-plan --project <project> --request "<their words, unchanged>" --intent <kind>
   ```

   | Kind | The person wants |
   |---|---|
   | `bug` | something broken or wrong to be fixed |
   | `performance` | something slow to be faster |
   | `feature` | a new ability, or a plain change to text or content |
   | `ui-redesign` | the look or feel of something existing to change |
   | `refactor` | code tidied without changing what it does |
   | `new-project` | a new site, app, game, video or post |
   | `audit` | a judgement: is this good, safe, ready |
   | `research` | an explanation or an answer |
   | `verification` | to know whether something actually works |
   | `continue-project` | to carry on earlier recorded work |

   If you cannot tell, leave `--intent` out and ask the one question it returns.
   The kind never widens permission: a question stays read-only, and a request
   to delete work, publish, send, buy or repeat an earlier talk stops for the
   person. Never reword a request to get past a stop.
3. Follow the plan's `Next` line:
   - **task**: `task-start` with the same request, plus `--scope <path>` for each
     file or folder that may change and `--validate "<command>"` for each check.
     Never invent these. If the plan suggests them, ask the person one plain
     yes-or-no question first. A task needs a saved git commit; if there is
     none, explain that and make one only if they agree, leaving secrets out.
   - **project**: `start` (below). Do not use `task-start` for a new direction.
   - **resume**: `status --project <project>`, then its next action.
   - **unresolved**: ask the named question and plan again. Do not guess.
   - **read-only**: investigate here; change nothing.

A follow-up on a recorded project is a new `task-start` in the same history.

### Running a task

- `ariadne.py task-run` picks a worker, runs it, reruns the checks itself and
  repairs within a fixed limit.
- To do the work yourself: `task-run --adapter host-session`, do it, write the
  marked return handoff to the path the job sheet names (include the
  `Methods applied` section: what you did and saw), then
  `task-return --input <file> --adapter host-session`.
- If an independent review is asked for, `task-review` needs a judgement from a
  different identity than the worker.
- `task-status` explains where things stand. `task-accept` records the person's
  decision; never run it for them.

A worker saying "done" means only implemented, not checked, reviewed or
accepted. If a return is refused, say why and how to continue.

## A project

1. Keep runtime files outside the project folder.
2. `python <root>/scripts/ariadne.py discover --project <project>` first. One
   match: `status --project <project>` and brief the person on goal, approved
   direction, problems and next step. Several: ask which is authoritative. Never
   create a second history just because the chat is new.
3. No run: start from the person's words. If the folder already holds other
   work, adopt it without overwriting anything (`--adopt-existing`). If
   `PROJECT.md` or `AGENTS.md` already exist, find the earlier run or stop.
4. Read the generated `packet.txt` yourself and do that stage, unless it needs a
   separate fresh session (independent review does). The person never handles
   packets, paths or stage codes.
5. `ariadne.py advance` records the output and prepares the next step.
6. A rejected direction: `restart-direction --project <project> --reason <their words>`.
   Other risks and decisions: `record-note`.

### Creative work

After the project brief exists, read `references/creative-intelligence.md`,
write the assessment it describes and run `creative-plan`. Record each method
honestly with `record-creative`: recommended, invoked, completed and used are
different things. A link is found, not inspected, until you saved what you saw.
Run `creative-check` before asking for the direction decision. A later optional
method is added with a `skill-activation` event.

After direction approval, read `references/creative-operations.md`. Record the
build, screenshots and reviews with `record-operations`, check with
`operations-check` (`operations-plan` rebuilds a missing trace).

Ariadne's records in `.ariadne/` are written only by these commands. Never edit
one by hand. If you deliberately changed a recorded document, run
`record-revision --project <project> --file <document> --reason "<why>"`.

Social posts are planned only when asked: use `<root>/skills/social-strategy.md`.
Never publish, sign in, schedule or invent numbers.

### Building and review

- Run `handoff-readiness` and the provider preflight before handing the build to
  another tool; if either blocks, do not send it. Give the person one file to
  paste, in plain words.
- `advance` reads the worker's return from the path the job sheet names
  (`ingest-return` recovers one saved elsewhere), then `validate-worker` checks
  it independently. A failed check can get a same-stage retry, never an
  overwrite. Scope breaks and repeated failures stop for the person.
- Give the reviewer only the review packet. Save the reply and run
  `ingest-review`. Never paraphrase a score or finding.
- Run `record-acceptance --outcome accepted` only after the person has accepted.
- A blocked permission at build time stays blocked. Only after the person
  decides and the contract is fixed: `resolve-authorization --identity <who>
  --failure <id>`.
- Worker events are logged in `worker-telemetry.jsonl`; unknown cost stays
  unknown.

### Other choices

- Codex is the default reasoner. Only if the person asks for Claude:
  `reasoner-status`, then `select-reasoner` (or `start --reasoner claude`). A
  failure is recorded with `record-reasoner-failure`. Never edit reasoner data.
- Work with a screen needs real browser captures (`task-render`). Without a
  browser it stays unproven, never passed.
- Project memory: `memory-status`, `memory-record`, `memory-correct`.
- Outside skills are never used until approved (`skills-discover`,
  `skills-approve`, `skills-install`).

## What only the person decides

Creative direction, major scope changes, new dependencies, account access,
acceptance, shipping and publishing. Never grant a gate, approve your own work
or edit an approval record.

## How to talk

Say what finished or what you found, what happens next, and whether they need to
act. Use plain stage names: project brief, design direction, build plan, build,
independent review. Keep IDs and hashes out unless they change a decision.
