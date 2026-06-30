"""DI provider for CallService."""

from dishka import AnyOf, Provider, Scope, provide

from apps.call_bot.repositories.protocols import (
    ContactCallMarker,
    ContactDispositionWriter,
)
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.services.call_service import CallService
from apps.call_bot.services.protocols import (
    CallHistoryReader,
    CallHistoryRefresher,
    CallInitiator,
    ContactCaller,
)
from libs.repositories.protocols import ManagerAuthChecker


class CallServiceProvider(Provider):
    """REQUEST scope: CallService → ContactCaller + CallHistoryRefresher."""

    scope = Scope.REQUEST

    @provide
    def call_service(
        self,
        call_initiator: CallInitiator,
        call_history: CallHistoryReader,
        call_state: RedisCallState,
        call_marker: ContactCallMarker,
        disposition_writer: ContactDispositionWriter,
        manager_reader: ManagerAuthChecker,
    ) -> AnyOf[CallService, ContactCaller, CallHistoryRefresher]:
        return CallService(
            call_initiator=call_initiator,
            call_history=call_history,
            call_state=call_state,
            call_marker=call_marker,
            disposition_writer=disposition_writer,
            manager_reader=manager_reader,
        )
