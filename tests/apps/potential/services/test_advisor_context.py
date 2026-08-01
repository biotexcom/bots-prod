"""AdvisorContextBuilder unit tests — chronology, D13 boundary, transfer line, state."""

from __future__ import annotations

import dataclasses
from datetime import UTC, date, datetime
from unittest.mock import AsyncMock, patch

import pytest
from hypothesis import given
from hypothesis import strategies as st

from apps.call_bot.models.contact import Contact
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.advisor_context import (
    AdvisorContextBuilder,
    _blocks_part,
    _current_cycle,
    _render_event,
)
from apps.potential.services.program_age_block import (
    ProgramAgeBlock,
    compute_program_age_block,
)
from apps.potential.services.track_state.question_state import (
    QuestionState,
    QuestionStateKind,
)


def _blk(
    *,
    dob: date | None = None,
    anketa_age: int | None = None,
    effective_program: str | None = None,
    donor_rejected: bool = False,
    today: date | None = date(2026, 7, 8),
) -> ProgramAgeBlock:
    return compute_program_age_block(
        dob=dob,
        anketa_age=anketa_age,
        effective_program=effective_program,
        donor_rejected=donor_rejected,
        today=today,
    )


_NOW = datetime(2026, 5, 20, tzinfo=UTC)


def _contact(**kw: object) -> Contact:
    defaults: dict[str, object] = {
        "id": 1,
        "name": None,
        "city": None,
        "age": None,
        "height": None,
        "weight": None,
        "children_count": None,
        "cesarean_count": None,
        "blood_type": None,
        "created_at": _NOW,
        "updated_at": _NOW,
    }
    defaults.update(kw)
    return Contact.model_validate(defaults)


def _event(
    *,
    id_: int = 1,
    event_type: EventType,
    payload: dict[str, object] | None = None,
    created_at: datetime = _NOW,
) -> CandidateEvent:
    return CandidateEvent(
        id=id_,
        contact_id=1,
        event_type=event_type,
        payload=payload or {},
        created_at=created_at,
        created_by=42,
    )


def _card(
    *,
    events: list[CandidateEvent] | None = None,
    period: PeriodState | None = None,
    coke: CokeState | None = None,
    analyses: AnalysesState | None = None,
    treatment: TreatmentState | None = None,
) -> PotentialCardData:
    return PotentialCardData(
        contact=_contact(),
        phones=[],
        events=events or [],
        period=period or PeriodState(),
        coke=coke or CokeState(),
        track_c=OtherTrackState(),
        analyses=analyses or AnalysesState(),
        treatment=treatment or TreatmentState(),
        doctor_1st=Doctor1stState(),
        doctor_2nd=Doctor2ndState(),
    )


def _builder_for(
    card: PotentialCardData, *, passport: object | None = None
) -> AdvisorContextBuilder:
    fetcher = AsyncMock()
    fetcher.fetch_card.return_value = card
    passports = AsyncMock()
    passports.latest_for_contact.return_value = passport
    return AdvisorContextBuilder(fetcher, passports)


async def test_history_lines_are_dated_english() -> None:
    events = [
        _event(
            id_=1,
            event_type=EventType.ADDED_TO_PIPELINE,
            created_at=datetime(2026, 4, 28, tzinfo=UTC),
        ),
        _event(
            id_=2,
            event_type=EventType.ACTION_SCHEDULED,
            # Real analyses payload key is `appointment_date` (analysis_service).
            payload={"kind": "analysis", "appointment_date": "2026-05-12"},
            created_at=datetime(2026, 5, 2, tzinfo=UTC),
        ),
    ]
    builder = _builder_for(_card(events=events))

    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)

    assert "2026-04-28 — added to pipeline" in result
    assert "2026-05-02 — analyses scheduled for 2026-05-12" in result
    assert result.index("added to pipeline") < result.index("analyses scheduled")


