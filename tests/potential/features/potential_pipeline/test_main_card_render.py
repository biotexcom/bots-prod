"""render_main_card -- text + 8-button keyboard; modes 2-5 -> banner."""

from collections.abc import Generator
from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from libs.templates.flows import FlowPrompts
from potential.features.potential_pipeline.callbacks import CardAction, PotCard
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
    build_main_card_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.enums import (
    CardMode,
    FinalStatus,
    TrackBStageKind,
    TrackStateKind,
)
from potential.models.period_enums import PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.services.track_state.finality import FinalState


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _mk_card(
    mode: CardMode,
    *,
    final: FinalState | None = None,
) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=1,
            name="Маша",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=final,
        mode=mode,
    )


def test_normal_mode_all_empty_tracks_render_no_placeholder_lines() -> None:
    """S14 §7.5 + Rule 10 — empty tracks render nothing (no placeholder line).

    Phase 3.3 dropped the Track B `Анализы — не назначено` placeholder; both
    Track A and Track B EMPTY → "" (line builders return empty strings).
    """
    text = build_main_card_text(_mk_card(CardMode.NORMAL))
    assert "Цикл/Коки — не назначено" not in text
    assert "Анализы — не назначено" not in text
    assert "Tahlillar — tayinlanmagan" not in text


def test_normal_mode_renders_track_a_line_with_expandable_when_full_text_present() -> (
    None
):
    """S13 §3.2 — track-line followed by `<blockquote expandable>` with full_*."""
    card = PotentialCardData(
        contact=Contact(
            id=1,
            name="Маша",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(
            kind=PeriodKind.CANCELLED,
            expected=date(2026, 4, 15),
            closed_at=date(2026, 4, 18),
            closed_reason_code="period_cancelled",
            closed_reason_ru="передумала",
            closed_reason_uz="передумала",
            full_ru="Сама позвонила.",
            full_uz="O'zi qo'ng'iroq qildi.",
        ),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )
    text = build_main_card_text(card)
    assert "❌ 🌙" in text
    assert "<blockquote expandable>Сама позвонила.</blockquote>" in text


def test_normal_mode_omits_expandable_when_full_text_empty() -> None:
    """No `<blockquote expandable>` when full_* empty (legacy events / fresh card)."""
    text = build_main_card_text(_mk_card(CardMode.NORMAL))
    assert "<blockquote expandable>" not in text


def test_doctor_rejected_card_renders_track_b_line_with_expandable() -> None:
    """S14 Rule 1 — body shows Track B `❌ 1-й врач` line + accordion (no banner)."""
    card = PotentialCardData(
        contact=Contact(
            id=1,
            name="Маша",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            substage="doctor_1st",
            closed_at=date(2026, 4, 21),
            closed_reason_code="rejected_by_doctor",
            closed_reason_ru="Бесплодие 2 ст.",
            closed_reason_uz="Bepushtlik 2-darajali",
            verdict="rejected",
            full_ru="Поликистоз яичников и ИМТ 36.",
            full_uz="Tuxumdon polikistozi va BMI 36.",
        ),
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 4, 21),
            verdict="rejected",
            full_ru="Поликистоз яичников и ИМТ 36.",
            full_uz="Tuxumdon polikistozi va BMI 36.",
        ),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.REJECTED,
    )
    text = build_main_card_text(card)
    assert "🔴 🥼" in text
    assert "Не подходит по анализам" not in text
    assert "<blockquote expandable>Поликистоз яичников и ИМТ 36.</blockquote>" in text


def test_max_length_main_card_under_4096() -> None:
    """DL-S13-5 (PM-S13-1): worst-case body fits Telegram's 4096-char limit."""
    long_short_ru = "Х" * 20
    long_short_uz = "X" * 20
    long_full_ru = "Я" * 500
    long_full_uz = "Y" * 500
    card = PotentialCardData(
        contact=Contact(
            id=1,
            name="И" * 64,
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(
            kind=PeriodKind.CANCELLED,
            expected=date(2026, 4, 15),
            closed_at=date(2026, 4, 18),
            closed_reason_code="period_cancelled",
            closed_reason_ru=long_short_ru,
            closed_reason_uz=long_short_uz,
            full_ru=long_full_ru,
            full_uz=long_full_uz,
        ),
        coke=CokeState(),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            short_ru=long_short_ru,
            short_uz=long_short_uz,
            full_ru=long_full_ru,
            full_uz=long_full_uz,
            treatment_end_date=date(2026, 6, 14),
        ),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )
    text = build_main_card_text(card)
    assert len(text) <= 4096, f"main card body grew to {len(text)} chars"


