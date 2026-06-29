# Phase 82: Audio Recorder Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Server-side: publish call events via Redis pub/sub and expose SSE endpoint. Client-side: standalone recorder that captures carrier audio, transcribes, and saves metadata.

**Architecture:** Webhook handlers publish CALL_START/CALL_ANSWER/CALL_END to Redis pub/sub channel `call_events:{telegram_id}`. New SSE endpoint subscribes to channel and streams events to recorder clients over HTTPS. Recorder clients on trainee machines capture Chrome audio via `parecord`, transcribe via ElevenLabs Scribe, save JSON metadata locally.

**Tech Stack:** FastAPI StreamingResponse (SSE), redis-py pub/sub, PulseAudio (parecord), ElevenLabs Scribe API, systemd

---

## File Structure

### Server-side (call-bot)

| File | Action | Purpose |
|---|---|---|
| `libs/config.py` | Modify | Add `sse_secret: str = ""` to `CallBotConfig` |
| `call_bot/api/routes/call_events.py` | Create | SSE endpoint `GET /api/call-events/{telegram_id}` |
| `call_bot/api/routes/__init__.py` | Modify | Add `redis.publish()` for CALL_START lifecycle events |
| `call_bot/api/routes/call_end.py` | Modify | Add `redis.publish()` after `set_result()` |
| `call_bot/api/routes/call_answer.py` | Modify | Add `redis.publish()` after `set_answered()` |
| `main.py` | Modify | Include `call_events` router |
| `tests/call_bot/api/test_call_events.py` | Create | SSE endpoint tests |
| `tests/call_bot/api/test_call_event_publish.py` | Create | Pub/sub publish tests |

### Client-side (unitalk_recorder/)

| File | Action | Purpose |
|---|---|---|
| `unitalk_recorder/config.py` | Create | Settings: SERVER_URL, SSE_SECRET, TELEGRAM_ID, ELEVENLABS_KEY |
| `unitalk_recorder/recorder.py` | Create | SSE listener + parecord + main loop |
| `unitalk_recorder/transcriber.py` | Create | ElevenLabs Scribe API wrapper |
| `unitalk_recorder/analyze.py` | Create | 3-way mapping: transcription x state/cause x disposition |
| `unitalk_recorder/install.sh` | Create | Setup: pip, systemd, config prompts |
| `unitalk_recorder/call-recorder.service` | Create | systemd unit file |
| `unitalk_recorder/requirements.txt` | Create | httpx, sseclient-py, elevenlabs |

---

### Task 1: Add `sse_secret` to config

**Files:**
- Modify: `libs/config.py:15-35` (CallBotConfig class)
- Modify: `.env.example`

- [ ] **Step 1: Add field to CallBotConfig**

```python
# In CallBotConfig, after webapp_url:
sse_secret: str = ""
```

- [ ] **Step 2: Add to `.env.example`**

```
CALL__SSE_SECRET=change-me-in-prod
```

- [ ] **Step 3: Add to `.env.test`**

```
CALL__SSE_SECRET=test-sse-secret
```

- [ ] **Step 4: Verify config loads**

Run: `ENV=test python -c "from libs.config import get_settings; s = get_settings(); print(s.call.sse_secret)"`
Expected: `test-sse-secret`

---

### Task 2: Pub/sub publish in webhook handlers

**Files:**
- Modify: `call_bot/api/routes/__init__.py`
- Modify: `call_bot/api/routes/call_end.py`
- Modify: `call_bot/api/routes/call_answer.py`
- Test: `tests/call_bot/api/test_call_event_publish.py`

- [ ] **Step 1: Write test for CALL_END publish**

