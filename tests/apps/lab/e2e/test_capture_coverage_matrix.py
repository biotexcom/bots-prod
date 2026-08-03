"""lab-one §4.17 — every input form takes ONE capture path.

The lab hands files over in whatever shape Telegram gave the sender: a
compressed photo, the same photo «as a file», a video, a video as a file, a PDF,
an album, a mixed pack. Every one of them must reach the same place — capture,
then the eye, then the matcher. A form that quietly takes a different branch is
how a big УЗИ clip ended up on the cloud download path and hung.
"""

from __future__ import annotations

import pytest
from aiogram.types import Message

from apps.lab.features.board.handlers import _extract_file

# Every test here is SYNCHRONOUS — the extractor is pure — so the module
# carries only the timeout marker (an asyncio mark on a sync test warns).
pytestmark = [pytest.mark.timeout(30)]


def _message(**fields: object) -> Message:
    """A Message with only the attributes `_extract_file` reads."""
    base: dict[str, object] = {"photo": None, "document": None, "video": None}
    base.update(fields)
    return type("_Msg", (), base)()  # type: ignore[return-value]


def _file(file_id: str, mime: str | None = None) -> object:
    return type("_F", (), {"file_id": file_id, "mime_type": mime})()


# (label, message, expected kind, expected mime)
_MATRIX: tuple[tuple[str, Message, str, str], ...] = (
    (
        "compressed photo",
        _message(photo=[_file("p-small"), _file("p-big")]),
        "photo",
        "image/jpeg",
    ),
    (
        "photo as a document",
        _message(document=_file("d-jpg", "image/jpeg")),
        "document",
        "image/jpeg",
    ),
    (
        "video",
        _message(video=_file("v", "video/mp4")),
        "video",
        "video/mp4",
    ),
    (
        "video as a document",
        _message(document=_file("d-mp4", "video/mp4")),
        "video",  # §4.17: normalised — it must take the video transport branch
        "video/mp4",
    ),
    (
        "quicktime video as a document",
        _message(document=_file("d-mov", "video/quicktime")),
        "video",
        "video/quicktime",
    ),
    (
        "PDF",
        _message(document=_file("d-pdf", "application/pdf")),
        "document",
        "application/pdf",
    ),
    (
        "document with no mime at all",
        _message(document=_file("d-raw", None)),
        "document",
        "application/octet-stream",
    ),
)


@pytest.mark.parametrize(
    ("label", "message", "kind", "mime"),
    _MATRIX,
    ids=[row[0] for row in _MATRIX],
)
def test_every_input_form_reaches_capture_with_the_right_kind(
    label: str, message: Message, kind: str, mime: str
) -> None:
    extracted = _extract_file(message)
    assert extracted is not None, f"{label} never reached capture"
    file_id, got_kind, got_mime = extracted
    assert file_id
    assert got_kind == kind, f"{label}: kind {got_kind!r} != {kind!r}"
    assert got_mime == mime, f"{label}: mime {got_mime!r} != {mime!r}"


def test_the_photo_branch_takes_the_LARGEST_size() -> None:
    """Telegram sends a ladder of sizes; the last is the biggest, and reading a
    thumbnail would lose the printed values the matcher needs."""
    extracted = _extract_file(_message(photo=[_file("small"), _file("large")]))
    assert extracted is not None
    assert extracted[0] == "large"


def test_an_unsupported_message_is_declined_not_guessed() -> None:
    assert _extract_file(_message()) is None


def test_an_album_is_just_several_messages_on_one_path() -> None:
    """An album arrives as N separate messages; each takes the SAME single path,
    which is why the burst collector (not the extractor) is what groups them."""
    album = [
        _message(photo=[_file(f"a{i}")]) for i in range(3)
    ]
    kinds = {_extract_file(m)[1] for m in album}  # type: ignore[index]
    assert kinds == {"photo"}


def test_a_mixed_pack_keeps_each_form_on_its_own_branch() -> None:
    pack = [
        _message(photo=[_file("p")]),
        _message(document=_file("d", "application/pdf")),
        _message(document=_file("v", "video/mp4")),
    ]
    kinds = [_extract_file(m)[1] for m in pack]  # type: ignore[index]
    assert kinds == ["photo", "document", "video"]
