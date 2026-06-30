# Video fixtures (LAB2b)

- `synthetic.mp4` — a tiny ffmpeg-generated clip (`testsrc`, ~2 s, no PII). Drives
  the opt-in `@pytest.mark.video` real-ffmpeg montage test in
  `tests/lab/services/test_video_frames.py`. Regenerate with:
  `ffmpeg -y -f lavfi -i testsrc=duration=2:size=320x240:rate=10 -pix_fmt yuv420p synthetic.mp4`

- `ultrasound_montage.jpg` — **owner-supplied at the acceptance test.** A real УЗИ
  frame montage (or a montage built by `extract_montage` from a real clip) used by
  the opt-in `@pytest.mark.vision` test in `tests/lab/test_video_vision_bank.py`.
  Until it exists that test SKIPS. **No third-party PII** — use the clinic's own
  demo УЗИ or a consented sample; crop any patient name before committing.

Both markers are excluded from the default suite (`-m 'not vision and not video'`),
so neither hits ffmpeg/Opus on a normal run.
