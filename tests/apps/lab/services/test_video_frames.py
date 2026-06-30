from pathlib import Path

import pytest

from apps.lab.services.video_frames import FRAME_COUNT, build_ffmpeg_args

assert FRAME_COUNT == 6  # default — owner-tunable, probed at acceptance


def test_build_ffmpeg_args_is_injection_safe_arg_list() -> None:
    args = build_ffmpeg_args(Path("/data/clip.mp4"), Path("/tmp/m.jpg"))
    assert args[0] == "ffmpeg"
    assert "/data/clip.mp4" in args  # -i input present
    assert args[-1] == "/tmp/m.jpg"  # output last
    assert "-frames:v" in args and "1" in args
    assert any("tile=3x2" in a for a in args)  # 6 frames → 3x2 grid
    assert any("mpdecimate" in a for a in args)
    assert all(";" not in a and "&" not in a for a in args)  # no shell metachars


def test_build_ffmpeg_args_respects_frame_count() -> None:
    args = build_ffmpeg_args(Path("/in.mp4"), Path("/out.jpg"), frames=4)
    assert any("tile=2x2" in a for a in args)


class _FakeProc:
    """Stand-in for the ffmpeg subprocess so the three error branches of
    extract_montage are covered WITHOUT a real ffmpeg (the happy path is the
    opt-in @pytest.mark.video test)."""

    def __init__(
        self, *, returncode: int = 0, stderr: bytes = b"", raise_timeout: bool = False
    ) -> None:
        self.returncode = returncode
        self._stderr = stderr
        self._raise_timeout = raise_timeout
        self.killed = False

    async def communicate(self) -> tuple[bytes, bytes]:
        if self._raise_timeout:
            raise TimeoutError  # propagates out of the asyncio.timeout context
        return b"", self._stderr

    def kill(self) -> None:
        self.killed = True

    async def wait(self) -> int:
        return self.returncode


def _patch_proc(monkeypatch: pytest.MonkeyPatch, proc: _FakeProc) -> None:
    async def _fake_exec(*_args: object, **_kw: object) -> _FakeProc:
        return proc

    monkeypatch.setattr("asyncio.create_subprocess_exec", _fake_exec)


@pytest.mark.asyncio
async def test_extract_montage_timeout_kills_and_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from apps.lab.services.video_frames import VideoExtractError, extract_montage

    proc = _FakeProc(raise_timeout=True)
    _patch_proc(monkeypatch, proc)
    with pytest.raises(VideoExtractError, match="timed out"):
        await extract_montage(Path("/data/clip.mp4"))
    assert proc.killed is True  # the hung subprocess was reaped


@pytest.mark.asyncio
async def test_extract_montage_nonzero_exit_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from apps.lab.services.video_frames import VideoExtractError, extract_montage

    _patch_proc(monkeypatch, _FakeProc(returncode=1, stderr=b"boom"))
    with pytest.raises(VideoExtractError, match="exit 1"):
        await extract_montage(Path("/data/clip.mp4"))


@pytest.mark.asyncio
async def test_extract_montage_empty_output_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # returncode 0 but the mock never writes the montage → the no-output guard.
    from apps.lab.services.video_frames import VideoExtractError, extract_montage

    _patch_proc(monkeypatch, _FakeProc(returncode=0))
    with pytest.raises(VideoExtractError, match="no montage"):
        await extract_montage(Path("/data/clip.mp4"))


@pytest.mark.video
@pytest.mark.asyncio
async def test_extract_montage_real_ffmpeg_produces_jpeg() -> None:
    from apps.lab.services.video_frames import extract_montage

    clip = Path(__file__).parent.parent / "fixtures" / "video" / "synthetic.mp4"
    out = await extract_montage(clip)
    try:
        assert out.exists() and out.stat().st_size > 0
        assert out.read_bytes()[:3] == b"\xff\xd8\xff"  # JPEG magic
    finally:
        out.unlink(missing_ok=True)