async def test_d13_boundary_cuts_previous_cycle() -> None:
    events = [
        _event(
            id_=1,
            event_type=EventType.ADDED_TO_PIPELINE,
            created_at=datetime(2026, 1, 5, tzinfo=UTC),
        ),
        _event(
            id_=2,
            event_type=EventType.ACTION_SCHEDULED,
            payload={"kind": "analysis", "scheduled_date": "2026-01-20"},
            created_at=datetime(2026, 1, 10, tzinfo=UTC),
        ),
        _event(
            id_=3,
            event_type=EventType.CONTACT_RETURNED_TO_QUEUE,
            created_at=datetime(2026, 2, 1, tzinfo=UTC),
        ),
        _event(
            id_=4,
            event_type=EventType.ADDED_TO_PIPELINE,
            created_at=datetime(2026, 4, 28, tzinfo=UTC),
        ),
        _event(
            id_=5,
            event_type=EventType.ACTION_SCHEDULED,
            payload={"kind": "analysis", "scheduled_date": "2026-05-12"},
            created_at=datetime(2026, 5, 2, tzinfo=UTC),
        ),
    ]
    builder = _builder_for(_card(events=events))

    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)

    assert "2026-04-28" in result
    assert "2026-05-02" in result
    # Strictly NOTHING from the previous cycle — not even a marker (D13).
    assert "2026-01-05" not in result
    assert "2026-01-10" not in result
    assert "2026-02-01" not in result


async def test_transfer_line_inside_chronology() -> None:
    events = [
        _event(
            id_=1,
            event_type=EventType.ADDED_TO_PIPELINE,
            created_at=datetime(2026, 4, 28, tzinfo=UTC),
        ),
        _event(
            id_=2,
            event_type=EventType.CONTACT_REASSIGNED,
            payload={"to_manager_name": "Aynura"},
            created_at=datetime(2026, 6, 1, tzinfo=UTC),
        ),
    ]
    builder = _builder_for(_card(events=events))

    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)

    assert "2026-06-01 — transferred to manager Aynura" in result


async def test_full_ru_quoted_verbatim() -> None:
    events = [
        _event(
            id_=1,
            event_type=EventType.ANALYSIS_RESULT,
            payload={
                "verdict": "treatment_needed",
                "full_ru": "Хламидиоз, доксициклин",
            },
            created_at=datetime(2026, 5, 19, tzinfo=UTC),
        ),
    ]
    builder = _builder_for(_card(events=events))

    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)

    assert "«Хламидиоз, доксициклин»" in result


async def test_current_state_block() -> None:
    card = _card(
        treatment=TreatmentState(
            kind=TrackBStageKind.ACTIVE,
            treatment_end_date=date(2026, 6, 19),
        ),
        analyses=AnalysesState(
            kind=TrackBStageKind.CLOSED_SUCCESS,
            submitted_at=date(2026, 5, 12),
        ),
        coke=CokeState(kind=CokeKind.EMPTY),
    )
    builder = _builder_for(card)

    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)

    assert "treatment: active until 2026-06-19" in result
    assert "analyses: closed success (submitted 2026-05-12)" in result
    assert "coke: none" in result


async def test_unknown_event_type_falls_back() -> None:
    events = [
        _event(
            id_=1,
            event_type=EventType.COKE_EXTENDED,
            payload={},
            created_at=datetime(2026, 5, 3, tzinfo=UTC),
        ),
    ]
    builder = _builder_for(_card(events=events))

    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)

    assert "2026-05-03 — contraceptive course extended" in result


async def test_output_shape() -> None:
    builder = _builder_for(_card())

    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)

    assert result.startswith("HISTORY:\n")
    assert "\nCURRENT STATE:\n" in result


async def test_period_waiting_kind_renders_english() -> None:
    events = [
        _event(
            id_=1,
            event_type=EventType.ACTION_SCHEDULED,
            # Real period payload key is `expected_date` (period_service).
            payload={"kind": "period_waiting", "expected_date": "2026-05-30"},
            created_at=datetime(2026, 5, 2, tzinfo=UTC),
        ),
        _event(
            id_=2,
            event_type=EventType.ACTION_SCHEDULED,
            # Real coke payload key is `start_date` (period_service).
            payload={"kind": "coke_course", "start_date": "2026-06-02"},
            created_at=datetime(2026, 5, 3, tzinfo=UTC),
        ),
    ]
    builder = _builder_for(_card(events=events))

    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)

    assert "period waiting scheduled for 2026-05-30" in result
    assert "contraceptive course scheduled for 2026-06-02" in result


