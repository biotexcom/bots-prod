"""TraineeCardService -- parallel contact+phones+events, then compute state."""

from __future__ import annotations

import asyncio

import structlog

from libs.common.time import business_today
from libs.repositories.protocols import ContactByIdReader, ContactPhoneReader
from potential.models.card_data import PotentialCardData
from potential.repositories.protocols import EventReader
from potential.services.track_state import (
    compute_card_mode,
    compute_coke,
    compute_finality,
    compute_period,
    compute_track_b,
    compute_track_c,
    compute_track_d,
)
from potential.services.track_state.compute_analyses import compute_analyses
from potential.services.track_state.compute_doctor_1st import compute_doctor_1st
from potential.services.track_state.compute_doctor_2nd import compute_doctor_2nd
from potential.services.track_state.compute_treatment import compute_treatment
from potential.services.track_state.finale_preconditions import (
    compute_finale_preconditions,
)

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
        period = compute_period(events, now=now)
        coke = compute_coke(events, now=now)
        track_b = compute_track_b(
            events,
            now=now,
            program_type=contact.program_type,
        )
        analyses = compute_analyses(events, now=now)
        treatment = compute_treatment(events, now=now)
        doctor_1st = compute_doctor_1st(events, now=now)
        doctor_2nd = compute_doctor_2nd(
            events,
            now=now,
            program_type=contact.program_type,
        )
        track_c = compute_track_c(events, now=now)
        track_d = compute_track_d(events)
        final = compute_finality(events)
        mode = compute_card_mode(events, (period, coke, track_b, track_c), final)
        finale_preconditions = compute_finale_preconditions(events)

        logger.debug(
            "card_fetched",
            telegram_id=telegram_id,
            contact_id=contact_id,
            mode=mode.value,
            events_count=len(events),
            finale_met=finale_preconditions.met,
        )

        return PotentialCardData(
            contact=contact,
            phones=phones_task.result(),
            events=events,
            period=period,
            coke=coke,
            track_b=track_b,
            analyses=analyses,
            treatment=treatment,
            doctor_1st=doctor_1st,
            doctor_2nd=doctor_2nd,
            track_c=track_c,
            track_d=track_d,
            final=final,
            mode=mode,
            finale_preconditions=finale_preconditions,
        )
