"""Recorder configuration — loads from .env file, then env vars."""

import os
from pathlib import Path

# Load .env file if exists (dev: .env.dev, prod: .env)
_dir = Path(__file__).parent
for _env_file in (".env.dev", ".env"):
    _path = _dir / _env_file
    if _path.exists():
        for line in _path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())
        break

# Server connection
SERVER_URL = os.environ.get("SERVER_URL", "https://your-domain.duckdns.org")
SSE_SECRET = os.environ.get("SSE_SECRET", "your-sse-secret")
TELEGRAM_ID = int(os.environ.get("TELEGRAM_ID", "0"))

# ElevenLabs Scribe transcription
ELEVENLABS_API_KEY = os.environ.get("ELEVENLABS_API_KEY", "")

# Local paths
RECORDINGS_DIR = os.environ.get("RECORDINGS_DIR", "~/recordings")

# PulseAudio device (monitor sink for capturing playback audio)
PARECORD_DEVICE = os.environ.get("PARECORD_DEVICE", "")

# Keep WAV files alongside JSON (for manual listening)
KEEP_WAV = os.environ.get("KEEP_WAV", "").lower() in ("1", "true", "yes")

# Recording limits
MAX_RECORD_SECONDS = 120  # Auto-stop if CALL_END event missed
PARECORD_FORMAT = "s16le"
PARECORD_RATE = 16000  # 16kHz — sufficient for speech
PARECORD_CHANNELS = 1
