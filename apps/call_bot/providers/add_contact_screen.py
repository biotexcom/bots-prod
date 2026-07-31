"""DI provider for AddContactScreenService."""

from dishka import Provider, Scope, provide

from apps.call_bot.repositories.protocols import (
    LiveCardByDigitsReader,
    PhoneHistoryReader,
)
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.services.add_contact_screen import AddContactScreenService


class AddContactScreenProvider(Provider):
    """REQUEST scope: the manual-add screen decision service."""

    @provide(scope=Scope.REQUEST)
    def add_contact_screen(
        self,
        live_cards: LiveCardByDigitsReader,
        history: PhoneHistoryReader,
        call_state: RedisCallState,
    ) -> AddContactScreenService:
        return AddContactScreenService(
            live_cards=live_cards, history=history, call_state=call_state
        )
