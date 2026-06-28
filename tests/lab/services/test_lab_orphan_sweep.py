import os
import time
from pathlib import Path

from lab.services.lab_orphan_sweep import ORPHAN_AGE_S, prune_orphan_files


def test_prune_deletes_old_files_keeps_fresh(tmp_path: Path) -> None:
    old = tmp_path / "old.mp4"
    old.write_bytes(b"x")
    fresh = tmp_path / "fresh.mp4"
    fresh.write_bytes(b"x")
    now = time.time()
    os.utime(old, (now - 7200, now - 7200))  # 2 h old
    os.utime(fresh, (now, now))
    deleted = prune_orphan_files(tmp_path, now_ts=now, max_age_s=3600)
    assert deleted == 1
    assert not old.exists() and fresh.exists()


def test_prune_isolates_per_file_errors(tmp_path: Path) -> None:
    # a non-existent root must not raise
    assert prune_orphan_files(tmp_path / "missing", now_ts=time.time()) == 0


def test_prune_orphan_files_deletes_every_type(tmp_path: Path) -> None:
    sub = tmp_path / "tok" / "photos"
    sub.mkdir(parents=True)
    for name in ("a.jpg", "b.pdf", "c.mp4", "d.bin", "e.noext"):
        f = sub / name
        f.write_bytes(b"x")
        os.utime(f, (0, 0))  # epoch mtime → far older than max_age
    deleted = prune_orphan_files(tmp_path, now_ts=10_000.0, max_age_s=ORPHAN_AGE_S)
    assert deleted == 5
    assert not list(sub.iterdir())


def test_prune_orphan_files_keeps_fresh(tmp_path: Path) -> None:
    f = tmp_path / "fresh.pdf"
    f.write_bytes(b"x")  # mtime ~ now
    deleted = prune_orphan_files(
        tmp_path, now_ts=f.stat().st_mtime + 10, max_age_s=ORPHAN_AGE_S
    )
    assert deleted == 0
    assert f.exists()
