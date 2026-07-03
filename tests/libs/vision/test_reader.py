from __future__ import annotations

import dataclasses

import pytest

from libs.vision.reader import FileRef, VisionReader


def test_fileref_is_frozen() -> None:
    ref = FileRef(gs_uri="gs://b/k", mime="application/pdf", size=10)
    with pytest.raises(dataclasses.FrozenInstanceError):
        ref.mime = "x"  # type: ignore[misc]


def test_fileref_defaults() -> None:
    ref = FileRef(gs_uri=None, mime="image/jpeg", size=1)
    assert ref.local_path is None
    assert ref.file_id is None


def test_vision_reader_is_runtime_protocol() -> None:
    assert hasattr(VisionReader, "read")