@pytest.mark.parametrize(
    ("kind", "payload", "expected"),
    [
        # First-input ACTION_SCHEDULED — real date key per writer service.
        (
            "analysis",
            {"appointment_date": "2026-05-12"},
            "analyses scheduled for 2026-05-12",
        ),
        (
            "coke_course",
            {"start_date": "2026-06-02"},
            "contraceptive course scheduled for 2026-06-02",
        ),
        (
            "period_waiting",
            {"expected_date": "2026-05-30"},
            "period waiting scheduled for 2026-05-30",
        ),
        (
            "doctor_1st",
            {"scheduled_date": "2026-05-20"},
            "doctor 1st visit scheduled for 2026-05-20",
        ),
        (
            "doctor_2nd",
            {"scheduled_date": "2026-05-25"},
            "doctor 2nd visit scheduled for 2026-05-25",
        ),
        ("treatment", {"end_date": "2026-06-19"}, "treatment scheduled for 2026-06-19"),
        ("other", {"end_date": "2026-06-09"}, "Other blocker scheduled for 2026-06-09"),
    ],
)
async def test_scheduled_date_resolved_per_kind(
    kind: str, payload: dict[str, object], expected: str
) -> None:
    events = [
        _event(
            id_=1,
            event_type=EventType.ACTION_SCHEDULED,
            payload={"kind": kind, **payload},
            created_at=datetime(2026, 5, 2, tzinfo=UTC),
        ),
    ]
    builder = _builder_for(_card(events=events))

    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)

    assert expected in result
    assert "scheduled for ?" not in result


async def test_scheduled_other_shows_reason_text() -> None:
    # «Другое» carries its date in `end_date` AND its reason in `full_ru` —
    # both must surface (the bug the manager hit on dev).
    events = [
        _event(
            id_=1,
            event_type=EventType.ACTION_SCHEDULED,
            payload={
                "kind": "other",
                "end_date": "2026-06-09",
                "full_ru": "Хочет остаться полненькой",
            },
            created_at=datetime(2026, 5, 2, tzinfo=UTC),
        ),
    ]
    builder = _builder_for(_card(events=events))

    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)

    expected = "Other blocker scheduled for 2026-06-09 «Хочет остаться полненькой»"
    assert expected in result


@pytest.mark.parametrize(
    ("event_type", "payload", "expected"),
    [
        (
            EventType.ACTION_EXTENDED,
            {"kind": "other", "new_end_date": "2026-06-20"},
            "Other blocker rescheduled to 2026-06-20",
        ),
        (
            EventType.ACTION_EXTENDED,
            {"kind": "analysis", "new_appointment_date": "2026-06-15"},
            "analyses rescheduled to 2026-06-15",
        ),
        (
            EventType.ACTION_EXTENDED,
            {"kind": "period_waiting", "new_expected_date": "2026-06-01"},
            "period waiting rescheduled to 2026-06-01",
        ),
        (
            EventType.DIF_RESCHEDULED,
            {"new_date": "2026-06-10"},
            "Diferelin rescheduled to 2026-06-10",
        ),
        (
            EventType.FLIGHT_RESCHEDULED,
            {"new_date": "2026-06-12"},
            "flight rescheduled to 2026-06-12",
        ),
    ],
)
async def test_reschedule_date_resolved_per_kind(
    event_type: EventType, payload: dict[str, object], expected: str
) -> None:
    events = [
        _event(
            id_=1,
            event_type=event_type,
            payload=payload,
            created_at=datetime(2026, 5, 2, tzinfo=UTC),
        ),
    ]
    builder = _builder_for(_card(events=events))

    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)

    assert expected in result
    assert "rescheduled to ?" not in result


# ---------- properties (post-work /test-quality) ----------

_PAYLOAD_VALUES = st.one_of(
    st.none(),
    st.text(max_size=20),
    st.integers(),
    st.dates(),
    st.lists(st.text(max_size=5), max_size=3),
)
_PAYLOADS = st.dictionaries(
    keys=st.sampled_from(
        ["kind", "scheduled_date", "new_scheduled_date", "full_ru", "verdict"]
    )
    | st.text(max_size=10),
    values=_PAYLOAD_VALUES,
    max_size=6,
)


@given(event_type=st.sampled_from(list(EventType)), payload=_PAYLOADS)
def test_render_event_never_crashes(
    event_type: EventType, payload: dict[str, object]
) -> None:
    # Corrupt/unknown DB payloads must degrade to a generic line, never raise:
    # a TypeError here is NOT caught by the asyncpg-only degrade path in
    # start_cli_normalization and would brick the flow.
    line = _render_event(_event(event_type=event_type, payload=payload))
    assert line.startswith("2026-05-20 — ")
    if event_type is EventType.PARTNER_MESSAGES_SEEN:
        # 1d §D-4.4: the read-marker deliberately renders an EMPTY body —
        # build_advisor_context filters it out (test_partner_messages_seen_
        # hidden); every other event still degrades to a non-empty line.
        return
    assert len(line) > len("2026-05-20 — ")


