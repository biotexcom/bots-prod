"""Gate-wiring locks: the dry-2 §4.8 texts + the hook keyword stay wired (dry-2)."""

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]


def _read(rel: str) -> str:
    return (_ROOT / rel).read_text()


def test_dev_design_has_reuse_gate() -> None:
    text = _read(".claude/skills/dev-design/SKILL.md")
    assert "Reuse gate" in text
    assert "docs/system/dry-registry.md" in text


def test_dev_plan_has_catalog_check_and_gate() -> None:
    text = _read(".claude/skills/dev-plan/SKILL.md")
    assert "Catalog check (MANDATORY)" in text
    assert text.count("REUSE-CATALOG") >= 3  # §3 bullet + §6 item + block template
    assert "SEVEN named" not in text  # stale count would desync skill vs hook
    assert "all seven" not in text


def test_hook_requires_reuse_catalog_gate() -> None:
    hook = _read(".claude/hooks/require-selfverify.sh")
    gates_line = next(
        line for line in hook.splitlines() if line.startswith("REQUIRED_GATES=")
    )
    assert "REUSE-CATALOG" in gates_line


def test_dev_execute_has_dry_in_flow() -> None:
    text = _read(".claude/skills/dev-execute/SKILL.md")
    assert "NEVER write the 3rd duplicate" in text


def test_design_reuse_verdict_gate_in_hook() -> None:
    # Anchor to the EXECUTABLE gate lines, not a comment mention — a keyword that
    # only survives in a comment must NOT satisfy this (behaviour is locked in
    # test_reuse_verdict_gate_behaviour.py; this pins the mechanism cheaply).
    lines = _read(".claude/hooks/require-selfverify.sh").splitlines()
    assert any("--diff-filter=A" in ln and "diff --cached" in ln for ln in lines), (
        "reuse-verdict gate must select newly-added designs on a staged diff"
    )
    assert any("DIRTY_DESIGNS" in ln for ln in lines), (
        "bypass guard must cover untracked design docs"
    )


def test_dev_design_ledger_names_reuse_verdict() -> None:
    text = _read(".claude/skills/dev-design/SKILL.md")
    assert "Reuse verdict:" in text  # §11 ledger ties Step 3 to the verdict


def test_dev_post_work_has_dry_gate_step() -> None:
    text = _read(".claude/skills/dev-post-work/SKILL.md")
    assert "3 dry gate" in text  # the step list
    assert "## 3. Dry gate" in text  # the section
    assert "tooling/dry/check.sh" in text  # names the ONE entry point
    assert "9 close phase" in text  # renumber landed
    assert "steps 1-5" not in text  # stale cross-refs would misdirect fixes
    assert "EXCEPT step 5" not in text
    assert "Step 8 ledger line" not in text
    assert "0–8" not in text


def test_dev_design_has_probe_step() -> None:
    text = _read(".claude/skills/dev-design/SKILL.md")
    assert "tooling.dry.probe.reuse_probe" in text
    assert "## New components/concepts" in text


def test_dev_plan_reads_symbol_shards_and_reruns_probe() -> None:
    text = _read(".claude/skills/dev-plan/SKILL.md")
    assert "dry-symbols" in text
    assert "RE-RUN" in text and "probe" in text
    assert "Catalog check (MANDATORY)" in text  # survived the edit


def test_dev_execute_has_glossary_and_docstring_line() -> None:
    text = _read(".claude/skills/dev-execute/SKILL.md")
    assert "checked against" in text and "glossary" in text
    assert "SAME commit" in text
    assert "NEVER write the 3rd duplicate" in text  # survived


def test_dev_post_work_has_delta_kpi_hatch_and_retirement() -> None:
    text = _read(".claude/skills/dev-post-work/SKILL.md")
    assert "delta read:" in text
    assert "kpi record" in text
    assert "hatch growth" in text.lower()
    assert "FEATURES.md" in text
    assert "## 3. Dry gate" in text and "9 close phase" in text  # survived


def test_dev_system_spec_has_description_convention() -> None:
    text = _read(".claude/skills/harden-skill/spec-template.md")
    assert "FEATURES.md" in text
    assert "description" in text


def test_dev_execute_has_twin_check_and_checkpoint_radar() -> None:
    """Execute must catch the duplicate the design-time reuse probe cannot see.

    The probe searches only code that EXISTS when it runs, so a twin minted by a
    LATER task of the SAME phase is invisible to it by construction (repair 732,
    clustering repairs 102/236/722). Two halves, both required: an
    extract-before-commit check on the 2nd copy (§2) and a jscpd pass over the
    phase's OWN new-or-changed files at the checkpoint (§4) — three phases each
    shipped their clone all the way to Post-work because the per-task DoD gates
    never run jscpd.
    """
    text = _read(".claude/skills/dev-execute/SKILL.md")
    # (a) the twin check — trigger, moment, and the by-construction reason.
    assert "TWIN CHECK" in text
    assert "BEFORE the task's commit" in text
    assert 'grep -rn "def <name>' in text  # the sibling-symbol trigger is runnable
    assert "BY CONSTRUCTION" in text  # why the Design/Plan probe cannot cover it
    # (b) the checkpoint radar — scoped to this phase's files, resolved HERE.
    assert "Checkpoint radar" in text
    assert "jscpd" in text
    assert "git diff --name-only" in text  # the phase's own new-or-changed set
    assert "not at Post-work" in text
    # The version pin stays single-sourced from check.sh — never a second pin.
    assert "JSCPD_VERSION" in text and "the ONE pin" in text
    # Both verdicts land in the ledger, or the check leaves no evidence.
    assert "radar: N pair(s)" in text
    assert "NEVER write the 3rd duplicate" in text  # survived the edit
