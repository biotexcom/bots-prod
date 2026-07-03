"""The BlobStore port (hexagonal, 1a design §2.3)."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class BlobStore(Protocol):
    async def put_file(self, path: Path, *, key: str, mime: str) -> str:
        """Upload the file at `path` under `key`; return its gs:// URI."""
        ...

    async def download(self, gs_uri: str, dest: Path) -> None:
        """Download the object at `gs_uri` to the local `dest` path."""
        ...
