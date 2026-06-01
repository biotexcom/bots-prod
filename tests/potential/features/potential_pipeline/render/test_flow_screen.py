"""Tests for flow screen text builder (S25 — header only, no blockquote)."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
    make_flow_screen_builder,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.services.protocols import CardFetcher


@pytest.fixture()
def _ru() -> None:
    _lang_var.set("ru")


def _mock_card(name: str = "Озода Шарипова") -> PotentialCardData:
    contact = MagicMock()
    contact.name = name
    contact.age = 31
    contact.city = "Кашкадарьинская"
    contact.program_type = "surrogate"
    card = MagicMock(spec=PotentialCardData)
    card.contact = contact
    card.events = []
    card.phones = []
    return card


@pytest.mark.usefixtures("_ru")
def test_build_flow_screen_text_header_only() -> None:
    card = _mock_card()
    text = build_flow_screen_text(card=card)
    assert "👩" in text
    assert "Озода Шарипова" in text
    assert "<blockquote" not in text


@pytest.mark.usefixtures("_ru")
async def test_make_flow_screen_builder_header_only() -> None:
    card = _mock_card()
    fetcher = AsyncMock(spec=CardFetcher)
    fetcher.fetch_card = AsyncMock(return_value=card)
    container = AsyncMock()
    container.get = AsyncMock(return_value=fetcher)
    builder = make_flow_screen_builder()
    text = await builder(100, 42, container)
    assert "👩" in text
    assert "<blockquote" not in text
    fetcher.fetch_card.assert_awaited_once_with(contact_id=42, telegram_id=100)


# ===== Phase S28: Track context on flow screens =====


def _mk_real_card(
    period: PeriodState, coke: CokeState | None = None
) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=1,
            name="Зулфия",
            created_at=datetime(2026, 5, 1),
            updated_at=datetime(2026, 5, 1),
        ),
        phones=[],
        events=[],
        period=period,
        coke=coke or CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


@pytest.fixture(autouse=False)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


@pytest.mark.usefixtures("_lang")
class TestFlowScreenWithPeriodContext:
    def test_period_context_includes_period_line(self) -> None:
        """S28 Bug #3: period flow screen must show period track line."""
        card = _mk_real_card(
            PeriodState(
                kind=PeriodKind.WAITING,
                expected=date(2026, 5, 14),
            )
        )
        text = build_flow_screen_text(card=card, track_context="period")
        assert "🌙" in text

    def test_no_context_omits_track_line(self) -> None:
        card = _mk_real_card(
            PeriodState(
                kind=PeriodKind.WAITING,
                expected=date(2026, 5, 14),
            )
        )
        text = build_flow_screen_text(card=card)
        assert "🌙" not in text


@pytest.mark.usefixtures("_lang")
class TestFlowScreenWithCokeContext:
    def test_coke_context_includes_coke_line(self) -> None:
        """S28 Bug #10: coke flow screen must show coke track line."""
        card = _mk_real_card(
            PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE,
                coke_start=date(2026, 5, 1),
                coke_day=10,
            ),
        )
        text = build_flow_screen_text(card=card, track_context="coke")
        assert "💊" in text
        assert "10/21" in text


# ===== Phase S29: other/dif context + accordion + override =====


def _mk_card_all_tracks(
    period: PeriodState | None = None,
    coke: CokeState | None = None,
    track_c: OtherTrackState | None = None,
    track_d: DifTrackState | None = None,
) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=1,
            name="Зулфия",
            created_at=datetime(2026, 5, 1),
            updated_at=datetime(2026, 5, 1),
        ),
        phones=[],
        events=[],
        period=period or PeriodState(),
        coke=coke or CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=track_c or OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
        track_d=track_d or DifTrackState(),
    )


@pytest.mark.usefixtures("_lang")
class TestFlowScreenOtherContext:
    def test_other_context_includes_track_line(self) -> None:
        """S29 Bug #1-4: other flow screen shows track C line."""
        card = _mk_card_all_tracks(
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                end_date=date(2026, 5, 18),
                full_ru="пьёт витамины",
                full_uz="vitamin ichmoqda",
            ),
        )
        text = build_flow_screen_text(card=card, track_context="other")
        assert "🔖" in text

    def test_other_context_includes_accordion(self) -> None:
        """S29 Bug #9: flow screen must render accordion."""
        card = _mk_card_all_tracks(
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                end_date=date(2026, 5, 18),
                full_ru="пьёт витамины",
                full_uz="vitamin ichmoqda",
            ),
        )
        text = build_flow_screen_text(card=card, track_context="other")
        assert "<blockquote expandable>" in text
        assert "пьёт витамины" in text


