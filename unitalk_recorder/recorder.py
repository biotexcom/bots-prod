"""Call recorder — listens to SSE events, records Chrome audio via parecord."""

import asyncio
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from httpx_sse import aconnect_sse

import config

recordings_dir = Path(config.RECORDINGS_DIR).expanduser()


def _daily_dir() -> Path:
    """Create and return today's recording directory."""
    today = datetime.now(tz=timezone.utc).strftime("%Y-%m-%d")
    d = recordings_dir / today
    d.mkdir(parents=True, exist_ok=True)
    return d


class Recorder:
    """Manages parecord subprocess lifecycle."""

    __slots__ = ("_contact_id", "_process", "_start_time", "_telegram_id", "_wav_path")

    def __init__(self) -> None:
        self._process: subprocess.Popen | None = None
        self._wav_path: Path | None = None
        self._contact_id: int | None = None
        self._telegram_id: int | None = None
        self._start_time: float | None = None

    @property
    def is_recording(self) -> bool:
        return self._process is not None

    def start(self, contact_id: int, telegram_id: int) -> None:
        """Start recording Chrome audio output."""
        if self.is_recording:
            self.stop()

        self._contact_id = contact_id
        self._telegram_id = telegram_id
        self._start_time = time.time()

        ts = int(self._start_time)
        self._wav_path = Path(f"/tmp/call_{contact_id}_{ts}.wav")

        cmd = [
            "parecord",
            f"--format={config.PARECORD_FORMAT}",
            f"--rate={config.PARECORD_RATE}",
            f"--channels={config.PARECORD_CHANNELS}",
        ]
        if config.PARECORD_DEVICE:
            cmd.append(f"--device={config.PARECORD_DEVICE}")
        cmd.append(str(self._wav_path))

        self._process = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print(f"[REC] Started recording contact={contact_id} -> {self._wav_path}")

    def stop(self) -> Path | None:
        """Stop recording and return wav path (or None if not recording)."""
        if self._process is None:
            return None

        self._process.terminate()
        try:
            self._process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()

        path = self._wav_path
        self._process = None
        self._wav_path = None
        print(f"[REC] Stopped recording -> {path}")
        return path

    def discard(self) -> None:
        """Stop recording and delete the wav file (call was answered)."""
        path = self.stop()
        if path and path.exists():
            path.unlink()
            print(f"[REC] Discarded {path} (call answered)")

    def check_timeout(self) -> None:
        """Auto-stop if recording exceeds MAX_RECORD_SECONDS."""
        if self._start_time and time.time() - self._start_time > config.MAX_RECORD_SECONDS:
            print(f"[REC] Timeout — auto-stopping after {config.MAX_RECORD_SECONDS}s")
            path = self.stop()
            if path and path.exists():
                path.unlink()


async def handle_event(event_data: dict, recorder: Recorder) -> None:
    """Process a single SSE event."""
    event_type = event_data.get("event")
    contact_id = event_data.get("contact_id", 0)
    telegram_id = event_data.get("telegram_id", 0)

    if event_type == "CALL_NEW":
        recorder.start(contact_id, telegram_id)

    elif event_type == "CALL_ANSWER":
        recorder.discard()

    elif event_type == "CALL_END":
        if not recorder.is_recording:
            return
        # Wait for carrier auto-reply to finish playing
        await asyncio.sleep(3)
        wav_path = recorder.stop()
        if wav_path and wav_path.exists():
            state = event_data.get("state", "UNKNOWN")
            cause = event_data.get("cause")
            await _save_metadata(
                wav_path=wav_path,
                contact_id=contact_id,
                telegram_id=telegram_id,
                state=state,
                cause=cause,
                timestamp=event_data.get("timestamp", time.time()),
            )


async def _save_metadata(
    *,
    wav_path: Path,
    contact_id: int,
    telegram_id: int,
    state: str,
    cause: int | None,
    timestamp: float,
) -> None:
    """Transcribe wav, save JSON metadata, delete wav."""
    transcription = ""
    try:
        from transcriber import transcribe

        transcription = await transcribe(wav_path)
    except Exception as exc:
        print(f"[ERR] Transcription failed: {exc}")
        transcription = f"[transcription_error: {exc}]"

    cause_str = str(cause) if cause is not None else "none"
    ts = int(timestamp)
    filename = f"call_{contact_id}_{state}_{cause_str}_{ts}.json"
    out_path = _daily_dir() / filename

    metadata = {
        "contact_id": contact_id,
        "telegram_id": telegram_id,
        "state": state,
        "cause": cause,
        "timestamp": timestamp,
        "transcription": transcription,
    }
    out_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2))
    print(f"[SAVE] {out_path}")

    if wav_path.exists():
        if config.KEEP_WAV:
            wav_dest = out_path.with_suffix(".wav")
            wav_path.rename(wav_dest)
            print(f"[WAV] {wav_dest}")
        else:
            wav_path.unlink()
            print(f"[DEL] {wav_path}")


async def _run() -> None:
    """Main loop — connect to SSE, handle events."""
    recorder = Recorder()
    url = f"{config.SERVER_URL}/api/call-events/{config.TELEGRAM_ID}"
    headers = {"X-SSE-Secret": config.SSE_SECRET}

    while True:
        try:
            print(f"[SSE] Connecting to {url}")
            async with httpx.AsyncClient(timeout=None) as client:
                async with aconnect_sse(client, "GET", url, headers=headers) as sse:
                    print("[SSE] Connected")
                    async for event in sse.aiter_sse():
                        recorder.check_timeout()
                        if event.data:
                            try:
                                data = json.loads(event.data)
                                await handle_event(data, recorder)
                            except json.JSONDecodeError:
                                pass
        except (httpx.ConnectError, httpx.ReadError, httpx.RemoteProtocolError) as exc:
            print(f"[SSE] Connection lost: {exc}. Reconnecting in 5s...")
            await asyncio.sleep(5)
        except Exception as exc:
            print(f"[SSE] Unexpected error: {exc}. Reconnecting in 10s...")
            await asyncio.sleep(10)


def main() -> None:
    """Entry point with graceful shutdown."""
    try:
        asyncio.run(_run())
    except KeyboardInterrupt:
        print("\n[EXIT] Done")


if __name__ == "__main__":
    main()
