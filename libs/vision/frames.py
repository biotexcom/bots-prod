"""ffmpeg frame-extraction for video УЗИ intake (design §1.2, LAB2b).

Tier-A only: turn a video into ONE contact-sheet montage so the existing
photo pipeline (read_file → operator → slotting) can answer «is this an
ultrasound?» with a single Claude vision read. Sampling is UNIFORM mpdecimate +
a ≥1 s cadence (ultrasound is a continuous sweep — neighbouring frames are
dupes; scene-detection would be wrong). NO measuring/reading findings.

`build_ffmpeg_args` is pure (unit-tested). `extract_montage` spawns ffmpeg OFF
the event loop via create_subprocess_exec + asyncio.timeout — never blocks, never
a shell string. Failure raises VideoExtractError → the intake catch-all parks the
file for retry.
"""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path
from uuid import uuid4

FRAME_COUNT = 6  # owner-tunable; confirmed by probing real УЗИ clips at acceptance
# Per-frame WIDTH cap (px). The scale filter bounds width only; height follows
# the source aspect ratio (-2). For the usual landscape УЗИ capture this is the
# long edge; a portrait clip's height is left unbounded by design (rare).
MAX_FRAME_WIDTH = 1024  # Claude vision; speckle + probe UI stay legible
FFMPEG_TIMEOUT_S = 60

# frame count → (cols, rows) tile grid (kept square-ish, cols ≥ rows)
_TILE: dict[int, tuple[int, int]] = {4: (2, 2), 6: (3, 2), 8: (4, 2), 9: (3, 3)}


class VideoExtractError(Exception):
    """ffmpeg failed (timeout / non-zero exit / empty output). Parked for retry."""


def _tile_dims(frames: int) -> tuple[int, int]:
    return _TILE.get(frames, (3, 2))


def build_ffmpeg_args(
    in_path: Path,
    out_path: Path,
    *,
    frames: int = FRAME_COUNT,
    max_width: int = MAX_FRAME_WIDTH,
) -> list[str]:
    """The injection-safe ffmpeg arg list for ONE montage JPEG. Pure.

    Filtergraph (tuned in Execute against a real clip):
    mpdecimate drops near-duplicate frames; the select keeps frames ≥1 s apart
    after dedup; scale caps the per-frame width (height follows aspect, -2); tile
    lays them on a grid; -frames:v 1 emits exactly one montage image.
    """
    cols, rows = _tile_dims(frames)
    vf = (
        "mpdecimate,"
        "select='isnan(prev_selected_t)+gte(t-prev_selected_t\\,1)',"
        f"scale='min({max_width}\\,iw)':-2,"
        f"tile={cols}x{rows}"
    )
    return [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(in_path),
        "-vf",
        vf,
        "-frames:v",
        "1",
        "-q:v",
        "2",
        str(out_path),
    ]


async def extract_montage(
    in_path: Path,
    *,
    frames: int = FRAME_COUNT,
    timeout_s: int = FFMPEG_TIMEOUT_S,
) -> Path:
    """Run ffmpeg off the loop → ONE montage JPEG in /tmp. Raise VideoExtractError
    on any failure. The caller deletes the returned scratch file."""
    out_path = Path(tempfile.gettempdir()) / f"lab_montage_{uuid4().hex}.jpg"
    args = build_ffmpeg_args(in_path, out_path, frames=frames)
    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        async with asyncio.timeout(timeout_s):
            _, stderr = await proc.communicate()
    except TimeoutError as exc:
        proc.kill()
        await proc.wait()
        raise VideoExtractError("ffmpeg timed out") from exc
    if proc.returncode != 0:
        detail = stderr.decode("utf-8", "replace")[:500]
        raise VideoExtractError(f"ffmpeg exit {proc.returncode}: {detail}")
    if not out_path.exists() or out_path.stat().st_size == 0:
        raise VideoExtractError("ffmpeg produced no montage")
    return out_path
