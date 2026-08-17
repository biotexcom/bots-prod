"""💬 badges (1d Task 22 / §D-4.8): list row suffix, card 🧪 button labels,
the dialog-entry unread hint — all fold-derived, restart-proof."""

from __future__ import annotations

from datetime import date, datetime

from apps.potential.features.potential_pipeline.render.list_view import (
    build_list_text,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)
from apps.potential.features.potential_pipeline.render.sub_track_b_menu import (
    build_sub_track_b_menu_keyboard,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import (
    CardMode,
    PriorityGroup,
    TrackStateKind,
)
from apps.potential.models.list_page import CandidateRow, ListPageData
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from libs.models.contact import Contact

_TODAY = date(2026, 7, 9)


def _row(*, unseen: int, rid: int = 1, name: str = "Анна") -> CandidateRow:
    return CandidateRow(
        id=rid,
        name=name,
        pipeline_added_at=datetime(2026, 7, 1),
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
        track_d=DifTrackState(),
        unseen_lab_msgs=unseen,
    )


def _page(rows: tuple[CandidateRow, ...]) -> ListPageData:
    return ListPageData(
        rows=rows,
        page=1,
        total_pages=1,
        total=len(rows),
        filter=None,
        counts={},
    )


def _card(*, unseen: int) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=42,
            name="Анна",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        analyses=AnalysesState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
        unseen_lab_msgs=unseen,
    )


def test_list_row_suffix_counts() -> None:
    text = build_list_text(
        _page((_row(unseen=2, rid=1), _row(unseen=1, rid=2, name="Лола"))),
        today=_TODAY,
    )
    assert "💬" not in text  # owner 2026-08-18: badge retired
    # fix-2 ledger 8: ALWAYS with the number — the bare-💬 special case for
    # exactly one unread is gone, so every site counts the same way.
    assert "Лола" in text


def test_list_row_no_suffix_when_clean() -> None:
    text = build_list_text(_page((_row(unseen=0),)), today=_TODAY)
    assert "💬" not in text


def test_track_b_button_badge_on_card() -> None:
    kb = build_main_card_keyboard(_card(unseen=2))
    labels = [b.text for row in kb.inline_keyboard for b in row]
    assert not any("💬" in t for t in labels)  # owner 2026-08-18: retired
    kb_clean = build_main_card_keyboard(_card(unseen=0))
    labels_clean = [b.text for row in kb_clean.inline_keyboard for b in row]
    assert not any("💬" in t for t in labels_clean)


def test_submenu_analyses_button_badge() -> None:
    """fix-2 ledger 8: the analyses button was the one numberless 💬."""
    kb = build_sub_track_b_menu_keyboard(_card(unseen=1))
    labels = [b.text for row in kb.inline_keyboard for b in row]
    assert not any("💬" in t for t in labels)  # owner 2026-08-18: retired
    kb3 = build_sub_track_b_menu_keyboard(_card(unseen=3))
    labels3 = [b.text for row in kb3.inline_keyboard for b in row]
    assert not any("💬" in t for t in labels3)


def test_every_badge_site_counts_the_same_way() -> None:
    """One rule, four sites (§4.9): 💬N always, zero → no icon at all."""
    text = build_list_text(_page((_row(unseen=1),)), today=_TODAY)
    card_labels = [
        b.text
        for row in build_main_card_keyboard(_card(unseen=1)).inline_keyboard
        for b in row
    ]
    sub_labels = [
        b.text
        for row in build_sub_track_b_menu_keyboard(_card(unseen=1)).inline_keyboard
        for b in row
    ]
    assert "💬" not in text
    assert not any("💬" in t for t in card_labels)
    assert not any("💬" in t for t in sub_labels)
    assert "💬" not in build_list_text(_page((_row(unseen=0),)), today=_TODAY)
    assert not any(
        "💬" in b.text
        for row in build_sub_track_b_menu_keyboard(_card(unseen=0)).inline_keyboard
        for b in row
    )


def test_the_dialog_entry_hint_is_gone() -> None:
    """fix-2 ledger 8: «💬 есть ответ — спроси меня» is DELETED. Unread
    correspondence is the thread's job now, with its own buttons under her
    card and the 💬N badge counting it — a hint telling her to ASK the brain
    belonged to the world where the brain did the reading."""
    from apps.potential.features.potential_pipeline.templates import (
        analysis_templates,
    )

    assert not hasattr(analysis_templates.ProducerDialogTemplates, "unread_hint")
