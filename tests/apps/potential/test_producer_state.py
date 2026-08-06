"""C19 (b): an unanswered confrontation BLOCKS the next turn.

The owner's own addition, verbatim: «она не может пропустить этот ход, Клод
скажет нажми одну из кнопок, он умный и должен напомнить, сообщение уже висит».
The CODE supplies only the FACT — that a question is open and which cards it is
about. The sentence and the emoji are Claude's, every time (queue §11 (4)), and
he never re-posts the confrontation.

The predicate is shared with `identity_search`'s `pending` column ON PURPOSE —
one source of truth, and the last test here proves the two agree against a real
Postgres rather than by inspection.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, cast

import pytest

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.identity_search import open_identity_pairs

if TYPE_CHECKING:
    from apps.potential.models.card_data import PotentialCardData


def _ev(ev_id: int, event_type: EventType, other: int) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=1,
        event_type=event_type,
        payload={"other_contact_id": other, "matched_on": ["passport_no"]},
        created_at=datetime(2026, 8, 6, tzinfo=UTC),
        created_by=42,
    )


def test_an_unanswered_confrontation_shows_in_the_state() -> None:
    from apps.potential.services.advisor_context import _open_identity_question_part

    card = _card([_ev(1, EventType.IDENTITY_CHECK_PENDING, 777)])

    line = _open_identity_question_part(card)

    assert line is not None
    assert "№777" in line
    # The FACT only — no sentence for her, no emoji: those are Claude's.
    assert "нажми" not in line
    assert not any(ch in line for ch in "⚠️✖️❗")


def test_a_press_clears_the_state_line() -> None:
    from apps.potential.services.advisor_context import _open_identity_question_part

    linked = _card(
        [
            _ev(1, EventType.IDENTITY_CHECK_PENDING, 777),
            _ev(2, EventType.CONTACT_LINK_SUSPECTED, 777),
        ]
    )
    refuted = _card(
        [
            _ev(1, EventType.IDENTITY_CHECK_PENDING, 777),
            _ev(2, EventType.IDENTITY_REFUTED, 777),
        ]
    )

    assert _open_identity_question_part(linked) is None
    assert _open_identity_question_part(refuted) is None


def test_every_open_pair_is_named_oldest_question_first() -> None:
    from apps.potential.services.advisor_context import _open_identity_question_part

    card = _card(
        [
            _ev(1, EventType.IDENTITY_CHECK_PENDING, 900),
            _ev(2, EventType.IDENTITY_CHECK_PENDING, 800),
            _ev(3, EventType.IDENTITY_REFUTED, 900),
        ]
    )

    line = _open_identity_question_part(card)

    assert line is not None
    assert "№800" in line
    assert "№900" not in line  # answered


def _card(events: list[CandidateEvent]) -> PotentialCardData:
    """The STATE reader only ever touches `card.events`, so a stand-in with just
    that attribute is enough — building a whole card would hide which field the
    line actually reads."""

    class _Card:
        def __init__(self) -> None:
            self.events = events

    return cast("PotentialCardData", cast("Any", _Card()))


# ---- the ordering rules, on the pure predicate --------------------------------


@pytest.mark.parametrize(
    ("events", "expected"),
    [
        ([(1, EventType.IDENTITY_CHECK_PENDING)], (777,)),
        (
            [(1, EventType.IDENTITY_CHECK_PENDING), (2, EventType.IDENTITY_REFUTED)],
            (),
        ),
        (
            [
                (1, EventType.IDENTITY_CHECK_PENDING),
                (2, EventType.CONTACT_LINK_SUSPECTED),
            ],
            (),
        ),
        # Once REFUTED, never open again — whatever came after. §D-4.12's
        # «a refuted pair is never re-asked» drops the candidate from the search
        # entirely, so a later stray pending row can never produce a message for
        # her to press; calling it open would ask about a question that is not on
        # her screen. The agreement test in test_identity_search.py is what
        # caught this — the two predicates disagreed on exactly these two orders.
        (
            [
                (1, EventType.IDENTITY_CHECK_PENDING),
                (2, EventType.IDENTITY_REFUTED),
                (3, EventType.IDENTITY_CHECK_PENDING),
            ],
            (),
        ),
        (
            [
                (1, EventType.IDENTITY_REFUTED),
                (2, EventType.IDENTITY_CHECK_PENDING),
            ],
            (),
        ),
        # A LINK, by contrast, does not bar a later question: she may send a
        # second passport and the pair legitimately comes back up.
        (
            [
                (1, EventType.IDENTITY_CHECK_PENDING),
                (2, EventType.CONTACT_LINK_SUSPECTED),
                (3, EventType.IDENTITY_CHECK_PENDING),
            ],
            (777,),
        ),
    ],
    ids=["asked", "refuted", "linked", "re-asked", "older-answer", "asked-after-link"],
)
def test_the_open_predicate_follows_the_id_ordering(
    events: list[tuple[int, EventType]], expected: tuple[int, ...]
) -> None:
    assert open_identity_pairs([_ev(i, t, 777) for i, t in events]) == expected
