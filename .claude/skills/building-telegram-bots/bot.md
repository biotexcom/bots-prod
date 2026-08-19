# Telegram Bot Development — Complete Reference

## Contents

- [When this skill applies](#when-this-skill-applies)
- [How the skill is organized](#how-the-skill-is-organized)
- [Quick decision trees](#quick-decision-trees)
- [The middleware vs filter hierarchy (CRITICAL)](#the-middleware-vs-filter-hierarchy-critical)

Comprehensive guide to building Telegram bots in Python. Covers every Bot API feature from 7.0 (Dec 2023) through 10.2 (Jul 2026), the full aiogram 3.x framework (the version installed here is what `uv pip show aiogram` prints; the latest release is at https://pypi.org/project/aiogram/), and alternative async libraries (Hydrogram, Telethon, PyroTGFork) for tasks Bot API can't handle.

## When this skill applies

Writing ANY Telegram bot code: handlers, middleware, filters, FSM, keyboards, callbacks, webhooks, Mini Apps, payments, forum topics. Debugging Telegram errors. Choosing between libraries (Bot API vs MTProto). Reading this skill's references BEFORE writing code prevents silent bugs caused by wrong version gates, wrong middleware order, or missed error cases.

## How the skill is organized

**`bot.md` (this file)** — quick-reference: decision trees, the middleware/filter execution order, the error-handling matrix, and short code patterns. Start here.

**The `bot-*` parts beside it** — deep dives on each topic. Read only the part relevant to the current task. Each part is self-contained.

| File | Read when |
|---|---|
| `bot-aiogram-architecture.md` | Designing router structure, middleware, or debugging "why didn't my handler fire?" |
| `bot-filters.md` | Writing filters (`Command`, `F`, custom), FSM states/storage, scenes |
| `bot-callback-data.md` | Designing button callbacks, fighting the 64-byte limit |
| `bot-callback-queries.md` | Inline buttons, answerCallbackQuery, popups, `CallbackAnswerMiddleware` |
| `bot-keyboards.md` | Inline/reply builders, colored buttons (9.4+), WebApp buttons, `copy_text` |
| `bot-messages.md` | Edit/delete limits, message effects, reactions, ReplyParameters (quotes), LinkPreviewOptions, media groups |
| `bot-text-streaming.md` | LLM output streaming — `sendMessageDraft` (9.3/9.5) vs `editMessageText` loop |
| `bot-forum-topics.md` | Supergroup topics, channel Direct Messages topics, **topics in private chats with the bot (9.3/9.4)** |
| `bot-mini-apps.md` | WebApp bot-side (`answerWebAppQuery`, `setChatMenuButton`), `initData` HMAC validation |
| `bot-webhooks.md` | `setWebhook`, `secret_token`, `allowed_updates`, FastAPI/aiohttp integration |
| `bot-error-handling.md` | Full aiogram exception tree, every 400-error string, retry matrix, global error handler |
| `bot-rate-limits.md` | All numeric limits (30/sec, 1/sec/chat, 20/min/group, 15s callback, 64-byte callback_data) |
| `bot-throttling.md` | Duplicate-click dedup, broadcast throttling, session-level retry middleware |
| `bot-business-mode.md` | `business_connection_id`, `BusinessBotRights`, business account management methods (9.0+) |
| `bot-stars-payments.md` | XTR currency, invoices, subscriptions, `refundStarPayment`, paid broadcasts, gift subscriptions |
| `bot-paid-media.md` | `sendPaidMedia`, `purchased_paid_media` update |
| `bot-gifts-stories.md` | Gifts (8.0+), unique gifts (9.0+), stories `postStory`/`editStory`/`deleteStory`/`repostStory` |
| `bot-deep-linking.md` | `t.me/<bot>?start=` / `startgroup=` / `startapp=`, 64-char payload, base64url |
| `bot-commands-info.md` | `setMyCommands/Name/Description` with `BotCommandScope` + `language_code` |
| `bot-api-versions.md` | Full changelog 7.0 → 10.2, feature-to-version lookup |
| `bot-alt-libraries.md` | When Bot API can't: MTProto libs (Hydrogram/PyroTGFork), hybrid patterns, status of Pyrogram/Telethon |
| `bot-gotchas.md` | Exhaustive list of surprises — read once end-to-end before shipping |

## Quick decision trees

### Which library?

```
Need to:
├── Respond to bot commands, inline buttons, typical bot UX?
│   └── aiogram 3.30.x — THE default. Supports every Bot API feature through 10.2 natively.
├── Download files > 20 MB (Bot API hard limit)?
│   └── Hybrid: aiogram + Hydrogram (active Pyrogram fork).
│       aiogram for user-facing, Hydrogram userbot for downloads.
├── Read full chat history as a user, join channels by invite link?
│   └── MTProto — Hydrogram (primary in 2026). Telethon archived Feb 2026. Pyrogram unmaintained.
├── Build a multi-step wizard UI?
│   └── aiogram-dialog 2.6+ for complex cases; aiogram Scenes for lighter flows; plain FSM for 2–5 step linear.
└── Support English-speaking bot community / conservative stack?
    └── python-telegram-bot 22.x — larger English community, more verbose API.
```

### Which aiogram version for this Bot API feature?

```
Bot API 10.2 (Rich Message blocks, Ephemeral Messages)  → aiogram 3.30.0+
Bot API 10.1 (Rich Messages)                            → aiogram 3.29.0+
Bot API 10.0 (Guest Mode)                               → aiogram 3.28.0+
Bot API 9.6 (Managed Bots, multi-correct polls)         → aiogram 3.27.0+
Bot API 9.5 (sendMessageDraft for all bots)             → aiogram 3.26.0+
Bot API 9.4 (colored buttons style, private chat topics create/delete) → aiogram 3.25.0+
Bot API 9.3 (topics in private chats, repostStory)      → aiogram 3.24.0+
Bot API 9.2 (channel Direct Messages topics)            → aiogram 3.22.0+
Bot API 9.1 (Checklists, getMyStarBalance)              → aiogram 3.21.0+
Bot API 9.0 (Business Accounts, Unique Gifts, Stories)  → aiogram 3.20.0+
Bot API 8.0 (Star subscriptions, Gifts, Mini App fullscreen) → aiogram 3.15.0+
Bot API 7.6 (sendPaidMedia)                             → aiogram 3.9.0+
Bot API 7.4 (XTR Stars, message effects)                → aiogram 3.7.0+
Bot API 7.0 (Reactions, ReplyParameters, LinkPreviewOptions) → aiogram 3.3.0+
```

If the installed aiogram doesn't support a feature yet, use the raw `TelegramMethod` pattern (see `bot-aiogram-architecture.md` §"Raw API call pattern"). aiogram tracks Telegram releases within days.

### Send one message → which method?

```
Text only             → bot.send_message(chat_id, text)
Text with a typing animation during long work → bot.send_chat_action(chat_id, "typing")
Text streaming from an LLM (9.5+, all bots)   → bot.send_message_draft(chat_id, text, draft_id="...")
Text to forum topic (supergroup or private-with-bot) → ...(chat_id, text, message_thread_id=T)
Text that needs edit-if-changed update         → first: send_message, keep message_id; then: edit_message_text
Photo / video / audio / document               → send_photo / send_video / send_audio / send_document
2–10 grouped media                             → send_media_group (MediaGroupBuilder for construction)
Invoice (Telegram Stars)                        → send_invoice(currency="XTR", provider_token="", prices=[...])
Paid media behind paywall                       → send_paid_media(star_count=N, media=[...])
Gift (Stars-cost collectible)                  → send_gift(user_id or chat_id, gift_id, ...)
Story (business mode only)                     → bot.post_story(business_connection_id, content=..., active_period=...)
Checklist                                       → bot.send_checklist(business_connection_id, chat_id, checklist=...)
```

## The middleware vs filter hierarchy (CRITICAL)

aiogram 3.x routes one Update through a precise sequence. Getting this wrong causes handlers to fire out of order, duplicate invocations, or silently-swallowed errors.

### Execution order for a single Update

```
1. Dispatcher.update.outer_middleware chain (fires once per Update, before dispatch):
   a. ErrorsMiddleware            (built-in, outermost — catches everything for dp.errors())
   b. UserContextMiddleware       (built-in — caches event_from_user, event_chat, event_thread_id)
   c. FSMContextMiddleware        (built-in — injects `state: FSMContext` and `raw_state`)
   d. your dp.update.outer_middleware(...) registrations (in registration order)

2. Dispatcher internal: _listen_update picks the update_type (message/callback_query/...) and runs
   propagate_event starting from itself.

3. For the matched observer (e.g. `router.message`) on the current router:
   a. Root observer filters (via observer.filter(...)) — apply to EVERY handler in this observer;
      if any returns False, this WHOLE router's observer returns UNHANDLED.
   b. outer_middleware of the matched observer on THIS router AND ancestor routers,
      registered root-most first (reversed chain_head). Runs BEFORE filter matching — sees the event
      regardless of whether any handler will match.
   c. For each handler in registration order:
      i.  Handler-level filters (Command, StateFilter, F, BaseFilter). Any False → try next handler.
      ii. First handler with all filters passing:
          - inner middleware chain (observer.middleware on this router + ancestors) wraps the call.
          - handler invoked with kwargs = workflow_data ∪ middleware-injected data ∪ filter return dicts.
          - Return (even None) stops propagation.
          - raise SkipHandler → next handler on same observer.

4. If observer returns UNHANDLED, iterate self.sub_routers in insertion order, recursing.
   First non-UNHANDLED wins.

5. Tree returns UNHANDLED → aiogram logs "not handled" at debug level.
```

**Two key distinctions:**

- **Outer middleware** runs BEFORE filter matching — it sees every event reaching the router, even those no handler will match. Use for logging, access control, language detection.
- **Inner middleware** runs AFTER filters match, wraps the handler call itself. Use for injecting per-handler data that's expensive to compute and only needed if the handler runs.
- **Filters** are opt-in per handler (or per router via `router.message.filter(...)` for the root level). They decide whether a handler runs, not whether middleware runs.

**Registration helpers:**

```python
# Fires on every Update, across all types:
dp.update.outer_middleware(mw)

# Fires only on message updates reaching this router:
router.message.outer_middleware(mw)   # before filters
router.message.middleware(mw)         # after filters, wraps handler

# Fires only on callback_query updates:
router.callback_query.outer_middleware(mw)
router.callback_query.middleware(mw)
```

There is **no wildcard for update type** — register the same middleware on each update type you care about.

**Sub-router order matters.** `include_router(a); include_router(b)` means `a` is tried first. If `a` has a filter that eats all messages (e.g. a content-type filter on a dialog router), `b` never sees them. Command handlers must be on the sub-router registered BEFORE the content-filter sub-router.

**Built-in FSMContextMiddleware is outer on `dp.update`.** By the time your `router.message.outer_middleware` runs, `state: FSMContext` and `raw_state: str | None` are already in `data`.

Full details including the dispatcher's special role, `chain_head`/`chain_tail`, and `resolve_used_update_types`: `bot-aiogram-architecture.md`.
