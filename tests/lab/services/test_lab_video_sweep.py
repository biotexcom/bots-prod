import os
import time
from pathlib import Path

from lab.services.lab_video_sweep import prune_orphan_videos


def test_prune_deletes_old_videos_keeps_fresh(tmp_path: Path) -> None:
    old = tmp_path / "old.mp4"
    old.write_bytes(b"x")
    fresh = tmp_path / "fresh.mp4"
    fresh.write_bytes(b"x")
    now = time.time()
    os.utime(old, (now - 7200, now - 7200))  # 2 h old
    os.utime(fresh, (now, now))
    deleted = prune_orphan_videos(tmp_path, now_ts=now, max_age_s=3600)
    assert deleted == 1
    assert not old.exists() and fresh.exists()


def test_prune_isolates_per_file_errors(tmp_path: Path) -> None:
    # a non-existent root must not raise
    assert prune_orphan_videos(tmp_path / "missing", now_ts=time.time()) == 0


def test_prune_spares_non_video_files_and_normalizes_suffix_case(
    tmp_path: Path,
) -> None:
    # The sweep runs over the shared Bot API volume: it MUST delete only video
    # files (by suffix, case-insensitive) and never touch anything else.
    note = tmp_path / "note.txt"  # old but NOT a video → kept
    note.write_bytes(b"x")
    upper = tmp_path / "clip.MP4"  # old video, uppercase suffix → deleted
    upper.write_bytes(b"x")
    now = time.time()
    os.utime(note, (now - 7200, now - 7200))
    os.utime(upper, (now - 7200, now - 7200))
    deleted = prune_orphan_videos(tmp_path, now_ts=now, max_age_s=3600)
    assert deleted == 1
    assert note.exists()  # non-video preserved
    assert not upper.exists()  # .MP4 normalized + deleted
