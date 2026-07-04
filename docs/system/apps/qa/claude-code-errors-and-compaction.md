# Claude Code CLI — errors and compaction (stream-json)

Specification for the Q&A assistant (Phase S49).
Source: official Claude Code documentation (May 2026).

## ⚠️ ARCHITECTURE UPDATE (claude-sdk-memory, 2026-06) — read first

This section OVERRIDES the stream-oriented scenarios below. The events
(`api_retry` #2, `compact_boundary` #3) still arrive and are handled —
but the engine and the memory changed:

- **Engine = Agent SDK `query()`.** Instead of a manual `claude -p` + stream-json
  parsing, the engine (`libs/llm/engine/claude_process_manager.py`) calls SDK
  `query(prompt, ClaudeAgentOptions(...))`: the SDK itself spawns ONE CLI process
  per question (the bundled self-contained binary from site-packages — there is
  no Node in the image any more) and reaps it in its own `finally`.
  Process-per-question is preserved by construction; the stdin hang (#3187) is
  impossible. `api_retry` / `compact_boundary` arrive as `SystemMessage`, the
  outcome as `ResultMessage`.
- **Memory = Redis `SessionStore` + `resume` (full transcript).** The SDK
  mirrors EVERY transcript line into Redis
  (`claude:tr:{surface}:{sid}:{subpath|-}`, surface ∈ {qa, norm}, TTL 7 days);
  our session pointer is `claude:sid:{surface}:{tid}` (TTL 7 days),
  OVERWRITTEN from every `ResultMessage` (protection against session-id
  rotation). The next question goes out with `resume=<sid>` — the model
  remembers the WHOLE dialogue of the visit, including which Skills it opened.
  The prompt is the bare question; there is no "PREVIOUS DIALOGUE" preamble in
  the prompt any more. Claude's local disk is only an ephemeral cache
  (`cleanupPeriodDays: 7` sweeps it).
- **A resume failure is invisible to the manager.** ANY error of a resumed
  attempt (an SDK exception or `ResultMessage.is_error`) → ONE silent retry
  without `resume` (a fresh session) + warning `claude_session_resume_failed`.
  Worst case: the assistant forgot the visit's earlier turns, but it ALWAYS
  answers. An idle timeout does NOT count as a resume failure (the model is
  slow, not the memory) — straight to the banner.
- **Memory deletion boundaries:** entering/leaving the ❓ tab, entering a new
  normalization, `[✅ Подтверждаю]` (after the translation), `[◀ Отмена]`,
  TTL 7 days. `clear_memory` deletes the pointer + all transcript keys of the
  current sid.
- **ALL errors → error topic.** The transient/serious split is REMOVED: every
  category (`classify_error`) is logged at `logger.error` →
  `TelegramErrorHandler` → topic. `category` stays as a log field.
- **Two-phase animation + walking dots.** Phase 1 (until `init` from the SDK):
  «⏳ Запускаюсь» / «⏳ Ishga tushyapman». Phase 2: 31 "thinking" phrases. The
  dots walk `.` → `..` → `...` on every 1.5 s tick; the phrase changes every
  4th tick. NOT a draft, NOT streamed typing: one placeholder message, edited
  via `editMessageText`; when the answer is ready the placeholder is deleted
  and the answer goes out via `send_llm_text`. Read every `sendMessageDraft`
  below as "placeholder edit / final message".
- **Idle timeout 120 s per read.** `asyncio.timeout(120)` around every message
  of the SDK iterator; every message resets the window; it fires ONLY on real
  silence → the iterator is closed (the SDK reaps the CLI), log
  `claude_process_stream_timeout` (field `idle_s`) → banner (scenario #8).
- **RAM cap.** A global `asyncio.Semaphore(2)` around `query()` — no more than
  two CLI processes at once across all managers (the 3rd question waits a
  couple of seconds behind the animation); the api container's memory limit is
  raised to 2 GiB.
- **A long answer is NOT truncated.** `send_llm_text` SPLITS the answer by
  paragraphs into several messages, each complete — nothing is cut at 4096 and
  there is no "answer truncated" suffix (scenario #9).
- **No "silent" dead-ends.** EVERY terminal path (idle timeout, crash, empty
  answer, a lost mirror write `claude_mirror_append_failed`) is logged and
  answers with a banner; the lock is released in `finally`. An empty answer →
  log `qa_empty_answer` + the "could not answer, ask again" banner.

## Stream-JSON protocol — event types

Format: NDJSON (one JSON line per event), the `type` field is mandatory.

| type | subtype | Description |
|---|---|---|
| `system` | `init` | Session start: session_id, tools, model, cwd |
| `system` | `api_retry` | Automatic retry on an API error |
| `system` | `compact_boundary` | Start of context compaction |
| `stream_event` | — | Token deltas: thinking_delta, text_delta |
| `assistant` | — | Full assistant message with content blocks |
| `result` | `success` / `error` | Final result of the answer |

## Errors — the `system/api_retry` event

When Claude Code gets an error from the API, it retries automatically (up to 10 times with exponential backoff) and emits an event:

```json
{
  "type": "system",
  "subtype": "api_retry",
  "attempt": 1,
  "max_retries": 10,
  "retry_delay_ms": 2000,
  "error_status": 429,
  "error": "rate_limit",
  "session_id": "..."
}
```

### Error categories (the `error` field)

Final-failure banners come from `classify_error` (`libs/templates/claude_banners.py`);
every category is logged at ERROR → error topic. The "unknown" category shows the
SURFACE's own fallback (QA: "⚠️ Не получилось ответить. Задайте вопрос ещё раз.").

| error | HTTP | Description | Banner on final failure |
|---|---|---|---|
| `rate_limit` | 429 | Max-subscription request limit | "⚠️ Лимит запросов исчерпан. Попробуйте позже." |
| `server_error` | 500/529 | Anthropic server unavailable | "⚠️ Сервер временно недоступен. Попробуйте через пару минут." |
| `authentication_failed` | 401 | Invalid token/key | "⚠️ Технические неполадки. Сообщите разработчику." |
| `billing_error` | — | Credit / usage-limit problems | "⚠️ Дневной лимит исчерпан. Сообщите разработчику." |
| `max_output_tokens` | — | Answer too long | Finalize the accumulated text as is |
| `unknown` | — | Unknown error | the surface's "could not answer" fallback banner |

### Automatic retry

Claude Code retries by itself — the bot must NOT retry on top. The manager will see a delay, but the answer will arrive. The bot may show "⏳ Повторная попытка..." when it sees an `api_retry` event.

## Result — the `result` event

### Success
```json
{
  "type": "result",
  "subtype": "success",
  "is_error": false,
  "result": "текст ответа",
  "session_id": "...",
  "duration_ms": 5200,
  "duration_api_ms": 4800,
  "num_turns": 1,
  "total_cost_usd": 0.003
}
```

### Error
```json
{
  "type": "result",
  "subtype": "error",
  "is_error": true,
  "error": "You've hit your session limit · resets 3:45pm",
  "session_id": "..."
}
```

### Result subtypes

| subtype | is_error | Description | Bot action |
|---|---|---|---|
| `success` | false | Normal answer | Finalize sendMessage |
| `error` | true | API error | Show the manager an error message |
| `max_turns` | false | Turn limit reached | Finalize the accumulated text |

The assistant's answer is always shown to the manager, even when the text contains special characters (`<`, `>`, `&`). Previously such an answer could fail to appear at all — now the manager is never left with an empty screen.

## Compaction — the `system/compact_boundary` event

### What it is
When the context fills up to ~95%, Claude Code automatically compresses the conversation history — it sends a separate API request with a "compress this into key facts" prompt and replaces the whole history with the compressed summary.

### The event in stream-json
```json
{
  "type": "system",
  "subtype": "compact_boundary",
  "trigger": "auto",
  "pre_tokens": 180000
}
```

| Field | Values | Description |
|---|---|---|
| `trigger` | `auto` / `manual` | Automatic or manual (/compact) |
| `pre_tokens` | int | Token count in the context before compression |

### What to show the manager
On receiving `compact_boundary` — show a draft:
```
🔄 Контекст сжимается, подождите...
```
After the next `stream_event` or `result` — remove the draft and continue.

### What survives compaction
- The current task and context
- Recently mentioned files
- Recent errors and decisions
- The project architecture (from CLAUDE.md — untouched)

### What is lost
- Earlier questions and answers of this session
- Intermediate reasoning
- Old code snippets from the discussion

### Important
`CLAUDE.md` is part of the system prompt — compaction does NOT touch it. All Q&A-assistant instructions survive.

## Process errors (not API)

| Situation | How to detect | Bot action |
|---|---|---|
| `claude` binary missing/broken | SDK `query()` raises on the question | classified `unknown` → the surface's fallback banner + ERROR log → topic (scenario #7) |
| Process died (crash) | SDK exception / `ResultMessage.is_error` | resumed attempt → ONE silent retry without `resume`; fresh attempt → banner (scenario #6) |
| Process hung | `asyncio.timeout(120)` per SDK-iterator read | "⚠️ Claude не ответил. Попробуйте ещё раз." (scenario #8) |
| Iterator closed without a result | `async for` ended, no `ResultMessage` | `qa_empty_answer` log + the surface's fallback banner |

## Max subscription limits

`classify_error` keys on substrings: `usage limit`/`credit` → the credit banner;
`rate limit`/`429` → the request-limit banner; a bare "limit" (session/weekly
texts) matches NOTHING and falls to `unknown` → the surface's fallback banner.

| Error | Description | Banner |
|---|---|---|
| `You've hit your usage limit` / credit exhausted | The bot's monthly Claude credit is spent | "⚠️ Дневной лимит исчерпан. Сообщите разработчику." |
| `You've hit your session limit` | Session limit exhausted | falls to `unknown` → the surface's fallback banner |
| `You've hit your weekly limit` | Weekly limit | falls to `unknown` → the surface's fallback banner |
| `You've hit your Opus limit` | Opus limit (not applicable — we use Sonnet) | — |

## Timeouts

| Parameter | Default | Description |
|---|---|---|
| `CLAUDE_CODE_MAX_RETRIES` | 10 | Number of automatic retries |
| `API_TIMEOUT_MS` | 600000 (10 min) | Timeout of one request |

## All scenarios through the manager's eyes

### Categories

| Category | Scenarios | Can the manager continue? |
|---|---|---|
| **Success** — the answer arrived | #1, #3, #6, #9, #10 | ✅ Next question right away |
| **Delay** — the answer arrives after a pause | #2 | ✅ After the pause |
| **Error — retry** — the manager asks again | #4, #8 | ✅ Try again |
| **Error — wait** — needs time | #5 | ⏳ Later / tell the developer |
| **Error — fatal** — impossible | #7 | ❌ Needs an admin |
| **UX limitation** — wrong input | #11 | ✅ Rephrase |
| **Navigation** | #12 | — |

---

### #1. Normal answer (3-5 s)
**Category:** Success
```
Manager: How do I add analyses?
Bot:     🤔 ...need to look at track-a.md, the section   ← sendMessageDraft (🤔 + last 300 chars of thinking)
         about analyses. The 🧪 button on the card...
Bot:     To add analyses:                                ← sendMessageDraft (answer text grows)
         1. Open the candidate's card
         2. Press 🧪 Analyses...
Bot:     [final message]                                 ← sendMessage (permanent)
```
**Message to the manager:**
```
ru: <b>Чтобы добавить анализы:</b>
    1. Откройте карточку кандидатки
    2. Нажмите <b>🧪 Анализы</b>
    3. Введите дату и результат

uz: <b>Tahlillarni qo'shish uchun:</b>
    1. Nomzod kartochkasini oching
    2. <b>🧪 Tahlillar</b> tugmasini bosing
    3. Sana va natijani kiriting
```
Claude decides the answer language — it answers in the language of the question.

---

### #2. Rate limit — Claude retries by itself (10-30 s)
**Category:** Delay
```
Manager: How does the period work?
Bot:     Bot is typing...                                ← send_chat_action
Bot:     ⏳ Повторная попытка (1/10)...                   ← sendMessageDraft
         ...pause of 2-10 s...
Bot:     🤔 ...the period is added via the button...     ← sendMessageDraft (answer started)
Bot:     [final message]                                 ← sendMessage
```
**Message to the manager (draft):**
```
ru: ⏳ Повторная попытка (1/10), подождите...
uz: ⏳ Qayta urinish (1/10), kuting...
```

---

### #3. Compaction — the context is being compressed (3-5 s)
**Category:** Success (transparent to the manager)
```
Manager: Tell me more about DIF
Bot:     🔄 Контекст сжимается, подождите...             ← sendMessageDraft
         ...3-5 s...
Bot:     🤔 ...DIF is the program, need to find...       ← sendMessageDraft (answer started)
Bot:     [final message]                                 ← sendMessage
```
**Message to the manager (draft):**
```
ru: 🔄 Контекст сжимается, подождите...
uz: 🔄 Kontekst siqilmoqda, kuting...
```

---

### #4. The Anthropic server is down (500/529) — all 10 retries failed
**Category:** Error — retry
```
Manager: What is track A?
Bot:     Bot is typing...                                ← send_chat_action
Bot:     ⏳ Повторная попытка (1/10)...                   ← sendMessageDraft
Bot:     ⏳ Повторная попытка (5/10)...                   ← sendMessageDraft
Bot:     ⏳ Повторная попытка (10/10)...                  ← sendMessageDraft
Bot:     [error message]                                 ← sendMessage
```
**Message to the manager:**
```
ru: ⚠️ Сервер временно недоступен.
    Попробуйте через пару минут.

uz: ⚠️ Server vaqtincha ishlamayapti.
    Bir necha daqiqadan keyin urinib ko'ring.
```

---

### #5. A limit is exhausted (rate limit / monthly credit)
**Category:** Error — wait
```
Manager: How do I add a callback?
Bot:     [error message]                                 ← sendMessage
```
**Message to the manager** — rate-limit-shaped errors (`rate limit`/`429`):
```
ru: ⚠️ Лимит запросов исчерпан.
    Попробуйте позже.

uz: ⚠️ So'rovlar limiti tugadi.
    Keyinroq urinib ko'ring.
```
The bot's monthly Claude credit exhausted (`usage limit`/`credit`):
```
ru: ⚠️ Дневной лимит исчерпан.
    Сообщите разработчику.

uz: ⚠️ Kunlik limit tugadi.
    Dasturchiga xabar bering.
```

---

### #6. A resumed attempt failed (crash / `is_error`) — the manager does NOT notice
**Category:** Success (the silent retry is transparent)
```
Manager: What is finalization?
         (the resumed attempt fails — SDK exception or ResultMessage.is_error;
          ONE silent retry WITHOUT resume, warning claude_session_resume_failed)
Bot:     ⏳ Starting up... / thinking phrases            ← placeholder edits
Bot:     [final message]                                 ← sendMessage
```
The manager sees no error — worst case the assistant forgot the visit's earlier turns, but it ALWAYS answers the current question. A failure of a FRESH (non-resumed) attempt is not retried — it goes straight to the classified banner (#4/#5/#7/#8).

---

### #7. The Claude binary is missing/broken on the server
**Category:** Error — fatal
```
Manager: [asks any question]
         (process-per-question: nothing is pre-spawned on tab entry, so the
          failure surfaces on the QUESTION — SDK query() raises)
Bot:     [error message]                                 ← sendMessage
```
**Message to the manager** — the exception text matches no category →
`unknown` → the QA surface's fallback banner:
```
ru: ⚠️ Не получилось ответить. Задайте вопрос ещё раз.
uz: ⚠️ Javob berib bo'lmadi. Savolni qaytadan yuboring.
```
Every attempt logs at ERROR → the Telegram error topic — the admin sees it
immediately; for the manager every retry fails the same way until the image is
fixed.

---

### #8. 120-second idle timeout — Claude hung
**Category:** Error — retry
```
Manager: A very hard question...
Bot:     ⏳ Starting up... / thinking phrases            ← placeholder edits
         ...120 s of real silence from the SDK iterator...
Bot:     [error message]                                 ← sendMessage
```
**Message to the manager:**
```
ru: ⚠️ Claude не ответил.
    Попробуйте ещё раз.

uz: ⚠️ Claude javob bermadi.
    Qaytadan urinib ko'ring.
```
Every SDK message resets the 120 s window — only REAL silence fires it; an
idle timeout is NOT treated as a resume failure (no silent retry).

---

### #9. Answer > 4096 characters (Telegram limit)
**Category:** Success
```
Manager: Tell me everything about all the tracks
Bot:     ⏳ Starting up... / thinking phrases            ← placeholder edits
Bot:     [message 1 of the answer]                       ← sendMessage
Bot:     [message 2 of the answer]                       ← sendMessage
Bot:     [message 3 of the answer]                       ← sendMessage
```
`send_llm_text` splits a long answer by paragraphs into several consecutive
messages, each complete — nothing is truncated and there is no "answer cut"
suffix. The manager always gets the whole answer.

---

### #10. The answer's HTML broke (TelegramBadRequest on send)
**Category:** Success (transparent)
```
Manager: What is the period?
Bot:     ⏳ Starting up... / thinking phrases            ← placeholder edits
Bot:     [final message, plain text]                     ← sendMessage (without parse_mode)
```
If the final message with `parse_mode=HTML` returns `TelegramBadRequest`
("can't parse entities"), `send_llm_text` resends it WITHOUT `parse_mode`. The
manager gets the full answer, just unformatted — never an empty screen.

---

### #11. The manager sends a photo/sticker/voice message
**Category:** UX limitation
```
Manager: [sends a photo]
Bot:     [transient reply, auto-deleted with the photo after ~3 s]  ← ContentFilterMiddleware
```
**Message to the manager** — waiting for a question (only text allowed):
```
ru: ✍️ Отправь текстом, пожалуйста
uz: ✍️ Iltimos, matn yuboring
```
While the assistant is thinking (NOTHING allowed — any message, text too):
```
ru: ❗Дождитесь ответа модели
uz: ❗Model javobini kuting
```
Handled by `ContentFilterMiddleware` (global) — the Q&A handler never even sees these messages; both the offending message and the reply are deleted after ~3 s.

---

### #12. The manager leaves — presses the Calling/Potential tab
**Category:** Navigation
```
Manager: [presses 💎 Potential]
         (all Q&A messages are deleted from the chat)
         (anchor: 💎 highlighted green)
         (main message → the potential list)
         (subprocess killed)
         (Redis msg_ids cleared)
         (FSM → clear)
```
There is no reply message — this is navigation.

---

## Recommendations for the Q&A handler (current edition, SDK)

1. **`SystemMessage(subtype="api_retry")`** — show «⏳ Повторная попытка (N/M)...» by editing the placeholder
2. **`SystemMessage(subtype="compact_boundary")`** — show «🔄 Контекст сжимается, подождите...»
3. **Check `ResultMessage.is_error`** — if true, classify and show the bilingual banner; ALL categories are logged at ERROR → topic
4. **Idle timeout 120 s per read** of the SDK iterator — on silence close the iterator and show the timeout banner
5. **Resume failure** — one silent retry without `resume` (warning), never a banner by itself
6. **Do NOT retry on top of Claude Code** — it retries up to 10 times by itself
7. **Do NOT truncate the answer** — `send_llm_text` splits a long answer into several complete messages
8. **Fallback without HTML** — on `TelegramBadRequest` ("can't parse entities") resend without `parse_mode`
9. **All texts bilingual** — via `_t(ru=..., uz=...)`

## Sources
- [Error reference — Claude Code Docs](https://code.claude.com/docs/en/errors)
- [Stream-JSON cheatsheet — takopi.dev](https://takopi.dev/reference/runners/claude/stream-json-cheatsheet/)
- [Stream-JSON — backgroundclaude.com](https://backgroundclaude.com/blog/stream-json)
- [Compaction — okhlopkov.com](https://okhlopkov.com/claude-code-compaction-explained/)
- [Control compaction — fazm.ai](https://fazm.ai/t/control-claude-code-context-compaction)
