"""The VisionReader port (hexagonal, 1a design §2.1/§4.1).

`DocumentReaderService` keeps its external contract but delegates the actual
document read to a `VisionReader` — `GeminiVisionReader` (primary, reads a
`gs://` URI natively from the GCS archive) or `ClaudeVisionReader` (fallback,
the Claude-vision path with a video → ffmpeg montage). Both return the shared
`DocumentFacts`; the empty/SAFETY/error path returns a structured `unreadable`
fact, never a silent empty success.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from google.genai import types

    from libs.llm.engine.document_reader import DocumentFacts
    from libs.models.enums import Surface


@dataclass(frozen=True, slots=True)
class FileRef:
    """A vision handle for one captured file (NOT the DB row — that is
    `FileRecord`). `gs_uri` is the primary read path (Gemini). `local_path` is a
    disk-path fallback the Claude adapter reads WHEN a caller supplies it — NOTE
    the lab `read_file` path rebuilds a `FileRef` from the `files` row (which has
    no local-path column), so there `local_path` is always None: a file whose GCS
    upload FAILED (gs_uri=None) is not read on that turn — it parks and the poller
    retry re-uploads it. A true no-GCS local fallback (persist the path / a
    re-upload job) is a 1d follow-up (the orphan-GCS reconciliation family)."""

    gs_uri: str | None  # gs://… ; None when the GCS upload failed (→ parked + retried)
    mime: str
    # `size` DROPPED (1d §D-4.15/F1): it was unused and fabricated 0 on the
    # DB path; the files.size_bytes COLUMN is untouched.
    local_path: Path | None = None
    file_id: str | None = None


@runtime_checkable
class VisionReader(Protocol):
    """Reads one file into `DocumentFacts`. Adapters: Gemini (primary) / Claude
    (fallback). `surface` names the calling brain for the llm_usage row."""

    async def read(
        self,
        *,
        ref: FileRef,
        prompt: str,
        telegram_id: int,
        contact_id: int | None,
        surface: Surface,
        response_schema: types.Schema | None = None,
    ) -> DocumentFacts: ...
