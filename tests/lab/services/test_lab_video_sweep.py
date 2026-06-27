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
