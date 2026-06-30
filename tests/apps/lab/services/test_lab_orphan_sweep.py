import os
import time
from pathlib import Path

import pytest
from structlog.testing import capture_logs

from apps.lab.services.lab_orphan_sweep import ORPHAN_AGE_S, prune_orphan_files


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


def test_prune_missing_root_returns_zero(tmp_path: Path) -> None:
    # a non-existent root must not raise
    assert prune_orphan_files(tmp_path / "missing", now_ts=time.time()) == 0


def test_prune_isolates_unlink_failure_and_surfaces_summary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # One stale file's unlink raises (e.g. bot-api-uid ≠ app-uid permission): the
    # sweep must NOT abort, must still delete the others, must NOT count the failed
    # one, and must surface a single ERROR summary (→ error topic) so a persistent
    # misconfig is visible before the capped volume fills (error-handling §3).
    for name in ("a.mp4", "b.mp4", "c.mp4"):
        f = tmp_path / name
        f.write_bytes(b"x")
        os.utime(f, (0, 0))  # epoch mtime → far older than max_age

    real_unlink = Path.unlink

    def flaky_unlink(self: Path, *, missing_ok: bool = False) -> None:
        if self.name == "b.mp4":
            raise PermissionError("uid mismatch")
        real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", flaky_unlink)
    with capture_logs() as logs:
        deleted = prune_orphan_files(tmp_path, now_ts=10_000.0, max_age_s=ORPHAN_AGE_S)

    assert deleted == 2  # a + c deleted; b failed, not counted
    assert (tmp_path / "b.mp4").exists()  # the failed one is left in place
    assert not (tmp_path / "a.mp4").exists() and not (tmp_path / "c.mp4").exists()
    events = [entry["event"] for entry in logs]
    assert "lab_orphan_sweep_unlink_failed" in events  # per-file WARNING detail
    summary = next(e for e in logs if e["event"] == "lab_orphan_sweep_unlink_failures")
    assert summary["log_level"] == "error" and summary["failed"] == 1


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


def test_prune_keeps_file_exactly_at_age_threshold(tmp_path: Path) -> None:
    # A file aged EXACTLY max_age_s is not "older than" the threshold → kept.
    # Pins the `> max_age_s` boundary so a `>`→`>=` regression (deleting an
    # in-flight file the server just finished writing) is caught.
    f = tmp_path / "edge.mp4"
    f.write_bytes(b"x")
    now = 1_000_000.0
    os.utime(f, (now - ORPHAN_AGE_S, now - ORPHAN_AGE_S))
    deleted = prune_orphan_files(tmp_path, now_ts=now, max_age_s=ORPHAN_AGE_S)
    assert deleted == 0
    assert f.exists()
