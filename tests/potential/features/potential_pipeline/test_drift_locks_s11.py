"""Phase S11 drift-locks: PM-S11-1 / -6 / -9 / -19 / -25.

These walk current enums + source files at import time so a future
addition of a new enum member or a regression to bare FilterCategory(raw)
fails CI immediately.
"""

from __future__ import annotations

import re
from pathlib import Path

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.list_view import _GROUP_ICON
from potential.features.potential_pipeline.templates.filter_menu import (
    FilterMenuTemplates,
)
from potential.features.potential_pipeline.templates.list import ListTemplates
from potential.models.enums import FilterCategory, PriorityGroup, TrackStateKind
from potential.services.track_state.filter_predicates import _PREDICATES

# ---------- PM-S11-25: every PriorityGroup has a renderer icon ----------


def test_pm_s11_25_group_icon_covers_every_priority_group() -> None:
    missing = [g for g in PriorityGroup if g not in _GROUP_ICON or not _GROUP_ICON[g]]
    assert not missing, f"PriorityGroup members without icon: {missing}"


# ---------- PM-S11-6: every FilterCategory has empty-state text + label ----------


def test_pm_s11_6_filter_category_has_empty_state_text() -> None:
    for cat in FilterCategory:
        for lang in ("ru", "uz"):
            _lang_var.set(lang)
            text = ListTemplates.empty_state_for(cat)
            assert text, f"empty_state_for({cat}) returned empty for lang={lang}"


def test_pm_s11_6_filter_category_in_predicates_dispatch() -> None:
    """Predicate dispatch must cover every FilterCategory enum value."""
    missing = [c for c in FilterCategory if c not in _PREDICATES]
    assert not missing, f"FilterCategory members missing in _PREDICATES: {missing}"


def test_pm_s11_6_filter_category_has_header_label() -> None:
    """category_label_for_header must return a non-default for every value."""
    for cat in FilterCategory:
        for lang in ("ru", "uz"):
            _lang_var.set(lang)
            label = FilterMenuTemplates.category_label_for_header(cat.value)
            # Default fallback returns the bare value; we want a translated label.
            assert label != cat.value, (
                f"missing header label for FilterCategory.{cat.name} ({lang})"
            )


# ---------- PM-S11-9: no bare FilterCategory(raw) outside the parser ----------


def test_pm_s11_9_no_bare_filtercategory_construction_in_handlers() -> None:
    """Bare `FilterCategory(raw)` in handler/coordinator code raises ValueError on
    legacy Redis values. parse_filter_or_default is the only sanctioned entry
    point. Drift-lock greps the named files."""
    repo_root = Path(__file__).resolve().parents[4]
    locked_paths = [
        repo_root / "potential/features/potential_pipeline/handlers/list.py",
        repo_root / "potential/features/potential_pipeline/handlers/card.py",
        repo_root / "potential/features/potential_pipeline/handlers/filter_menu.py",
        repo_root / "call_bot/services/tab_render_coordinator.py",
    ]
    pattern = re.compile(r"FilterCategory\((?!self|category|self_)")
    offenders: list[str] = []
    for path in locked_paths:
        if not path.is_file():
            continue
        for i, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            if pattern.search(stripped):
                offenders.append(f"{path.name}:{i}: {stripped}")
    assert not offenders, (
        "Bare FilterCategory(...) construction found — use parse_filter_or_default:\n"
        + "\n".join(offenders)
    )


# ---------- PM-S11-1: every TrackStateKind covered by list-line dispatch ----------


def test_pm_s11_1_all_track_state_kinds_have_list_handling() -> None:
    """Every TrackStateKind must produce a non-crashing list render via
    format_candidate_state_lines (the dispatch happens by priority_group +
    track kind). EMPTY → caller-handled (NEW group); CLOSED_* → IDLE group;
    active states → corresponding active group."""
    # Smoke: walk the enum and assert every value is one of:
    #   EMPTY (handled by NEW path) or CLOSED_* (IDLE path) or active.
    handled_via_dispatch = {
        TrackStateKind.EMPTY,
        TrackStateKind.WAITING_PERIOD,
        TrackStateKind.COKE_ACTIVE,
        TrackStateKind.ANALYSIS_ACTIVE,
        TrackStateKind.TREATMENT_ACTIVE,
        TrackStateKind.OTHER_ACTIVE,
        TrackStateKind.CLOSED_SUCCESS,
        TrackStateKind.CLOSED_NEGATIVE,
    }
    missing = set(TrackStateKind) - handled_via_dispatch
    assert not missing, (
        f"new TrackStateKind member without list-line dispatch: {missing}"
    )


# ---------- PM-S11-19: Track C ENTRY flow uses llm_method='short' ----------


def test_pm_s11_19_track_c_entry_uses_short_normalizer() -> None:
    """The ENTRY flow for [💭 Другое] MUST set llm_method='short' so list
    summaries are ≤20 chars."""
    repo_root = Path(__file__).resolve().parents[4]
    src = (
        repo_root
        / "potential/features/potential_pipeline/handlers/track_c/other_text_flow.py"
    )
    text = src.read_text(encoding="utf-8")
    assert 'llm_method="short"' in text, (
        'Track C ENTRY flow missing `llm_method="short"` in TextInputLLMConfig'
    )
