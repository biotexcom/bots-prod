# Phase 82b: Webhook Handler Refactoring + Transcriber Retry

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extract CALL_START to separate handler, split `call_end.py` alerting/render into functions (reduce C(13) to A-B), add stamina retry to transcriber.

**Architecture:** Pure refactoring of webhook handlers (no behavior change) + one new feature (retry on transcribe). Each handler file follows the same pattern: receive payload → process → publish → return Response.

**Tech Stack:** FastAPI, redis-py, stamina, structlog

---

## File Structure

| File | Action | Purpose |
|---|---|---|
| `call_bot/api/routes/call_start.py` | Create | `handle_call_start()` — extracted from `__init__.py` lifecycle branch |
| `call_bot/api/routes/__init__.py` | Modify | Remove CALL_START inline logic, dispatch to `handle_call_start()` |
| `call_bot/api/routes/call_end.py` | Modify | Extract `_check_alerts()` and `_render_card_best_effort()` functions |
| `unitalk_recorder/transcriber.py` | Modify | Add `stamina.retry` to `transcribe()` |
| `unitalk_recorder/requirements.txt` | Modify | Add `stamina` |
| `tests/call_bot/api/test_unitalk.py` | Modify | Add test for CALL_START with meta → publish |

---

### Task 1: Extract CALL_START to `call_start.py`

**Files:**
- Create: `call_bot/api/routes/call_start.py`
- Modify: `call_bot/api/routes/__init__.py`
- Modify: `tests/call_bot/api/test_unitalk.py`

- [ ] **Step 1: Write test for CALL_START with meta publishes event**

In `tests/call_bot/api/test_unitalk.py`, add to the `TestLifecycleEvents` class (or create new class):

```python
class TestCallStartPublish:
    def test_call_start_with_meta_returns_200(self) -> None:
        """CALL_START with valid meta publishes event and returns 200."""
        payload = {
            "event": "CALL_START",
            "call": {
                "id": 999,
                "from": "10884",
                "to": ["998901234567"],
                "meta": "42:111222",
                "secondsFullTime": 0,
                "secondsTalk": 0,
                "direction": "OUT",
            },
        }
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
        assert resp.status_code == 200

    def test_call_start_without_meta_returns_200(self) -> None:
        """CALL_START without meta still returns 200 (no publish)."""
        payload = {
            "event": "CALL_START",
            "call": {
                "id": 999,
                "from": "10884",
                "to": ["998901234567"],
                "secondsFullTime": 0,
                "secondsTalk": 0,
                "direction": "OUT",
            },
        }
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
        assert resp.status_code == 200
```

- [ ] **Step 2: Run tests to verify they pass (current code already handles this)**

Run: `pytest tests/call_bot/api/test_unitalk.py::TestCallStartPublish -v`
Expected: 2 PASS (existing code already works)

- [ ] **Step 3: Create `call_start.py`**

```python
"""Unitalk CALL_START webhook handler — call initiated."""

from __future__ import annotations

import structlog
from fastapi import Response
from redis.asyncio import Redis

from call_bot.api.routes.call_events import publish_call_event
from call_bot.api.routes.webhook_utils import parse_meta
from call_bot.models.unitalk import CallEndPayload

logger = structlog.get_logger(__name__)


async def handle_call_start(
    payload: CallEndPayload,
    *,
    redis: Redis,
) -> Response:
    """Process CALL_START event: log lifecycle, publish for recorder."""
    logger.info(
        "webhook_lifecycle",
        webhook_event=payload.event,
        **payload.call.model_dump(by_alias=True),
    )

    if payload.call.meta:
        ids = parse_meta(payload.call.meta)
        if ids:
            contact_id, telegram_id = ids
            await publish_call_event(
                redis,
                event="CALL_START",
                contact_id=contact_id,
                telegram_id=telegram_id,
            )

    return Response(status_code=200)
```

- [ ] **Step 4: Update `__init__.py` — dispatch CALL_START to handler**

Replace the lifecycle branch in `handle_webhook`:

```python
from call_bot.api.routes.call_start import handle_call_start

# In handle_webhook, replace the lifecycle block:
    if payload.event == "CALL_START":
        return await handle_call_start(payload, redis=redis)

    # Other lifecycle events (CALL_TRANSFER, etc.)
    logger.info(
        "webhook_lifecycle",
        webhook_event=payload.event,
        **payload.call.model_dump(by_alias=True),
    )
    return Response(status_code=200)
```

Remove unused imports: `parse_meta`, `publish_call_event` (now only used in `call_start.py`).

- [ ] **Step 5: Run all webhook tests**

Run: `pytest tests/call_bot/api/test_unitalk.py -v`
Expected: All pass (behavior unchanged — refactoring only)

- [ ] **Step 6: Commit**

```bash
git add call_bot/api/routes/call_start.py call_bot/api/routes/__init__.py tests/call_bot/api/test_unitalk.py
git commit -m "refactor(phase82b): extract CALL_START to call_start.py"
```