@given(types=st.lists(st.sampled_from(list(EventType)), max_size=30))
def test_current_cycle_is_suffix_from_latest_pipeline_entry(
    types: list[EventType],
) -> None:
    events = [_event(id_=i + 1, event_type=t) for i, t in enumerate(types)]
    cycle = _current_cycle(events)
    assert cycle == events[len(events) - len(cycle) :]  # always a suffix
    if EventType.ADDED_TO_PIPELINE in types:
        # D13: starts at the LATEST pipeline entry, none after it.
        assert cycle[0].event_type == EventType.ADDED_TO_PIPELINE
        assert EventType.ADDED_TO_PIPELINE not in [ev.event_type for ev in cycle[1:]]
    else:
        assert cycle == events


async def test_current_state_period_and_coke_details() -> None:
    card = _card(
        period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 30)),
        coke=CokeState(
            kind=CokeKind.ACTIVE,
            coke_day=5,
            coke_total_days=21,
        ),
    )
    builder = _builder_for(card)

    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)

    assert "period: waiting (expected 2026-05-30)" in result
    assert "coke: active (day 5/21)" in result


# ---- MED0 D5: role-scoped history ----------------------------------------------


async def test_manager_scope_byte_identical_to_default() -> None:
    from apps.potential.services.advisor_context import HistoryScope

    card = _card(
        events=[_event(id_=1, event_type=EventType.ADDED_TO_PIPELINE)],
        treatment=TreatmentState(
            kind=TrackBStageKind.ACTIVE, treatment_end_date=date(2026, 6, 19)
        ),
    )
    builder = _builder_for(card)
    default = await builder.build_advisor_context(contact_id=1, telegram_id=9)
    manager = await builder.build_advisor_context(
        contact_id=1, telegram_id=9, scope=HistoryScope.MANAGER
    )
    assert manager == default


async def test_lab_scope_keeps_only_uploads() -> None:
    from apps.potential.services.advisor_context import HistoryScope

    events = [
        _event(id_=1, event_type=EventType.ADDED_TO_PIPELINE),
        _event(id_=2, event_type=EventType.ANALYSIS_SUBMITTED),
        _event(id_=3, event_type=EventType.CONTACT_REJECTED),  # doctor decision — no
        _event(
            id_=4,
            event_type=EventType.CONTACT_REASSIGNED,
            payload={"to_manager_name": "Aynura"},
        ),
    ]
    builder = _builder_for(_card(events=events))
    out = await builder.build_advisor_context(
        contact_id=1, telegram_id=9, scope=HistoryScope.LAB
    )
    assert "analyses submitted" in out
    assert "transferred to manager" not in out
    assert "added to pipeline" not in out
    assert "doctor rejected" not in out
    # the CURRENT STATE block for LAB is analyses-only — no period/coke/doctor
    state = out.split("CURRENT STATE:\n", 1)[1]
    assert "period" not in state
    assert "coke" not in state
    assert "doctor" not in state
    assert "treatment" not in state


async def test_doctor_scope_keeps_medical_drops_routing() -> None:
    from apps.potential.services.advisor_context import HistoryScope

    events = [
        _event(id_=1, event_type=EventType.ADDED_TO_PIPELINE),
        _event(
            id_=2,
            event_type=EventType.ANALYSIS_RESULT,
            payload={"verdict": "treatment_needed"},
        ),
        _event(id_=3, event_type=EventType.CONTACT_REJECTED),
        _event(
            id_=4,
            event_type=EventType.CONTACT_REASSIGNED,  # manager internal — drop
            payload={"to_manager_name": "Aynura"},
        ),
    ]
    builder = _builder_for(_card(events=events))
    out = await builder.build_advisor_context(
        contact_id=1, telegram_id=9, scope=HistoryScope.DOCTOR
    )
    assert "doctor's verdict: treatment_needed" in out  # medical kept
    assert "doctor rejected the candidate" in out
    assert "transferred to manager" not in out  # routing dropped
    assert "added to pipeline" not in out  # manager-internal dropped
    # the CURRENT STATE block for DOCTOR excludes period/coke/DIF/flight
    state = out.split("CURRENT STATE:\n", 1)[1]
    assert "period" not in state
    assert "coke" not in state
    assert "DIF" not in state
    assert "flight" not in state


