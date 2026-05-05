"""DL-S14-9: main-card surfaces use bare DD месяц format — no relative dates.

Relative-date words (через, назад, просрочено, сегодня, завтра, задержка,
bugun, kundan keyin, kun avval, kechikkan) are FORBIDDEN in all template
and render files EXCEPT ``relative_date.py`` (list-view S11/S18 helper).
"""

from __future__ import annotations

import pathlib
import re

_TEMPLATES_ROOT = pathlib.Path("potential/features/potential_pipeline/templates")
_RENDER_ROOT = pathlib.Path("potential/features/potential_pipeline/render")

_FORBIDDEN_WORDS = re.compile(
    r"(?:через |назад|просрочено |сегодня|завтра|задержка "
    r"|bugun|kundan keyin|kun avval|kechikkan)",
)

_MAIN_CARD_TEMPLATES = frozenset(
    {
        "period_templates.py",
        "analysis_templates.py",
        "track_c.py",
        "main_card.py",
    }
)

_MAIN_CARD_RENDER = frozenset(
    {
        "main_card.py",
        "header.py",
        "track_a_line.py",
        "track_b_line.py",
        "track_c_line.py",
        "sub_period.py",
        "sub_analyses_waiting.py",
        "sub_analyses_result.py",
        "sub_treatment.py",
        "sub_other.py",
        "sub_coke.py",
        "full_text_block.py",
        "phone_format.py",
        "bmi.py",
    }
)


def _scan_files() -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    for p in sorted(_TEMPLATES_ROOT.rglob("*.py")):
        if "__pycache__" not in str(p) and p.name in _MAIN_CARD_TEMPLATES:
            files.append(p)
    for p in sorted(_RENDER_ROOT.rglob("*.py")):
        if "__pycache__" not in str(p) and p.name in _MAIN_CARD_RENDER:
            files.append(p)
    return files


def test_no_relative_date_phrasing_in_templates_and_render() -> None:
    failures: list[str] = []
    for path in _scan_files():
        text = path.read_text()
        for i, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith("#") or line.lstrip().startswith('"""'):
                continue
            if _FORBIDDEN_WORDS.search(line):
                failures.append(f"{path}:{i}: {line.strip()[:80]}")
    assert not failures, (
        "Relative-date phrasing found (forbidden on main-card surfaces):\n"
        + "\n".join(failures)
    )
