#!/usr/bin/env python3
"""Break kept code that the removed Decision Runtime suites used to guard.

The runtime left in 2.5; the document resolver and the batch dependency check did
not, so their deliberate breaks stay here. Every one must turn its suite red.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from harness import mutation_ledger  # noqa: E402

CHECK = ROOT / "scripts" / "check.py"
ECONOMICS = ROOT / "src" / "ariadne_engine" / "economics.py"

BREAKS = (
    ('weaken batch independence', ECONOMICS, 'test-engine-core.py', (
        ('    depends = {str(key): {str(item) for item in (value or [])} for key, value in dict(depends_on or {}).items()}\n    ids = {str(question.get("question_id", "")) for question in questions or ()}',
         '    return []\n    depends = {str(key): {str(item) for item in (value or [])} for key, value in dict(depends_on or {}).items()}\n    ids = {str(question.get("question_id", "")) for question in questions or ()}'),
    )),
    ('let the document resolver take the first match', CHECK, 'test-writing-architecture.py', (
        ('    if len(matches) > 1:\n        raise DocumentResolutionError(\n            "AMBIGUOUS_DOCUMENT", wanted, "found " + ", ".join(sorted(matches)))',
         '    if False:\n        pass'),
    )),
    ('let the document resolver ignore a missing document', CHECK, 'test-writing-architecture.py', (
        ('    if not matches:\n        raise DocumentResolutionError(\n            "DOCUMENT_NOT_FOUND", wanted,\n            "searched " + ", ".join(DOCUMENT_DIRECTORIES))',
         '    if not matches:\n        return wanted'),
    )),
    ('let the document resolver accept path traversal', CHECK, 'test-writing-architecture.py', (
        ('    if any(part == ".." for part in parts):\n        return "path traversal is not a document identity"',
         '    if False:\n        return ""'),
    )),
    ('let the document resolver accept absolute paths', CHECK, 'test-writing-architecture.py', (
        ('    if os.path.isabs(text) or os.path.splitdrive(text)[0] or text[:1] in ("/", "\\\\"):\n        return "an absolute path is not a document identity"',
         '    if False:\n        return ""'),
    )),
    ('let the document resolver skip its containment check', CHECK, 'test-writing-architecture.py', (
        ('DOCUMENT_DIRECTORIES = (".", "docs/guides", "docs/policies", "docs")',
         'DOCUMENT_DIRECTORIES = (".", "docs/guides", "docs/policies", "docs", "..")'),
        ('        if candidate == ".." or candidate.startswith("../"):\n            raise DocumentResolutionError(\n                "UNSAFE_DOCUMENT_NAME", str(name), f"resolved to {candidate}, outside the repository")',
         '        if False:\n            pass'),
    )),
    ('let the document resolver search the whole repository', CHECK, 'test-writing-architecture.py', (
        ('DOCUMENT_DIRECTORIES = (".", "docs/guides", "docs/policies", "docs")',
         'DOCUMENT_DIRECTORIES = (".", "docs", "docs/guides", "docs/policies",\n                          "benchmarks/results", "dist", "src", "scripts")'),
    )),
)


def green(suite: str) -> bool:
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / suite)], cwd=str(ROOT),
        capture_output=True, timeout=1800, stdin=subprocess.DEVNULL,
    ).returncode == 0


def main() -> int:
    for suite in sorted({row[2] for row in BREAKS}):
        if not green(suite):
            print(f"{suite} is not green to begin with; breaks cannot be judged")
            return 1
    missed = 0
    for index, (rule, target, suite, edits) in enumerate(BREAKS, start=1):
        source = target.read_text(encoding="utf-8")
        mutated = source
        for before, after in edits:
            if before not in mutated:
                print(f"NOT-APPLIED  M{index:02d}  {rule}")
                missed += 1
                break
            mutated = mutated.replace(before, after, 1)
        else:
            with mutation_ledger.mutation_transaction(
                ROOT, harness="carried-mutations", mutation_id=f"M{index:02d}", targets=[target],
            ) as report:
                target.write_text(mutated, encoding="utf-8")
                caught = not green(suite)
            restored = bool((report.get("restoration") or {}).get("restored"))
            missed += not (caught and restored)
            print(f"{'caught' if caught else 'SURVIVED'}  M{index:02d}  {rule}")
            if not restored:
                print(f"RESTORATION NOT PROVEN  M{index:02d}")
    print(f"\n{len(BREAKS) - missed}/{len(BREAKS)} mutations caught")
    return 1 if missed else 0


if __name__ == "__main__":
    raise SystemExit(main())
