"""ElevenLabs Scribe transcription — original language only."""

from pathlib import Path

import httpx
import stamina
from elevenlabs.client import AsyncElevenLabs

import config

_client: AsyncElevenLabs | None = None


def _get_client() -> AsyncElevenLabs:
    global _client  # noqa: PLW0603
    if _client is None:
        _client = AsyncElevenLabs(api_key=config.ELEVENLABS_API_KEY)
    return _client


@stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=60,
)
async def transcribe(wav_path: Path) -> str:
    """Transcribe wav file using ElevenLabs Scribe. Returns original text."""
    client = _get_client()

    with open(wav_path, "rb") as f:
        result = await client.speech_to_text.convert(
            file=f,
            model_id="scribe_v1",
            tag_audio_events=False,
            diarize=False,
        )

    text = result.text.strip() if result.text else ""
    if not text:
        return "[silence]"
    return text