async def test_sent_to_lab_renders_english_with_quote() -> None:
    events = [
        _event(
            id_=1,
            event_type=EventType.SENT_TO_LAB,
            payload={
                "lab_id": 2,
                "appointment_date": "2026-05-12",
                "full_ru": "сдаёт завтра",
            },
            created_at=datetime(2026, 5, 2, tzinfo=UTC),
        )
    ]
    builder = _builder_for(_card(events=events))
    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    # A registered renderer, NOT the generic fallback — the brain reads this
    # to see its own dispatch (design §4.5).
    assert "analyses sent to lab (lab 2) for 2026-05-12 «сдаёт завтра»" in result


async def test_state_carries_donor_age_block() -> None:
    card = dataclasses.replace(_card(), age_block=_blk(anketa_age=34))
    builder = _builder_for(card)
    out = await builder.build_advisor_context(contact_id=1, telegram_id=7)
    assert "age/program blocks: donor programs closed (age 34 > 31)" in out


async def test_state_carries_full_stop() -> None:
    card = dataclasses.replace(_card(), age_block=_blk(dob=date(1980, 7, 8)))
    builder = _builder_for(card)
    out = await builder.build_advisor_context(contact_id=1, telegram_id=7)
    assert "all programs closed (passport age 46 > 40)" in out


async def test_state_carries_soft_warning_and_dif() -> None:
    card = dataclasses.replace(
        _card(),
        contact=_contact(program_type="donor"),
        age_block=_blk(anketa_age=43, effective_program="donor"),
    )
    builder = _builder_for(card)
    out = await builder.build_advisor_context(contact_id=1, telegram_id=7)
    assert "anketa age 43 unconfirmed — needs a passport" in out
    assert "DIF: blocked by program (donor)" in out


async def test_state_block_line_absent_when_clean() -> None:
    builder = _builder_for(_card())
    out = await builder.build_advisor_context(contact_id=1, telegram_id=7)
    assert "age/program blocks" not in out


async def test_program_switched_renders() -> None:
    events = [
        _event(
            id_=1,
            event_type=EventType.PROGRAM_SWITCHED,
            payload={
                "program": "surrogate_donor",
                "prev_program": "surrogate",
                "decided_by": "manager",
            },
            created_at=datetime(2026, 5, 2, tzinfo=UTC),
        )
    ]
    builder = _builder_for(_card(events=events))
    out = await builder.build_advisor_context(contact_id=1, telegram_id=7)
    assert "program switched: surrogate → surrogate_donor (decided by manager)" in out


async def test_identity_refuted_renders() -> None:
    events = [
        _event(
            id_=1,
            event_type=EventType.IDENTITY_REFUTED,
            payload={"other_contact_id": 55},
            created_at=datetime(2026, 5, 2, tzinfo=UTC),
        )
    ]
    builder = _builder_for(_card(events=events))
    out = await builder.build_advisor_context(contact_id=1, telegram_id=7)
    assert "identity answered: NOT the same person as contact 55" in out


async def test_contact_link_suspected_renders_named() -> None:
    events = [
        _event(
            id_=1,
            event_type=EventType.CONTACT_LINK_SUSPECTED,
            payload={"other_contact_id": 55, "matched_on": ["passport_no", "dob"]},
            created_at=datetime(2026, 5, 2, tzinfo=UTC),
        )
    ]
    builder = _builder_for(_card(events=events))
    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "possible same person as contact 55 (matched: passport_no, dob)" in result


# ---- F-B6 (live acceptance 2026-07-06): program + passport in MANAGER state


def _passport(
    created_at: datetime | None, *, expiry_date: date | None = None
) -> object:
    from apps.potential.repositories.passport_repo import PassportRecord

    return PassportRecord(
        id=7,
        contact_id=1,
        surname="PARDABOEVA",
        given_name="MARJONA",
        patronymic=None,
        dob=date(2001, 6, 16),
        passport_no="FB2242465",
        doc_type="international",
        mrz=None,
        telegram_file_id="tg-1",
        expiry_date=expiry_date,
        created_at=created_at,
    )


