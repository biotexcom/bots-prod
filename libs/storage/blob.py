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

    async def list_keys(self, *, prefix: str) -> list[tuple[str, int]]:
        """(key, generation) pairs under `prefix` — one Class A page per
        ≤1000 objects (fields projection; 1d Task 20)."""
        ...

    async def delete_key(self, key: str, *, generation: int) -> bool:
        """Generation-guarded delete. False on 412 PreconditionFailed (the
        object was concurrently re-written — it survives)."""
        ...
