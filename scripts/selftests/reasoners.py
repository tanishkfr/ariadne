# Self-test of scripts/reasoners.py, moved out of the shipped file. It runs in that module's
# globals (see its self_test), so every name below resolves exactly as it did there.
# ruff: noqa: F821


def self_test() -> int:
    cases = []

    def case(name: str, passed: bool) -> None:
        cases.append((name, passed))

    contract = load_contract()
    case("reasoner contract passes (positive control)", not contract_problems(contract))
    changed = json.loads(json.dumps(contract))
    changed["default"] = "claude"
    case("Claude cannot become the default", bool(contract_problems(changed)))
    changed = json.loads(json.dumps(contract))
    changed["reasoning_stages"].append("S4B")
    case("reasoner contract cannot absorb implementation", bool(contract_problems(changed)))
    changed = json.loads(json.dumps(contract))
    changed["providers"]["claude"]["capabilities"]["handoff"] = "magic"
    case("unknown capability evidence state is rejected", bool(contract_problems(changed)))
    changed = json.loads(json.dumps(contract))
    del changed["providers"]["claude"]["capabilities"]["handoff"]
    case("capability matrix row drift is rejected", bool(contract_problems(changed)))
    skill = read(CLAUDE_SKILL)
    case("optional Claude skill contract passes (positive control)", not skill_contract_problems(skill))
    case(
        "optional Claude skill cannot lose the failure boundary",
        bool(skill_contract_problems(skill.replace("record-reasoner-failure", "continue-anyway", 1))),
    )
    fixture_value = json.loads(read(FLOW_FIXTURES))
    runtime_text = read(ROOT / "scripts" / "ariadne.py") + read(ROOT / "scripts" / "selftests" / "ariadne.py")
    case("five realistic reasoner fixtures map to executable controls", not fixture_problems(fixture_value, runtime_text))
    changed_fixtures = json.loads(json.dumps(fixture_value))
    changed_fixtures["fixtures"][0]["runtime_test"] = "nonexistent optimistic test"
    case("fixture without an executable control is rejected", bool(fixture_problems(changed_fixtures, runtime_text)))

    missing = detect("claude", contract, which=lambda _name: None)
    case("missing Claude CLI is blocked", not selectable(missing) and missing["classification"] == "blocked")

    class Result:
        returncode = 0
        stdout = "2.1.128 (Claude Code)\n"
        stderr = ""

    detected = detect(
        "claude", contract,
        which=lambda _name: Path("C:/fixture/claude.exe"),
        runner=lambda *_args, **_kwargs: Result(),
    )
    case(
        "detected Claude CLI remains execution-unverified",
        selectable(detected)
        and detected["classification"] == "reasonably-assumed"
        and "unverified" in detected["execution"],
    )
    case("legacy state defaults to Codex", selected({})["id"] == "codex")

    switch = continuity_record(
        "reasoner-switch", "R-S3", "S3", "codex", "claude",
        "User explicitly selected Claude.", "verified", "2026-08-23T00:00:00+05:30",
    )
    parent = {"packet_id": "R-S3", "stage": "S3"}
    temporary = ROOT / "validation" / "reasoner-continuity-self-test.json"
    try:
        temporary.write_text(json.dumps(switch, indent=2) + "\n", encoding="utf-8")
        case("reasoner switch evidence passes (positive control)", not continuity_problems(temporary, parent))
        changed_switch = dict(switch)
        changed_switch["gate_effect"] = "G1 approved"
        temporary.write_text(json.dumps(changed_switch, indent=2) + "\n", encoding="utf-8")
        case("reasoner evidence cannot grant a gate", bool(continuity_problems(temporary, parent)))
        changed_switch = dict(switch)
        changed_switch["packet_id"] = "other"
        temporary.write_text(json.dumps(changed_switch, indent=2) + "\n", encoding="utf-8")
        case("wrong reasoner parent is rejected", bool(continuity_problems(temporary, parent)))
    finally:
        if temporary.exists():
            temporary.unlink()

    print("ARIADNE REASONER SELF-TEST\n")
    for name, passed in cases:
        print(("ok    " if passed else "FAIL  ") + name)
    failed = [name for name, passed in cases if not passed]
    print(f"\n{'FAILED' if failed else 'PASS'}  {len(cases) - len(failed)}/{len(cases)}")
    return 1 if failed else 0
