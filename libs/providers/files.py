"""DI for the conduit total-capture layer (1a design §2.4/§2.6).

`FilesRepository` (over the shared Pool) + `FileCaptureService` (the code seam
that writes a files row + a GCS blob per inbound file). `env` = the GCS key
prefix, matching the bucket: `test` on dev (debug), `prod` otherwise.
"""

from __future__ import annotations

import asyncpg
from dishka import Provider, Scope, provide

from libs.core.config import Settings
from libs.files.capture import FileCaptureService
from libs.files.repo import FilesRepository
from libs.storage.blob import BlobStore
from libs.vision.classifier import FileClassifier


class FilesProvider(Provider):
    scope = Scope.APP

    @provide
    def files_repo(self, pool: asyncpg.Pool) -> FilesRepository:
        return FilesRepository(pool)

    @provide
    def file_capture(
        self,
        repo: FilesRepository,
        blob: BlobStore,
        settings: Settings,
        classifier: FileClassifier,
    ) -> FileCaptureService:
        env = "test" if settings.debug else "prod"
        # 1d §D-4.11: every captured blob gets a best-effort Flash label.
        return FileCaptureService(repo, blob, env=env, classifier=classifier)
