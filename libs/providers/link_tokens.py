"""LinkTokenProvider — the thread's temporary file links (fix-2 §4.8).

APP scope: the service is stateless over the APP-scope Redis. A LIBS provider,
so it is listed BY HAND in `get_libs_providers()` — `libs/providers/` is never
auto-discovered (DI §6).
"""

from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from libs.files.link_tokens import LinkTokenService


class LinkTokenProvider(Provider):
    @provide(scope=Scope.APP)
    def link_tokens(self, redis: Redis) -> LinkTokenService:
        return LinkTokenService(redis)