async def test_passport_line_states_an_expiry_as_a_fact() -> None:
    # vision-speed §4.4: the expiry is a FACT the brain voices once — never a
    # gate. The manager decides (owner 2026-07-31).
    with patch(
        "apps.potential.services.advisor_context.business_today",
        return_value=date(2026, 7, 6),
    ):
        builder = _builder_for(
            _card(),
            passport=_passport(
                datetime(2026, 7, 6, 10, 0, tzinfo=UTC), expiry_date=date(2029, 1, 15)
            ),
        )
        result = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "expires 2029-01-15" in result


async def test_passport_line_names_an_expired_document() -> None:
    with patch(
        "apps.potential.services.advisor_context.business_today",
        return_value=date(2026, 7, 6),
    ):
        builder = _builder_for(
            _card(),
            passport=_passport(
                datetime(2026, 7, 6, 10, 0, tzinfo=UTC), expiry_date=date(2026, 5, 1)
            ),
        )
        result = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "expired 2026-05-01" in result
    assert "refus" not in result.lower()  # a fact, never a gate


async def test_a_passport_without_an_expiry_says_nothing_about_one() -> None:
    with patch(
        "apps.potential.services.advisor_context.business_today",
        return_value=date(2026, 7, 6),
    ):
        builder = _builder_for(
            _card(), passport=_passport(datetime(2026, 7, 6, 10, 0, tzinfo=UTC))
        )
        result = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "expire" not in result


async def test_a_record_without_a_read_date_still_states_the_expiry() -> None:
    # created_at=None (hand-built records) + a known expiry: the no-read-date
    # branch interpolates the expiry note too — pin the rendered string.
    with patch(
        "apps.potential.services.advisor_context.business_today",
        return_value=date(2026, 7, 6),
    ):
        builder = _builder_for(
            _card(), passport=_passport(None, expiry_date=date(2026, 5, 1))
        )
        result = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "expired 2026-05-01" in result


async def test_state_carries_program_and_no_passport() -> None:
    builder = _builder_for(_card())
    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "program: not set" in result
    assert "passport: none on file" in result


async def test_state_fresh_passport_is_reusable() -> None:
    with patch(
        "apps.potential.services.advisor_context.business_today",
        return_value=date(2026, 7, 6),
    ):
        builder = _builder_for(
            _card(), passport=_passport(datetime(2026, 7, 6, 10, 0, tzinfo=UTC))
        )
        result = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "fresh, reusable" in result


async def test_state_stale_passport_older_than_two_months() -> None:
    with patch(
        "apps.potential.services.advisor_context.business_today",
        return_value=date(2026, 7, 6),
    ):
        builder = _builder_for(
            _card(), passport=_passport(datetime(2026, 4, 1, 10, 0, tzinfo=UTC))
        )
        result = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "stale — older than 2 months" in result


async def test_doctor_scope_gets_no_passport_line() -> None:
    from apps.potential.services.advisor_context import HistoryScope

    builder = _builder_for(
        _card(), passport=_passport(datetime(2026, 7, 6, 10, 0, tzinfo=UTC))
    )
    result = await builder.build_advisor_context(
        contact_id=1, telegram_id=42, scope=HistoryScope.DOCTOR
    )
    assert "passport" not in result
    assert "program:" not in result


async def test_history_dates_render_in_tashkent_night_event() -> None:
    # fix-4 §4.8 / grill §5.5: tz-AWARE UTC fixture — naive would make
    # astimezone system-tz-dependent and the test flaky off-UTC.
    events = [
        _event(
            id_=1,
            event_type=EventType.ADDED_TO_PIPELINE,
            created_at=datetime(2026, 7, 8, 21, 30, tzinfo=UTC),
        ),
    ]
    builder = _builder_for(_card(events=events))
    out = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "2026-07-09 — added to pipeline" in out  # 02:30 Tashkent next day


async def test_doctor_reschedule_resolves_kind_and_date_via_chain() -> None:
    # fix-4 §4.7: reschedule_doctor writes {previous_event_id,
    # new_scheduled_date} with NO kind (analysis_service.py:426-431).
    events = [
        _event(
            id_=1,
            event_type=EventType.ADDED_TO_PIPELINE,
            created_at=datetime(2026, 6, 1, tzinfo=UTC),
        ),
        _event(
            id_=2,
            event_type=EventType.ACTION_SCHEDULED,
            payload={"kind": "doctor_1st", "scheduled_date": "2026-07-01"},
            created_at=datetime(2026, 6, 2, tzinfo=UTC),
        ),
        _event(
            id_=3,
            event_type=EventType.ACTION_EXTENDED,
            payload={"previous_event_id": 2, "new_scheduled_date": "2026-07-15"},
            created_at=datetime(2026, 7, 1, tzinfo=UTC),
        ),
    ]
    builder = _builder_for(_card(events=events))
    out = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "doctor 1st visit rescheduled to 2026-07-15" in out
    assert "rescheduled to ?" not in out


