# Alternative Async Telegram Libraries

## Contents

- [When Bot API is enough](#when-bot-api-is-enough)
- [When you need MTProto](#when-you-need-mtproto)
- [Hydrogram — current primary MTProto choice](#hydrogram-current-primary-mtproto-choice)
- [Hybrid pattern — aiogram + Hydrogram](#hybrid-pattern-aiogram-hydrogram)
- [python-telegram-bot (v22+)](#python-telegram-bot-v22)
- [gramio — newer option](#gramio-newer-option)
- [Telethon — legacy MTProto (archived)](#telethon-legacy-mtproto-archived)
- [Migration plan: Telethon → Hydrogram](#migration-plan-telethon-hydrogram)
- [MTProto session management](#mtproto-session-management)
- [Performance characteristics](#performance-characteristics)
- [Choosing for a greenfield bot](#choosing-for-a-greenfield-bot)
- [Further reading](#further-reading)

aiogram speaks Bot API (HTTPS). For things Bot API can't do — downloading files >20 MB, reading full chat history, joining channels by invite link, running userbots — you need an MTProto library. The aiogram row was re-verified 2026-08-04 (PyPI); the MTProto rows below are still the April 2026 snapshot and have not been re-checked since:

| Library | Status | Protocol | License | Recommendation |
|---|---|---|---|---|
| **aiogram 3.30** | Active, tracks Telegram within days | Bot API | MIT | Primary for Telegram bots |
| **python-telegram-bot** v22.x | Active async since v20 | Bot API | LGPL-3 / MPL | Mature alt; larger English community |
| **Pyrogram** | **Unmaintained** (Snyk flags inactive) | MTProto | LGPL-3 | Do NOT start new projects |
| **Telethon** | **Archived Feb 21, 2026** (repo read-only) | MTProto | MIT | Migration path needed for existing projects |
| **Hydrogram** | **Active** Pyrogram fork | MTProto | LGPL-3 | Primary MTProto choice in 2026 |
| **PyroTGFork** (`pyrotgfork` on PyPI) | **Active** | MTProto | LGPL-3 | Alternative Pyrogram fork |
| **aiograph** | Stable | Telegraph API | MIT | Telegraph article CRUD only |
| **grammY** | Active | Bot API | MIT | TS/JS — not Python |
| **gramio** | Active | Bot API | MIT | Newer Python Bot API lib; smaller community |

## When Bot API is enough

Use aiogram alone when:
- User-facing bot UX (handlers, menus, forms, Mini Apps).
- Outbound messaging, keyboards, inline mode.
- Payments, gifts, stars.
- File upload ≤ 50 MB, download ≤ 20 MB.
- Business Mode (bot acting on behalf of Premium user).
- Forum topics, reactions, stories (9.0+).

## When you need MTProto

Bot API hard limitations that push you toward Hydrogram / PyroTGFork:

1. **File downloads >20 MB**
   - Bot API cloud: 20 MB download cap.
   - Self-hosted `telegram-bot-api` server: 2 GB.
   - MTProto user: 2 GB (4 GB Premium).
   - Workaround without MTProto: run your own Bot API server.

2. **File uploads >50 MB**
   - Bot API cloud: 50 MB.
   - Self-hosted Bot API: 2 GB.
   - MTProto: 2 GB (4 GB Premium).

3. **Read full message history as a user**
   - Bot API: bots only receive updates after they join. Can't read older messages in a group (even as admin).
   - MTProto: any history the user account has access to.

4. **Join channels / groups programmatically**
   - Bot API: bots can only be added by a user or via deep link (`?startgroup=`).
   - MTProto user: can join public channels or by invite link.

5. **Userbots**
   - Bot API: no user-level actions (edit profile, send stories as user, etc., outside Business Mode).
   - MTProto: full client capabilities.

6. **Contacts, secret chats, account settings**
   - Bot API: none of these.
   - MTProto: full.

7. **Scheduled messages on own account**
   - Bot API: no scheduled sending.
   - MTProto: `schedule_date` on send.

**Risk**: MTProto userbots can violate Telegram ToS and get the account banned. Use a dedicated account, respect rate limits, don't scrape massively.

## Hydrogram — current primary MTProto choice

Active Pyrogram fork, tracks TgCrypto updates, fully async.

```python
# pip install hydrogram tgcrypto
from hydrogram import Client

async def main():
    async with Client("my_session", api_id=API_ID, api_hash=API_HASH) as client:
        # As a user:
        async for message in client.get_chat_history(chat_id, limit=1000):
            print(message.text)

        # Download big file:
        msg = await client.get_messages(chat_id, message_ids=12345)
        path = await client.download_media(msg, file_name="out.mp4")
```

- Session-based — `.session` file stores auth. Store securely (equivalent to the user's password).
- `api_id` / `api_hash` from `my.telegram.org/apps` — per-user, not bot.
- Can also run as a bot (`bot_token=...`) but then you lose the user features — defeats the purpose.

## Hybrid pattern — aiogram + Hydrogram

Most common production setup when you need both Bot API UX and MTProto capabilities:

```
┌─────────────────────────┐         ┌──────────────────────────┐
│  aiogram bot process    │         │  Hydrogram userbot proc  │
│  (user-facing UX)       │         │  (heavy ops)             │
│                         │  queue  │                          │
│  - handlers, menus      │────────▶│  - download big files    │
│  - forum topics         │         │  - scrape history        │
│  - payments             │◀────────│  - join channels         │
│  - webhook              │         │                          │
└─────────────┬───────────┘         └──────────┬───────────────┘
              │                                 │
              │          shared DB              │
              └─────────────────────────────────┘
```

Split reasoning:
- Different event loop runtimes; isolating prevents one's crash from killing the other.
- `.session` file (Hydrogram) shouldn't be anywhere near the bot token.
- Different scaling needs — bot can autoscale on updates; userbot typically runs single-instance on a fixed machine.

Communication:
- Queue (Redis streams, RabbitMQ) for job dispatch.
- Shared Postgres for state.
- Direct HTTP if both are on the same network.

## python-telegram-bot (v22+)

Mature English-community alternative to aiogram for Bot API:

```python
# pip install python-telegram-bot
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("hi")

app = Application.builder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.run_polling()
```

Different architecture — Application/Builder pattern vs aiogram's Dispatcher/Router. ConversationHandler instead of FSM + StatesGroup.

Pick PTB over aiogram when:
- You prefer the LGPL-friendly license for commercial projects.
- Your team has PTB experience.
- You want Telegram-corp-acknowledged tooling (PTB is more cited in official docs examples).

## gramio — newer option

```python
# pip install gramio
from gramio import Bot

bot = Bot(token=TOKEN)

@bot.on_message()
async def on_msg(msg):
    await msg.answer("hi")

bot.run_forever()
```

Smaller community, modern design. Evaluate maturity before committing.

## Telethon — legacy MTProto (archived)

```python
# pip install telethon
from telethon import TelegramClient, events

client = TelegramClient("session", API_ID, API_HASH)

@client.on(events.NewMessage)
async def handler(event):
    print(event.raw_text)

client.start()
client.run_until_disconnected()
```

Repo archived Feb 21, 2026 — no new releases. Existing projects should plan migration to Hydrogram. Last working version remains usable but security fixes stop.

## Migration plan: Telethon → Hydrogram

1. Install Hydrogram: `pip install hydrogram tgcrypto`.
2. API similar but renamed: `client.iter_messages` → `client.get_chat_history`.
3. `events.NewMessage` → `client.on_message()` decorator.
4. Session file format differs — re-login required on first run (same `api_id`/`api_hash`).

## MTProto session management

`.session` files contain:
- Auth key (equivalent to a persistent password).
- DC coordinates, server salts, current state.

Rules:
- Treat as sensitive credential; encrypt at rest if multi-user.
- One session per user per `api_id` — reusing across concurrent processes causes authorization drift.
- Rotate `api_id` / session if suspected compromise.
- For shared team use: each developer has their own session; don't commit `.session` to git.

## Performance characteristics

| Task | Bot API (aiogram) | MTProto (Hydrogram) |
|---|---|---|
| Send 1000 messages / user | 30 min (30/sec) | faster per-chat (not aggregated) but same per-chat limits apply |
| Download 500 MB video | Impossible (20 MB cap) | ~1 min on good connection |
| Read 10k messages from group | Impossible (join-only) | ~2 min via `iter_messages` |
| Fan out to 100 channels | N/A (can't join programmatically) | ~10 s to join + post |

## Choosing for a greenfield bot

Default: **aiogram 3.30** alone.

Add Hydrogram if any of these are hard requirements:
- Users upload/download files >50 MB / >20 MB respectively.
- You need to analyze historical chat logs.
- You need to interact with channels your bot isn't in.
- You need user-level actions (stories for a non-Business account, secret chats, contact management).

Do not add Hydrogram just because "MTProto is faster" — for normal bot workloads, Bot API is fast enough and much simpler operationally.

## Further reading

- Hydrogram docs: <https://docs.hydrogram.org/>
- PyroTGFork PyPI: <https://pypi.org/project/pyrotgfork/>
- Telethon (archived): <https://github.com/LonamiWebs/Telethon>
- python-telegram-bot docs: <https://docs.python-telegram-bot.org/>
- Self-hosted Bot API server: <https://github.com/tdlib/telegram-bot-api>
