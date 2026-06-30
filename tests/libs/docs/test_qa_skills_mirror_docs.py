from __future__ import annotations

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_DOCS = _ROOT / "docs"
_QA = _ROOT / "ai" / "surfaces" / "qa-assistant"
QA_SKILL_PROJECTS = ("call", "potential", "qa", "webapp", "ad_telegram", "lab")


def _docs_specs(proj: str) -> set[str]:
    return {p.stem for p in (_DOCS / proj).glob("*.md")}


def test_every_docs_spec_has_a_verbatim_committed_skill_copy() -> None:
    for proj in QA_SKILL_PROJECTS:
        for stem in _docs_specs(proj):
            skill = _QA / proj / "skills" / f"{proj}-{stem}" / "SKILL.md"
            assert skill.is_file(), f"missing committed skill copy for {proj}-{stem}"
            assert skill.read_text(encoding="utf-8") == (
                _DOCS / proj / f"{stem}.md"
            ).read_text(encoding="utf-8"), f"{proj}-{stem} skill drifted from docs spec"


def test_no_extra_skill_dirs_beyond_docs_specs() -> None:
    for proj in QA_SKILL_PROJECTS:
        committed = {p.name for p in (_QA / proj / "skills").iterdir() if p.is_dir()}
        expected = {f"{proj}-{stem}" for stem in _docs_specs(proj)}
        assert committed == expected, (
            f"{proj} skill set drifted: {committed ^ expected}"
        )