---

### Task 2: Split `call_end.py` — extract alert and render functions

**Files:**
- Modify: `call_bot/api/routes/call_end.py`

- [ ] **Step 1: Run radon to verify current complexity**

Run: `radon cc call_bot/api/routes/call_end.py -s`
Expected: `handle_call_end - C (13)`

- [ ] **Step 2: Extract `_check_alerts()` function**

Add above `handle_call_end`:

```python
def _check_alerts(
    state: str,
    cause: int | None,
    contact_id: int,
    telegram_id: int,
) -> None:
    """Log alerts for unusual call outcomes. No business logic — observability only."""
    if cause is not None and (state, cause) not in _KNOWN_COMBOS:
        logger.error(
            "unknown_call_combo",
            state=state,
            cause=cause,
            contact_id=contact_id,
        )

    if state == "NOMONEY":
        logger.error(
            "unitalk_nomoney",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )

    if state == "BUSYOUT":
        logger.warning(
            "unitalk_busyout",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )

    if cause is not None and (state, cause) in {("FAIL", 1), ("FAIL", 41)}:
        logger.warning(
            "dead_number_detected",
            contact_id=contact_id,
            telegram_id=telegram_id,
            unitalk_state=state,
            cause=cause,
        )
```

- [ ] **Step 3: Extract `_render_card_best_effort()` function**

Add above `handle_call_end`:

```python
async def _render_card_best_effort(
    *,
    card_fetcher: CardDataFetcher,
    bot: Bot,
    session: RedisTraineeSession,
    telegram_id: int,
    contact_id: int,
    webapp_url: str,
) -> None:
    """Render card after webhook — best-effort, never breaks webhook response."""
    try:
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        _lang_var.set(data.call_state.lang)
        await render_card(
            bot,
            telegram_id,
            data,
            session,
            webapp_url=webapp_url,
        )
    except* ContactNotFoundError:
        logger.warning(
            "webhook_contact_not_found",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
    except* Exception:
        logger.exception(
            "webhook_render_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
```

Note: added `contact_id` to `webhook_render_failed` log (PR review finding).

- [ ] **Step 4: Simplify `handle_call_end` to use extracted functions**

Replace inline alert block (lines ~118-151) with:
```python
    _check_alerts(payload.call.state, cause, contact_id, telegram_id)
```

Replace inline render block (lines ~153-172) with:
```python
    await _render_card_best_effort(
        card_fetcher=card_fetcher,
        bot=bot,
        session=session,
        telegram_id=telegram_id,
        contact_id=contact_id,
        webapp_url=settings.call.webapp_url,
    )
```

- [ ] **Step 5: Run radon to verify complexity reduction**

Run: `radon cc call_bot/api/routes/call_end.py -s`
Expected: `handle_call_end` drops from C(13) to A-B range, `_check_alerts` and `_render_card_best_effort` each A-B.

- [ ] **Step 6: Run all webhook tests**

Run: `pytest tests/call_bot/api/test_unitalk.py -v`
Expected: All pass (behavior unchanged — refactoring only)

- [ ] **Step 7: Commit**

```bash
git add call_bot/api/routes/call_end.py
git commit -m "refactor(phase82b): extract _check_alerts + _render_card_best_effort from call_end"
```

---

### Task 3: Add stamina retry to transcriber

**Files:**
- Modify: `unitalk_recorder/transcriber.py`
- Modify: `unitalk_recorder/requirements.txt`

- [ ] **Step 1: Add stamina to requirements.txt**

```
httpx>=0.27
httpx-sse>=0.4
elevenlabs>=1.0
stamina>=24.2
```

- [ ] **Step 2: Add `@stamina.retry` to `transcribe()`**

```python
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
```

- [ ] **Step 3: Commit**

```bash
git add unitalk_recorder/transcriber.py unitalk_recorder/requirements.txt
git commit -m "feat(phase82b): add stamina retry to transcriber (3 attempts, 60s timeout)"
```

---

### Task 4: Update rules + docs

**Files:**
- Modify: `.claude/rules/project-structure.md`

- [ ] **Step 1: Add `call_start.py` to project-structure.md**

After `call_events.py` line:
```
      call_start.py            # handle_call_start() — CALL_START: log lifecycle, publish for recorder
```

- [ ] **Step 2: Run full test suite**

Run: `pytest tests/call_bot/ tests/libs/ -q`
Expected: All pass

- [ ] **Step 3: Commit**

```bash
git add .claude/rules/project-structure.md
git commit -m "docs(phase82b): add call_start.py to project structure"
```

---

## Post-work sequence

After all tasks:
1. `/lint` — ruff + mypy + PyCharm diagnostics
2. `/test-quality` — manual mutation analysis
3. `/audit` — complexity (verify C→A-B), dead code, security
4. `/pr-review-toolkit:review-pr` — multi-agent diff review
5. `/commit` — final commit
6. `/progress` — update PROGRESS.md
