"""FileCaptureService — the code-driven total-capture seam (foundation §10 /
1a design §4.4).

CODE (never an MCP tool the model could forget) writes exactly one `files` row
per inbound file, unconditionally and BEFORE the model runs. The row is written
first with `gs_uri=NULL` (so the file is never lost even if GCS fails — the
`telegram_file_id` is the second source), then the blob is streamed to GCS and
the row patched with its `gs://` URI. Memory-safe (D9): the hash streams the
file in chunks and the upload streams from disk — a 1 GB video never loads into
memory. A GCS failure is logged (→ error topic) but never raised; the returned
`FileRef.gs_uri` is then None → the Claude fallback reads the local path.
"""

from __future__ import annotations

import asyncio
import hashlib
import mimetypes
from typing import TYPE_CHECKING, NamedTuple

import asyncpg
import structlog
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError

from libs.core.timezone import now_tashkent
from libs.models.enums import FileCategory, FileSource
from libs.vision.reader import FileRef

if TYPE_CHECKING:
    from pathlib import Path

    from libs.files.repo import FilesRepository
    from libs.storage.blob import BlobStore
    from libs.vision.classifier import FileClassifier

logger = structlog.get_logger(__name__)


class CaptureResult(NamedTuple):
    """`capture_and_classify`'s labelled return (post-work type-design review #4)
    — tuple-compatible (test stubs may return a plain 3-tuple), but named at the
    source so a swapped position is a type error, not a silent mix-up."""

    ref: FileRef
    record_id: int
    category: FileCategory


