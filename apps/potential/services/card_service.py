"""TraineeCardService -- parallel contact+phones+events, then compute state."""

from __future__ import annotations

import asyncio

import structlog

from apps.potential.models.card_data import PotentialCardData
from apps.potential.repositories.protocols import EventReader
from apps.potential.services.track_state.finale_preconditions import (
    compute_finale_preconditions,
)
from apps.potential.services.track_state.fold import fold_card_states
from libs.core.timezone import business_today
from libs.models.age import display_age
from libs.repositories.protocols import ContactByIdReader, ContactPhoneReader

logger = structlog.get_logger(__name__)


class TraineeCardService:
    __slots__ = ("_contacts", "_events", "_phones")

    def __init__(
        self,
        *,
        contacts: ContactByIdReader,
        phones: ContactPhoneReader,
        events: EventReader,
    ) -> None:
        self._contacts = contacts
        self._phones = phones
        self._events = events

    async def fetch_card(
        self,
        contact_id: int,
        telegram_id: int,
    ) -> PotentialCardData:
        async with asyncio.TaskGroup() as tg:
            contact_task = tg.create_task(
                self._contacts.get_by_id(contact_id),
                name=f"pot-card-contact-{contact_id}",
            )
            phones_task = tg.create_task(
                self._phones.get_by_contact_id(contact_id),
                name=f"pot-card-phones-{contact_id}",
            )
            events_task = tg.create_task(
                self._events.get_for_contact(contact_id),
                name=f"pot-card-events-{contact_id}",
            )

        now = business_today()
        contact = contact_task.result()
        events = events_task.result()
        # Shared fold (same as list/counts services — DRY single source).
        # The 4 per-stage track-B boxes are folded there too (design §4, Level 1).
        f = fold_card_states(events, now=now, age=display_age(contact))
        finale_preconditions = compute_finale_preconditions(events)

        logger.debug(
            "card_fetched",
            telegram_id=telegram_id,
            contact_id=contact_id,
            mode=f.mode.value,
            events_count=len(events),
            finale_met=finale_preconditions.met,
        )

        return PotentialCardData(
            contact=contact,
            phones=phones_task.result(),
            events=events,
            period=f.period,
            coke=f.coke,
            analyses=f.analyses,
            treatment=f.treatment,
            doctor_1st=f.doctor_1st,
            doctor_2nd=f.doctor_2nd,
            track_c=f.track_c,
            track_d=f.track_d,
            final=f.final,
            mode=f.mode,
            finale_preconditions=finale_preconditions,
            unseen_lab_msgs=f.unseen_lab_msgs,
            pending_identity=f.pending_identity,
        )
