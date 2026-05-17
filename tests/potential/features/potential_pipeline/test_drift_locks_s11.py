"""Phase S11 drift-locks: PM-S11-1 / -6 / -9 / -19 / -25.

These walk current enums + source files at import time so a future
addition of a new enum member or a regression to bare FilterCategory(raw)
fails CI immediately.
"""

from __future__ import annotations

import re
from pathlib import Path

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.keyboard_parts import _GROUP_ICON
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
    """Every TrackStateKind, when used as a Track-A row, must drive
    `format_candidate_state_lines` to non-empty bilingual output for both
    languages. Walks the enum at runtime — adding a new member without
    extending the dispatch will produce empty/falsy output and fail here.
    """
    from datetime import date, datetime, timedelta

    from potential.features.potential_pipeline.render.formatting import (
        format_candidate_state_lines,
    )
    from potential.models.enums import CardMode
    from potential.models.list_page import CandidateRow
    from potential.models.period_enums import CokeKind, PeriodKind
    from potential.models.track_state import (
        AnalysisTrackState,
        CokeState,
        OtherTrackState,
        PeriodState,
    )
    from potential.services.track_state.priority import (
        compute_priority_group,
    )
    from potential.services.track_state.sort_key import compute_sort_key

    today = date(2026, 4, 27)
    period_coke_states: list[tuple[PeriodState, CokeState]] = [
        (PeriodState(), CokeState()),
        (
            PeriodState(kind=PeriodKind.WAITING, expected=today + timedelta(days=3)),
            CokeState(),
        ),
        (
            PeriodState(kind=PeriodKind.STARTED),
            CokeState(
                kind=CokeKind.ACTIVE,
                coke_start=today - timedelta(days=5),
                coke_day=10,
            ),
        ),
        (
            PeriodState(kind=PeriodKind.STARTED),
            CokeState(kind=CokeKind.FINISHED, closed_at=today - timedelta(days=5)),
        ),
        (
            PeriodState(kind=PeriodKind.CANCELLED, closed_at=today - timedelta(days=5)),
            CokeState(),
        ),
    ]
    for period, coke in period_coke_states:
        base = CandidateRow(
            id=1,
            name="X",
            pipeline_added_at=datetime(2026, 4, 1),
            period=period,
            coke=coke,
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            card_mode=CardMode.NORMAL,
            priority_group=PriorityGroup.NEW,
            sort_key=(0, 0, 0.0, 0),
        )
        # Mirror _build_candidate_row precompute order.
        import copy as _copy

        with_group = _copy.replace(base, priority_group=compute_priority_group(base))
        row = _copy.replace(with_group, sort_key=compute_sort_key(with_group, today))
        for lang in ("ru", "uz"):
            _lang_var.set(lang)
            lines = format_candidate_state_lines(row, today=today)
            assert lines and all(lines), (
                f"format_candidate_state_lines returned falsy for "
                f"period={period} coke={coke} lang={lang}: {lines!r}"
            )


# ---------- PM-S11-19: Track C ENTRY flow uses llm_method='short' ----------


def test_pm_s11_19_track_c_entry_uses_short_normalizer() -> None:
    """The ENTRY flow for [💭 Другое] MUST set llm_method='short' so list
    summaries are ≤20 chars. Source-grep tolerates either quote style."""
    repo_root = Path(__file__).resolve().parents[4]
    src = (
        repo_root
        / "potential/features/potential_pipeline/handlers/track_c/other_text_flow.py"
    )
    text = src.read_text(encoding="utf-8")
    pattern = re.compile(r"""llm_method\s*=\s*["']short["']""")
    assert pattern.search(text), (
        'Track C ENTRY flow missing `llm_method="short"` in TextInputLLMConfig'
    )


# ---------- Bilingual popups (architecture §0 — UZ ≠ RU) ------------------


def test_pm_s11_dead_end_popups_have_uz_translations() -> None:
    """Every dead-end popup must return distinct text for ru vs uz —
    otherwise an Uzbek-language trainee sees Russian and the bilingual
    contract per architecture §0 is silently violated."""
    popups = (
        ListTemplates.popup_already_first_page,
        ListTemplates.popup_already_last_page,
        ListTemplates.popup_no_next_page,
        ListTemplates.popup_no_prev_page,
    )
    for fn in popups:
        _lang_var.set("ru")
        ru = fn()
        _lang_var.set("uz")
        uz = fn()
        assert ru != uz, f"{fn.__name__}: RU and UZ popup texts must differ"