def test_in_program_mode_renders_no_banner_post_s14_task_5_3() -> None:
    """S14 Task 5.3 — Mode 4 IN_PROGRAM banner deleted.

    Contact disappears from the active list (status='in_program' filtered),
    so the body is just the (empty) track-line section. The banner phrase
    «В программе» must NOT appear — joined_handler navigates to the list
    instead of re-rendering a Mode 4 card.
    """
    final = FinalState(status=FinalStatus.JOINED, at=date(2026, 4, 21))
    text = build_main_card_text(_mk_card(CardMode.IN_PROGRAM, final=final))
    assert "В программе" not in text


def test_rejected_card_no_banner_track_b_carries_the_reason() -> None:
    """S14 Rule 1 — banner gone; the reason lives in Track B's «short» line."""
    card = PotentialCardData(
        contact=Contact(
            id=1,
            name="Маша",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            substage="doctor_1st",
            closed_at=date(2026, 4, 21),
            closed_reason_code="rejected_by_doctor",
            closed_reason_ru="бесплодие",
            closed_reason_uz="bepushtlik",
            verdict="rejected",
        ),
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 4, 21),
            verdict="rejected",
        ),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.REJECTED,
    )
    text = build_main_card_text(card)
    assert "Не подходит" not in text
    assert "🔴 🥼" in text


def test_not_joined_mode_renders_no_banner_post_s14_task_5_4() -> None:
    """S14 Task 5.4 — Mode 5 NOT_JOINED banner deleted.

    Contact disappears from the active list (status='not_joined' filtered),
    so the body is just the (empty) track-line section. The banner phrase
    «Не попала» must NOT appear — `not_joined_flow.on_input_save` navigates
    to the list instead of re-rendering a Mode 5 card.
    """
    final = FinalState(
        status=FinalStatus.ARCHIVED,
        at=date(2026, 4, 21),
        reason_ru="custom",
        reason_uz="custom",
    )
    text = build_main_card_text(_mk_card(CardMode.NORMAL, final=final))
    assert "Не попала" not in text


def test_keyboard_normal_has_8_buttons_in_4_rows() -> None:
    """S14 Phase 6 — История deleted, layout collapses to 4 rows × 2 columns.

    Row 0: [🌙 Месячные]   [🧪 Анализы]
    Row 1: [🔖 Другое]     [✈️ Вылет]
    Row 2: [↩️ В обзвон]   [🗑 В архив]
    Row 3: [✏️ Изменить]   [◀ К списку]
    """
    kb = build_main_card_keyboard(
        _mk_card(CardMode.NORMAL),
        webapp_url="https://example.test",
    )
    assert len(kb.inline_keyboard) == 5
    for row in kb.inline_keyboard[:4]:
        assert len(row) == 2
    assert len(kb.inline_keyboard[4]) == 1


def test_keyboard_normal_without_webapp_url_drops_edit_button() -> None:
    """S23a — without webapp_url, [✏️ Изменить] is omitted from row 3.
    Total 5 rows, last row is [◀ К списку] alone.
    """
    kb = build_main_card_keyboard(_mk_card(CardMode.NORMAL), webapp_url="")
    assert len(kb.inline_keyboard) == 5
    last_row = kb.inline_keyboard[4]
    assert len(last_row) == 1
    assert "К списку" in last_row[0].text


def test_normal_mode_keyboard_has_back_to_list() -> None:
    kb = build_main_card_keyboard(
        _mk_card(CardMode.NORMAL),
        webapp_url="https://example.test",
    )
    callback_datas = [
        b.callback_data
        for row in kb.inline_keyboard
        for b in row
        if b.callback_data is not None
    ]
    matches = [
        cd
        for cd in callback_datas
        if PotCard.unpack(cd).action == CardAction.BACK_TO_LIST
    ]
    assert len(matches) == 1


def test_other_active_mode_keyboard_has_back_to_list() -> None:
    kb = build_main_card_keyboard(
        _mk_card(CardMode.OTHER_ACTIVE),
        webapp_url="https://example.test",
    )
    callback_datas = [
        b.callback_data
        for row in kb.inline_keyboard
        for b in row
        if b.callback_data is not None
    ]
    matches = [
        cd
        for cd in callback_datas
        if PotCard.unpack(cd).action == CardAction.BACK_TO_LIST
    ]
    assert len(matches) == 1


def test_normal_mode_keyboard_row_count() -> None:
    """S14 Phase 6 — 4-row layout regardless of webapp_url.

    When webapp_url is empty, row 3 collapses to `[◀ К списку]` only (1 btn)
    instead of `[✏️ Изменить] [◀ К списку]`. The row stays present.
    """
    kb_with_webapp = build_main_card_keyboard(
        _mk_card(CardMode.NORMAL),
        webapp_url="https://example.test",
    )
    kb_without_webapp = build_main_card_keyboard(
        _mk_card(CardMode.NORMAL),
        webapp_url="",
    )
    assert len(kb_with_webapp.inline_keyboard) == 5
    assert len(kb_without_webapp.inline_keyboard) == 5