_HASH_CHUNK = 1 << 20  # 1 MiB


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(_HASH_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def _extension(mime: str) -> str:
    ext = mimetypes.guess_extension(mime)
    return ext.removeprefix(".") if ext else "bin"


_pending_classifications: set[asyncio.Task[None]] = set()


def _on_classify_done(task: asyncio.Task[None]) -> None:
    _pending_classifications.discard(task)
    if not task.cancelled() and task.exception() is not None:
        # The task body warns-and-swallows the EXPECTED DB-infra errors; an
        # exception reaching here is therefore an UNEXPECTED bug on the
        # classify path — page it once (error topic) so it can't hide at
        # warning on this fire-and-forget task.
        logger.error(
            "file_classify_crashed",
            task_name=task.get_name(),
            error=str(task.exception()),
        )


async def drain_pending_classifications() -> None:
    """Test/shutdown helper (testing.md §21 drain discipline)."""
    if _pending_classifications:
        await asyncio.gather(*_pending_classifications, return_exceptions=True)


class FileCaptureService:
    __slots__ = ("_blob", "_classifier", "_env", "_repo")

    def __init__(
        self,
        repo: FilesRepository,
        blob: BlobStore,
        *,
        env: str,
        classifier: FileClassifier | None = None,
    ) -> None:
        self._repo = repo
        self._blob = blob
        self._env = env
        # None = classification off (tests / dev without Vertex creds).
        self._classifier = classifier

    async def capture(
        self,
        *,
        local_path: Path,
        file_id: str,
        source: FileSource,
        contact_id: int | None,
        created_by: int,
        mime: str,
    ) -> FileRef:
        ref, record_id, gs_uri, content_hash = await self._capture_row(
            local_path=local_path,
            file_id=file_id,
            source=source,
            contact_id=contact_id,
            created_by=created_by,
            mime=mime,
        )
        if gs_uri is not None:
            # Step 5 (1d §D-4.11, owner overruled the deferral): label the
            # blob — hash-dedup first, else a fire-and-forget Flash call.
            # NEVER blocks/parks capture; the task body swallows everything.
            await self._start_classification(
                record_id=record_id,
                content_hash=content_hash,
                gs_uri=gs_uri,
                mime=mime,
                contact_id=contact_id,
            )
        return ref

    async def capture_and_classify(
        self,
        *,
        local_path: Path,
        file_id: str,
        source: FileSource,
        contact_id: int | None,
        created_by: int,
        mime: str,
    ) -> CaptureResult:
        """Total capture + AWAITED label (f8b §4.9, C12): the same row+GCS body
        as `capture()`, then hash-dedup or ONE classifier call INLINE — no
        fire-and-forget double-classify. Returns (ref, files_row_id, category);
        classifier None / APIError / no gs_uri -> `FileCategory.UNCLASSIFIED`.
        The bare-file doctor path needs the label + the row id back on the same
        turn to compose its glance marker."""
        ref, record_id, gs_uri, content_hash = await self._capture_row(
            local_path=local_path,
            file_id=file_id,
            source=source,
            contact_id=contact_id,
            created_by=created_by,
            mime=mime,
        )
        category = await self._classify_now(
            record_id=record_id,
            content_hash=content_hash,
            gs_uri=gs_uri,
            mime=mime,
            contact_id=contact_id,
        )
        return CaptureResult(ref=ref, record_id=record_id, category=category)

    async def _capture_row(
        self,
        *,
        local_path: Path,
        file_id: str,
        source: FileSource,
        contact_id: int | None,
        created_by: int,
        mime: str,
    ) -> tuple[FileRef, int, str | None, str]:
        """The shared total-capture body: hash → insert row → GCS upload.
        Returns (ref, files_row_id, gs_uri, content_hash). Behaviour is
        byte-identical for both public entry points."""
        content_hash = await asyncio.to_thread(_sha256_file, local_path)
        size = local_path.stat().st_size
        record = await self._repo.insert(
            contact_id=contact_id,
            category=FileCategory.UNCLASSIFIED,
            telegram_file_id=file_id,
            content_hash=content_hash,
            mime=mime,
            size_bytes=size,
            source=source,
            created_by=created_by,
        )

        gs_uri: str | None = None
        prefix = (
            f"contact_{contact_id}" if contact_id is not None else "contact_unassigned"
        )
        ts = int(now_tashkent().timestamp())
        key = f"{self._env}/{prefix}/{ts}_{file_id}.{_extension(mime)}"
        try:
            gs_uri = await self._blob.put_file(local_path, key=key, mime=mime)
            await self._repo.set_gs_uri(record.id, gs_uri)
        except (GoogleAPIError, GoogleAuthError):
            # BOTH families: GoogleAPIError (network/quota/5xx) AND GoogleAuthError
            # (e.g. RefreshError on a rotated/expired SA key — a DISJOINT hierarchy,
            # NOT a GoogleAPIError subclass). The row already exists
            # (telegram_file_id is the second source) — the file is not LOST, just
            # not yet archived. Surface to the error topic; NEVER break the intake
            # flow (the docstring's "never raised" promise). Re-upload reconciliation
            # = a 1d follow-up.
            logger.exception(
                "file_capture_gcs_failed", file_id=file_id, key=key, source=source.value
            )

        logger.info(
            "file_captured",
            file_id=file_id,
            source=source.value,
            contact_id=contact_id,
            size=size,
            has_gs_uri=gs_uri is not None,
        )
        ref = FileRef(
            gs_uri=gs_uri,
            mime=mime,
            local_path=local_path,
            file_id=file_id,
        )
        return ref, record.id, gs_uri, content_hash

    async def _dedup_by_hash(
        self, record_id: int, content_hash: str
    ) -> FileCategory | None:
        """Byte-identical re-send — copy the known label, no model call. Shared
        by both classify paths (awaited + fire-and-forget)."""
        known = await self._repo.category_by_hash(content_hash)
        if known is not None:
            await self._repo.set_category(record_id, known)
            logger.info(
                "file_classified_dedup", file_id=record_id, category=known.value
            )
        return known

    async def _classify_now(
        self,
        *,
        record_id: int,
        content_hash: str,
        gs_uri: str | None,
        mime: str,
        contact_id: int | None,
    ) -> FileCategory:
        """AWAITED classify (C12): hash-dedup first, else ONE classifier call.
        Never raises — classifier None / no gs_uri / an APIError all degrade to
        UNCLASSIFIED (the fire-and-forget path's swallow policy, made sync)."""
        if self._classifier is None or gs_uri is None:
            return FileCategory.UNCLASSIFIED
        known = await self._dedup_by_hash(record_id, content_hash)
        if known is not None:
            return known
        # The classifier catches its OWN APIError → UNCLASSIFIED (classifier.py);
        # only the category write can raise the repo-standard asyncpg pair, and a
        # lost label there is a warning (the file stays UNCLASSIFIED — valid).
        category = await self._classifier.classify(
            gs_uri=gs_uri, mime=mime, contact_id=contact_id
        )
        try:
            await self._repo.set_category(record_id, category)
        except (asyncpg.PostgresError, asyncpg.InterfaceError) as exc:
            logger.warning("file_classify_failed", file_id=record_id, error=str(exc))
            return FileCategory.UNCLASSIFIED
        return category

    async def _start_classification(
        self,
        *,
        record_id: int,
        content_hash: str,
        gs_uri: str,
        mime: str,
        contact_id: int | None,
    ) -> None:
        if self._classifier is None:
            return
        if await self._dedup_by_hash(record_id, content_hash) is not None:
            return

        async def _classify() -> None:
            try:
                assert self._classifier is not None
                category = await self._classifier.classify(
                    gs_uri=gs_uri, mime=mime, contact_id=contact_id
                )
                await self._repo.set_category(record_id, category)
            except (asyncpg.PostgresError, asyncpg.InterfaceError) as exc:
                # Best-effort enrichment: a transient DB blip on the category
                # write is a lost label (file stays UNCLASSIFIED — valid), not
                # worth paging. A genuine bug is NOT asyncpg → it propagates to
                # _on_classify_done, which pages it once at ERROR.
                logger.warning(
                    "file_classify_failed", file_id=record_id, error=str(exc)
                )

        task = asyncio.create_task(_classify(), name=f"file-classify-{record_id}")
        _pending_classifications.add(task)
        task.add_done_callback(_on_classify_done)
