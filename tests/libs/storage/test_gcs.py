"""GcsStore — streamed upload/download via to_thread, gs:// URI (mocked client)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from libs.storage.gcs import GcsStore


async def test_put_file_uploads_and_returns_gs_uri(tmp_path: Path) -> None:
    f = tmp_path / "x.pdf"
    f.write_bytes(b"data")
    client = MagicMock()
    blob = client.bucket.return_value.blob.return_value
    store = GcsStore(client, "clinic-bot-files-dev")
    uri = await store.put_file(f, key="test/contact_5/1_F1.pdf", mime="application/pdf")
    assert uri == "gs://clinic-bot-files-dev/test/contact_5/1_F1.pdf"
    client.bucket.assert_called_once_with("clinic-bot-files-dev")
    client.bucket.return_value.blob.assert_called_once_with("test/contact_5/1_F1.pdf")
    args, kwargs = blob.upload_from_filename.call_args
    assert kwargs["content_type"] == "application/pdf"
    assert args[0] == str(f)
    # Durability is staked on the SDK-native retry (in lieu of @stamina.retry) —
    # dropping the retry= kwarg would silently make uploads non-retrying.
    from google.cloud.storage.retry import DEFAULT_RETRY

    assert kwargs["retry"] is DEFAULT_RETRY


async def test_download_parses_uri_and_writes_dest(tmp_path: Path) -> None:
    client = MagicMock()
    store = GcsStore(client, "b")
    dest = tmp_path / "out.mp4"
    await store.download("gs://other/some/key.mp4", dest)
    client.bucket.assert_called_once_with("other")
    client.bucket.return_value.blob.assert_called_once_with("some/key.mp4")
    args, kwargs = (
        client.bucket.return_value.blob.return_value.download_to_filename.call_args
    )
    assert args[0] == str(dest)
    from google.cloud.storage.retry import DEFAULT_RETRY

    assert kwargs["retry"] is DEFAULT_RETRY
