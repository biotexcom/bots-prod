"""The VisionReader port (hexagonal, 1a design §2.1/§4.1).

`DocumentReaderService` keeps its external contract but delegates the actual
document read to a `VisionReader` — `GeminiVisionReader` (primary, reads a
`gs://` URI natively from the GCS archive) or `ClaudeVisionReader` (fallback,
today's Opus-vision path with a video → ffmpeg montage). Both return the shared
`DocumentFacts`; the empty/SAFETY/error path returns a structured `unreadable`
fact, never a silent empty success.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from libs.llm.engine.document_reader import DocumentFacts


@dataclass(frozen=True, slots=True)
class FileRef:
    """A vision handle for one captured file (NOT the DB row — that is
    `FileRecord`). `gs_uri` is the primary read path; `local_path` is the
    fallback disk path for the Claude adapter when the GCS upload failed."""

    gs_uri: str | None  # gs://… (None only if the GCS upload failed → Claude fallback)
    mime: str
    size: int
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
        surface: str,
    ) -> DocumentFacts: ...
