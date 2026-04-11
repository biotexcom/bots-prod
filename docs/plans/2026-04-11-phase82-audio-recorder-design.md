# Phase 82: Audio Recorder — Carrier Auto-Reply Collection

## Goal
Record what trainees hear from carrier auto-replies (IVR) during unanswered calls. Build a 3-way mapping table: **what trainee hears** → **Unitalk state/cause** → **disposition button pressed**. This table drives Phase 82 Part B (disposition button hints).

## Context
- 6 trainees in one office, Ubuntu machines, Chrome browser (WebRTC SIP)
- ~200 calls/day, ~142 unanswered (recorded)
- Unitalk webhook delivers CALL_START, CALL_ANSWER, CALL_END events
- NOANSWER/cause=16 is 65% of all calls — same state/cause for different carrier messages ("абонент недоступен", гудки, "номер не зарегистрирован"). Only the trainee can tell by listening
- Server: AWS t3.micro, Docker (postgres, redis, api, caddy). Redis in internal bridge network — not accessible from trainee machines

## Architecture: SSE Event Delivery
Redis pub/sub can't reach trainee machines (internal Docker network). Solution: SSE (Server-Sent Events) endpoint bridges Redis pub/sub to HTTP.
```
Unitalk API
    │ webhook
    ▼
FastAPI (AWS)
    │
    ├─► Redis pub/sub (Docker internal)
    │       │
    │       ▼
    │   SSE endpoint ──── HTTPS ────► Recorder client (trainee machine)
    │                                     │
    │                                     ├─► parecord (audio capture)
    │                                     ├─► ElevenLabs Scribe (transcription)
    │                                     └─► JSON metadata (saved locally)
    │
    └─► existing logic (RedisCallState, render card...)
```

## Server-Side Changes (call-bot)

### 1. Redis pub/sub publish
Webhook handlers publish events after processing:

| Webhook event | When to publish | Message payload |
|---|---|---|
| CALL_START | After lifecycle logging (`__init__.py`) | `{event, contact_id, telegram_id, timestamp}` |
| CALL_ANSWER | After `set_answered()` (`call_answer.py`) | `{event, contact_id, telegram_id, timestamp}` |
| CALL_END | After `set_result()` (`call_end.py`) | `{event, contact_id, telegram_id, state, cause, timestamp}` |

Channel: `call_events:{telegram_id}` — per-trainee isolation.
Publish is fire-and-forget — failure does not break webhook processing.

### 2. SSE endpoint
New file: `call_bot/api/routes/call_events.py`
- `GET /api/call-events/{telegram_id}` — FastAPI `StreamingResponse`, `media_type="text/event-stream"`
- Auth: `X-SSE-Secret` header, `hmac.compare_digest` against `settings.call.sse_secret`
- Subscribes to Redis pub/sub channel `call_events:{telegram_id}`
- Forwards JSON events to client
- Heartbeat: `: keepalive\n\n` every 30 seconds (prevents Caddy/NAT timeout)

### 3. Config
New field in `CallBotConfig` (`libs/config.py`):
```python
sse_secret: str = ""
```
Env vars: `CALL__SSE_SECRET` in `.env`, `.env.test`, GitHub Secrets.

### 4. New/changed files (server)

| File | Change |
|---|---|
| `call_bot/api/routes/call_events.py` | **New** — SSE endpoint |
| `call_bot/api/routes/__init__.py` | Add `redis.publish()` for CALL_START |
| `call_bot/api/routes/call_end.py` | Add `redis.publish()` after `set_result()` |
| `call_bot/api/routes/call_answer.py` | Add `redis.publish()` after `set_answered()` |
| `libs/config.py` | Add `sse_secret` to `CallBotConfig` |
| `main.py` | Include `call_events` router |
| `.env` / `.env.test` | Add `CALL__SSE_SECRET` |
| `.github/workflows/deploy.yml` | Add `CALL__SSE_SECRET` to secrets |

## Client-Side (unitalk_recorder/)

### Recording flow
```
CALL_START → start parecord (record monitor sink → /tmp/call_{contact_id}_{timestamp}.wav)
     │
     ├── CALL_ANSWER → stop parecord, delete wav (contact answered — not IVR)
     │
     └── CALL_END (no prior ANSWER) → stop parecord → transcribe → save JSON → delete wav
```

