"""LAB2b mock parity: production calls bot.get_file(video_file_id) directly (the
video branch reads file.file_path on disk in local mode). getFile is already
routed in the mock; this proves it returns a usable file_path for a video id."""

from __future__ import annotations

from tests.mock_server import MockBot


async def test_get_file_returns_path_for_video() -> None:
    async with MockBot() as mock:
        file = await mock.bot.get_file("v1")
        assert file.file_path  # non-empty path the local-mode branch reads on disk
