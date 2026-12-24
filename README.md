![Ariadne banner](assets/ariadne-banner.png)

# Ariadne

**It catches an AI that says "done" when it is not.**

You ask an AI agent for a change. It tells you the work is finished. Ariadne does
not take its word for it: it runs your checks itself, compares what changed with
what was allowed, and writes down what is proven and what is not.

| The worker | Ariadne says |
|---|---|
| Did the work and the check passes | accepted, with a receipt |
| Says it is done but the check fails | not validated |
| Changed something it was not allowed to | refused |

[Install](#install) · [Documentation](#documentation) · [Release v2.5.0](https://github.com/tanishkfr/ariadne/releases/tag/v2.5.0)

## What it does

- **Agrees the job first.** Which files may change and which command proves it.
- **Checks independently.** A worker's summary is input to the check, not the result.
- **Stops for you.** Direction, new dependencies, acceptance, shipping and publishing stay your decisions.
- **Remembers where it was.** Interrupted or failed work stays visible and can be resumed.
- **Says what it did not check.** A missing browser or provider is recorded as unknown, never as a pass.

It also has a longer workflow for new creative projects (brief, direction, build,
independent review). That workflow organises the work and keeps evidence. It has
not been shown to make designs better: in our one small comparison the difference
was within the spread between two runs of the same setup, and it cost about twice
as much.

## Install

You need Python 3.10 or newer, git, and an AI coding agent (Codex, Claude Code
or OpenCode). Ariadne itself needs no paid service and has no dependencies.

Ariadne is not on PyPI: the name `ariadne` there belongs to an unrelated GraphQL
library. Install from the GitHub release.

```bash
python -m pip show ariadne
python -m pip install --user "https://github.com/tanishkfr/ariadne/releases/download/v2.5.0/ariadne-2.5.0-py3-none-any.whl"
python -m ariadne install
python -m ariadne doctor
```

If `pip show ariadne` describes a GraphQL library, use a separate Python
environment. `python -m ariadne --version` prints the installed version.

### Tell your agent about it

The install above adds the `ariadne` skill for **Codex** at
`~/.agents/skills/ariadne`.

For **Claude Code**, run this inside your project (it writes
`.claude/skills/ariadne`):

```bash
npx skills add tanishkfr/ariadne --skill ariadne -a claude-code
```

For **OpenCode** or another agent that reads project skills, run this inside your
project (it writes `.agents/skills/ariadne`):

```bash
npx skills add tanishkfr/ariadne --skill ariadne
```

These copy instructions only; the engine comes from the install above. Do not add
`-g` for Codex or OpenCode: a global copy replaces the skill Ariadne manages.
Details: [Installation](docs/guides/INSTALL.md).

## Use it

Open your agent in the project, invoke the `ariadne` skill (`$ariadne` in
Codex), and say what you want in ordinary words:

> Fix the failing login check, add a test for it, and prove it works.

Ariadne works out what kind of job it is, asks you to confirm the files and the
check, hands the job to a worker, reruns the check itself and reports the result.
It never records your approval for you.

Without any AI, you can watch the engine work:

```bash
python examples/01_basic_task.py
python examples/02_approval_boundary.py
```

`python -m ariadne --help` shows the setup commands; `python -m ariadne
--help-all` lists every work command.

## What is tested, and what is not

| | |
|---|---|
| Windows | Tested on one machine |
| macOS, Linux | Same code, not run for 2.5.0 |
| Codex | Default agent; skill install checked on Windows |
| Claude Code, OpenCode | Skill folder layout checked; a live session was not |
| Browser checks | Optional. Without a browser, visual work stays unproven |

## Limits you should know

- It is not a sandbox. The check commands you approve run with your own rights.
- Its records are ordinary local files. It notices a hand edit to its creative
  records, but it is not tamper-proof against someone who also edits its run folder.
- It cannot make a model immune to instructions hidden in web pages or files.
- Releases are protected by checksums, not signed by the maintainer.
- A "passed" receipt means those requirements were checked, not that the work is
  free of bugs.

More: [Trust boundaries](docs/guides/TRUST.md), [platform and host limits](docs/HOSTS-AND-LIMITS.md).

## Update and remove

```bash
python -m ariadne update
python -m ariadne rollback
```

```bash
python -m ariadne uninstall
python -m pip uninstall ariadne
```

The first command removes the runtime and the managed skill and keeps your
Projects, project documents, evidence, source files and edited instructions. The
second removes the launcher.

## Documentation

- [Quick start](docs/guides/QUICKSTART.md) · [Installation](docs/guides/INSTALL.md) · [Getting started](docs/guides/GETTING-STARTED.md)
- [Updates and rollback](docs/guides/UPDATE.md) · [Troubleshooting](docs/guides/TROUBLESHOOTING.md) · [Coming from 1.x](docs/guides/MIGRATING-v1-to-v2.md)
- [Trust boundaries](docs/guides/TRUST.md) · [Outside skills](docs/SKILL-TRUST.md) · [Privacy](docs/policies/PRIVACY-POLICY.md)
- [Workflow](docs/policies/WORKFLOW.md) · [Examples](examples/README.md) · [Benchmarks](benchmarks/README.md)
- [Release notes](RELEASE-NOTES.md) · [Changelog](CHANGELOG.md)

## Licence

[Apache License 2.0](LICENSE). For security reports, open a private security
advisory on the repository, with the version, the command and the smallest
reproduction.
