"""TraineeCard DI provider — REQUEST scope."""

from dishka import AnyOf, Provider, Scope, provide

from apps.call_bot.repositories.protocols import (
    ContactArchiveHistoryReader,
    ContactByIdReader,
    ContactPhoneReader,
)
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.protocols import CardDataFetcher
from apps.call_bot.services.trainee_card_service import TraineeCardService


class TraineeCardProvider(Provider):
    """REQUEST scope: TraineeCardService -> CardDataFetcher."""

    @provide(scope=Scope.REQUEST)
    def trainee_card_service(
        self,
        session: RedisTraineeSession,
        call_state: RedisCallState,
        reader: ContactByIdReader,
        phone_reader: ContactPhoneReader,
        archive_reader: ContactArchiveHistoryReader,
    ) -> AnyOf[TraineeCardService, CardDataFetcher]:
        return TraineeCardService(
            session=session,
            call_state=call_state,
            reader=reader,
            phone_reader=phone_reader,
            archive_reader=archive_reader,
        )