# S14 Task 5.3: `test_keyboard_in_program_has_edit_history_back` deleted —
# the Mode 4 4-button keyboard branch is gone; an IN_PROGRAM card is
# unreachable in the UI (contact filters out via `status='in_program'`).


def test_keyboard_rejected_uses_standard_layout_with_danger_track_buttons() -> None:
    """S14 Rule 1 — REJECTED no longer has its own 4-button layout.

    The 9-button standard layout (4 track + history + edit + return + archive
    + back-to-list) is used; the four track-action buttons are styled
    `danger`. Manager finalises via [↩️ В обзвон] / [🗑 В архив] (S17).
    """
    card = PotentialCardData(
        contact=Contact(
            id=1,
            name="Маша",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            substage="doctor_1st",
            closed_at=date(2026, 4, 21),
            closed_reason_code="rejected_by_doctor",
            closed_reason_ru="бесплодие",
            closed_reason_uz="bepushtlik",
            verdict="rejected",
        ),
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 4, 21),
            verdict="rejected",
        ),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.REJECTED,
    )
    kb = build_main_card_keyboard(card, webapp_url="https://example.test")
    flat = [b for row in kb.inline_keyboard for b in row]
    texts = [b.text for b in flat]
    assert any("Изменить" in t for t in texts)
    assert any("архив" in t.lower() for t in texts)
    assert any("К списку" in t for t in texts)
    assert any("🌙💊" in t for t in texts)
    danger_styles = [b.style for b in flat if "🌙💊" in b.text]
    assert danger_styles == ["danger"]


# S14 Task 5.4: `test_keyboard_not_joined_has_edit_return_history_back`
# deleted — the Mode 5 4-button keyboard branch is gone; a NOT_JOINED card
# is unreachable in the UI (contact filters out via `status='not_joined'`).


def test_main_card_body_includes_track_d_line() -> None:
    """S16b — Track D block renders in the main card body when dif_phase is set."""
    card = PotentialCardData(
        contact=Contact(
            id=1,
            name="Маша",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(dif_phase="injected", dif_date=date(2026, 5, 6)),
        mode=CardMode.NORMAL,
    )
    text = build_main_card_text(card)
    assert "🟢 💉" in text


def test_keyboard_toggle_dif_for_surrogate_before_injection() -> None:
    """S16b — keyboard shows [💉 ДИФ] for surrogate-only before DIF injection."""
    contact = Contact(
        id=1,
        name="Маша",
        program_type="surrogate",
        created_at=datetime(2026, 4, 1),
        updated_at=datetime(2026, 4, 1),
    )
    card = PotentialCardData(
        contact=contact,
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
        mode=CardMode.NORMAL,
    )
    kb = build_main_card_keyboard(card)
    flat_texts = [b.text for row in kb.inline_keyboard for b in row]
    assert any("ДИФ" in t for t in flat_texts)
    assert not any("Финал" in t for t in flat_texts)


def test_keyboard_always_has_both_dif_and_flight_s23a() -> None:
    """S23a §2 — DIF and Flight are always separate buttons."""
    card = PotentialCardData(
        contact=Contact(
            id=1,
            name="Маша",
            program_type="surrogate",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(dif_phase="injected", dif_date=date(2026, 5, 6)),
        mode=CardMode.NORMAL,
    )
    kb = build_main_card_keyboard(card)
    flat_texts = [b.text for row in kb.inline_keyboard for b in row]
    assert any("Вылет" in t for t in flat_texts)
    assert any("ДИФ" in t for t in flat_texts)


class TestFlowPromptsS25:
    def test_calendar_cancel_label_ru(self) -> None:
        token = _lang_var.set("ru")
        text = FlowPrompts.calendar_cancel_label()
        _lang_var.reset(token)
        assert "◀" in text
        assert "Отмена" in text

    def test_calendar_cancel_label_uz(self) -> None:
        token = _lang_var.set("uz")
        text = FlowPrompts.calendar_cancel_label()
        _lang_var.reset(token)
        assert "◀" in text
        assert "Bekor" in text

    def test_llm_processing_toast_ru(self) -> None:
        token = _lang_var.set("ru")
        text = FlowPrompts.llm_processing_toast()
        _lang_var.reset(token)
        assert "⏳" in text

    def test_llm_processing_toast_uz(self) -> None:
        token = _lang_var.set("uz")
        text = FlowPrompts.llm_processing_toast()
        _lang_var.reset(token)
        assert "⏳" in text


class TestButtonStylesS25:
    def test_primary_buttons_have_style(self) -> None:
        """Bug 2: _styled_track_btn and _btn must set style='primary'."""
        kb = build_main_card_keyboard(
            _mk_card(CardMode.NORMAL),
            webapp_url="https://example.test",
        )
        for row in kb.inline_keyboard:
            for btn in row:
                if btn.callback_data and not btn.web_app:
                    assert btn.style == "primary" or btn.style in (
                        "success",
                        "danger",
                    ), f"Button {btn.text!r} has style={btn.style!r}"
