"""Recorder configuration — edit per machine or via install.sh."""

# Server connection
SERVER_URL = "https://your-domain.duckdns.org"
SSE_SECRET = "your-sse-secret"
TELEGRAM_ID = 0  # Set to trainee's telegram_id

# ElevenLabs Scribe transcription
ELEVENLABS_API_KEY = ""

# Local paths
RECORDINGS_DIR = "~/recordings"

# Recording limits
MAX_RECORD_SECONDS = 120  # Auto-stop if CALL_END event missed
PARECORD_FORMAT = "s16le"
PARECORD_RATE = 16000  # 16kHz — sufficient for speech
PARECORD_CHANNELS = 1