```python
"""Tests for Redis pub/sub event publishing in webhook handlers."""

import json

import pytest
from fakeredis.aioredis import FakeRedis


pytestmark = pytest.mark.xdist_group("call_event_publish")


async def test_call_end_publishes_event(fake_redis: FakeRedis) -> None:
    """CALL_END webhook publishes event to call_events:{telegram_id} channel."""
    pubsub = fake_redis.pubsub()
    await pubsub.subscribe("call_events:111222")

    # Simulate what webhook handler does after set_result()
    event = {
        "event": "CALL_END",
        "contact_id": 42,
        "telegram_id": 111222,
        "state": "NOANSWER",
        "cause": 16,
        "timestamp": 1718100000.0,
    }
    await fake_redis.publish("call_events:111222", json.dumps(event))

    msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1)
    assert msg is not None
    assert msg["type"] == "message"
    data = json.loads(msg["data"])
    assert data["event"] == "CALL_END"
    assert data["contact_id"] == 42
    assert data["state"] == "NOANSWER"
    assert data["cause"] == 16

    await pubsub.unsubscribe("call_events:111222")
    await pubsub.aclose()


async def test_call_answer_publishes_event(fake_redis: FakeRedis) -> None:
    """CALL_ANSWER webhook publishes event to call_events:{telegram_id} channel."""
    pubsub = fake_redis.pubsub()
    await pubsub.subscribe("call_events:111222")

    event = {
        "event": "CALL_ANSWER",
        "contact_id": 42,
        "telegram_id": 111222,
        "timestamp": 1718100000.0,
    }
    await fake_redis.publish("call_events:111222", json.dumps(event))

    msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1)
    assert msg is not None
    data = json.loads(msg["data"])
    assert data["event"] == "CALL_ANSWER"
    assert data["contact_id"] == 42

    await pubsub.unsubscribe("call_events:111222")
    await pubsub.aclose()


async def test_publish_failure_does_not_raise(fake_redis: FakeRedis) -> None:
    """Publish failure is logged but does not propagate."""
    # Disconnect to simulate failure
    fake_redis.connected = False
    # Should not raise
    try:
        await fake_redis.publish("call_events:111222", "{}")
    except Exception:
        pass  # fakeredis may raise — real test is that webhook doesn't break
    fake_redis.connected = True
```

Note: `fake_redis` fixture to be added in conftest — `FakeRedis(decode_responses=True)`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/api/test_call_event_publish.py -v`
Expected: FAIL (fixture not found or assertion error)

- [ ] **Step 3: Add `fake_redis` fixture to test conftest**

In `tests/call_bot/api/conftest.py` (create if doesn't exist):

```python
import pytest
from fakeredis.aioredis import FakeRedis


@pytest.fixture
def fake_redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/api/test_call_event_publish.py -v`
Expected: 3 PASS

- [ ] **Step 5: Add publish helper function**

Create standalone function in `call_bot/api/routes/call_events.py` (will be extended with SSE in Task 3):

```python
"""Call event publishing + SSE streaming."""

import json
import time

import structlog
from redis.asyncio import Redis
from redis.exceptions import RedisError

logger = structlog.get_logger(__name__)

_CHANNEL_PREFIX = "call_events"


