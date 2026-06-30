"""Drift-lock (design §4.4): every potential action-icon glyph lives ONLY in the
`ActionIcon` registry. No render module — neither runtime code NOR docstrings NOR
comments — may hold a raw glyph, so the active-stage icon can never drift from the
single source. A raw-text scan is intentionally airtight: it also forbids glyphs in
documentation (reference the icon by its `ActionIcon.*` name instead).
"""

from __future__ import annotations

from pathlib import Path

import apps.potential.features.potential_pipeline.render as render_pkg

# The 9 potential-domain action icons. 🥼 is a substring of 🥼🥼 — scanning for the
# single glyph already covers the double, so listing 🥼 alone suffices.
_ICONS = ["🌙", "💊", "🧪", "🥼", "🤒", "🔖", "💉", "✈️"]
_RENDER_DIR = Path(render_pkg.__file__).parent
# Only the registry may hold the literals. Composite labels (🌙💊, 🧪🥼🤒) are
# assembled from ActionIcon at their call sites, so no inline composite is whitelisted.
_ALLOWED = {"action_icon.py"}


def test_no_hardcoded_action_icons_in_render() -> None:
    offenders: dict[str, list[str]] = {}
    for path in _RENDER_DIR.glob("*.py"):
        if path.name in _ALLOWED or path.name.startswith("test_"):
            continue
        text = path.read_text(encoding="utf-8")
        hits = [ic for ic in _ICONS if ic in text]
        if hits:
            offenders[path.name] = hits
    assert not offenders, f"hardcoded action icons outside ActionIcon: {offenders}"
