"""media_albums — Telegram album partitioning + posting (f8b design §4.9/§2)."""

from __future__ import annotations

from typing import cast
from unittest.mock import AsyncMock, MagicMock

from aiogram.types import InputMediaDocument, InputMediaPhoto, InputMediaVideo
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.telegram.media_albums import (
    FilePair,
    input_media_for,
    partition_for_albums,
    post_file_albums,
)


def test_input_media_for_dispatches_by_kind() -> None:
    assert isinstance(input_media_for("photo", "f"), InputMediaPhoto)
    assert isinstance(input_media_for("video", "f"), InputMediaVideo)
    assert isinstance(input_media_for("document", "f"), InputMediaDocument)
    assert isinstance(input_media_for("anything-else", "f"), InputMediaDocument)


def test_partition_mixed_kinds() -> None:
    # Photos+videos share an album; documents go in their own (messages.md:234).
    files: list[FilePair] = [
        ("p1", "photo"),
        ("v1", "video"),
        ("d1", "document"),
        ("p2", "photo"),
    ]
    parts = partition_for_albums(files)
    assert parts == [
        [("p1", "photo"), ("v1", "video"), ("p2", "photo")],
        [("d1", "document")],
    ]


def test_partition_chunks_at_ten() -> None:
    files: list[FilePair] = [(f"p{i}", "photo") for i in range(23)]
    parts = partition_for_albums(files)
    assert [len(p) for p in parts] == [10, 10, 3]


def test_partition_empty() -> None:
    assert partition_for_albums([]) == []


async def test_post_single_file_uses_kind_send() -> None:
    sender = AsyncMock()
    sender.send_photo.return_value = MagicMock(message_id=901)
    ids = await post_file_albums(sender, -100, 7, [("p1", "photo")])
    assert ids == [901]
    sender.send_photo.assert_awaited_once()
    sender.send_media_group.assert_not_awaited()


async def test_post_two_photos_is_one_media_group() -> None:
    sender = AsyncMock()
    sender.send_media_group.return_value = [
        MagicMock(message_id=902),
        MagicMock(message_id=903),
    ]
    ids = await post_file_albums(sender, -100, 7, [("p1", "photo"), ("p2", "photo")])
    assert ids == [902, 903]
    sender.send_media_group.assert_awaited_once()


async def test_post_mixed_partitions_into_two_sends() -> None:
    sender = AsyncMock()
    sender.send_media_group.side_effect = [
        [MagicMock(message_id=1), MagicMock(message_id=2)],  # photo+video album
        [MagicMock(message_id=3), MagicMock(message_id=4)],  # documents album
    ]
    ids = await post_file_albums(
        sender,
        -100,
        7,
        [("p1", "photo"), ("v1", "video"), ("d1", "document"), ("d2", "document")],
    )
    assert ids == [1, 2, 3, 4]
    assert sender.send_media_group.await_count == 2


async def test_post_empty_returns_empty() -> None:
    sender = AsyncMock()
    assert await post_file_albums(sender, -100, 7, []) == []
    sender.send_media_group.assert_not_awaited()


# --- f8b post-work test-quality: partition invariants for ANY file mix ------

_pairs = st.lists(
    st.tuples(
        st.text(min_size=1, max_size=6),
        st.sampled_from(["photo", "video", "document", "audio"]),
    ),
    max_size=25,
)


@settings(max_examples=100)
@given(files=_pairs)
def test_partition_invariants_for_any_mix(files: list[tuple[str, str]]) -> None:
    # The strategy deliberately exceeds the FileKind Literal ("audio") — the
    # partition stays TOTAL over legacy/unknown kinds (they ride the document
    # arm), so the property casts past the tightened type on purpose.
    parts = partition_for_albums(cast("list[FilePair]", files))
    # Telegram-legal sizes: never empty, never above 10.
    assert all(1 <= len(p) <= 10 for p in parts)
    # Homogeneity: a part is all-visual or all-document, never mixed.
    for p in parts:
        assert len({k in ("photo", "video") for _, k in p}) == 1
    # Nothing lost, nothing invented, order preserved inside each class.
    visual = [f for f in files if f[1] in ("photo", "video")]
    other = [f for f in files if f[1] not in ("photo", "video")]
    flat = [f for p in parts for f in p]
    assert [f for f in flat if f[1] in ("photo", "video")] == visual
    assert [f for f in flat if f[1] not in ("photo", "video")] == other
    assert len(flat) == len(files)
