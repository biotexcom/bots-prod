"""fix-4 F2-55-доп-2 — the analyses summary's category map + its drift-lock."""

from __future__ import annotations

import structlog

from apps.doctor.services.analysis_categories import (
    CATEGORY_ORDER,
    AnalysisCategory,
    category_of,
)
from apps.lab.features.board.panels import PANEL_ITEMS


def test_every_panel_item_of_every_program_is_categorized() -> None:
    """The drift-lock of §2.3: a panel item nobody categorized would silently
    fall into «Прочее» in a doctor's summary. A test may import `apps/lab`;
    production code may not, which is why the map is authored doctor-side."""
    unmapped = sorted(
        {
            item.id
            for items in PANEL_ITEMS.values()
            for item in items
            if item.kind == "analysis"
            and not item.is_document
            and category_of(item.id) is AnalysisCategory.OTHER
        }
    )
    assert unmapped == [], f"uncategorized panel slots: {unmapped}"


def test_the_surrogate_panel_holds_the_owners_28_positions() -> None:
    # «🩸 Анализы — 28 позиций» is the owner's own worked example; it is the
    # count of NON-DOCUMENT analysis slots, which is what the summary counts.
    from apps.lab.models.enums import LabProgram

    positions = [
        i
        for i in PANEL_ITEMS[LabProgram.SURROGATE]
        if i.kind == "analysis" and not i.is_document
    ]
    assert len(positions) == 28


def test_an_unknown_slot_falls_into_other_and_warns() -> None:
    with structlog.testing.capture_logs() as logs:
        assert category_of("brand_new_2027") is AnalysisCategory.OTHER
    assert any(e["event"] == "doctor_delivery_uncategorized_slot" for e in logs)


def test_the_reading_order_covers_every_category_once() -> None:
    assert set(CATEGORY_ORDER) == set(AnalysisCategory)
    assert len(CATEGORY_ORDER) == len(AnalysisCategory)
    assert CATEGORY_ORDER[-1] is AnalysisCategory.OTHER  # unmapped stays visible
