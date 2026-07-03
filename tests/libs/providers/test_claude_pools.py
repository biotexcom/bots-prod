import pytest
from dishka import make_async_container

from libs.core.config import Settings
from libs.llm.engine.claude_pool import DEFAULT_POOL, ClaudePool
from libs.providers.claude_pools import ClaudePoolProvider

pytestmark = pytest.mark.asyncio


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("BOT_TOKEN", "x")
    monkeypatch.setenv("DATABASE_URL", "postgresql://x/x")
    return Settings()


async def test_default_pool_is_the_shared_singleton(settings: Settings) -> None:
    container = make_async_container(ClaudePoolProvider(), context={Settings: settings})
    # the DI ClaudePool must BE the module DEFAULT_POOL (shared semaphore) so
    # everything resolved on the default pool shares the cap with direct callers.
    pool = await container.get(ClaudePool)
    assert pool is DEFAULT_POOL
    await container.close()