### parecord
```bash
parecord --format=s16le --rate=16000 --channels=1 /tmp/call_{contact_id}_{timestamp}.wav
```
- `--rate=16000` — sufficient for speech, 2.7x smaller than 44100
- Captures monitor sink = Chrome audio output only (NOT microphone)
- Launched as subprocess, killed via `process.terminate()`
- Safety timeout: auto-stop after 120 seconds without CALL_END

### Transcription (ElevenLabs Scribe)
- Auto-detects language (Uzbek carriers speak Uzbek or Russian)
- Only original transcription, no translation
- Cost: ~$0.17/day ($5/month) for 142 recordings × 20 sec average
- Wav deleted immediately after successful transcription

### Storage (on trainee machine)
```
~/recordings/
  2026-04-11/
    call_4620_NOANSWER_16_1718100000.json
    call_4621_FAIL_1_1718100120.json
  2026-04-12/
    ...
```
Each JSON file (~200 bytes):
```json
{
  "contact_id": 4620,
  "telegram_id": 123456,
  "state": "NOANSWER",
  "cause": 16,
  "timestamp": 1718100000.0,
  "transcription": "Сиз терган абонент вақтинча алоқа зонасидан ташқарида"
}
```
Storage: ~30 KB/day per machine (text only, wav deleted).

### SSE reconnection
Built into SSE protocol. If connection drops (WiFi, server restart) — client auto-reconnects. Missed events during disconnect = missed recordings (acceptable for data collection).

### File structure
```
unitalk_recorder/
  recorder.py           # SSE listener + parecord + main loop
  transcriber.py        # ElevenLabs Scribe API wrapper
  analyze.py            # 3-way mapping: transcription × state/cause × disposition
  config.py             # SERVER_URL, SSE_SECRET, TELEGRAM_ID, ELEVENLABS_KEY
  install.sh            # Setup: pip install, systemd enable, config prompts
  call-recorder.service # systemd unit (Restart=on-failure, auto-start on boot)
  requirements.txt      # httpx, sseclient-py
```

## Analysis (analyze.py)

Reads all JSON from `~/recordings/`, connects to Postgres (via DATABASE_URL), builds 3-way table:

1. **Group by (state, cause)** — from JSON metadata
2. **Count transcription frequencies** — how many times each carrier message appears
3. **Join disposition** — from Postgres `contacts` table by `contact_id`
4. **Output mapping table:**

```
┌────────────────────────────────────────┬──────────────┬─────────────────────┬───────┐
│ Carrier message                        │ state/cause  │ Disposition pressed │ Count │
├────────────────────────────────────────┼──────────────┼─────────────────────┼───────┤
│ "абонент алоқа зонасидан ташқарида"    │ NOANSWER/16  │ 📴 Выключен         │ 34    │
│ [silence / ringback tone]              │ NOANSWER/16  │ 🔔 Не берёт         │ 25    │
│ "рақам мавжуд эмас"                   │ FAIL/1       │ 🚫 Не существует    │ 12    │
└────────────────────────────────────────┴──────────────┴─────────────────────┴───────┘
```

Always connects to DB (no `--db` flag).

## Dev Testing
1. Run call-bot locally (`ENV=test`, ngrok, Docker postgres + redis)
2. Run `python3 unitalk_recorder/recorder.py` on same machine
3. Click "Call" in Telegram → webhook → pub/sub → SSE → recorder captures audio
4. Verify: JSON file created, transcription correct, state/cause match

## Production Deployment

### Step 1: Server
Merge master → main → CI/CD deploys new image with SSE endpoint + pub/sub.

### Step 2: Trainee machines (6x, via SSH)
```bash
scp -r unitalk_recorder/ trainee1:~/unitalk_recorder/
ssh trainee1 "cd ~/unitalk_recorder && sudo bash install.sh"
```
`install.sh` prompts for TELEGRAM_ID, installs dependencies, enables systemd service.
Verify: `ssh trainee1 "systemctl status call-recorder"` → active (running).

## Estimates
- **Server changes:** 2 new files, 4 modified files
- **Client:** 7 files in `unitalk_recorder/`
- **Storage:** ~30 KB/day/machine (JSON only)
- **Cost:** ~$5/month (ElevenLabs Scribe)
- **Collection period:** 1-2 weeks → enough data for mapping table
