"""TraineeCardService — collects card display data from 4 sources."""

import asyncio

from call_bot.models.card_data import CardData
from call_bot.repositories.protocols import (
    ContactArchiveHistoryReader,
    ContactByIdReader,
    ContactPhoneReader,
)
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession


class TraineeCardService:
    """Collects card data from Contact repo + Redis + ContactPhones."""

    __slots__ = (
        "_archive_reader",
        "_call_state",
        "_phone_reader",
        "_reader",
        "_session",
    )

    def __init__(
        self,
        session: RedisTraineeSession,
        call_state: RedisCallState,
        reader: ContactByIdReader,
        phone_reader: ContactPhoneReader,
        archive_reader: ContactArchiveHistoryReader,
    ) -> None:
        self._session = session
        self._call_state = call_state
        self._reader = reader
        self._phone_reader = phone_reader
        self._archive_reader = archive_reader

    async def get_card_data(self, telegram_id: int, contact_id: int) -> CardData:
        """Fetch contact, call state, msg_id, phones, and archive in parallel."""
        async with asyncio.TaskGroup() as tg:
            contact_task = tg.create_task(self._reader.get_by_id(contact_id))
            state_task = tg.create_task(
                self._call_state.get_state(telegram_id, contact_id),
            )
            msg_id_task = tg.create_task(self._session.get_main_msg_id(telegram_id))
            phones_task = tg.create_task(
                self._phone_reader.get_by_contact_id(contact_id),
            )
            archive_task = tg.create_task(
                self._archive_reader.get_archive_history_by_contact(contact_id),
            )
        return CardData(
            contact=contact_task.result(),
            call_state=state_task.result(),
            msg_id=msg_id_task.result(),
            phones=phones_task.result(),
            archive=archive_task.result(),
        )
