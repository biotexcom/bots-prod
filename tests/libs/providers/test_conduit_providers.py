"""Resolution tests for the conduit-1a libs providers (storage / files / usage /
vision). `storage.Client` is patched (no real GCP creds); the Pool is a stand-in
(never called during resolution)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import asyncpg
import pytest
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

from libs.core.config import Settings
from libs.files.capture import FileCaptureService
from libs.llm.engine.document_reader import DocumentReaderService
from libs.llm.usage import LlmUsageRecorder
from libs.providers.classifier import ClassifierProvider
from libs.providers.claude_pools import ClaudePoolProvider
from libs.providers.dialog_capture import DialogCaptureProvider
from libs.providers.files import FilesProvider
from libs.providers.llm_usage import LlmUsageProvider
from libs.providers.storage import BlobStorageProvider
from libs.providers.vision import VisionProvider
from libs.storage.blob import BlobStore

pytestmark = pytest.mark.asyncio


def _settings(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *, bucket: str
) -> Settings:
    brain = tmp_path / "document-reader"
    brain.mkdir(exist_ok=True)
    (brain / "CLAUDE.md").write_text("# Role\nreader", encoding="utf-8")
    monkeypatch.setenv("BOT_TOKEN", "x")
    monkeypatch.setenv("DATABASE_URL", "postgresql://x/x")
    monkeypatch.setenv("DOCUMENT_READER_PROJECT_PATH", str(brain))
    monkeypatch.setenv("GEMINI_PROJECT", "test-project")
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "/tmp/fake-sa.json")
    monkeypatch.setenv("GCS_FILES_BUCKET", bucket)
    return Settings()


class _RedisStub(Provider):
    # C21 (1d Task 19): VisionProvider gained a Redis dep (kill + throttle).
    @provide(scope=Scope.APP)
    def redis(self) -> Redis:
        return FakeRedis(server=FakeServer(), decode_responses=True)


def _container(settings: Settings) -> AsyncContainer:
    pool = MagicMock()  # asyncpg.Pool — never touched during resolution
    return make_async_container(
        _RedisStub(),
        ClaudePoolProvider(),
        BlobStorageProvider(),
        ClassifierProvider(),  # 1d Task 18 — FileCaptureService's new dep
        FilesProvider(),
        LlmUsageProvider(),
        DialogCaptureProvider(),  # F2: VisionProvider gains a DialogRecorder dep
        VisionProvider(),
        context={Settings: settings, asyncpg.Pool: pool},
    )


async def test_conduit_providers_resolve(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("libs.providers.storage.storage.Client", MagicMock())
    container = _container(
        _settings(monkeypatch, tmp_path, bucket="clinic-bot-files-dev")
    )
    assert isinstance(await container.get(BlobStore), BlobStore)
    assert isinstance(await container.get(LlmUsageRecorder), LlmUsageRecorder)
    assert isinstance(await container.get(FileCaptureService), FileCaptureService)
    svc = await container.get(DocumentReaderService)
    assert isinstance(svc, DocumentReaderService)
    # ф2 wiring drift-lock: the Claude eye's manager carries recorder + surface.
    from libs.models.enums import Surface

    manager = svc._claude._manager  # type: ignore[attr-defined]  # ClaudeVisionReader
    assert manager.recorder is not None
    assert manager.surface is Surface.DOCUMENT_READER
    await container.close()


async def test_empty_bucket_fails_loud_at_resolution(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("libs.providers.storage.storage.Client", MagicMock())
    container = _container(_settings(monkeypatch, tmp_path, bucket=""))
    with pytest.raises(ValueError, match="gcs_files_bucket"):
        await container.get(BlobStore)
    await container.close()
