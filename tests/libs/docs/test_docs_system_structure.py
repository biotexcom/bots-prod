"""Lock the docs/<project>/system/ relocation (Phase: docs-system-foundation).

These assert WHERE files live after the move. They go green only once Task 4
(the atomic relocation + script edits) has run.
"""

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]  # tests/libs/docs/ -> repo root
_DOCS = _ROOT / "docs"


def test_repo_root_resolved() -> None:
    assert (_DOCS).is_dir(), f"docs/ not found from {_ROOT}"


def test_assistant_prompt_in_qa_system() -> None:
    # The assistant's system prompt is the qa feature's brain, not a manager
    # spec — it lives under docs/qa/system/ (invisible to the non-recursive
    # glob), never at the old docs/potential/ home nor at the docs/ root.
    assert (_DOCS / "qa" / "system" / "assistant-claude.md").is_file()
    assert not (_DOCS / "assistant-claude.md").exists()
    assert not (_DOCS / "potential" / "qa-claude.md").exists()


def test_qa_s49_spec_in_qa_system() -> None:
    assert (_DOCS / "qa" / "system" / "claude-code-errors-and-compaction.md").is_file()
    assert not (_DOCS / "qa" / "claude-code-errors-and-compaction.md").exists()


def test_potential_system_files_relocated() -> None:
    sys_dir = _DOCS / "potential" / "system"
    assert (sys_dir / "db-schema.md").is_file()
    assert (sys_dir / "logging-events.md").is_file()
    assert not (_DOCS / "potential" / "db-schema.md").exists()
    assert not (_DOCS / "potential" / "logging-events.md").exists()


def test_normalizer_brain_relocated_to_ai() -> None:
    ai = _ROOT / "ai" / "surfaces" / "potential-normalizer"
    assert (ai / "CLAUDE.md").is_file()
    assert {p.name for p in (ai / ".claude" / "rules").glob("*.md")} == {
        "1-formatting.md",
        "2-glossary.md",
        "3-examples.md",
        "4-actions.md",
        "5-reason-quality.md",
        "6-pipeline-knowledge.md",
        "7-treatment.md",
    }
    norm = _DOCS / "potential" / "system" / "normalizer"
    assert not (norm / "potential-normalizer-claude.md").exists()


def test_lab_and_vision_brains_relocated_to_ai() -> None:
    assert (_ROOT / "ai" / "surfaces" / "lab-operator" / "CLAUDE.md").is_file()
    assert (_ROOT / "ai" / "mcp" / "document-reader" / "CLAUDE.md").is_file()
    assert (_ROOT / "ai" / "common" / "rules" / "messaging.md").is_file()
    assert (_ROOT / "ai" / "common" / "rules" / "purchase-control.md").is_file()
    assert not (_DOCS / "libs" / "vision" / "document-reader.md").exists()
    assert not (_DOCS / "libs" / "normalizer" / "messaging.md").exists()


def test_call_rules_removed() -> None:
    # docs/call/system/rules.md was a meta "how to write a spec" doc that merely
    # duplicated CLAUDE.md + the dev-cycle rules (development-plan.md, since
    # dissolved). Deleted in the call-skills-rewrite phase. It must not reappear
    # at the flat OR system level.
    assert not (_DOCS / "call" / "rules.md").exists()
    assert not (_DOCS / "call" / "system" / "rules.md").exists()


def test_ad_telegram_system_dir_exists() -> None:
    assert (_DOCS / "ad_telegram" / "system").is_dir()


def test_potential_list_split_files_exist() -> None:
    d = _DOCS / "potential"
    for stem in ("list", "list-sorting", "list-filters-search"):
        assert (d / f"{stem}.md").is_file(), f"missing flat skill {stem}.md"


def test_potential_system_list_exists() -> None:
    assert (_DOCS / "potential" / "system" / "list.md").is_file()


def test_potential_system_track_b_exists() -> None:
    assert (_DOCS / "potential" / "system" / "track-b.md").is_file()


def test_potential_system_terminal_exists() -> None:
    assert (_DOCS / "potential" / "system" / "terminal.md").is_file()


def test_potential_main_card_split_files_exist() -> None:
    d = _DOCS / "potential"
    for stem in ("main-card", "main-card-buttons", "main-card-subcards"):
        assert (d / f"{stem}.md").is_file()


def test_potential_system_main_card_exists() -> None:
    assert (_DOCS / "potential" / "system" / "main-card.md").is_file()


def test_potential_per_feature_system_twins_exist() -> None:
    sys = _DOCS / "potential" / "system"
    for stem in (
        "track-a",
        "track-c",
        "track-d",
        "llm-normalization",
        "pipeline-overview",
        "transfer",
    ):
        assert (sys / f"{stem}.md").is_file(), f"missing system/{stem}.md"


def test_potential_cross_cutting_system_files_exist() -> None:
    sys = _DOCS / "potential" / "system"
    for stem in ("redis-keys", "card-modes", "events-catalog"):
        assert (sys / f"{stem}.md").is_file(), f"missing system/{stem}.md"


# Every potential system twin authored/refreshed in the potential-skills phase.
# The phase's premise is "all technical detail lives in system/ ONLY", so an empty
# or truncated twin is silent data loss that the is_file() locks above cannot see.
# Hold a content floor: a real twin has an H1 and a substantive body.
_POTENTIAL_SYSTEM_TWINS = (
    "list",
    "main-card",
    "track-a",
    "track-b",
    "track-c",
    "track-d",
    "terminal",
    "llm-normalization",
    "pipeline-overview",
    "transfer",
    "redis-keys",
    "card-modes",
    "events-catalog",
    "db-schema",
    "logging-events",
)


def test_potential_system_twins_are_non_empty() -> None:
    sys = _DOCS / "potential" / "system"
    for stem in _POTENTIAL_SYSTEM_TWINS:
        f = sys / f"{stem}.md"
        assert f.is_file(), f"missing system/{stem}.md"
        lines = [ln for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()]
        assert len(lines) >= 10, (
            f"system/{stem}.md is a stub ({len(lines)} non-blank lines) — twin lost"
        )
        assert any(ln.startswith("# ") for ln in lines), f"system/{stem}.md has no H1"
