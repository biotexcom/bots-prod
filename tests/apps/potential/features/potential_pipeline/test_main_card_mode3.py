"""S14 §7.7 Rule 1 — doctor-rejected card uses standard 8-button keyboard
with track-action buttons styled `danger` (no Mode 3 banner / 4-button layout).
"""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock

from apps.potential.features.potential_pipeline.callbacks import CardAction
from apps.potential.features.potential_pipeline.handlers.card import _blocking_popup
from apps.potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
    build_main_card_text,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.program_age_block import compute_program_age_block
from apps.potential.services.track_state.question_state import (
    QuestionState,
    QuestionStateKind,
)


def _card(  # noqa: PLR0913 — a stub card carries one optional slot per track state
    mode: CardMode,
    *,
    contact_id: int = 42,
    period: PeriodState | None = None,
    coke: CokeState | None = None,
    track_c: OtherTrackState | None = None,
    analyses: AnalysesState | None = None,
    treatment: TreatmentState | None = None,
    doctor_1st: Doctor1stState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
) -> MagicMock:
    """Lightweight stub PotentialCardData for keyboard-build assertions."""
    card = MagicMock()
    card.unseen_lab_msgs = 0
    card.unseen_doctor_msgs = 0
    card.mode = mode
    card.final = None
    card.period = period if period is not None else PeriodState()
    card.coke = coke if coke is not None else CokeState()
    card.track_c = (
        track_c if track_c is not None else OtherTrackState(kind=TrackStateKind.EMPTY)
    )
    card.analyses = analyses if analyses is not None else AnalysesState()
    card.treatment = treatment if treatment is not None else TreatmentState()
    card.doctor_1st = doctor_1st if doctor_1st is not None else Doctor1stState()
    card.doctor_2nd = doctor_2nd if doctor_2nd is not None else Doctor2ndState()
    card.track_d = DifTrackState()
    card.events = []
    card.contact = MagicMock()
    card.contact.id = contact_id
    card.contact.name = "Test"
    card.contact.age = 29
    card.contact.date_of_birth = None  # mig 018: display_age falls back to age
    card.contact.city = "Ташкент"
    card.contact.height = 158
    card.contact.weight = 50
    card.contact.blood_type = None
    card.contact.children_count = 1
    card.contact.cesarean_count = 0
    card.contact.program_type = None
    phone = MagicMock()
    phone.phone = "+998901234567"
    phone.is_primary = True
    phone.has_whatsapp = False
    phone.has_telegram = False
    phone.telegram_username = None
    card.phones = [phone]
    # f9 §4.7: a real card carries a folded QuestionState — a bare MagicMock
    # attribute is truthy and would falsely trip the pre-entry full stop.
    card.question = QuestionState()
    return card


def test_doctor_rejected_card_body_renders_track_b_line_no_banner() -> None:
    card = _card(
        CardMode.REJECTED,
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 4, 21),
            verdict="rejected",
        ),
    )
    text = build_main_card_text(card)
    assert "🔴 🥼" in text
    assert "Не подходит по анализам" not in text


def test_doctor_rejected_card_keyboard_keeps_the_whole_grid() -> None:
    """fix-5 F2-65 §1 INVERTS f9 §4.8 (owner annulled it 2026-07-23: «что за
    бред… я так изначально хотел [красные с тостом]»).

    A full-stop card no longer collapses to three buttons — it keeps its WHOLE
    grid so the card looks normal; the closed actions are RED and their press
    only pops a toast. This test used to assert `len(flat) == 3`."""
    card = _card(
        CardMode.REJECTED,
        doctor_1st=Doctor1stState(kind=TrackBStageKind.CLOSED_NEGATIVE),
    )
    kb = build_main_card_keyboard(card, webapp_url="https://example/webapp")
    texts = [b.text for row in kb.inline_keyboard for b in row]
    assert MainCardTemplates.btn_archive() in texts
    assert MainCardTemplates.btn_back_to_list() in texts
    # Every button the collapse used to REMOVE is back — visible, and red.
    for kept in (
        MainCardTemplates.btn_other(),
        MainCardTemplates.btn_dif(),
        MainCardTemplates.btn_final(),
        MainCardTemplates.btn_transfer(),
        MainCardTemplates.btn_return_to_queue(),
    ):
        assert kept in texts


def test_normal_mode_track_buttons_have_no_danger_style() -> None:
    """Sanity — normal cards with coke active must not get danger styling."""
    card = _card(
        CardMode.NORMAL,
        period=PeriodState(kind=PeriodKind.STARTED),
        coke=CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 1), coke_day=10),
    )
    kb = build_main_card_keyboard(card, webapp_url="https://example/webapp")
    flat = [b for row in kb.inline_keyboard for b in row]
    by_text = {b.text: b for b in flat}
    for label in ("🧪🥼🤒", MainCardTemplates.btn_final()):
        assert by_text[label].style != "danger"


def _pre_entry_stop_card() -> MagicMock:
    """A girl the doctor closed on BOTH programs before any analyses."""
    card = _card(CardMode.NORMAL)
    card.question = QuestionState(
        kind=QuestionStateKind.DENIED,
        surrogate_denied_pre_entry=True,
        donor_denied_pre_entry=True,
    )
    card.age_block = compute_program_age_block(
        dob=None,
        anketa_age=29,
        effective_program=None,
        donor_rejected=True,  # the pre-entry donor deny arrives here (§4.7)
        today=date(2026, 7, 20),
    )
    return card


def test_pre_entry_stopped_card_also_keeps_the_whole_grid() -> None:
    """The same inversion for the OTHER stop — both doors render one layout."""
    kb = build_main_card_keyboard(
        _pre_entry_stop_card(), webapp_url="https://example/webapp"
    )
    texts = [b.text for row in kb.inline_keyboard for b in row]
    assert MainCardTemplates.btn_dif() in texts
    assert MainCardTemplates.btn_archive() in texts


def test_the_two_stops_render_identical_keyboards() -> None:
    # Owner item 9: both stops look the same.
    reject = _card(
        CardMode.REJECTED,
        doctor_1st=Doctor1stState(kind=TrackBStageKind.CLOSED_NEGATIVE),
    )
    kb_reject = build_main_card_keyboard(reject, webapp_url="https://example/webapp")
    kb_pre = build_main_card_keyboard(
        _pre_entry_stop_card(), webapp_url="https://example/webapp"
    )
    texts_reject = [b.text for row in kb_reject.inline_keyboard for b in row]
    texts_pre = [b.text for row in kb_pre.inline_keyboard for b in row]
    assert texts_reject == texts_pre


def test_a_press_pops_the_popup_matching_the_stop_cause() -> None:
    """The manager must be able to tell the two stops apart.

    The pre-entry stop keeps its own shipped «до анализов» line; a real d1
    reject with no recorded words wears the owner-authored full-stop text
    (fix-5, ruling 2026-07-27 — it replaced the older «Врач отказал» fallback)."""
    assert _blocking_popup(_pre_entry_stop_card(), CardAction.ANALYSES_MENU) == (
        "🔴 Врач отказал до анализов — девушку можно только в архив"
    )
    reject = _card(
        CardMode.REJECTED,
        doctor_1st=Doctor1stState(kind=TrackBStageKind.CLOSED_NEGATIVE),
    )
    assert _blocking_popup(reject, CardAction.ANALYSES_MENU) == (
        MainCardTemplates.popup_door_full_stop()
    )