async def test_chain_chase_crosses_cycle_boundary() -> None:
    # grill §5.1: the parent ACTION_SCHEDULED lives in the PREVIOUS cycle —
    # the index is built from the FULL list, not the _current_cycle slice.
    events = [
        _event(
            id_=1,
            event_type=EventType.ACTION_SCHEDULED,
            payload={"kind": "doctor_2nd", "scheduled_date": "2026-06-01"},
            created_at=datetime(2026, 5, 1, tzinfo=UTC),
        ),
        _event(
            id_=2,
            event_type=EventType.ADDED_TO_PIPELINE,
            created_at=datetime(2026, 6, 1, tzinfo=UTC),
        ),
        _event(
            id_=3,
            event_type=EventType.ACTION_EXTENDED,
            payload={"previous_event_id": 1, "new_scheduled_date": "2026-07-15"},
            created_at=datetime(2026, 7, 1, tzinfo=UTC),
        ),
    ]
    builder = _builder_for(_card(events=events))
    out = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "doctor 2nd visit rescheduled to 2026-07-15" in out


async def test_chain_loop_falls_back_generic_no_hang() -> None:
    events = [
        _event(
            id_=1,
            event_type=EventType.ADDED_TO_PIPELINE,
            created_at=datetime(2026, 6, 1, tzinfo=UTC),
        ),
        _event(
            id_=2,
            event_type=EventType.ACTION_EXTENDED,
            payload={"previous_event_id": 3, "new_date": "2026-07-15"},
            created_at=datetime(2026, 7, 1, tzinfo=UTC),
        ),
        _event(
            id_=3,
            event_type=EventType.ACTION_EXTENDED,
            payload={"previous_event_id": 2, "new_date": "2026-07-15"},
            created_at=datetime(2026, 7, 2, tzinfo=UTC),
        ),
    ]
    builder = _builder_for(_card(events=events))
    out = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "rescheduled to 2026-07-15" in out  # returned — bounded, no hang


async def test_chain_dangling_parent_falls_back_generic() -> None:
    # corrupt-payload history: a previous_event_id pointing at an event ABSENT
    # from the card (pruned / cascade-deleted / cross-contact) hits the
    # `parent is None` break → generic render, never a crash or «rescheduled to ?».
    events = [
        _event(
            id_=1,
            event_type=EventType.ADDED_TO_PIPELINE,
            created_at=datetime(2026, 6, 1, tzinfo=UTC),
        ),
        _event(
            id_=2,
            event_type=EventType.ACTION_EXTENDED,
            payload={"previous_event_id": 9999, "new_date": "2026-07-15"},
            created_at=datetime(2026, 7, 1, tzinfo=UTC),
        ),
    ]
    builder = _builder_for(_card(events=events))
    out = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "rescheduled to 2026-07-15" in out
    assert "rescheduled to ?" not in out


async def test_chain_corrupt_prev_id_type_falls_back_generic() -> None:
    # A non-int previous_event_id (corrupt payload) hits the
    # `except (TypeError, ValueError)` break → generic render, no crash.
    events = [
        _event(
            id_=1,
            event_type=EventType.ADDED_TO_PIPELINE,
            created_at=datetime(2026, 6, 1, tzinfo=UTC),
        ),
        _event(
            id_=2,
            event_type=EventType.ACTION_EXTENDED,
            payload={"previous_event_id": "abc", "new_date": "2026-07-15"},
            created_at=datetime(2026, 7, 1, tzinfo=UTC),
        ),
    ]
    builder = _builder_for(_card(events=events))
    out = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "rescheduled to 2026-07-15" in out
    assert "rescheduled to ?" not in out


