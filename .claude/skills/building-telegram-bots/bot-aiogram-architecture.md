# aiogram 3.x Architecture

## Contents

- [Installed version check](#installed-version-check)
- [Version → Bot API mapping (key releases)](#version-bot-api-mapping-key-releases)
- [Router tree](#router-tree)
- [Dispatcher — the special root](#dispatcher-the-special-root)
- [Middleware registration surfaces](#middleware-registration-surfaces)
- [Exact execution order for one Update](#exact-execution-order-for-one-update)

Deep dive on Router/Dispatcher internals, middleware ordering, raw API access, Dishka integration, and aiogram-dialog. Reference for designing bot structure.

## Installed version check

```bash
python -c "import aiogram; print(aiogram.__version__, aiogram.__api_version__)"
```

Current latest (July 2026): **aiogram 3.30.0** supporting Bot API 10.2. Python 3.10–3.14. Uses aiohttp (not httpx). License MIT.

## Version → Bot API mapping (key releases)

| aiogram | Date | Bot API | Notable |
|---|---|---|---|
| 3.30.0 | 2026-07-17 | 10.2 | Rich Message blocks (`InputRichBlock*`, `InputMediaVoiceNote`), Ephemeral Messages (`is_ephemeral` commands, `receiver_user`) |
| 3.29.0 | 2026-06-14 | 10.1 | Rich Messages — `RichText*` / `RichBlock*` families for structured text and streamed AI replies |
| 3.28.0 | 2026-05-08 | 10.0 | Guest Mode (`answerGuestQuery`), reaction deletion, poll media |
| 3.27.0 | 2026-04-03 | 9.6 | Managed Bots, multi-correct polls, `CommandStart(deep_link=False)` rejects deep-link args |
| 3.26.0 | 2026-03-03 | 9.5 | `sendMessageDraft` universal, `setChatMemberTag`, `date_time` MessageEntity |
| 3.25.0 | 2026-02-10 | 9.4 | Colored buttons (`style`, `icon_custom_emoji_id`), `createForumTopic` in private chats, `setMyProfilePhoto` |
| 3.24.0 | 2026-01-02 | 9.3 | Topics in private chats (`has_topics_enabled`), `repostStory`, `UserRating`, `message_effect_id` on forward/copy |
| 3.23.0 | 2025-12-07 | 9.2 | **Breaking**: Py 3.9 dropped. Py 3.14 supported. Pydantic → 2.12 |
| 3.22.0 | 2025-08-17 | 9.2 | Direct Messages in channels (`DirectMessagesTopic`), `hmac.compare_digest` for initData |
| 3.21.0 | 2025-07-05 | 9.1 | Checklists, `getMyStarBalance`, `DirectMessagePriceChanged` |
| 3.20.0 | 2025-04-14 | 9.0 | Business Accounts, story methods (`postStory` etc.), gift management, `giftPremiumSubscription` |
| 3.15.0 | 2024-11-17 | 8.0 | Star subscriptions, Gifts, Mini App fullscreen/home-screen/location |
| 3.9.0 | 2024-07-06 | 7.6 | Paid media (`sendPaidMedia`) |
| 3.7.0 | 2024-05-31 | 7.4 | **Breaking**: removed `parse_mode` / `disable_web_page_preview` / `protect_content` kwargs on Bot → `DefaultBotProperties` |
| 3.3.0 | 2023-12-31 | 7.0 | Reactions, `ReplyParameters`, `LinkPreviewOptions`, chat boosts |
| 3.2.0 | 2023-11-24 | 6.9 | Scenes framework, `CHAT_TOPIC` FSM strategy |
| 3.0.0 | 2023-09-01 | 6.8 | Stable 3.x (Router tree, Pydantic v2, MagicFilter, `CallbackData`) |

Deprecation reminders for 3.25+:
- Bot constructor: use `Bot(token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))`. The direct `parse_mode=` kwarg was removed in 3.7.
- `RedisStorage.from_url(url)` — not the pre-3.0 `connection_pool` kwarg.
- Observer registration via `observer.register(handler, *filters)` doesn't accept `**kwargs` — raises `UnsupportedKeywordArgument`.

## Router tree

`Router` (`aiogram/dispatcher/router.py`) owns 23 observers — one per update type: `message`, `edited_message`, `channel_post`, `edited_channel_post`, `inline_query`, `chosen_inline_result`, `callback_query`, `shipping_query`, `pre_checkout_query`, `purchased_paid_media`, `poll`, `poll_answer`, `my_chat_member`, `chat_member`, `chat_join_request`, `message_reaction`, `message_reaction_count`, `chat_boost`, `removed_chat_boost`, `business_connection`, `business_message`, `edited_business_message`, `deleted_business_messages`, plus the root `update` observer.

Also: `startup: EventObserver`, `shutdown: EventObserver`, `parent_router`, `sub_routers: list[Router]`.

### Router API

- `include_router(router) -> router` — attach child (sets `parent_router`, appends to `sub_routers`). A router can be included **once only**; second include raises `RuntimeError`. Self-reference and cycles raise too.
- `include_routers(*routers)` — convenience variant.
- `resolve_used_update_types(skip_events=None) -> list[str]` — walks the whole tree and returns the sorted list of observer names with handlers. Use this for `set_webhook(allowed_updates=...)` or `start_polling(allowed_updates=...)`.
- `emit_startup(**kwargs)` / `emit_shutdown(**kwargs)` — recursive post-order through `sub_routers`. `router` kwarg injected automatically.
- `chain_head` — generator from `self` up through parents.
- `chain_tail` — generator from `self` down through all descendants (pre-order DFS).
- `propagate_event(update_type, event, **kwargs)` — dispatches to this router's observer; if observer returns `UNHANDLED`, walks `sub_routers` in insertion order; stops on first non-UNHANDLED.

## Dispatcher — the special root

`Dispatcher(Router)` (`aiogram/dispatcher/dispatcher.py`) is the root router. Differences from plain `Router`:

**Constructor:**
```python
Dispatcher(
    storage=None,                    # BaseStorage | None
    fsm_strategy=FSMStrategy.USER_IN_CHAT,
    events_isolation=None,           # BaseEventIsolation | None
    disable_fsm=False,
    name=None,
    **kwargs,                         # stored into workflow_data
)
```

**Built-in outer middlewares on `self.update`**, registered in this exact order at construction:

1. `ErrorsMiddleware(self)` — catches unhandled exceptions, dispatches to user-registered `dp.errors(...)` handlers.
2. `UserContextMiddleware()` — caches `event_from_user`, `event_chat`, `event_thread_id`, `event_business_connection_id` into `data` so FSM and everyone downstream get them free.
3. `FSMContextMiddleware(storage, strategy, events_isolation)` — unless `disable_fsm=True`. Injects `state: FSMContext` and `raw_state: str | None`.

**Dispatcher `.parent_router` is forced to `None`** — its setter raises. You cannot include a Dispatcher into another router.

**`workflow_data`** — any `**kwargs` passed to Dispatcher constructor, plus anything assigned via `dp["key"] = value`, merged into every handler's call kwargs. Classic pattern: `dp["dishka_container"] = container`, then access via `dispatcher["dishka_container"]` in startup hooks (where Dishka middleware doesn't inject).

### Dispatcher API

- `feed_update(bot, update, **kwargs)` — canonical entry point.
- `feed_raw_update(bot, update_dict, **kwargs)` — accepts a raw dict (from webhook JSON).
- `feed_webhook_update(bot, update, _timeout=55, **kwargs)` — webhook variant. If handler exceeds 55 s, responds 200 OK immediately and continues in background. Logs `RuntimeWarning`. Docstring states: "Telegram is waiting for response only first 60 seconds and then re-send update."
- `start_polling(*bots, polling_timeout=10, handle_as_tasks=True, backoff_config=DEFAULT_BACKOFF_CONFIG, allowed_updates=UNSET, handle_signals=True, close_bot_session=True, tasks_concurrency_limit=None, **kwargs)`:
  - `allowed_updates=UNSET` → auto-resolved via `resolve_used_update_types()`.
  - `tasks_concurrency_limit` (3.20+) — `asyncio.Semaphore` cap on concurrent update handlers.
  - `backoff_config` — 1 s → 5 s, factor 1.3, jitter 0.1 for `getUpdates` retry on error.
  - Handles SIGTERM/SIGINT for graceful stop.
- `run_polling(...)` — sync wrapper; uses `uvloop` via `asyncio.Runner` if installed, else `asyncio.run`.
- `stop_polling()` — coro; sets stop signal.

## Middleware registration surfaces

```python
# Dispatcher-level outer — runs once per Update, before dispatch to type-specific observer:
dp.update.outer_middleware(mw)
dp.update.outer_middleware.register(mw)   # equivalent

# Per-update-type outer — runs before handler filter matching:
router.message.outer_middleware(mw)
router.callback_query.outer_middleware(mw)

# Per-update-type inner — runs AFTER filters match, wraps handler invocation:
router.message.middleware(mw)
router.callback_query.middleware(mw)
```

**Crucial:**
- `dp.update.X` fires once per Update **before** the update-type split.
- `router.message.X` fires per Message update reaching that router. No wildcard across types — register separately for each type you care about.
- Parent router outer middleware is inherited by children automatically. `_resolve_middlewares` walks `chain_head` in reverse (root-most first) so root middleware wraps innermost-first (= outermost overall).

## Exact execution order for one Update

```
1. Dispatcher.update.outer_middleware chain:
   a. ErrorsMiddleware       (built-in, outermost)
   b. UserContextMiddleware  (built-in)
   c. FSMContextMiddleware   (built-in, unless disable_fsm=True)
   d. user-registered dp.update.outer_middleware (in registration order)

2. Dispatcher.update handler runs → _listen_update → detects update_type → propagate_event.

3. For the matched observer on the current router:
   a. Root filters on the observer (observer.filter(...)) — applied to EVERY handler in this observer;
      if any returns False, this WHOLE router's observer returns UNHANDLED early.
   b. outer_middleware for this observer on THIS router + all ancestors,
      root-most first (reversed chain_head). Wraps BEFORE filter matching — sees the event
      whether or not any handler will match.
   c. For each handler in registration order:
       i.  Handler filters (Command, StateFilter, F, BaseFilter). Any False → try next handler.
       ii. First handler with all filters passing:
           - inner middleware chain (observer.middleware on this router + ancestors) wraps the call.
           - handler invoked with kwargs = workflow_data ∪ middleware-injected data ∪ filter return dicts.
           - Any return (including None) stops propagation.
           - raise SkipHandler → loop to next handler in same observer.

4. If this router's observer returns UNHANDLED, iterate self.sub_routers in insertion order, recursing.
   First non-UNHANDLED wins.

5. Tree returns UNHANDLED → aiogram logs "not handled" at DEBUG level.
```

**Terminology traps:**
- "Outer middleware" = runs BEFORE filter matching; can short-circuit before any handler is considered.
- "Inner middleware" = runs AFTER filters match; wraps the handler call itself.
- "Handler filters" vs "router filters" — at the Dispatcher `update` level they're the same (dp.update's only handler is `_listen_update`).
