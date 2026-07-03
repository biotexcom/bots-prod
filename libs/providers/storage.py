"""DI for the conduit blob storage (1a design §2.3/§2.6).

One APP-scope `storage.Client` (SA ADC via GOOGLE_APPLICATION_CREDENTIALS, the
same env the Gemini client sets) behind the `BlobStore` port. Fail-loud on an
empty bucket at resolution (mirrors `build_gemini_client`).
"""

from __future__ import annotations

import os

from dishka import Provider, Scope, provide
from google.cloud import storage

from libs.core.config import Settings
from libs.storage.blob import BlobStore
from libs.storage.gcs import GcsStore


class BlobStorageProvider(Provider):
    # NOT `StorageProvider` — that name is taken by apps/call_bot/providers/storage.py
    # (the FSM RedisStorage provider); a collision would break _filter_providers.
    scope = Scope.APP

    @provide
    def blob_store(self, settings: Settings) -> BlobStore:
        if not settings.gcs_files_bucket:
            # Fail loudly at resolution (cf. build_gemini_client) — an empty
            # bucket would silently drop every captured file.
            raise ValueError(
                "gcs_files_bucket is empty — set GCS_FILES_BUCKET to the "
                "conduit archive bucket (prod clinic-bot-files-prod / dev "
                "clinic-bot-files-dev)"
            )
        # `storage.Client()` resolves ADC EAGERLY at construction. Set the SA
        # credential path from Settings HERE (mirroring build_gemini_client) rather
        # than depend on VisionProvider having run build_gemini_client first —
        # Dishka may resolve this blob dependency before that provider's body runs,
        # so relying on its os.environ side effect is a resolution-order trap.
        if settings.google_application_credentials:
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = (
                settings.google_application_credentials
            )
        client = storage.Client(project=settings.gemini_project or None)
        return GcsStore(client, settings.gcs_files_bucket)
