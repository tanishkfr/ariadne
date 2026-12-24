# Self-test of scripts/install-ariadne-skill.py, moved out of the shipped file. It runs in that module's
# globals (see its self_test), so every name below resolves exactly as it did there.
# ruff: noqa: F821


@contextlib.contextmanager
def self_test_workspace():
    path = ROOT / "validation" / f"skill-install-self-test-{uuid.uuid4().hex}"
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

    with self_test_workspace() as first_workspace, self_test_workspace() as second_workspace:
        case(
            "independent installer self-test workspaces do not collide",
            first_workspace != second_workspace and first_workspace.exists() and second_workspace.exists(),
        )

    with self_test_workspace() as workspace:
        target = workspace / "managed-skill"
        install(target)
        case("managed skill installs and verifies (positive control)", not verify(target))
        skill = target / "SKILL.md"
        skill.write_text(skill.read_text(encoding="utf-8") + "drift\n", encoding="utf-8")
        case("installed source drift is detected", any("drifted" in item for item in verify(target)))
        install(target)
        extra = target / "unexpected.txt"
        extra.write_text("unexpected\n", encoding="utf-8")
        case("unmanaged installed files are detected", any("unmanaged" in item for item in verify(target)))
        extra.unlink()
        location = json.loads((target / INSTALLATION).read_text(encoding="utf-8"))
        case("installed skill records the canonical checkout", Path(location["ariadne_root"]).resolve() == ROOT.resolve())

        unmanaged = workspace / "unmanaged-skill"
        unmanaged.mkdir()
        (unmanaged / "SKILL.md").write_text("personal work\n", encoding="utf-8")
        try:
            install(unmanaged)
            unmanaged_refused = False
        except InstallError:
            unmanaged_refused = True
        case("unmanaged skill is never overwritten", unmanaged_refused)

    print("ARIADNE SKILL INSTALL SELF-TEST\n")
    for name, passed in cases:
        print(("ok    " if passed else "FAIL  ") + name)
    failed = [name for name, passed in cases if not passed]
    print(f"\n{'FAILED' if failed else 'PASS'}  {len(cases) - len(failed)}/{len(cases)}")
    return 1 if failed else 0
