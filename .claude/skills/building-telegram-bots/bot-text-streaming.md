# Text Streaming — sendMessageDraft and the edit-based fallback

## Contents

- [sendMessageDraft (Bot API 9.5+, aiogram 3.26+)](#sendmessagedraft-bot-api-95-aiogram-326)
- [Edit-based fallback (pre-9.3 or restricted bots)](#edit-based-fallback-pre-93-or-restricted-bots)
- [Hybrid pattern](#hybrid-pattern)
- [Combining with other features](#combining-with-other-features)
- [Message length management during streaming](#message-length-management-during-streaming)
- [Gotchas](#gotchas)

Streaming LLM output (or any slowly-arriving text) into a Telegram message is a common request. The API evolved in 2026:

- **Bot API 9.3 (Dec 2025)**: `sendMessageDraft` introduced, but restricted to a limited bot cohort.
- **Bot API 9.5 (Mar 2026)**: `sendMessageDraft` available to **all bots** in all chat types.
- **Pre-9.3 / restricted bots**: use throttled `editMessageText` — lower fidelity, visible flicker on most clients.

## sendMessageDraft (Bot API 9.5+, aiogram 3.26+)

### Method signature

```
sendMessageDraft(
    chat_id: int | str,
    text: str,
    parse_mode: str = None,
    entities: list[MessageEntity] = None,
    link_preview_options: LinkPreviewOptions = None,
    reply_parameters: ReplyParameters = None,
    message_thread_id: int = None,
    reply_markup: ... = None,
    business_connection_id: str = None,
    draft_id: str,                       # CRITICAL — keep consistent across calls to stream into same message
) -> Message
```

### Streaming pattern

1. Start with a fresh `draft_id` (any unique string — UUID is a safe choice).
2. On each chunk arrival: call `sendMessageDraft` with the SAME `draft_id` and the accumulated text so far.
3. Telegram animates the new characters natively — no flicker, no flood limits.
4. **Finalize** when done: call `sendMessage` (or `editMessageText`) to convert the draft to a proper message. Without finalization it stays as a draft (can't be reacted to, can't be replied to by other users).

### Full example

```python
import asyncio
import uuid
from aiogram import Bot

async def stream_llm_response(bot: Bot, chat_id: int, llm_stream) -> None:
    draft_id = uuid.uuid4().hex
    accumulated = ""
    last_sent_at = 0.0

    async for chunk in llm_stream:
        accumulated += chunk
        now = asyncio.get_event_loop().time()
        # Optional micro-throttle: send at most every 200ms to avoid excess drafts
        if now - last_sent_at < 0.2:
            continue
        await bot.send_message_draft(
            chat_id=chat_id,
            text=accumulated,
            draft_id=draft_id,
        )
        last_sent_at = now

    # FINALIZE — otherwise draft stays in a pending state
    await bot.send_message(chat_id=chat_id, text=accumulated)
```

### Key properties

- **No 429 during streaming** — drafts don't count against the 1 msg/sec/chat limit.
- **No "message is not modified"** — Telegram handles diffing internally.
- **Animation** — new characters appear with a typing animation on modern clients.
- **Only text streaming** — media can't be streamed this way.
- **Private chats and groups/topics** — works everywhere in 9.5+.

### Version gating

```python
from aiogram import __api_version__

def supports_message_draft() -> bool:
    try:
        major, minor = map(int, __api_version__.split(".")[:2])
    except ValueError:
        return False
    return (major, minor) >= (9, 5)
```

If you need it in 9.3/9.4 for all bots: check the `supports_message_draft` feature flag on the bot via BotFather. If the bot was not whitelisted for the 9.3 cohort, it fails with `TelegramBadRequest`.

## Edit-based fallback (pre-9.3 or restricted bots)

Before `sendMessageDraft`, the standard approach was:

1. Send an initial placeholder message.
2. On each chunk, call `editMessageText` with accumulated text.
3. Throttle updates to ~1 per 800–1500 ms (Telegram rate-limits `editMessageText` to ~1/sec per chat; bursts of 2–3 OK).
4. Expect `TelegramBadRequest("message is not modified")` when a chunk is just whitespace or equals the last sent text — swallow at debug level.

### Example

```python
import asyncio
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter

async def stream_via_edit(bot: Bot, chat_id: int, llm_stream) -> None:
    # Send placeholder
    msg = await bot.send_message(chat_id, "...")
    accumulated = ""
    last_sent = ""
    last_sent_at = 0.0
    EDIT_INTERVAL = 1.0  # seconds

    async for chunk in llm_stream:
        accumulated += chunk
        now = asyncio.get_event_loop().time()
        if now - last_sent_at < EDIT_INTERVAL:
            continue
        if accumulated == last_sent:
            continue
        try:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=msg.message_id,
                text=accumulated,
            )
            last_sent = accumulated
            last_sent_at = now
        except TelegramBadRequest as e:
            if "message is not modified" in str(e):
                continue   # duplicate text — normal
            raise
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after)

    # Final edit with the complete text
    if accumulated != last_sent:
        try:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=msg.message_id,
                text=accumulated,
            )
        except TelegramBadRequest:
            pass
```

### Drawbacks

- **Visible flicker** — many clients redraw the whole message on each edit.
- **Rate-limited** — hard cap around 1 edit/sec per chat before 429.
- **Length limits trigger early** — `MESSAGE_TOO_LONG` if accumulated exceeds 4096 chars. Need to split or truncate.
- **`message is not modified` noise** — need to catch and swallow at debug level.

## Hybrid pattern

Check the feature support and pick the best path:

```python
async def stream_text(bot: Bot, chat_id: int, llm_stream) -> None:
    if supports_message_draft():
        await stream_llm_response(bot, chat_id, llm_stream)
    else:
        await stream_via_edit(bot, chat_id, llm_stream)
```

## Combining with other features

### Streaming into a forum topic

```python
await bot.send_message_draft(
    chat_id=chat_id,
    text=accumulated,
    draft_id=draft_id,
    message_thread_id=topic_id,  # private-chat topic or supergroup topic
)
```

### Streaming with an expanding keyboard

`reply_markup` can change across calls. Last `reply_markup` wins when finalized.

### Finalizing with a reply keyboard

```python
await bot.send_message(
    chat_id=chat_id,
    text=accumulated,
    reply_markup=build_final_keyboard(),
)
```

## Message length management during streaming

Accumulated text can easily exceed 4096 characters (the Telegram text limit). Approach:

```python
MAX_TG_LEN = 4096
SOFT_CAP = 4000   # leave headroom for any markdown/HTML

async def stream_with_split(bot: Bot, chat_id: int, llm_stream) -> None:
    draft_id = uuid.uuid4().hex
    current = ""

    async for chunk in llm_stream:
        if len(current) + len(chunk) > SOFT_CAP:
            # Finalize current draft, start a new one
            await bot.send_message(chat_id=chat_id, text=current)
            draft_id = uuid.uuid4().hex
            current = chunk
        else:
            current += chunk
        await bot.send_message_draft(chat_id=chat_id, text=current, draft_id=draft_id)

    if current:
        await bot.send_message(chat_id=chat_id, text=current)
```

## Gotchas

- **Finalize call is mandatory.** A draft without finalization stays as a draft: no reactions, no replies possible, may expire after an unspecified window.
- **Different `draft_id` = different message.** If you regenerate the UUID mid-stream by accident, you start a NEW draft. Keep `draft_id` stable.
- **Rate limiting still applies to the finalize call** — count the `sendMessage` against your 1/sec/chat budget.
- **Groups and topics**: both work in 9.5+. In private chats since 9.3 (with restriction).
- **`parse_mode` on drafts**: if you set it, Telegram re-parses on each draft update. If your accumulated text is partial HTML (e.g. mid-tag), it will fail `can't parse entities`. Two options: (a) accumulate raw text only, parse mode on finalize; (b) sanitize each chunk before sending.
