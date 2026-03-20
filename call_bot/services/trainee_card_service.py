"""TraineeCardService — collects card display data from 3 sources."""

from call_bot.models.card_data import CardData
from call_bot.repositories.protocols import ContactByIdReader
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession


class TraineeCardService:
    """Collects card data from Contact repo + RedisCallState + RedisTraineeSession."""

    __slots__ = ("_call_state", "_reader", "_session")

    def __init__(
        self,
        session: RedisTraineeSession,
        call_state: RedisCallState,
        reader: ContactByIdReader,
    ) -> None:
        self._session = session
        self._call_state = call_state
        self._reader = reader

    async def get_card_data(self, telegram_id: int, contact_id: int) -> CardData:
        """Fetch contact, call state, and msg_id from their respective sources."""
        contact = await self._reader.get_by_id(contact_id)
        state = await self._call_state.get_state(telegram_id, contact_id)
        msg_id = await self._session.get_msg_id(telegram_id)
        return CardData(contact=contact, call_state=state, msg_id=msg_id)
