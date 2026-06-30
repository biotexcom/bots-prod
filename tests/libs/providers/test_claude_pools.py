from pathlib import Path

import pytest
from dishka import make_async_container

from libs.core.config import Settings
from libs.llm.engine.claude_pool import DEFAULT_POOL, ClaudePool
from libs.llm.engine.document_reader import DocumentReaderService
from libs.providers.claude_pools import ClaudePoolProvider, DocumentReaderProvider

pytestmark = pytest.mark.asyncio


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Settings:
    # The provider now reads the brain at construction (brain-flip), so the path
    # must point at a real brain dir with a CLAUDE.md.
    brain = tmp_path / "document-reader"
    brain.mkdir()
    (brain / "CLAUDE.md").write_text("# Role\nreader", encoding="utf-8")
    monkeypatch.setenv("BOT_TOKEN", "x")
    monkeypatch.setenv("DATABASE_URL", "postgresql://x/x")
    monkeypatch.setenv("DOCUMENT_READER_PROJECT_PATH", str(brain))
    return Settings()


async def test_default_pool_is_the_shared_singleton(settings: Settings) -> None:
    container = make_async_container(ClaudePoolProvider(), context={Settings: settings})
    # the DI ClaudePool must BE the module DEFAULT_POOL (shared semaphore) so
    # everything resolved on the default pool shares the cap with direct callers.
    pool = await container.get(ClaudePool)
    assert pool is DEFAULT_POOL
    await container.close()


async def test_document_reader_service_resolves_on_lab_pool(settings: Settings) -> None:
    container = make_async_container(
        ClaudePoolProvider(), DocumentReaderProvider(), context={Settings: settings}
    )
    svc = await container.get(DocumentReaderService)
    assert isinstance(svc, DocumentReaderService)
    await container.close()
