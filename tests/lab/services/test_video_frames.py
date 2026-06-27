from pathlib import Path

import pytest

from lab.services.video_frames import FRAME_COUNT, build_ffmpeg_args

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


@pytest.mark.video
@pytest.mark.asyncio
async def test_extract_montage_real_ffmpeg_produces_jpeg() -> None:
    from lab.services.video_frames import extract_montage

    clip = Path(__file__).parent.parent / "fixtures" / "video" / "synthetic.mp4"
    out = await extract_montage(clip)
    try:
        assert out.exists() and out.stat().st_size > 0
        assert out.read_bytes()[:3] == b"\xff\xd8\xff"  # JPEG magic
    finally:
        out.unlink(missing_ok=True)
