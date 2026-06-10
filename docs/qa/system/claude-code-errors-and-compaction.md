# Claude Code CLI — errors and compaction (stream-json)

Specification for the Q&A assistant (Phase S49).
Source: official Claude Code documentation (May 2026).

## ⚠️ ARCHITECTURE UPDATE (claude-sdk-memory, 2026-06) — read first

This section OVERRIDES the stream-oriented scenarios below. The events
(`api_retry` #2, `compact_boundary` #3) still arrive and are handled —
but the engine and the memory changed:

- **Engine = Agent SDK `query()`.** Instead of a manual `claude -p` + stream-json
  parsing, the engine (`libs/services/claude_process_manager.py`) calls SDK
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
  `claude_process_stream_timeout` (field `idle_s`) → banner. Replaces
  "#8 60-second timeout" below.
- **RAM cap.** A global `asyncio.Semaphore(2)` around `query()` — no more than
  two CLI processes at once across all managers (the 3rd question waits a
  couple of seconds behind the animation); the api container's memory limit is
  raised to 2 GiB.
- **A long answer is NOT truncated (fix of the outdated #9).** `send_llm_text`
  SPLITS the answer by paragraphs into several messages, each complete —
  nothing is cut at 4096 and there is no "answer truncated" suffix. The old #9
  is obsolete.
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

| error | HTTP | Description | What to show the manager |
|---|---|---|---|
| `rate_limit` | 429 | Max-subscription request limit | "⏳ Подождите, слишком много запросов" |
| `server_error` | 500/529 | Anthropic server unavailable | "⚠️ Сервер временно недоступен, подождите" |
| `authentication_failed` | 401 | Invalid token/key | "⚠️ Помощник недоступен" + log to error topic |
| `billing_error` | — | Billing problems | "⚠️ Помощник недоступен" + log to error topic |
| `max_output_tokens` | — | Answer too long | Finalize the accumulated text as is |
| `unknown` | — | Unknown error | "⚠️ Произошла ошибка, попробуйте ещё раз" |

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
| `claude` not found | `FileNotFoundError` on `create_subprocess_exec` | "⚠️ Помощник недоступен" + log |
| Process died (crash) | `proc.returncode is not None` | Auto-restart `start(tid)`, resend the question |
| Process hung | `asyncio.timeout(60)` on the stdout read | "⚠️ Claude не ответил, попробуйте ещё раз" |
| stdout closed | `async for` ended without `result` | Finalize the accumulated text or show an error |

## Max subscription limits

| Error | Description | What to show |
|---|---|---|
| `You've hit your session limit` | Session limit exhausted | "⚠️ Лимит запросов, попробуйте через N минут" |
| `You've hit your weekly limit` | Weekly limit | "⚠️ Недельный лимит, попробуйте позже" |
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
| **Success** — the answer arrived | #1, #3, #6, #10 | ✅ Next question right away |
| **Delay** — the answer arrives after a pause | #2 | ✅ After the pause |
| **Error — retry** — the manager asks again | #4, #8 | ✅ Try again |
| **Error — wait** — needs time | #5 | ⏳ In N minutes |
| **Error — fatal** — impossible | #7 | ❌ Needs an admin |
| **UX limitation** — wrong input | #9, #11 | ✅ Rephrase |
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
    Попробуйте задать вопрос через пару минут.

uz: ⚠️ Server vaqtincha ishlamayapti.
    Bir necha daqiqadan keyin savolingizni bering.
```

---

### #5. The subscription limit is exhausted
**Category:** Error — wait
```
Manager: How do I add a callback?
Bot:     [error message]                                 ← sendMessage
```
**Message to the manager:**
```
ru: ⚠️ Лимит запросов исчерпан.
    Попробуйте через 15 минут.

uz: ⚠️ So'rovlar limiti tugadi.
    15 daqiqadan keyin urinib ko'ring.
```

---

### #6. The process died (crash) — the manager does NOT notice
**Category:** Success (the auto-restart is transparent)
```
Manager: What is finalization?
         (the bot detects the crash, auto-restart ~1 s)
Bot:     Bot is typing...                                ← send_chat_action
Bot:     🤔 ...finalization is the closing stage...      ← sendMessageDraft
Bot:     [final message]                                 ← sendMessage
```
The manager sees no error — the bot automatically restarts the process and resends the question. Extra delay ~1 s.

---

### #7. Claude is not found on the server (FileNotFoundError)
**Category:** Error — fatal
```
Manager: [presses the ❓ tab]
Bot:     [main message with the error]                   ← edit main message
```
**Message to the manager (main message):**
```
ru: ⚠️ Помощник временно недоступен.
    Обратитесь к координатору.

uz: ⚠️ Yordamchi vaqtincha ishlamayapti.
    Koordinatorga murojaat qiling.
```
The log goes to the Telegram error topic for the admin.

---

### #8. 60-second timeout — Claude hung
**Category:** Error — retry
```
Manager: A very hard question...
Bot:     Bot is typing...                                ← send_chat_action
         ...60 s of silence...
Bot:     [error message]                                 ← sendMessage
```
**Message to the manager:**
```
ru: ⚠️ Claude не ответил.
    Попробуйте задать вопрос ещё раз.

uz: ⚠️ Claude javob bermadi.
    Savolingizni qaytadan bering.
```

---

### #9. Answer > 4096 characters (Telegram limit)
**Category:** UX limitation
```
Manager: Tell me everything about all the tracks
Bot:     🤔 ...this is a big question...                 ← sendMessageDraft
Bot:     [answer truncated to 4096 characters]           ← sendMessage
```
**Message to the manager:**
The final answer is truncated to 4096 characters. The last line:
```
ru: \n\n⚠️ Ответ обрезан. Задайте более конкретный вопрос.
uz: \n\n⚠️ Javob qisqartirildi. Aniqroq savol bering.
```

---

### #10. The draft HTML broke (TelegramBadRequest on the draft)
**Category:** Success (transparent)
```
Manager: What is the period?
Bot:     To add a period:                                ← sendMessageDraft (no parse_mode, plain text)
         1. Open the card...
Bot:     [final message with HTML]                       ← sendMessage (with parse_mode)
```
If a draft with `parse_mode=HTML` returns `TelegramBadRequest` (incomplete HTML mid-stream), the bot repeats the draft without `parse_mode`. The final `sendMessage` still carries HTML. The manager sees plain text only during the streaming.

---

### #11. The manager sends a photo/sticker/voice message
**Category:** UX limitation
```
Manager: [sends a photo]
Bot:     [popup or reply]                                ← ContentFilterMiddleware
```
**Message to the manager:**
```
ru: Используйте кнопки меню
uz: Menyu tugmalaridan foydalaning
```
Handled by `ContentFilterMiddleware` (global) — the Q&A handler never even sees this message.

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