@pytest.mark.usefixtures("_lang")
class TestFlowScreenDifContext:
    def test_dif_context_includes_track_line(self) -> None:
        """S29 Bug #13: dif flow screen shows track D line."""
        card = _mk_card_all_tracks(
            track_d=DifTrackState(
                dif_phase="rescheduled",
                dif_date=date(2026, 5, 20),
                dif_full_ru="перенесли",
                dif_full_uz="ko'chirildi",
            ),
        )
        text = build_flow_screen_text(card=card, track_context="dif")
        assert "💉" in text
        assert "<blockquote expandable>" in text


@pytest.mark.usefixtures("_lang")
class TestFlowScreenAccordionForAllTracks:
    def test_period_context_renders_accordion(self) -> None:
        """S29 Bug #9: period flow screen must render accordion too."""
        card = _mk_card_all_tracks(
            period=PeriodState(
                kind=PeriodKind.WAITING,
                expected=date(2026, 5, 18),
                full_ru="ждём начала",
                full_uz="boshlanishini kutamiz",
            ),
            coke=CokeState(),
        )
        text = build_flow_screen_text(card=card, track_context="period")
        assert "<blockquote expandable>" in text
        assert "ждём начала" in text


@pytest.mark.usefixtures("_lang")
class TestFlowScreenOverride:
    def test_override_replaces_track_accordion(self) -> None:
        """S29 Bug #10: full_override replaces DB-fetched text on calendar screen."""
        card = _mk_card_all_tracks(
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                end_date=date(2026, 5, 18),
                full_ru="old text",
                full_uz="eski matn",
            ),
        )
        text = build_flow_screen_text(
            card=card,
            track_context="other",
            full_ru_override="new LLM text",
            full_uz_override="yangi LLM matn",
        )
        assert "new LLM text" in text
        assert "old text" not in text


@pytest.mark.usefixtures("_lang")
class TestFlowScreenStandaloneOverride:
    def test_override_without_track_context_shows_accordion(self) -> None:
        """Bug #4: no track_context but an override present → header + accordion."""
        card = _mk_card_all_tracks()
        text = build_flow_screen_text(
            card=card,
            full_ru_override="перенос по болезни",
            full_uz_override="kasallik tufayli",
        )
        assert "<blockquote expandable>" in text
        assert "перенос по болезни" in text

    def test_override_with_empty_track_shows_accordion(self) -> None:
        """Bug #4: «Другое» entry has an EMPTY track (no lines) → fallback fires."""
        card = _mk_card_all_tracks(
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        )
        text = build_flow_screen_text(
            card=card,
            track_context="other",
            full_ru_override="пьёт витамины",
            full_uz_override="vitamin ichmoqda",
        )
        assert "<blockquote expandable>" in text
        assert "пьёт витамины" in text

    def test_override_single_language_shows_accordion(self) -> None:
        # RU present, UZ empty (degraded translation): the OR-guard must still
        # render. Kills a mutant turning `not (ru or uz)` into `not (ru and uz)`,
        # which would drop the text whenever either side is empty.
        card = _mk_card_all_tracks()
        text = build_flow_screen_text(
            card=card,
            full_ru_override="перенос по болезни",
            full_uz_override="",
        )
        assert "<blockquote expandable>" in text
        assert "перенос по болезни" in text

    def test_no_override_no_context_header_only(self) -> None:
        card = _mk_card_all_tracks()
        text = build_flow_screen_text(card=card)
        assert "<blockquote" not in text


@pytest.mark.usefixtures("_lang")
class TestShowStage2CalendarShowsReason:
    async def test_empty_track_other_with_override_renders_reason(self) -> None:
        from unittest.mock import AsyncMock as AM

        from potential.features.potential_pipeline.render.flow_screen import (
            show_stage2_calendar,
        )
        from potential.services.protocols import CardFetcher

        card = _mk_card_all_tracks(
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        )
        fetcher = AM(spec=CardFetcher)
        fetcher.fetch_card = AM(return_value=card)
        bot = AM()
        sent = MagicMock()
        sent.message_id = 1
        bot.send_message = AM(return_value=sent)

        await show_stage2_calendar(
            bot=bot,
            cancel_label="◀",
            card_fetcher=fetcher,
            lang="ru",
            track_context="other",
            full_ru_override="пьёт витамины",
            full_uz_override="vitamin ichmoqda",
            telegram_id=100,
            entity_id=42,
            send_new=True,
        )

        text = bot.send_message.await_args.args[1]
        assert "пьёт витамины" in text
        assert "<blockquote expandable>" in text
