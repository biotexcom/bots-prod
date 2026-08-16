"""GcsStore.list_keys / delete_key (1d Task 20): fields-projected listing +
generation-guarded deletes (412 → False, never a crash)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

from google.api_core.exceptions import PreconditionFailed

from libs.storage.gcs import GcsStore


def _client_with_blobs(blobs: list[SimpleNamespace]) -> MagicMock:
    client = MagicMock()
    client.list_blobs.return_value = iter(blobs)
    return client


async def test_list_keys_returns_key_generation_pairs() -> None:
    client = _client_with_blobs(
        [
            SimpleNamespace(name="test/contact_1/1_F.pdf", generation=11),
            SimpleNamespace(name="test/contact_2/2_G.jpg", generation=22),
        ]
    )
    store = GcsStore(client, "bucket")
    keys = await store.list_keys(prefix="test/")
    assert keys == [
        ("test/contact_1/1_F.pdf", 11),
        ("test/contact_2/2_G.jpg", 22),
    ]
    kwargs = client.list_blobs.call_args.kwargs
    assert kwargs["prefix"] == "test/"
    assert "generation" in kwargs["fields"]  # Class A page projection


async def test_delete_key_generation_guard() -> None:
    client = MagicMock()
    blob = client.bucket.return_value.blob.return_value
    store = GcsStore(client, "bucket")

    assert await store.delete_key("k", generation=7) is True
    blob.delete.assert_called_once()
    assert blob.delete.call_args.kwargs["if_generation_match"] == 7

    # google-api-core ships no type stubs for its exception constructors, so
    # mypy reads this as an untyped call in a typed context.
    blob.delete.side_effect = PreconditionFailed("412")  # type: ignore[no-untyped-call]
    assert await store.delete_key("k", generation=7) is False  # survived
