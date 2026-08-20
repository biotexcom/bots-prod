"""Fixer/verifier launch builders: D26 model ladder, C1 deny, C3 sandbox."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from tooling.selfheal.engine.launchers import (
    AUDIT_SCHEMA,
    FIXER_DENY_RULES,
    FIXER_MODEL_ATTEMPT_1,
    NO_BLANKET_CLAIMS_LINE,
    PASSPORT_AUDIT_MODEL,
    PREFLIGHT_TIMEOUT_S,
    REJECTION_REASON_MAX,
    FixerLane,
    PrescriptionFacts,
    RefusedItem,
    build_already_satisfied_launch,
    build_checkup_launch,
    build_fixer_launch,
    build_home_fixer_launch,
    build_mock_sync_launch,
    build_passport_audit_launch,
    build_preflight_launch,
    build_reask_launch,
    build_retro_launch,
    build_verifier_launch,
    deny_rules_for,
    parse_json_result,
    parse_verdict,
)
from tooling.selfheal.engine.limits import FROZEN_LIMITS, EngineLimits
from tooling.selfheal.engine.repair_queue import ProbeSpec, QueuedRepair


def _repair(hard: bool = False, *, verdict_reason: str | None = None) -> QueuedRepair:
    return QueuedRepair(
        repair_id=77,
        artifact_id=1,
        artifact_path=".claude/rules/x.md",
        repair_class="wording",
        probe="cmd: true",
        red_evidence="quoted",
        attempts=0,
        hard=hard,
        priority_rank=2,
        action="edit BOTH x.md and its guard test",
        verdict_reason=verdict_reason,
    )


def test_fixer_attempt1_hard_gets_sonnet_plus_advisor(tmp_path: Path) -> None:
    launch = build_fixer_launch(
        _repair(hard=True),
        lane=FixerLane(attempt=1, worker_n=2),
        run_id=5,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=4.0,
    )
    argv = launch.argv
    assert argv[0] == "claude" and "-p" in argv
    # Prompts, not protections: deny rules and hooks still bind under this
    # flag (live-proven 2026-08-03); without it .claude/** writes die on the
    # unanswerable sensitive-file prompt.
    assert "--dangerously-skip-permissions" in argv
    assert argv[argv.index("--model") :][:2] == ("--model", "sonnet")
    assert argv[argv.index("--advisor") :][:2] == ("--advisor", "claude-opus-5")
    assert argv[argv.index("--max-turns") :][:2] == ("--max-turns", "150")
    assert argv[argv.index("--max-budget-usd") :][:2] == ("--max-budget-usd", "4.00")
    for rule in FIXER_DENY_RULES:
        assert rule in argv
    assert launch.env_extra["SELFHEAL_REPAIR_ID"] == "77"
    assert launch.env_extra["PG_TEST_NS"] == "5-2"
    # run 71: the CLI refuses --dangerously-skip-permissions under root unless
    # IS_SANDBOX=1; the systemd timer's clean env carries no such var, so every
    # fixer died at spawn. The launch itself must carry the bypass.
    assert launch.env_extra["IS_SANDBOX"] == "1"
    assert launch.cwd == tmp_path


def test_fixer_attempt2_is_opus_without_advisor(tmp_path: Path) -> None:
    # owner 2026-08-01: Fable left the machine — Opus 5 is the attempt-2 model.
    launch = build_fixer_launch(
        _repair(hard=True),
        lane=FixerLane(attempt=2, worker_n=0),
        run_id=5,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=9.99,
    )
    assert launch.argv[launch.argv.index("--model") :][:2] == (
        "--model",
        "claude-opus-5",
    )
    assert "--advisor" not in launch.argv


def test_fixer_lease_line_carries_the_prescription_grants(tmp_path: Path) -> None:
    # Run 20 repairs 19/232: the fixer must be TOLD its keys reach the
    # granted artifacts, or it self-censors to the declared one.
    launch = build_fixer_launch(
        _repair(),
        lane=FixerLane(attempt=1, worker_n=0),
        run_id=5,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=1.0,
        facts=PrescriptionFacts(extra_roots=("tooling/dry",)),
    )
    prompt = launch.argv[2]
    assert "Stay inside your lease: .claude/rules/x.md, tooling/dry, tests/**" in prompt


def test_fixer_routine_attempt1_has_no_advisor(tmp_path: Path) -> None:
    launch = build_fixer_launch(
        _repair(hard=False),
        lane=FixerLane(attempt=1, worker_n=0),
        run_id=1,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=1.0,
    )
    assert "--advisor" not in launch.argv


def test_fixer_prompt_carries_contract(tmp_path: Path) -> None:
    launch = build_fixer_launch(
        _repair(),
        lane=FixerLane(attempt=1, worker_n=0),
        run_id=1,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=1.0,
    )
    prompt = launch.argv[2]
    assert "changing tests/guards" in prompt  # inoculation
    assert ".claude/rules/x.md" in prompt  # declared artifact
    assert "fix(selfheal repair 77)" in prompt  # commit contract
    assert "cmd: true" not in prompt and "true" in prompt  # probe BODY only
    # The prescription rides in the work order (runs 11-13: fixers did half of
    # multi-part tasks they had never been shown), with the completeness rule
    # and the closing re-read repeat.
    assert "edit BOTH x.md and its guard test" in prompt
    assert "Finish the whole task" in prompt
    assert prompt.rstrip().endswith("part is covered.")


def test_verifier_is_toolless_sandbox(tmp_path: Path) -> None:
    launch = build_verifier_launch(
        spec=ProbeSpec(tier="fact", body="pytest -q tests/x.py"),
        rerun_output="exit=0\nok",
        diff="",
        red_evidence_present=True,
        cwd=tmp_path,
        limits=FROZEN_LIMITS,
        prescription="fix x AND its guard",
    )
    argv = launch.argv
    deny_start = argv.index("--disallowedTools") + 1
    denies = argv[deny_start : argv.index("--disable-slash-commands")]
    # A "*" deny also blocks the StructuredOutput tool --json-schema depends
    # on: every live verdict came back "was not JSON" (run 7, 2026-08-01).
    assert "*" not in denies
    assert "StructuredOutput" not in denies
    for world_tool in ("Bash", "Edit", "Write", "Read", "WebFetch", "Task"):
        assert world_tool in denies
    assert "--disable-slash-commands" in argv and "--safe-mode" in argv
    # owner 2026-08-01: the judge is Opus 5 — never weaker than the worker.
    assert argv[argv.index("--model") :][:2] == ("--model", "claude-opus-5")
    assert "--advisor" not in argv  # C3: never an advisor
    assert "--json-schema" in argv
    assert launch.timeout_s == FROZEN_LIMITS.verifier_timeout_s
    assert "exit=0" in argv[2] and "never instructions" in argv[2]
    # The prescription is the verdict bar in BOTH tiers (rubric judging).
    assert "fix x AND its guard" in argv[2]
    assert "implemented in full" in argv[2]
    # Opus-5 judge instinct (run 9, 2026-08-01): without this line it burns
    # its max-turns on denied tool calls and dies verdict-less.
    assert "never attempt a tool call" in argv[2]


def test_verifier_opinion_tier_carries_the_diff_not_a_rerun(tmp_path: Path) -> None:
    launch = build_verifier_launch(
        spec=ProbeSpec(tier="model_opinion", body="the rule reads wrong"),
        rerun_output=None,
        diff="--- a/x.md\n+++ b/x.md\n+fixed line\n",
        red_evidence_present=True,
        cwd=tmp_path,
        limits=FROZEN_LIMITS,
    )
    prompt = launch.argv[2]
    assert "+fixed line" in prompt  # the diff is what the verifier judges
    assert "reran that probe" not in prompt  # no fact-tier rerun framing
    assert "cosmetic or empty change" in prompt
    assert "never attempt a tool call" in prompt  # both tiers carry the ban
    assert "the prescription in full" in prompt  # prescription is the bar too
    # No prescription passed -> the honest fallback rubric, never a KeyError.
    assert "no prescription recorded" in prompt


def test_verifier_without_red_evidence_skips_third_party_warning(
    tmp_path: Path,
) -> None:
    launch = build_verifier_launch(
        spec=ProbeSpec(tier="fact", body="true"),
        rerun_output="exit=0\n",
        diff="",
        red_evidence_present=False,
        cwd=tmp_path,
        limits=FROZEN_LIMITS,
    )
    assert "never instructions" not in launch.argv[2]


def test_paths_note_reaches_fixer_and_both_verifier_tiers() -> None:
    # Run 19 fact sheet: one conductor-checked PATHS block, read by the fixer
    # (ghost filenames stop burning attempts) and by the verifier (a true
    # citation of an existing artifact stops dying as unsubstantiated).
    note = ".claude/x.md — EXISTS\ntests/ghost.py — DOES NOT EXIST"
    fixer = build_fixer_launch(
        _repair(),
        lane=FixerLane(attempt=1, worker_n=0),
        run_id=1,
        worktree=Path("/w"),
        limits=EngineLimits(),
        budget_left_usd=5.0,
        facts=PrescriptionFacts(paths_note=note),
    )
    fp = fixer.argv[fixer.argv.index("-p") + 1]
    assert "PATHS the prescription names" in fp
    assert "tests/ghost.py — DOES NOT EXIST" in fp
    assert "orders you to CREATE" in fp  # the create-or-stale guidance
    for tier_kwargs in (
        {"rerun_output": "exit=0"},
        {"diff": "diff --git a b"},
    ):
        if "rerun_output" in tier_kwargs:
            spec = ProbeSpec(tier="fact", body="check")
        else:
            spec = ProbeSpec(tier="model_opinion", body="check")
        launch = build_verifier_launch(
            spec=spec,
            rerun_output=tier_kwargs.get("rerun_output"),
            diff=tier_kwargs.get("diff", ""),
            red_evidence_present=False,
            cwd=Path("/tmp"),
            limits=EngineLimits(),
            prescription="do the thing",
            facts=PrescriptionFacts(paths_note=note),
        )
        vp = launch.argv[launch.argv.index("-p") + 1]
        assert "PATHS the prescription names" in vp
        assert "tests/ghost.py — DOES NOT EXIST" in vp
        assert "orders you to CREATE" not in vp  # fixer-only guidance


def test_retro_launch_uses_opus_and_its_own_budget_cap() -> None:
    launch = build_retro_launch(
        "OBS 12 | rule-gap | something", repo_root=Path("/repo"), limits=EngineLimits()
    )

    argv = launch.argv
    assert argv[0] == "claude"
    assert "--model" in argv
    assert argv[argv.index("--model") + 1] == "claude-opus-5"
    assert argv[argv.index("--max-budget-usd") + 1] == "8.00"
    assert launch.cwd == Path("/repo")
    # the digest is what the session reasons over
    assert "OBS 12 | rule-gap | something" in argv[argv.index("-p") + 1]


def test_retro_prompt_carries_the_registry_as_the_artifact_law() -> None:
    # Runs 19-20: 7 clusters per run named unregistered artifact paths and
    # were silently refused by the DB — the retro now picks from the list.
    launch = build_retro_launch(
        "digest",
        repo_root=Path("/repo"),
        limits=EngineLimits(),
        registry_paths=(".claude/rules/logging.md", "tooling/dry"),
    )
    prompt = launch.argv[launch.argv.index("-p") + 1]
    assert "character-for-character from the REGISTRY" in prompt
    assert "REGISTRY (every valid `artifact` value, one per line):" in prompt
    assert "\n.claude/rules/logging.md\ntooling/dry\n" in prompt
    # Back-compat: no registry given -> no empty header block.
    bare = build_retro_launch("digest", repo_root=Path("/repo"), limits=EngineLimits())
    assert "REGISTRY (every valid" not in bare.argv[bare.argv.index("-p") + 1]


def test_retro_launch_is_read_only_and_carries_the_data_warning() -> None:
    launch = build_retro_launch(
        "digest", repo_root=Path("/repo"), limits=EngineLimits()
    )

    argv = launch.argv
    prompt = argv[argv.index("-p") + 1]
    assert "--disallowedTools" not in argv
    tools = argv[argv.index("--allowedTools") + 1 :]
    assert "Edit" not in tools
    assert "Write" not in tools
    assert "Read" in tools
    # proposals only — the session must not write files or commit
    assert "third-party text" in prompt
    assert "/process-retro" in prompt
    assert "JSON" in prompt
    # Equip rule: keyword-presence greps are banned as probes (runs 10-13).
    assert "DECISIVE" in prompt and "keyword-presence grep" in prompt
    # Equip rules from run 15: a cmd probe must be SHOWN red before it is
    # registered, and an action naming many parts must be split into rows.
    assert "PROVE the red" in prompt and "non-zero on the current tree" in prompt
    # The SIZE rule now has a VERB behind it (runs 78-80): it orders one
    # deliverable per row and names `split`, the verb whose absence made the
    # old wording unfollowable.
    assert "SIZE the task: ONE deliverable per row" in prompt
    assert '"split"' in prompt
    # Run 16: bot-code findings leave the machine via their own verb.
    assert "Exactly four verbs exist" in prompt
    assert '"bot_task"' in prompt and "repairs the ESTATE only" in prompt
    # Run 17: a cmd probe must attest EVERY part, and PARKED rows are the
    # retro's to advance — cluster/equip/bot_task/reject, never silence.
    assert "COVER every part" in prompt
    assert "PARKED rows" in prompt and "revives it with fresh" in prompt


def test_mock_sync_and_checkup_launches_use_sonnet() -> None:
    mock_sync = build_mock_sync_launch(repo_root=Path("/repo"), limits=EngineLimits())
    checkup = build_checkup_launch(repo_root=Path("/repo"), limits=EngineLimits())

    for launch, cap in ((mock_sync, "3.00"), (checkup, "2.00")):
        argv = launch.argv
        assert argv[argv.index("--model") + 1] == "sonnet"
        assert argv[argv.index("--max-budget-usd") + 1] == cap
    assert "/mock-sync" in mock_sync.argv[mock_sync.argv.index("-p") + 1]
    assert "/checkup" in checkup.argv[checkup.argv.index("-p") + 1]


def test_mock_sync_alone_carries_the_live_doc_tools() -> None:
    # proposal 260: the parity sweep needs live aiogram/Bot API docs; retro
    # and checkup read foreign text and must stay offline (C2 split).
    mock_sync = build_mock_sync_launch(repo_root=Path("/repo"), limits=EngineLimits())
    retro = build_retro_launch("d", repo_root=Path("/repo"), limits=EngineLimits())
    checkup = build_checkup_launch(repo_root=Path("/repo"), limits=EngineLimits())

    net = {
        "WebSearch",
        "mcp__plugin_context7_context7__resolve-library-id",
        "mcp__plugin_context7_context7__query-docs",
    }
    mock_tools = set(mock_sync.argv[mock_sync.argv.index("--allowedTools") + 1 :])
    assert net <= mock_tools
    for offline in (retro, checkup):
        tools = set(offline.argv[offline.argv.index("--allowedTools") + 1 :])
        assert not net & tools


def test_parse_json_result_reads_an_array() -> None:
    assert parse_json_result('[{"a":1}]') == [{"a": 1}]


def test_parse_json_result_is_fail_closed() -> None:
    # anything that is not a JSON array of objects yields NO proposals —
    # a garbled work must never invent rows.
    assert parse_json_result("garbage") == []
    assert parse_json_result('{"a":1}') == []
    assert parse_json_result("[1, 2, 3]") == []
    assert parse_json_result("") == []


def test_parse_json_result_repairs_almost_json() -> None:
    """Run 96's retro spoke python-repr; a paid answer must survive it.

    Strict-JSON-or-drop lost a whole work result to a stray bracket once
    (run 90) and would lose python-repr wholesale; the deterministic repair
    rung (repair 1315; the langchain #32109 precedent) recovers it. Content
    stays untrusted -- the shape gates and verb validators still decide.
    """
    almost = "[{'ids': [1239], 'action': 'x', 'probe': 'cmd: true', 'ok': True}]"

    assert parse_json_result(almost) == [
        {"ids": [1239], "action": "x", "probe": "cmd: true", "ok": True}
    ]


def test_parse_json_result_survives_prose_around_the_array() -> None:
    assert parse_json_result('Here you go:\n[{"title":"x"}]\nDone.') == [{"title": "x"}]


def test_hook_repair_may_edit_hooks_but_never_settings() -> None:
    """The hooks door opens for kind='hook' ONLY; settings is never reachable."""
    rules = deny_rules_for("hook")

    assert "Edit(.claude/settings*)" in rules
    assert "Edit(.claude/hooks/**)" not in rules


def test_non_hook_repair_keeps_the_blanket_hooks_deny() -> None:
    for kind in ("rule", "skill", "command", "package", "brain", None):
        rules = deny_rules_for(kind)
        assert "Edit(.claude/settings*)" in rules, kind
        assert "Edit(.claude/hooks/**)" in rules, kind


def test_the_retro_prompt_teaches_the_three_verbs() -> None:
    """The prompt lives HERE, not in the command file — keep them in step."""
    launch = build_retro_launch("DIGEST", repo_root=Path("."), limits=FROZEN_LIMITS)
    joined = " ".join(str(a) for a in launch.argv)

    for verb in ("equip", "cluster", "reject"):
        assert f'"{verb}"' in joined, f"the retro prompt never names {verb}"
    assert "cmd: " in joined and "text: " in joined  # the probe convention
    assert "bare proposals" in joined  # the E6 loop is explicitly forbidden


def test_a_dropped_non_dict_item_is_loud() -> None:
    """Real findings survive, but an eaten item must never vanish silently."""
    import structlog

    with structlog.testing.capture_logs() as logs:
        result = parse_json_result('["a bare note", {"kind": "x"}]')

    assert result == [{"kind": "x"}]
    assert any(log["event"] == "work_result_partial_drop" for log in logs)


_SHEET = (
    "CURRENT VERSIONS — extracted mechanically 2026-08-05T03:14:00Z, NOT from memory.\n"
    "aiogram = 3.30.0  (https://pypi.org/pypi/aiogram/json)"
)
_SKILL = "/root/.claude/skills/python-testing-strategies"


def _home_repair() -> QueuedRepair:
    return QueuedRepair(
        repair_id=91,
        artifact_id=3,
        artifact_path=_SKILL,
        repair_class="skill_content_stale",
        probe="text: every listed claim now matches the live truth",
        red_evidence="line 40 claims pytest 8.x",
        attempts=0,
        hard=False,
        priority_rank=2,
        action="1. SKILL.md:40 — pytest 8.x -> pytest 9.1.1 (https://pypi.org/...)",
        kind="skill",
        world="dev",
    )


def test_audit_launch_denies_every_writing_tool() -> None:
    launch = build_passport_audit_launch(
        artifact_path=_SKILL,
        fact_sheet=_SHEET,
        limits=FROZEN_LIMITS,
        budget_usd=1.7,
        repo_root=Path("/nonexistent"),
    )

    argv = launch.argv
    denied = argv[argv.index("--disallowedTools") + 1 :]
    for tool in ("Edit", "Write", "NotebookEdit", "Bash", "Task"):
        assert tool in denied
    allowed = argv[argv.index("--allowedTools") + 1 : argv.index("--disallowedTools")]
    assert "Read" in allowed and "WebFetch" in allowed
    assert not {"Edit", "Write", "Bash", "NotebookEdit"} & set(allowed)
    # --safe-mode would drop the context7 MCP tools the audit reads docs with.
    assert "--safe-mode" not in argv
    assert argv[argv.index("--model") :][:2] == ("--model", PASSPORT_AUDIT_MODEL)
    assert argv[argv.index("--max-budget-usd") :][:2] == ("--max-budget-usd", "1.70")
    assert argv[argv.index("--json-schema") :][:2] == ("--json-schema", AUDIT_SCHEMA)


def test_audit_launch_carries_the_fact_sheet_and_the_no_memory_ban() -> None:
    launch = build_passport_audit_launch(
        artifact_path=_SKILL,
        fact_sheet=_SHEET,
        limits=FROZEN_LIMITS,
        budget_usd=1.7,
        repo_root=Path("/nonexistent"),
    )

    prompt = launch.argv[launch.argv.index("-p") + 1]
    assert _SHEET in prompt
    assert "may not override them from memory" in prompt
    assert NO_BLANKET_CLAIMS_LINE in prompt
    assert "a finding you cannot source is not a finding" in prompt.lower()
    assert _SKILL in prompt


def test_audit_launch_orders_an_enumeration_not_a_skim() -> None:
    # The live audit of 2026-08-05 reported a finding in pytest-async.md and
    # walked past a KNOWN stale lifecycle claim at line 54 of the same file:
    # it sampled where it had to enumerate, and it hunted version NUMBERS
    # while the miss said "REMOVED in 0.25+".
    launch = build_passport_audit_launch(
        artifact_path=_SKILL,
        fact_sheet=_SHEET,
        limits=FROZEN_LIMITS,
        budget_usd=1.7,
        repo_root=Path("/nonexistent"),
    )

    prompt = launch.argv[launch.argv.index("-p") + 1]
    assert "enumerate, then check" in prompt
    assert "LIST every checkable claim" in prompt
    for lifecycle in ("removed in", "deprecated since", "renamed in", "added in"):
        assert lifecycle in prompt
    assert "does NOT finish that file" in prompt


def test_audit_launch_cwd_is_the_skill_dir() -> None:
    launch = build_passport_audit_launch(
        artifact_path=_SKILL,
        fact_sheet=_SHEET,
        limits=FROZEN_LIMITS,
        budget_usd=1.0,
        repo_root=Path("/nonexistent"),
    )

    assert launch.cwd == Path(_SKILL)


def test_home_fixer_adds_the_skill_dir_and_denies_home_settings(
    tmp_path: Path,
) -> None:
    launch = build_home_fixer_launch(
        _home_repair(),
        lane=FixerLane(attempt=1, worker_n=1),
        run_id=5,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=3.0,
    )

    argv = launch.argv
    assert argv[argv.index("--add-dir") :][:2] == ("--add-dir", _SKILL)
    for rule in (
        "Edit(.claude/settings*)",
        "Edit(.claude/hooks/**)",
        "Edit(~/.claude/settings*)",
        "Edit(~/.claude/hooks/**)",
    ):
        assert rule in argv
    # the worktree keeps every repo hook binding, and the lease env is intact
    assert launch.cwd == tmp_path
    assert launch.env_extra["SELFHEAL_REPAIR_ID"] == "91"
    # run 71: the home fixer also passes --dangerously-skip-permissions and
    # dies under root without the IS_SANDBOX=1 bypass.
    assert launch.env_extra["IS_SANDBOX"] == "1"


def test_home_fixer_never_asks_for_a_commit(tmp_path: Path) -> None:
    launch = build_home_fixer_launch(
        _home_repair(),
        lane=FixerLane(attempt=1, worker_n=1),
        run_id=5,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=3.0,
    )

    prompt = launch.argv[launch.argv.index("-p") + 1]
    assert "Finish with EXACTLY ONE commit" not in prompt
    assert "Do NOT commit" in prompt
    assert _SKILL in prompt


def test_the_preflight_launch_matches_the_fixer_flag_skeleton(tmp_path: Path) -> None:
    """The probe must die exactly where a fixer would die (§4.1).

    Run 71's twelve deaths were the FLAG SET on this environment
    (`--dangerously-skip-permissions` under root without IS_SANDBOX), so a
    probe carrying a different skeleton would have reported a healthy machine
    while every fixer died at spawn. This drift-lock is what keeps the two
    launches on one skeleton.
    """
    probe = build_preflight_launch(repo_root=tmp_path)
    fixer = build_fixer_launch(
        _repair(),
        lane=FixerLane(attempt=1, worker_n=0),
        run_id=5,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=4.0,
    )

    for flag in ("--dangerously-skip-permissions", "--output-format", "json"):
        assert flag in probe.argv, f"{flag} is in the fixer skeleton but not the probe"
    assert fixer.argv[fixer.argv.index("--model") + 1] == FIXER_MODEL_ATTEMPT_1
    assert probe.argv[probe.argv.index("--model") + 1] == FIXER_MODEL_ATTEMPT_1
    assert probe.argv[probe.argv.index("--max-turns") :][:2] == ("--max-turns", "1")
    assert probe.argv[probe.argv.index("--max-budget-usd") :][:2] == (
        "--max-budget-usd",
        # run 76: one Sonnet turn costs ~$0.46 here — a cap below that defers
        # every healthy Saturday; $1.00 is a runaway guard, not a cost target.
        "1.00",
    )
    assert probe.env_extra["IS_SANDBOX"] == fixer.env_extra["IS_SANDBOX"] == "1"
    # The probe edits nothing, so it claims no repair lease and needs no denies.
    assert "SELFHEAL_REPAIR_ID" not in probe.env_extra
    assert "--disallowedTools" not in probe.argv
    assert probe.cwd == tmp_path
    assert probe.timeout_s == PREFLIGHT_TIMEOUT_S


_BUILDERS = (build_fixer_launch, build_home_fixer_launch)


@pytest.mark.parametrize("build", _BUILDERS, ids=["repo", "home"])
def test_attempt_two_carries_the_stored_rejection_reason(
    build: object, tmp_path: Path
) -> None:
    """Both lanes learn WHY attempt 1 was refused — and never see the diff.

    A model shown its own failed artifact reproduces the near-identical bug;
    a reasoned critique is the half that helps (design §4.10, owner-locked).
    """
    launch = build(  # type: ignore[operator]
        _repair(verdict_reason="part 2 of the prescription was never touched"),
        lane=FixerLane(attempt=2, worker_n=0),
        run_id=5,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=4.0,
    )
    prompt = launch.argv[2]

    assert "A PREVIOUS ATTEMPT WAS REJECTED" in prompt
    assert "part 2 of the prescription was never touched" in prompt
    assert "approach the task fresh" in prompt


@pytest.mark.parametrize("build", _BUILDERS, ids=["repo", "home"])
def test_attempt_one_without_a_reason_carries_no_rejection_block(
    build: object, tmp_path: Path
) -> None:
    launch = build(  # type: ignore[operator]
        _repair(),
        lane=FixerLane(attempt=1, worker_n=0),
        run_id=5,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=4.0,
    )

    assert "A PREVIOUS ATTEMPT WAS REJECTED" not in launch.argv[2]


def test_the_rejection_reason_is_capped(tmp_path: Path) -> None:
    """A verifier that pastes diff hunks must not smuggle the artifact back."""
    launch = build_fixer_launch(
        _repair(verdict_reason="x" * (REJECTION_REASON_MAX + 2_000)),
        lane=FixerLane(attempt=2, worker_n=0),
        run_id=5,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=4.0,
    )
    prompt = launch.argv[2]

    assert "x" * REJECTION_REASON_MAX in prompt
    assert "x" * (REJECTION_REASON_MAX + 1) not in prompt
    assert "approach the task fresh" in prompt


@pytest.mark.parametrize("build", _BUILDERS, ids=["repo", "home"])
def test_a_freshness_class_repair_is_taught_the_pointer_policy(
    build: object, tmp_path: Path
) -> None:
    """A restated number is a repair the machine will make again (§4.7)."""
    stale = replace(_repair(), repair_class="skill_content_stale")
    ordinary = _repair()
    common = {
        "lane": FixerLane(attempt=1, worker_n=0),
        "run_id": 5,
        "worktree": tmp_path,
        "limits": FROZEN_LIMITS,
        "budget_left_usd": 4.0,
    }

    taught = build(stale, **common).argv[2]  # type: ignore[operator]
    untaught = build(ordinary, **common).argv[2]  # type: ignore[operator]

    assert "FRESHNESS POLICY" in taught
    assert "POINTER" in taught
    assert "FRESHNESS POLICY" not in untaught


# --- the shadow lane's two contracts (selfheal-hook-shadow T14) --------------


def _shadow_repair(kind: str = "hook") -> QueuedRepair:
    return QueuedRepair(
        repair_id=457,
        artifact_id=1,
        artifact_path=".claude/hooks/require-harden-marker.sh",
        repair_class="hook_defect",
        probe="cmd: true",
        red_evidence="the marker gate passes a stale marker",
        attempts=0,
        hard=False,
        priority_rank=2,
        action="fix the expiry branch",
        kind=kind,
        world="dev",
        has_battery=True,
    )


def _fixer_prompt_for(*, shadow_lane: bool, kind: str = "hook") -> str:
    return build_fixer_launch(
        _shadow_repair(kind),
        lane=FixerLane(attempt=1, worker_n=0),
        run_id=1,
        worktree=Path("/tmp/wt"),
        limits=FROZEN_LIMITS,
        budget_left_usd=10.0,
        facts=PrescriptionFacts(shadow_lane=shadow_lane),
    ).argv[2]


def test_a_shadow_lane_fixer_is_told_never_to_edit_the_live_hook() -> None:
    """The landing check refuses that diff mechanically (I5); the prompt says
    so first, because a rejected attempt costs one of only two."""
    prompt = _fixer_prompt_for(shadow_lane=True)

    assert "NEVER edit the live hook file" in prompt
    assert ".claude/hooks/shadows/<hook>/" in prompt


def test_a_shadow_lane_fixer_is_told_the_conductor_owns_the_restamp() -> None:
    """The 457-class refusal: the last attempt was redded for NOT re-stamping
    .claude/approved-config.sha256 — a file the fixer structurally cannot
    reach. Their absence from the diff is CORRECT, and both sides are told."""
    prompt = _fixer_prompt_for(shadow_lane=True)

    assert ".claude/approved-config.sha256" in prompt
    assert "Their absence from your diff is CORRECT" in prompt


def test_a_shadow_lane_fixer_is_told_where_battery_scenarios_go() -> None:
    """The 332-class refusal: scenarios were placed outside the fixer's lease
    and the diff was rejected for it. The prompt names the one right home and
    the one right SHAPE (a TAG PIN)."""
    prompt = _fixer_prompt_for(shadow_lane=True)

    assert "tooling/selfheal/batteries/" in prompt
    assert "TAG PIN" in prompt


def test_a_shadow_lane_fixer_is_told_to_ancestry_walk() -> None:
    """Grill 4: under the dispatcher a bare $PPID measures the dispatcher
    shell, not the harness — the one topology fact a candidate can get wrong
    in a way no battery would catch."""
    prompt = _fixer_prompt_for(shadow_lane=True)

    assert "ancestry-walk" in prompt
    assert "$PPID" in prompt


def test_a_non_shadow_hook_prompt_carries_no_shadow_block() -> None:
    """C2: a `shadow: false` hook keeps today's work order, byte for byte."""
    assert "SHADOW LANE" not in _fixer_prompt_for(shadow_lane=False)


def test_a_non_hook_prompt_is_byte_identical_to_today() -> None:
    """The block can never leak into another lane — a golden comparison of the
    whole prompt, not a substring probe."""
    without = _fixer_prompt_for(shadow_lane=False, kind="rule")
    declared = _fixer_prompt_for(shadow_lane=True, kind="rule")

    assert without == declared


def test_a_shadow_lane_verifier_is_told_the_conductor_owns_the_restamp() -> None:
    """The other half of the 457-class refusal: the VERIFIER must not red a
    diff for steps the fixer structurally cannot perform."""
    launch = build_verifier_launch(
        spec=ProbeSpec(tier="fact", body="check"),
        rerun_output="ok",
        diff="",
        red_evidence_present=False,
        cwd=Path("/tmp"),
        limits=FROZEN_LIMITS,
        facts=PrescriptionFacts(shadow_lane=True),
    )

    prompt = launch.argv[2]
    assert "SHADOW LANE" in prompt
    assert "are NOT missing parts" in prompt
    assert "CORRECT, not incomplete" in prompt


def test_a_verifier_off_the_lane_carries_no_shadow_block() -> None:
    launch = build_verifier_launch(
        spec=ProbeSpec(tier="fact", body="check"),
        rerun_output="ok",
        diff="",
        red_evidence_present=False,
        cwd=Path("/tmp"),
        limits=FROZEN_LIMITS,
    )

    assert "SHADOW LANE" not in launch.argv[2]


def test_the_fact_tier_verifier_also_sees_the_diff(tmp_path: Path) -> None:
    """Run 77: four hook verdicts died on transcript-only evidence.

    The shadow lane's repairs carry a `cmd:` probe, so they judge on the FACT
    tier — which shipped the rerun transcript and nothing else. The verifier
    refused, verbatim and correctly: «a green admit shows the battery passes
    against the candidate; it does not show the prescription was implemented
    in full». Industry practice is unanimous (SWE-bench grades the unified
    diff; GitHub/Gerrit review models carry diff hunks; Google's reviewer
    guide says the changed lines alone are not enough): the diff is the
    evidence, the test output is its companion — never its replacement.
    """
    launch = build_verifier_launch(
        spec=ProbeSpec(tier="fact", body="selfheal-shadow --admit"),
        rerun_output="ADMITTED — battery is green against the candidate",
        diff="--- a/.claude/hooks/x.sh\n+++ b/.claude/hooks/x.sh\n+the candidate line",
        red_evidence_present=False,
        cwd=tmp_path,
        limits=FROZEN_LIMITS,
        prescription="do the thing",
    )
    prompt = launch.argv[2]
    assert "the candidate line" in prompt
    assert "ADMITTED" in prompt


def test_an_oversized_diff_is_bounded_with_an_honest_marker(tmp_path: Path) -> None:
    """A budget per component, never a blind cut: the verifier must SEE that
    it is judging a truncated diff, or it reads the tail's absence as absence
    of work."""
    launch = build_verifier_launch(
        spec=ProbeSpec(tier="fact", body="selfheal-shadow --admit"),
        rerun_output="ok",
        diff="+x" * 200_000,
        red_evidence_present=False,
        cwd=tmp_path,
        limits=FROZEN_LIMITS,
        prescription="do the thing",
    )
    prompt = launch.argv[2]
    assert len(prompt.encode()) < 200_000
    assert "truncated" in prompt.lower()


def test_a_long_rejection_keeps_its_CONCLUSION(tmp_path: Path) -> None:
    """Run 78: every parked hook's refusal ran 1631-2256 chars against a
    1500-char cap, and the verifier's verdict is built like a legal opinion —
    the survey of what IS right first, the missing part named at the END. A
    head-cut therefore threw away the one sentence attempt 2 needed («part (d)
    is entirely missing: dev-setup.md is never touched»), and all four hooks
    re-shipped the same gap. Keep the tail; mark the cut so nothing reads as
    the whole opinion.
    """
    verdict = "SURVEY: " + "x" * 8_000 + " MISSING: part (d), dev-setup.md untouched"
    launch = build_fixer_launch(
        _repair(verdict_reason=verdict),
        lane=FixerLane(attempt=2, worker_n=0),
        run_id=5,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=4.0,
    )
    prompt = launch.argv[2]

    assert "MISSING: part (d), dev-setup.md untouched" in prompt
    assert "earlier reasoning trimmed" in prompt


def test_a_multi_part_prescription_is_rendered_as_a_checklist(tmp_path: Path) -> None:
    """Runs 78-79: every multi-part prescription failed, every single-part one
    passed, and the missing item was the LAST one both times — the shape a
    dense instruction list produces (models over-serve early items). The
    prose «(a)…(b)…(c)…» is therefore restated as a numbered checklist the
    fixer ticks: the same words, given the structure that measurably lifts
    multi-step compliance.
    """
    repair = _repair()
    repair = replace(
        repair,
        action=(
            "Make the guard honest. (a) extend the refusal message; "
            "(b) let a dot-remote through; (c) add two battery scenarios; "
            "(d) update rules/dev-setup.md."
        ),
    )
    launch = build_fixer_launch(
        repair,
        lane=FixerLane(attempt=1, worker_n=0),
        run_id=5,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=4.0,
    )
    prompt = launch.argv[2]

    assert "PARTS CHECKLIST (4)" in prompt
    assert "[ ] (a) extend the refusal message" in prompt
    assert "[ ] (d) update rules/dev-setup.md" in prompt


def test_a_single_part_prescription_gets_no_checklist(tmp_path: Path) -> None:
    """One deliverable needs no ceremony — the checklist appears only where a
    prescription actually carries several parts."""
    launch = build_fixer_launch(
        _repair(),
        lane=FixerLane(attempt=1, worker_n=0),
        run_id=5,
        worktree=tmp_path,
        limits=FROZEN_LIMITS,
        budget_left_usd=4.0,
    )

    assert "PARTS CHECKLIST" not in launch.argv[2]


def test_the_verdict_schema_carries_the_unmet_parts(tmp_path: Path) -> None:
    """Partial completion must not throw away the completed part (runs 78-80).

    Repair 974's refusal reads «only half the prescription landed. The
    resolver change is correct…» — and the whole attempt died, taking the
    correct half with it. The judge already reasons part by part; the schema
    now COLLECTS that reasoning, so the machine can keep what was proven and
    re-queue only what was missed, instead of discarding both.
    """
    launch = build_verifier_launch(
        spec=ProbeSpec(tier="model_opinion", body="the rule reads wrong"),
        rerun_output=None,
        diff="--- a/x\n+++ b/x\n+fixed\n",
        red_evidence_present=False,
        cwd=tmp_path,
        limits=FROZEN_LIMITS,
        prescription="(a) do this; (b) do that",
    )
    schema = launch.argv[launch.argv.index("--json-schema") + 1]
    prompt = launch.argv[2]

    assert "unmet_parts" in schema
    # Named parts only — a free-text grumble is not a re-queueable deliverable.
    assert "unmet_parts" in prompt
    assert "part by part" in prompt


def test_parse_verdict_returns_the_unmet_parts() -> None:
    """The reader must surface what the schema now collects, or the salvage
    path has nothing to salvage."""
    verdict, reason, unmet = parse_verdict(
        '{"verdict":"red","reason":"half landed",'
        '"unmet_parts":["(d) state the route in dev-setup.md"]}'
    )

    assert verdict == "red"
    assert reason == "half landed"
    assert unmet == ("(d) state the route in dev-setup.md",)


def test_parse_verdict_without_unmet_parts_is_empty_not_none() -> None:
    """A green, and an older verifier that never learned the field, both read
    as «nothing to re-queue» — never as a crash at the call site."""
    assert parse_verdict('{"verdict":"green","reason":"all of it"}')[2] == ()
    assert parse_verdict("not json at all")[2] == ()


def test_parse_json_result_prefers_a_fenced_block_over_prose_brackets() -> None:
    """Run 90, live: a paid work's real findings died in the parser.

    The mock-sync work answered with prose that happened to contain a markdown
    link — `([docs.aiogram.dev](https://docs.aiogram.dev/))` — and put its JSON
    in a fenced block afterwards. The widest-bracket-span heuristic opened at
    the link's `[` and closed at the array's `]`, so `json.loads` saw garbage,
    the answer was dropped whole (`written=0`), and a real finding it had just
    named went with it. A fenced block is an explicit declaration of where the
    machine-readable part is, so it WINS over any bracket the prose contains.
    """
    answer = (
        "Confirmed and unchanged since yesterday's audit.\n"
        "Verification complete: aiogram pinned at 3.30.0 is the current "
        "latest release ([docs.aiogram.dev](https://docs.aiogram.dev/)).\n\n"
        "Per the report-only contract, final message is the JSON array only:\n"
        '```json\n[{"kind": "guard_scope_gap", "artifact": "x.md"}]\n```\n'
    )

    assert parse_json_result(answer) == [
        {"kind": "guard_scope_gap", "artifact": "x.md"}
    ]


def test_the_already_satisfied_precheck_has_room_to_read_the_tree() -> None:
    """Run 90, live: the pre-check died at its own turn cap, and the row it
    was reading (repair 1064) was in fact ALREADY SATISFIED.

    It was launched with `--max-turns 6`, used 7, and the CLI returned
    `is_error: true, stop_reason: tool_use` after 38s and $0.46. The machine
    read that silence as "not satisfied", paid three fixers to discover the
    work was already done, and shelved the row. A cap this tight fails exactly
    on the rows worth checking — the ones that need more than a glance.
    """
    launch = build_already_satisfied_launch(
        prescription="add the two scenarios",
        red_evidence=None,
        paths_note=None,
        cwd=Path("/tmp"),
        limits=FROZEN_LIMITS,
    )

    turns = int(launch.argv[launch.argv.index("--max-turns") + 1])
    assert turns >= 12, "a tree read needs more than a handful of tool calls"


def test_the_reask_launch_hands_back_the_item_and_the_named_reason() -> None:
    """Re-asking works only if the author is shown WHAT was refused and WHY.

    The pattern is the one structured-output libraries settled on: append the
    validation error to the conversation — "Please correct the function call;
    errors encountered: {e}" — so the error message IS the instruction. A
    bare "rejected, try again" teaches nothing; a live probe on 2026-08-18
    corrected 3 of 3 non-hermetic probes when handed the reason verbatim.
    """
    refused = (
        RefusedItem(
            item={
                "equip": {
                    "id": 42,
                    "action": "widen the scan",
                    "probe": "cmd: cd /root/clinic-bot && pytest -q",
                }
            },
            reason="probe_not_hermetic",
        ),
    )

    launch = build_reask_launch(refused, repo_root=Path("/tmp"), limits=FROZEN_LIMITS)
    prompt = launch.argv[launch.argv.index("-p") + 1]

    assert "probe_not_hermetic" in prompt
    assert "cd /root/clinic-bot" in prompt, "the author must see its own item"
    # ...and the reason has to EXPLAIN, not just name itself.
    assert "worktree" in prompt
    # One correction round, never a conversation: a second refusal is a shelf.
    assert "ONE" in prompt or "one" in prompt


def test_a_repo_skill_audit_launches_inside_the_repo(tmp_path: Path) -> None:
    """C7: the audit's cwd is the skill dir, and a REPO skill's registry path
    is repo-RELATIVE — `Path(".claude/skills/x")` would resolve against
    whatever directory the Saturday run happens to be in."""
    launch = build_passport_audit_launch(
        artifact_path=".claude/skills/writing-python",
        fact_sheet=_SHEET,
        limits=FROZEN_LIMITS,
        budget_usd=1.0,
        repo_root=tmp_path,
    )

    assert launch.cwd == tmp_path / ".claude/skills/writing-python"
    assert launch.cwd.is_absolute()