async def test_period_completed_renders_kind_via_chain() -> None:
    # period_service.complete_period_waiting: {previous_event_id,
    # reason_code, period_date} — no kind (period_service.py:74-78).
    events = [
        _event(
            id_=1,
            event_type=EventType.ADDED_TO_PIPELINE,
            created_at=datetime(2026, 6, 1, tzinfo=UTC),
        ),
        _event(
            id_=2,
            event_type=EventType.ACTION_SCHEDULED,
            payload={"kind": "period_waiting", "expected_date": "2026-07-05"},
            created_at=datetime(2026, 6, 2, tzinfo=UTC),
        ),
        _event(
            id_=3,
            event_type=EventType.ACTION_COMPLETED,
            payload={
                "previous_event_id": 2,
                "reason_code": "period_started",
                "period_date": "2026-07-06",
            },
            created_at=datetime(2026, 7, 6, tzinfo=UTC),
        ),
    ]
    builder = _builder_for(_card(events=events))
    out = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "period waiting completed" in out


def test_history_renders_question_and_ruling_and_cancel() -> None:
    # f9 §4.6-1: the pre-entry chain must be readable in HISTORY with no extra
    # wiring — the question, its ruling and a withdrawal.
    question = _event(
        id_=10,
        event_type=EventType.DOCTOR_MESSAGE,
        payload={
            "direction": "manager",
            "text_ru": "можно ли её в сурмаму?",
            "question": {"kind": "pre_entry", "program": "surrogate"},
        },
    )
    assert "question to the doctor" in _render_event(question)

    ruling = _event(
        id_=11,
        event_type=EventType.PRE_ENTRY_DECISION,
        payload={
            "question_event_id": 10,
            "program": "surrogate",
            "answer": "no",
            "clinician_kind": "doctor",
            "motivation": "гипертония",
        },
    )
    body = _render_event(ruling)
    assert "pre-entry ruling (doctor): no" in body
    assert "гипертония" in body

    cancelled = _event(
        id_=12,
        event_type=EventType.DOCTOR_QUESTION_CANCELLED,
        payload={"question_event_id": 10, "full_ru": "передумали"},
    )
    assert "question withdrawn" in _render_event(cancelled)


def test_history_renders_a_plain_doctor_message_without_the_question_wording() -> None:
    plain = _event(
        id_=5,
        event_type=EventType.DOCTOR_MESSAGE,
        payload={"direction": "doctor", "text_ru": "пусть сдаст ТТГ"},
    )
    body = _render_event(plain)
    assert "doctor message" in body
    assert "question to the doctor" not in body


def _question_card(**over: object) -> PotentialCardData:
    """A card whose only interesting state is its folded question (f9 §4.7)."""
    card = _card()
    return dataclasses.replace(card, **over)  # type: ignore[arg-type]


def test_blocks_line_names_a_pre_entry_donor_close_not_a_d2_reject() -> None:
    card = _question_card(
        age_block=_blk(dob=date(2000, 1, 2), donor_rejected=True),
        question=QuestionState(donor_denied_pre_entry=True),
    )
    line = _blocks_part(card)
    assert line is not None
    assert "donor closed by the doctor pre-entry" in line


def test_blocks_line_hints_the_donor_ask_when_surrogate_closed_pre_entry() -> None:
    card = _question_card(
        age_block=_blk(dob=date(2000, 1, 2)),
        question=QuestionState(surrogate_denied_pre_entry=True),
    )
    line = _blocks_part(card)
    assert line is not None
    assert "surrogate closed by the doctor pre-entry" in line
    assert "hint, never auto" in line


def test_blocks_line_names_an_open_question() -> None:
    card = _question_card(
        age_block=_blk(dob=date(2000, 1, 2)),
        question=QuestionState(kind=QuestionStateKind.OPEN),
    )
    line = _blocks_part(card)
    assert line is not None
    assert "doctor question open" in line


# ---- primary-and-transition T8: whose decision the program is (§4.9b) -------


def _accept_event(send_id: int = 7, id_: int = 700) -> CandidateEvent:
    return _event(
        id_=id_,
        event_type=EventType.ANALYSIS_ACCEPTED,
        payload={"send_id": send_id, "panel_item": "hiv", "accepted_on": "2026-08-01"},
        created_at=datetime(2026, 8, 1, tzinfo=UTC),
    )


async def test_the_state_names_the_doctor_as_program_authority() -> None:
    # §4.9(b) / C15: a code gate the brain cannot SEE is a gate it walks into.
    # The brain must be able to refuse the switch in words before calling.
    builder = _builder_for(_card(events=[_accept_event()]))

    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)

    assert "program authority: her doctor" in result


async def test_before_the_boundary_the_state_says_nothing_about_authority() -> None:
    builder = _builder_for(_card())

    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)

    assert "program authority" not in result
