"""Call result DI provider — CallResultService."""

from dishka import Provider, Scope, provide

from call_bot.services.call_result_service import CallResultService


class CallResultProvider(Provider):
    """REQUEST scope: CallResultService."""

    scope = Scope.REQUEST
    call_result_service = provide(CallResultService)
