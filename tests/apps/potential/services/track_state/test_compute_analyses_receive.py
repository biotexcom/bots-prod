"""compute_analyses — the 1d receive state machine (§D-4.2): lab milestones
fold back with send_id anchoring; no-show auto-closes; the reasoned close
after a red no-show supersedes via supersedes_send_id."""

from __future__ import annotations

from datetime import UTC, date, datetime

from hypothesis import given, settings
from hypothesis import strategies as st

from apps.potential.models.analyses_state import Deviation
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, ReasonCode, TrackBStageKind
from apps.potential.services.track_state.compute_analyses import compute_analyses

_NOW = date(2026, 7, 6)


def _ev(
    event_type: EventType,
    payload: dict[str, object],
    *,
    ev_id: int = 1,
) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=100,
        event_type=event_type,
        payload=payload,
        created_at=datetime(2026, 7, 5, tzinfo=UTC),
        created_by=1,
    )


def _sent(ev_id: int = 1, send_id: int = 5) -> CandidateEvent:
    return _ev(
        EventType.SENT_TO_LAB,
        {"send_id": send_id, "appointment_date": "2026-07-06"},
        ev_id=ev_id,
    )


_DEVIATION: dict[str, object] = {
    "panel_item": "tsh",
    "name": "ТТГ",
    "value": "9.1",
    "unit": "мкМЕ/мл",
    "reference": "0.4–4.0",
    "flag": "above",
}

_FINDING: dict[str, object] = {
    "kind": "finding",
    "panel_item": "us_pelvis_afc",
    "label": "УЗИ малого таза",
    "finding_text": "аденомиоз матки",
}


def _collected_with(deviations: list[dict[str, object]]) -> tuple[Deviation, ...]:
    evs = [
        _sent(ev_id=1),
        _ev(
            EventType.ANALYSES_COLLECTED,
            {"send_id": 5, "collected_on": "2026-07-08", "deviations": deviations},
            ev_id=2,
        ),
    ]
    return compute_analyses(evs, now=_NOW).deviations


def test_parse_deviations_finding_entry() -> None:
    # ф3 §4.4 (§5.2): a finding entry is NOT dropped — it parses to a finding
    # Deviation carrying its label + verbatim text.
    devs = _collected_with([_FINDING])
    assert len(devs) == 1
    d = devs[0]
    assert d.kind == "finding"
    assert d.panel_item == "us_pelvis_afc"
    assert d.label == "УЗИ малого таза"
    assert d.finding_text == "аденомиоз матки"


def test_parse_deviations_numeric_still_works() -> None:
    devs = _collected_with([_DEVIATION])
    assert len(devs) == 1
    assert devs[0].kind == "numeric"
    assert devs[0].name == "ТТГ"


def test_parse_deviations_mixed_numeric_and_finding() -> None:
    devs = _collected_with([_DEVIATION, _FINDING])
    assert {d.kind for d in devs} == {"numeric", "finding"}


def test_parse_deviations_malformed_finding_skipped() -> None:
    # A finding entry missing `label` is skipped (tolerant), no crash.
    bad: dict[str, object] = {
        "kind": "finding",
        "panel_item": "us_breast",
        "finding_text": "x",
    }
    assert _collected_with([bad]) == ()


def test_lab_came_sets_came_on() -> None:
    evs = [
        _sent(ev_id=1),
        _ev(EventType.LAB_CAME, {"send_id": 5, "came_on": "2026-07-06"}, ev_id=2),
    ]
    st_ = compute_analyses(evs, now=_NOW)
    assert st_.kind is TrackBStageKind.ACTIVE
    assert st_.came_on == date(2026, 7, 6)
    assert st_.send_id == 5


def test_stale_send_id_ignored() -> None:
    evs = [
        _sent(ev_id=1, send_id=5),
        _ev(EventType.LAB_CAME, {"send_id": 4, "came_on": "2026-07-06"}, ev_id=2),
    ]
    st_ = compute_analyses(evs, now=_NOW)
    assert st_.came_on is None  # a stale/foreign send's milestone never lands


def test_collected_closes_success_with_deviations() -> None:
    evs = [
        _sent(ev_id=1),
        _ev(
            EventType.ANALYSES_COLLECTED,
            {
                "send_id": 5,
                "collected_on": "2026-07-08",
                "deviations": [_DEVIATION],
            },
            ev_id=2,
        ),
    ]
    st_ = compute_analyses(evs, now=_NOW)
    assert st_.kind is TrackBStageKind.CLOSED_SUCCESS
    assert st_.closed_at == date(2026, 7, 8)
    assert st_.submitted_at == date(2026, 7, 8)
    assert st_.closed_event_id == 2
    assert st_.deviations == (
        Deviation(
            panel_item="tsh",
            name="ТТГ",
            value="9.1",
            unit="мкМЕ/мл",
            reference="0.4–4.0",
            flag="above",
        ),
    )
    # Owner re-check ②: send_id is KEPT on the closed state — the clean-panel
    # render arm keys on it to tell a lab-collected close from a legacy one.
    assert st_.send_id == 5


