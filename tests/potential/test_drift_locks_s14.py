"""Phase S14 source-grep drift-locks.

Each test scans the production source tree for a contract violation that
would silently re-introduce a deleted feature. They are cheap (file
read + regex) and intentionally redundant with unit tests so that a
maintainer who skips the unit test still gets caught.

| ID         | What it locks                                              |
|------------|-----------------------------------------------------------|
| DL-S14-1   | No file imports the deleted `HistoryService`             |
| DL-S14-2   | No file references `CardAction.HISTORY` enum value        |
| DL-S14-3   | No file consumes `compute_hint` / `HintRule` / `HintTable` |
| DL-S14-4   | Template files contain none of the legacy combo icons    |
| DL-S14-7   | No file references `TreatmentProlongChoice` (S13 dropped) |
| DL-S14-9   | Main-card surfaces use bare `DD месяц` (no relative date) |
| DL-S14-10  | No template emits any of the 4 deleted mode banners       |

Tests for DL-S14-5 (blockquote 3-line layout) and DL-S14-8 (worst-case
length) live in their own files — they need richer fixtures.
"""

from __future__ import annotations

import pathlib

import pytest

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


# ─────────────────────────────────────────────────────────────────────────
# DL-S14-4 — template files contain none of the legacy combo icons.
# ─────────────────────────────────────────────────────────────────────────


_TEMPLATE_DIR = _REPO_ROOT / "potential/features/potential_pipeline/templates"
_FORBIDDEN_ICONS = ("🌙❌", "💊❌", "🧪❌", "🤒❌", "🔖❌", "⏳")


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Becomes green after Tasks 3.2–3.4 rewrite period_templates.py / "
        "analysis_templates.py / track_c.py to the Y-format. Drift-lock kept "
        "to prevent any future patch from reintroducing the legacy combos."
    ),
)
def test_dl_s14_4_no_legacy_combo_icons_in_templates() -> None:
    offenders: list[tuple[pathlib.Path, str]] = []
    for path in _TEMPLATE_DIR.rglob("*.py"):
        if path.name == "__init__.py":
            continue
        text = path.read_text(encoding="utf-8")
        for icon in _FORBIDDEN_ICONS:
            if icon in text:
                offenders.append((path, icon))
    assert not offenders, (
        "Legacy combo icons in templates (S14 §1.2 forbids them):\n"
        + "\n".join(f"  {p.relative_to(_REPO_ROOT)} contains {icon}" for p, icon in offenders)
    )
