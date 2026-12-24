# Self-test of scripts/install-claude-reasoner-skill.py, moved out of the shipped file. It runs in that module's
# globals (see its self_test), so every name below resolves exactly as it did there.
# ruff: noqa: F821


@contextlib.contextmanager
def self_test_workspace():
    path = ROOT / "validation" / f"claude-skill-self-test-{uuid.uuid4().hex}"
    path.mkdir()
    try:
        yield path
    finally:
        if path.exists():
            shutil.rmtree(path)


def self_test() -> int:
    cases = []

    def case(name: str, passed: bool) -> None:
        cases.append((name, passed))

    with self_test_workspace() as workspace:
        target = workspace / "skill-self-test-target" / "ariadne"
        install(target, require_cli=False)
        case("optional Claude skill installs and verifies (positive control)", not verify(target))
        skill = target / "SKILL.md"
        skill.write_text(skill.read_text(encoding="utf-8") + "drift\n", encoding="utf-8")
        case("optional skill drift is detected", any("drifted" in item for item in verify(target)))
        install(target, require_cli=False)
        uninstall(target)
        case("optional skill can be removed without touching Ariadne", not target.exists() and ROOT.is_dir())

        unavailable = workspace / "unavailable" / "ariadne"
        original = cli_available
        try:
            globals()["cli_available"] = lambda which=shutil.which: False
            try:
                install(unavailable)
                missing_cli_blocked = False
            except InstallError:
                missing_cli_blocked = True
        finally:
            globals()["cli_available"] = original
        case("missing Claude CLI blocks the optional install", missing_cli_blocked and not unavailable.exists())

        unmanaged = workspace / "unmanaged" / "ariadne"
        unmanaged.mkdir(parents=True)
        (unmanaged / "SKILL.md").write_text("personal skill\n", encoding="utf-8")
        try:
            install(unmanaged, require_cli=False)
            unmanaged_blocked = False
        except InstallError:
            unmanaged_blocked = True
        case("unmanaged Claude skill is never overwritten", unmanaged_blocked)

    print("CLAUDE REASONER SKILL SELF-TEST\n")
    for name, passed in cases:
        print(("ok    " if passed else "FAIL  ") + name)
    failed = [name for name, passed in cases if not passed]
    print(f"\n{'FAILED' if failed else 'PASS'}  {len(cases) - len(failed)}/{len(cases)}")
    return 1 if failed else 0