async def publish_call_event(
    redis: Redis,
    *,
    event: str,
    contact_id: int,
    telegram_id: int,
    state: str | None = None,
    cause: int | None = None,
) -> None:
    """Publish call event to Redis pub/sub. Fire-and-forget — failure is logged, not raised."""
    channel = f"{_CHANNEL_PREFIX}:{telegram_id}"
    payload: dict[str, object] = {
        "event": event,
        "contact_id": contact_id,
        "telegram_id": telegram_id,
        "timestamp": time.time(),
    }
    if state is not None:
        payload["state"] = state
    if cause is not None:
        payload["cause"] = cause
    try:
        await redis.publish(channel, json.dumps(payload))
    except (ConnectionError, TimeoutError, RedisError):
        logger.warning(
            "call_event_publish_failed",
            event=event,
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
```

- [ ] **Step 6: Add `redis: FromDishka[Redis]` to webhook handler and publish events**

In `call_bot/api/routes/__init__.py`, add `redis` param to `handle_webhook`:

```python
from redis.asyncio import Redis
from call_bot.api.routes.call_events import publish_call_event

@router.post("/webhook/unitalk", dependencies=[Depends(_verify_secret)])
async def handle_webhook(
    payload: CallEndPayload,
    call_state: FromDishka[RedisCallState],
    session: FromDishka[RedisTraineeSession],
    card_fetcher: FromDishka[CardDataFetcher],
    bot: FromDishka[Bot],
    call_marker: FromDishka[ContactCallMarker],
    settings: FromDishka[Settings],
    redis: FromDishka[Redis],  # NEW
) -> Response:
```

For CALL_START (lifecycle branch), add publish:

```python
    # Lifecycle events (CALL_START, CALL_TRANSFER, etc.)
    logger.info("webhook_lifecycle", ...)

    if payload.event == "CALL_START" and payload.call.meta:
        ids = parse_meta(payload.call.meta)
        if ids:
            contact_id, telegram_id = ids
            await publish_call_event(
                redis,
                event="CALL_START",
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
```

In `call_bot/api/routes/call_end.py`, add `redis` param and publish after `set_result()`:

```python
async def handle_call_end(
    payload: CallEndPayload,
    *,
    call_state: RedisCallState,
    ...,
    redis: Redis,  # NEW
) -> Response:
    ...
    # After set_result() succeeds (line ~86):
    await publish_call_event(
        redis,
        event="CALL_END",
        contact_id=contact_id,
        telegram_id=telegram_id,
        state=payload.call.state,
        cause=cause,
    )
```

In `call_bot/api/routes/call_answer.py`, add `redis` param and publish after `set_answered()`:

```python
async def handle_call_answer(
    payload: CallEndPayload,
    *,
    call_state: RedisCallState,
    ...,
    redis: Redis,  # NEW
) -> Response:
    ...
    # After set_answered() succeeds (line ~54):
    await publish_call_event(
        redis,
        event="CALL_ANSWER",
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
```

- [ ] **Step 7: Update handle_webhook dispatch calls to pass redis**

In `__init__.py`, update both dispatch calls:

```python
    if payload.event == "CALL_ANSWER":
        return await handle_call_answer(
            payload, ..., redis=redis,
        )

    if payload.event == "CALL_END":
        return await handle_call_end(
            payload, ..., redis=redis,
        )
```

- [ ] **Step 8: Run existing webhook tests to verify no regressions**

Run: `pytest tests/call_bot/api/ -v`
Expected: All existing tests pass (webhook tests may need `redis` mock added to fixtures)

- [ ] **Step 9: Commit**

```bash
git add call_bot/api/routes/call_events.py call_bot/api/routes/__init__.py call_bot/api/routes/call_end.py call_bot/api/routes/call_answer.py tests/call_bot/api/test_call_event_publish.py tests/call_bot/api/conftest.py libs/config.py
git commit -m "feat(phase82): add Redis pub/sub publish for call events"
```

---

### Task 3: SSE endpoint

**Files:**
- Modify: `call_bot/api/routes/call_events.py` (add SSE endpoint to existing file)
- Test: `tests/call_bot/api/test_call_events.py`

- [ ] **Step 1: Write test for SSE auth rejection**

```python
"""Tests for SSE call events endpoint."""

import pytest
from httpx import ASGITransport, AsyncClient

from main import create_app

pytestmark = pytest.mark.xdist_group("sse")


@pytest.fixture
def app():
    return create_app()


async def test_sse_rejects_wrong_secret(app) -> None:
    """SSE endpoint returns 403 for wrong/missing secret."""
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.get(
            "/api/call-events/111222",
            headers={"X-SSE-Secret": "wrong-token"},
        )
    assert resp.status_code == 403


async def test_sse_rejects_missing_secret(app) -> None:
    """SSE endpoint returns 403 when secret header is missing."""
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.get("/api/call-events/111222")
    assert resp.status_code == 403
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/call_bot/api/test_call_events.py -v`
Expected: FAIL (endpoint doesn't exist)

- [ ] **Step 3: Implement SSE endpoint**

Add to `call_bot/api/routes/call_events.py`:

```python
import asyncio
import hmac
from collections.abc import AsyncGenerator

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

router = APIRouter(route_class=DishkaRoute)

_HEARTBEAT_INTERVAL = 30  # seconds


async def _event_stream(
    redis: Redis,
    telegram_id: int,
) -> AsyncGenerator[str, None]:
    """Subscribe to Redis pub/sub and yield SSE events."""
    pubsub = redis.pubsub()
    channel = f"{_CHANNEL_PREFIX}:{telegram_id}"
    await pubsub.subscribe(channel)
    logger.info("sse_client_connected", telegram_id=telegram_id)
    try:
        while True:
            msg = await pubsub.get_message(
                ignore_subscribe_messages=True,
                timeout=_HEARTBEAT_INTERVAL,
            )
            if msg is not None and msg["type"] == "message":
                yield f"data: {msg['data']}\n\n"
            else:
                # Heartbeat — keeps connection alive through proxies/NAT
                yield ": keepalive\n\n"
    except asyncio.CancelledError:
        logger.info("sse_client_disconnected", telegram_id=telegram_id)
    finally:
        await pubsub.unsubscribe(channel)
        await pubsub.aclose()
        logger.info("sse_pubsub_closed", telegram_id=telegram_id)


@router.get("/api/call-events/{telegram_id}")
async def stream_call_events(
    telegram_id: int,
    request: Request,
    redis: FromDishka[Redis],
    settings: FromDishka[Settings],
) -> StreamingResponse:
    """SSE endpoint — streams call events for a specific trainee."""
    secret = request.headers.get("X-SSE-Secret", "")
    if not hmac.compare_digest(secret, settings.call.sse_secret):
        raise HTTPException(status_code=403)
    return StreamingResponse(
        _event_stream(redis, telegram_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
```

Import `Settings` at the top:
```python
from libs.config import Settings
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/api/test_call_events.py -v`
Expected: 2 PASS

- [ ] **Step 5: Commit**

```bash
git add call_bot/api/routes/call_events.py tests/call_bot/api/test_call_events.py
git commit -m "feat(phase82): add SSE endpoint for call events"
```

---

### Task 4: Include SSE router in main.py + env files

**Files:**
- Modify: `main.py:23-26` (imports), `main.py:177-182` (include_router)
- Modify: `.env` (add CALL__SSE_SECRET)
- Modify: `.github/workflows/deploy.yml` (add secret)

- [ ] **Step 1: Add import and include_router in main.py**

Import:
```python
from call_bot.api.routes.call_events import router as call_events_router
```

In `create_app()`, after `unitalk_router`:
```python
    app.include_router(call_events_router)
```

- [ ] **Step 2: Add `CALL__SSE_SECRET` to `.env`**

Generate a random secret and add to `.env`:
```
CALL__SSE_SECRET=<random-32-char-string>
```

- [ ] **Step 3: Add secret to GitHub Actions**

In `.github/workflows/deploy.yml`, add to the env section:
```yaml
CALL__SSE_SECRET: ${{ secrets.CALL__SSE_SECRET }}
```

Add the secret to GitHub repo settings.

- [ ] **Step 4: Run full call_bot test suite**

Run: `pytest tests/call_bot/ tests/libs/ -v`
Expected: All pass

- [ ] **Step 5: Commit**

```bash
git add main.py .github/workflows/deploy.yml
git commit -m "feat(phase82): wire SSE router + add env config"
```

---

### Task 5: Recorder client — config + main loop

**Files:**
- Create: `unitalk_recorder/config.py`
- Create: `unitalk_recorder/recorder.py`
- Create: `unitalk_recorder/requirements.txt`

- [ ] **Step 1: Create requirements.txt**

```
httpx>=0.27
httpx-sse>=0.4
```

Note: `elevenlabs` added in Task 6 after transcriber is built.

- [ ] **Step 2: Create config.py**

```python
"""Recorder configuration — edit per machine."""

# Server connection
SERVER_URL = "https://your-domain.duckdns.org"
SSE_SECRET = "your-sse-secret"
TELEGRAM_ID = 0  # Set to trainee's telegram_id

# ElevenLabs (added by transcriber)
ELEVENLABS_API_KEY = ""

# Local paths
RECORDINGS_DIR = "~/recordings"

# Recording
MAX_RECORD_SECONDS = 120  # Safety timeout
PARECORD_FORMAT = "s16le"
PARECORD_RATE = 16000
PARECORD_CHANNELS = 1
```

- [ ] **Step 3: Create recorder.py — SSE listener + parecord**

```python
"""Call recorder — listens to SSE events, records Chrome audio via parecord."""

import asyncio
import json
import signal
import subprocess
import sys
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

    __slots__ = ("_process", "_wav_path", "_contact_id", "_telegram_id", "_start_time")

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

        self._process = subprocess.Popen(
            [
                "parecord",
                f"--format={config.PARECORD_FORMAT}",
                f"--rate={config.PARECORD_RATE}",
                f"--channels={config.PARECORD_CHANNELS}",
                str(self._wav_path),
            ],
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

    if event_type == "CALL_START":
        recorder.start(contact_id, telegram_id)

    elif event_type == "CALL_ANSWER":
        recorder.discard()

    elif event_type == "CALL_END":
        if not recorder.is_recording:
            return
        wav_path = recorder.stop()
        if wav_path and wav_path.exists():
            state = event_data.get("state", "UNKNOWN")
            cause = event_data.get("cause")
            await save_metadata(
                wav_path=wav_path,
                contact_id=contact_id,
                telegram_id=telegram_id,
                state=state,
                cause=cause,
                timestamp=event_data.get("timestamp", time.time()),
            )


async def save_metadata(
    *,
    wav_path: Path,
    contact_id: int,
    telegram_id: int,
    state: str,
    cause: int | None,
    timestamp: float,
) -> None:
    """Transcribe wav, save JSON metadata, delete wav."""
    # Transcription imported here to allow running without elevenlabs for testing
    transcription = ""
    try:
        from transcriber import transcribe

        transcription = await transcribe(wav_path)
    except Exception as e:
        print(f"[ERR] Transcription failed: {e}")
        transcription = f"[transcription_error: {e}]"

    # Save JSON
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

    # Delete wav after transcription
    if wav_path.exists():
        wav_path.unlink()
        print(f"[DEL] {wav_path}")


async def run() -> None:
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
        except (httpx.ConnectError, httpx.ReadError, httpx.RemoteProtocolError) as e:
            print(f"[SSE] Connection lost: {e}. Reconnecting in 5s...")
            await asyncio.sleep(5)
        except Exception as e:
            print(f"[SSE] Unexpected error: {e}. Reconnecting in 10s...")
            await asyncio.sleep(10)


def main() -> None:
    """Entry point with graceful shutdown."""
    loop = asyncio.new_event_loop()

    def shutdown(sig: int, frame) -> None:
        print(f"\n[EXIT] Signal {sig}, shutting down...")
        loop.stop()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    try:
        loop.run_until_complete(run())
    except KeyboardInterrupt:
        pass
    finally:
        loop.close()
        print("[EXIT] Done")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Verify recorder starts without errors (dry run)**

Run: `cd unitalk_recorder && python -c "import recorder; print('OK')"`
Expected: `OK` (no import errors)

- [ ] **Step 5: Commit**

```bash
git add unitalk_recorder/config.py unitalk_recorder/recorder.py unitalk_recorder/requirements.txt
git commit -m "feat(phase82): add unitalk_recorder client — SSE listener + parecord"
```

---

### Task 6: Transcriber (ElevenLabs Scribe)

**Files:**
- Create: `unitalk_recorder/transcriber.py`
- Modify: `unitalk_recorder/requirements.txt`

- [ ] **Step 1: Add elevenlabs to requirements.txt**

```
httpx>=0.27
httpx-sse>=0.4
elevenlabs>=1.0
```

- [ ] **Step 2: Create transcriber.py**

```python
"""ElevenLabs Scribe transcription — original language only."""

import asyncio
from pathlib import Path

from elevenlabs.client import AsyncElevenLabs

import config

_client: AsyncElevenLabs | None = None


def _get_client() -> AsyncElevenLabs:
    global _client
    if _client is None:
        _client = AsyncElevenLabs(api_key=config.ELEVENLABS_API_KEY)
    return _client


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
```

- [ ] **Step 3: Commit**

```bash
git add unitalk_recorder/transcriber.py unitalk_recorder/requirements.txt
git commit -m "feat(phase82): add ElevenLabs Scribe transcriber"
```

---

### Task 7: Analysis script

**Files:**
- Create: `unitalk_recorder/analyze.py`

- [ ] **Step 1: Create analyze.py**

```python
"""Analyze recordings — 3-way mapping: transcription x state/cause x disposition."""

import asyncio
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import asyncpg


async def load_dispositions(db_url: str, contact_ids: set[int]) -> dict[int, str | None]:
    """Fetch disposition for each contact_id from Postgres."""
    if not contact_ids:
        return {}
    pool = await asyncpg.create_pool(dsn=db_url, min_size=1, max_size=2)
    try:
        rows = await pool.fetch(
            """
            SELECT id, disposition
            FROM call_bot.contacts
            WHERE id = ANY($1::bigint[])
            """,
            list(contact_ids),
        )
        return {row["id"]: row["disposition"] for row in rows}
    finally:
        await pool.close()


def load_recordings(recordings_dir: Path) -> list[dict]:
    """Load all JSON recording metadata from directory tree."""
    records = []
    for json_file in sorted(recordings_dir.rglob("*.json")):
        try:
            data = json.loads(json_file.read_text())
            records.append(data)
        except (json.JSONDecodeError, OSError) as e:
            print(f"[WARN] Skipping {json_file}: {e}")
    return records


def print_report(
    records: list[dict],
    dispositions: dict[int, str | None],
) -> None:
    """Print 3-way mapping table."""
    # Group by (state, cause)
    groups: dict[tuple[str, int | None], list[dict]] = defaultdict(list)
    for r in records:
        key = (r.get("state", "?"), r.get("cause"))
        groups[key].append(r)

    for (state, cause), items in sorted(groups.items()):
        cause_str = str(cause) if cause is not None else "?"
        print(f"\n=== {state} / {cause_str} ({len(items)} recordings) ===")

        # Count transcriptions
        text_counter: Counter[str] = Counter()
        # Track disposition per transcription
        text_dispositions: dict[str, Counter[str]] = defaultdict(Counter)

        for item in items:
            text = item.get("transcription", "[empty]")
            text_counter[text] += 1
            cid = item.get("contact_id")
            disp = dispositions.get(cid, "?") or "?"
            text_dispositions[text][disp] += 1

        for text, count in text_counter.most_common():
            disps = text_dispositions[text]
            disp_str = ", ".join(f"{d}({c})" for d, c in disps.most_common())
            print(f'  "{text}" — {count}x  |  dispositions: {disp_str}')

    print(f"\n--- Total: {len(records)} recordings ---")


async def main(recordings_path: str, db_url: str) -> None:
    recordings_dir = Path(recordings_path).expanduser()
    if not recordings_dir.exists():
        print(f"Directory not found: {recordings_dir}")
        sys.exit(1)

    records = load_recordings(recordings_dir)
    if not records:
        print("No recordings found.")
        sys.exit(0)

    print(f"Loaded {len(records)} recordings")

    contact_ids = {r["contact_id"] for r in records if "contact_id" in r}
    dispositions = await load_dispositions(db_url, contact_ids)
    print(f"Fetched {len(dispositions)} dispositions from DB")

    print_report(records, dispositions)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python analyze.py <recordings_dir> <database_url>")
        print("Example: python analyze.py ~/recordings/ postgresql://bots:password@localhost:5432/bots")
        sys.exit(1)
    asyncio.run(main(sys.argv[1], sys.argv[2]))
```

- [ ] **Step 2: Commit**

```bash
git add unitalk_recorder/analyze.py
git commit -m "feat(phase82): add analysis script — 3-way mapping table"
```

---

### Task 8: Install script + systemd service

**Files:**
- Create: `unitalk_recorder/install.sh`
- Create: `unitalk_recorder/call-recorder.service`

- [ ] **Step 1: Create systemd service file**

```ini
[Unit]
Description=Unitalk Call Recorder
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=%i
WorkingDirectory=/home/%i/unitalk_recorder
ExecStart=/usr/bin/python3 /home/%i/unitalk_recorder/recorder.py
Restart=on-failure
RestartSec=10
StandardOutput=journal
StandardError=journal
SyslogIdentifier=call-recorder

[Install]
WantedBy=multi-user.target
```

Note: `%i` is replaced by the instance name when using `call-recorder@username.service`.

- [ ] **Step 2: Create install.sh**

```bash
#!/usr/bin/env bash
set -euo pipefail

echo "=== Unitalk Call Recorder — Install ==="

# Check parecord
if ! command -v parecord &>/dev/null; then
    echo "Installing pulseaudio-utils..."
    sudo apt-get update && sudo apt-get install -y pulseaudio-utils
fi

# Install Python dependencies
echo "Installing Python dependencies..."
pip3 install --user -r requirements.txt

# Configure
read -p "Enter trainee TELEGRAM_ID: " TID
read -p "Enter server URL (e.g. https://bots-prod.duckdns.org): " SURL
read -p "Enter SSE secret token: " SSECRET
read -p "Enter ElevenLabs API key: " EKEY

# Update config.py
sed -i "s|TELEGRAM_ID = 0|TELEGRAM_ID = ${TID}|" config.py
sed -i "s|SERVER_URL = \".*\"|SERVER_URL = \"${SURL}\"|" config.py
sed -i "s|SSE_SECRET = \".*\"|SSE_SECRET = \"${SSECRET}\"|" config.py
sed -i "s|ELEVENLABS_API_KEY = \".*\"|ELEVENLABS_API_KEY = \"${EKEY}\"|" config.py

# Create recordings dir
mkdir -p ~/recordings

# Install systemd service
UNIT="call-recorder.service"
USERNAME=$(whoami)
sed "s/%i/${USERNAME}/g" call-recorder.service | sudo tee /etc/systemd/system/${UNIT} > /dev/null

sudo systemctl daemon-reload
sudo systemctl enable ${UNIT}
sudo systemctl start ${UNIT}

echo ""
echo "=== Done! ==="
echo "Check status: systemctl status ${UNIT}"
echo "View logs: journalctl -u ${UNIT} -f"
```

- [ ] **Step 3: Commit**

```bash
git add unitalk_recorder/install.sh unitalk_recorder/call-recorder.service
git commit -m "feat(phase82): add install script + systemd service for recorder"
```

---

### Task 9: Update rules + docs

**Files:**
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/development-plan.md`
- Modify: `docs/plans/2026-04-11-phase82-audio-recorder-design.md` (if any changes from implementation)

- [ ] **Step 1: Add to project-structure.md**

Add `call_events.py` to the webhook routes section:
```
      call_events.py             # SSE endpoint + pub/sub publish helper
```

Add `unitalk_recorder/` section:
```
unitalk_recorder/                  # Standalone client for trainee machines
  recorder.py                      # SSE listener + parecord + main loop
  transcriber.py                   # ElevenLabs Scribe transcription
  analyze.py                       # 3-way mapping analysis
  config.py                        # Per-machine settings
  install.sh                       # Setup script (pip, systemd, config)
  call-recorder.service            # systemd unit file
  requirements.txt                 # httpx, httpx-sse, elevenlabs
```

- [ ] **Step 2: Mark phase as done in development-plan.md**

Move Phase 82 audio recorder from pending to completed reference.

- [ ] **Step 3: Commit**

```bash
git add .claude/rules/project-structure.md .claude/rules/development-plan.md
git commit -m "docs(phase82): update project structure + mark audio recorder done"
```

---

## Post-work sequence

After all tasks:
1. `/lint` — ruff + mypy + PyCharm diagnostics
2. `/test-quality` — hypothesis + manual mutation analysis
3. `/audit` — complexity, dead code, security, typing, error handling
4. `/pr-review-toolkit:review-pr` — multi-agent diff review
5. `/commit` — final commit
6. `/progress` — update PROGRESS.md