def test_lab_no_show_autocloses_negative() -> None:
    evs = [
        _sent(ev_id=1),
        _ev(EventType.LAB_NO_SHOW, {"send_id": 5, "on_date": "2026-07-07"}, ev_id=2),
    ]
    st_ = compute_analyses(evs, now=_NOW)
    assert st_.kind is TrackBStageKind.CLOSED_NEGATIVE
    assert st_.closed_reason_code == ReasonCode.LAB_NO_SHOW.value
    assert st_.closed_at == date(2026, 7, 7)
    # The lab knows no reason — the render supplies the bare-fact line.
    assert st_.full_ru == "" and st_.full_uz == ""
    assert st_.send_id == 5  # the resolve path needs it


def test_reasoned_close_after_lab_no_show_supersedes() -> None:
    evs = [
        _sent(ev_id=1),
        _ev(EventType.LAB_NO_SHOW, {"send_id": 5, "on_date": "2026-07-07"}, ev_id=2),
        _ev(
            EventType.ACTION_CANCELLED,
            {
                "kind": "analysis",
                "reason_code": "no_show",
                "cancel_date": "2026-07-08",
                "supersedes_send_id": 5,
                "full_ru": "Не пришла — уехала в кишлак",
                "full_uz": "Kelmadi — qishloqqa ketgan",
            },
            ev_id=3,
        ),
    ]
    st_ = compute_analyses(evs, now=_NOW)
    assert st_.kind is TrackBStageKind.CLOSED_NEGATIVE
    assert st_.closed_reason_code == ReasonCode.NO_SHOW.value  # standard ❌ now
    assert st_.full_ru == "Не пришла — уехала в кишлак"
    assert st_.closed_event_id == 3  # last-event-wins


def test_reasoned_close_without_supersede_still_ignored_when_no_chain() -> None:
    # After the auto-close the chain is reset — a plain ACTION_CANCELLED
    # without supersedes_send_id must stay ignored (pre-1d behaviour).
    evs = [
        _sent(ev_id=1),
        _ev(EventType.LAB_NO_SHOW, {"send_id": 5, "on_date": "2026-07-07"}, ev_id=2),
        _ev(
            EventType.ACTION_CANCELLED,
            {
                "kind": "analysis",
                "reason_code": "no_show",
                "cancel_date": "2026-07-08",
                "full_ru": "текст",
                "full_uz": "matn",
            },
            ev_id=3,
        ),
    ]
    st_ = compute_analyses(evs, now=_NOW)
    assert st_.closed_reason_code == ReasonCode.LAB_NO_SHOW.value  # unchanged
    assert st_.full_ru == ""


def test_malformed_deviation_entry_skipped() -> None:
    evs = [
        _sent(ev_id=1),
        _ev(
            EventType.ANALYSES_COLLECTED,
            {
                "send_id": 5,
                "collected_on": "2026-07-08",
                "deviations": [_DEVIATION, {"garbage": True}, "not-a-dict"],
            },
            ev_id=2,
        ),
    ]
    st_ = compute_analyses(evs, now=_NOW)
    assert st_.kind is TrackBStageKind.CLOSED_SUCCESS
    assert len(st_.deviations) == 1  # the good one survives, the rest skipped


def test_receive_events_before_dispatch_are_noops() -> None:
    evs = [
        _ev(EventType.LAB_CAME, {"send_id": 5, "came_on": "2026-07-06"}, ev_id=1),
        _ev(EventType.LAB_NO_SHOW, {"send_id": 5, "on_date": "2026-07-07"}, ev_id=2),
    ]
    st_ = compute_analyses(evs, now=_NOW)
    assert st_.kind is TrackBStageKind.EMPTY


_RECEIVE_POOL = [
    _sent(ev_id=1),
    _ev(EventType.LAB_CAME, {"send_id": 5, "came_on": "2026-07-06"}, ev_id=2),
    _ev(EventType.LAB_CAME, {"send_id": 5}, ev_id=3),  # missing came_on
    _ev(EventType.LAB_NO_SHOW, {"send_id": 5, "on_date": "2026-07-07"}, ev_id=4),
    _ev(EventType.LAB_NO_SHOW, {}, ev_id=5),  # missing everything
    _ev(
        EventType.ANALYSES_COLLECTED,
        {"send_id": 5, "collected_on": "2026-07-08", "deviations": [_DEVIATION]},
        ev_id=6,
    ),
    _ev(
        EventType.ANALYSES_COLLECTED,
        {"send_id": 5, "collected_on": "2026-07-08", "deviations": "garbage"},
        ev_id=7,
    ),
    _ev(
        EventType.ACTION_CANCELLED,
        {"reason_code": "no_show", "supersedes_send_id": 5},
        ev_id=8,
    ),
    _ev(EventType.LAB_MESSAGE, {"direction": "lab", "text_uz": "x"}, ev_id=9),
    _ev(EventType.PARTNER_MESSAGES_SEEN, {"up_to_event_id": 9}, ev_id=10),
    _ev(EventType.IDENTITY_CHECK_PENDING, {"other_contact_id": 7}, ev_id=11),
]


@given(
    picks=st.lists(
        st.integers(min_value=0, max_value=len(_RECEIVE_POOL) - 1),
        max_size=20,
    )
)
@settings(max_examples=200, deadline=None)
def test_fold_never_raises_on_shuffled_duplicated_receive_events(
    picks: list[int],
) -> None:
    # Order-robust fold (foundation §9): any interleaving / duplication of the
    # receive events must fold to SOME state, never crash the card.
    evs = [_RECEIVE_POOL[i] for i in picks]
    compute_analyses(evs, now=_NOW)  # must not raise
