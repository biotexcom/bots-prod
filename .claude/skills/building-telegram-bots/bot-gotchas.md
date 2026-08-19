# Gotchas — The Long List

## Contents

- [Exceptions and errors](#exceptions-and-errors)
- [Rate limits](#rate-limits)
- [Buttons and keyboards](#buttons-and-keyboards)
- [Callbacks](#callbacks)
- [Forum topics](#forum-topics)
- [Messages](#messages)
- [Reactions](#reactions)
- [Webhooks](#webhooks)
- [Text streaming](#text-streaming)
- [Mini Apps](#mini-apps)
- [Business Mode](#business-mode)
- [Payments (Stars)](#payments-stars)
- [Deep linking](#deep-linking)
- [Commands and bot info](#commands-and-bot-info)
- [FSM and storage](#fsm-and-storage)
- [aiogram misc](#aiogram-misc)
- [Miscellaneous](#miscellaneous)
- [Checklists (9.1+)](#checklists-91)
- [General advice](#general-advice)

Exhaustive list of Telegram / aiogram surprises. Read end-to-end once before shipping. Each entry is a real thing that caused a production bug.

## Exceptions and errors

1. **`"message is not modified"` must log at DEBUG, not warning.** It fires every time a user spams a refresh button with identical content. Warning level floods error topics.
2. **`TelegramNotFound`, not `TelegramBadRequest`** for `"message to edit not found"`. Two different exception types for the same user-facing cause — the user deleted the message.
3. **Never catch `TelegramUnauthorizedError`.** Token revoked — crash loud so monitoring sees it.
4. **Never catch `TelegramConflictError`.** Two pollers or getUpdates+webhook conflict — deployment bug, crash.
5. **`TelegramRetryAfter.retry_after` is an int (seconds).** It's on the exception attribute, not in `description` string. Don't try to regex the message.
6. **aiogram auto-retries `TelegramRetryAfter` ONLY for `getUpdates`.** User-initiated calls raise — you must handle.
7. **Error handlers (`dp.errors(...)`) CANNOT raise.** Uncaught exceptions inside them are logged and swallowed. Don't put risky logic in an error handler.
8. **`TelegramMigrateToChat` isn't an error — it's a migration.** Update DB with `exc.migrate_to_chat_id`, retry the call with the new id.
9. **`ClientDecodeError`** = Telegram returned bad JSON. Infrastructure incident; don't swallow.

## Rate limits

10. **429 retry_after is in `parameters`, not top-level.** aiogram parses correctly; if you call raw API, beware.
11. **Rate limits are token-bucket since Bot API 7.0 (Jan 2025).** Bursts above the nominal rate get 429 with accurate `retry_after`.
12. **30 msg/sec is bot-wide.** Per-chat is 1/sec private, 20/min group.
13. **`editMessageText` rate limits too** (~1/sec per chat). Streaming via `editMessageText` chokes fast — use `sendMessageDraft` if available.
14. **Paid broadcasts require bot Star balance.** Running out mid-broadcast kills delivery silently.

## Buttons and keyboards

15. **`callback_data` is 1–64 UTF-8 BYTES**, not characters. Unicode eats budget fast.
16. **Exceeding 64 bytes raises `ValueError` at `CallbackData.pack()` — good.** Exceeding with raw callback_data string raises `TelegramBadRequest: BUTTON_DATA_INVALID` at send time — test at the boundary.
17. **`style` and `icon_custom_emoji_id` are orthogonal** to the action field. "Exactly one action field" rule stays; style/icon are additions. Bot API 9.4+.
18. **`icon_custom_emoji_id` requires bot owner to have Telegram Premium.** Otherwise setting it errors.
19. **`pay` button must be first in first row.** Places elsewhere error.
20. **WebApp buttons must be inline, not reply, in groups.** `INLINE_KEYBOARD_EXPECTED` otherwise. Reply-keyboard WebApp only in private.
21. **Bot username/domain must be registered** with @BotFather (`/setdomain`) for WebApp URL to work. Otherwise `BOT_DOMAIN_INVALID`.
22. **Reply keyboards in groups need `selective=True`** or they appear to everyone (they don't — Telegram shows them only to addressed users — but without `selective`, addressing is off).
23. **`CallbackQuery.message` can be `InaccessibleMessage`** for very old buttons. Check `isinstance(cb.message, Message)` before `.edit_text()`.

## Callbacks

24. **Must answer `CallbackQuery` within 15 seconds** or spinner stays on button forever. Use `CallbackAnswerMiddleware(pre=True)` to answer instantly.
25. **Don't call `callback.answer()` twice.** Second call raises `CallbackAnswerException`. Pre-middleware already answered.
26. **`answerCallbackQuery.url` restricted** to `t.me/<bot>?start=...` or declared game URL. Arbitrary URLs rejected.
27. **`pre=False` + `callback_answer.text`** is the only way to do dynamic text. With `pre=True` the answer is already sent.
28. **Decorator order matters**: `@router.callback_query(...)` → `@flags.callback_answer(...)` → `@inject` → `async def`. Wrong order breaks flag detection.

## Forum topics

29. **`message_thread_id=1` is the General topic.** Has its own methods (`editGeneralForumTopic` etc.). Don't call regular topic methods on thread 1.
30. **`forum_topic_created` service message is undeletable.** Also `channel_chat_created`, `group_chat_created`, `supergroup_chat_created`. Plan UX around.
31. **`editForumTopic(icon_custom_emoji_id="")` REMOVES the icon.** Omit the field to keep.
32. **`deleteForumTopic` is irreversible.** Deletes topic AND all its messages.
33. **Private chat topics need `User.has_topics_enabled=True`.** User must opt in via @BotFather. Check before calling `createForumTopic(user_id, ...)`.
34. **Topic creation in private chats (9.4+) doesn't need admin rights** — the bot controls its own topics in its DMs.
35. **FSM state leaks across topics without `FSMStrategy.USER_IN_TOPIC`.** Multiple concurrent topic flows by the same user share state — bug.

## Messages

36. **Bot's own messages have no 48h edit limit** — that's only for user messages in groups. Bots can edit own messages years later.
37. **Cannot edit other bots' or users' messages.** Only your own.
38. **`deleteMessages` batch** is max 100 IDs, same chat, per call.
39. **Service messages** (`new_chat_members`, `left_chat_member`, etc.) deletable with `can_delete_messages`; forum_topic_created / *_chat_created are NEVER deletable.
40. **Dice in private chat: can't delete for 24 hours** after sending. Telegram reserves the animation window.
41. **`parse_mode="MarkdownV2"` requires escaping** `_ * [ ] ( ) ~ \` > # + - = | { } . !` everywhere. Partial escape = `can't parse entities` error.
42. **`message_effect_id` works ONLY in private chats.** Silently ignored in groups/channels — not raised as error.
43. **`LinkPreviewOptions.is_disabled=True` wins** over other LinkPreviewOptions fields.
44. **`ReplyParameters.quote` must be exact substring** of the replied-to message text. Whitespace and case matter.
45. **`ReplyParameters.quote_position` is UTF-16 offset**, not character offset. For ASCII it matches; for emoji/CJK it doesn't.
46. **Cross-chat `ReplyParameters` NOT allowed for business** accounts.

## Reactions

47. **Bots CANNOT set `ReactionTypePaid`.** Only users (via MTProto). Bots can only receive aggregate counts via `message_reaction_count`.
48. **`message_reaction` updates require BOTH** `allowed_updates=["message_reaction", ...]` AND bot admin in groups/supergroups.
49. **`ReactionTypeCustomEmoji`** requires the custom_emoji_id to be in the chat's allow list (Premium user emoji, or channel-curated).
50. **`is_big=True` only applies to the first reaction.** Ignored when removing.

## Webhooks

51. **Telegram waits ~60 seconds** for webhook response. aiogram's internal timeout is 55s — after that responds 200 and continues handler in background.
52. **`secret_token` is mandatory in production.** Without it, anyone who finds your webhook URL can POST fake updates.
53. **`allowed_updates=[]` means "all EXCEPT opt-in-required".** Opt-in-required: `chat_member`, `message_reaction`, `message_reaction_count`, `business_*`, `chat_boost`, `removed_chat_boost`, `purchased_paid_media`. Must be explicitly listed.
54. **`TelegramConflictError` on polling startup** = webhook still set. Call `delete_webhook` first.
55. **Webhook URL must be HTTPS on port 443/80/88/8443.** Nothing else.
56. **`TokenBasedRequestHandler` leaks token to proxy logs.** Don't use it.

## Text streaming

57. **`sendMessageDraft` MUST be finalized** with `sendMessage` or `editMessageText`. Otherwise draft stays as draft — no reactions, no replies.
58. **Consistent `draft_id`** across calls — regenerating mid-stream starts a NEW draft.
59. **`sendMessageDraft` was restricted in 9.3, universal in 9.5.** Version-gate or have a fallback.
60. **`editMessageText` streaming** hits ~1/sec per chat limit. Identical text raises `"message is not modified"`.

## Mini Apps

61. **aiogram's `safe_parse_webapp_init_data` does NOT check `auth_date` expiration.** Add your own 300-second freshness check, else initData replay is possible forever.
62. **initData sorted alphabetically by key** before HMAC. Sort order matters.
63. **HMAC uses `secret_key = HMAC_SHA256(b"WebAppData", bot_token)`**, then that is used as the actual HMAC key for `data_check_string`. Two-stage.
64. **Ed25519 signature (9.0+)** is separate from HMAC — use for token-isolated verifiers.
65. **Fullscreen / Home Screen / BiometricManager are client-side only.** No bot API for them.
66. **`?startapp=` opens Main Mini App** only if it's configured via @BotFather. Otherwise falls through to `/start`.

## Business Mode

67. **Every act-as-user call needs `business_connection_id`.** Forgetting means bot sends as itself — silently wrong.
68. **`BusinessBotRights` can be reduced without a new `business_connection` update.** Check current rights before acting.
69. **Cross-chat `ReplyParameters` not allowed in business.**
70. **When user disables the bot** (`is_enabled=False`), sends fail. Check or catch.

## Payments (Stars)

71. **`currency="XTR"` requires `provider_token=""`** (empty string, not None in some versions). Wrong provider_token = `PAYMENT_PROVIDER_INVALID`.
72. **`pre_checkout_query` must be answered within 10 seconds.** Otherwise payment fails silently.
73. **`refund_star_payment` uses `telegram_payment_charge_id`** from the payment, not `provider_payment_charge_id`.
74. **`edit_user_star_subscription` needs the charge_id from the FIRST payment** of the subscription, not a later renewal.
75. **`giftPremiumSubscription` prices are fixed**: 1000/3mo, 1500/6mo, 2500/12mo. Other combos fail.

## Deep linking

76. **Payload max 64 chars AFTER URL encoding.** `?start=hello world` → `hello%20world` = 13 chars.
77. **Allowed chars in payload: `A-Z a-z 0-9 _ -` only.** Use base64url (no padding).
78. **`CommandStart(deep_link=False)` in aiogram 3.27+ rejects** `/start <payload>`. Pre-3.27 accepted silently.
79. **`CommandStart(deep_link_encoded=True)` raises `ValueError`** on malformed base64. Wrap in try/except.
80. **`?startgroup=` only fires `/start`** if bot has `can_receive_commands` right.

## Commands and bot info

81. **`setMyDescription` cache is ~5 min client-side.** Changes not immediate.
82. **`setMyCommands` per `(scope, language_code)` caps at 100** commands.
83. **`BotCommand.command` must match `[a-z0-9_]{1,32}`.** Uppercase or dashes = `BOT_COMMAND_INVALID`.
84. **`BotCommandScopeChatAdministrators` is UI-only.** Don't rely on it for security — validate in handler.
85. **`setMyName=""` with language_code="ru"` removes the Russian override**, not the default name.

## FSM and storage

86. **`MemoryStorage` loses state on restart.** Use `RedisStorage` in production.
87. **`StateFilter` defaults to `None`**. A handler without StateFilter only matches when state is None. Use `StateFilter("*")` for any state.
88. **`DefaultKeyBuilder(with_bot_id=True)` required for multi-bot shared Redis.** Otherwise keys collide.
89. **`destiny != "default"` requires `with_destiny=True`** on `DefaultKeyBuilder`, else `ValueError`.
90. **Scenes store history under destiny `"scenes_history"`** (max 10 entries).
91. **Event isolation with `RedisEventIsolation` prevents races** on rapid same-user updates. `DisabledEventIsolation` (default) allows them.
92. **`FSMStrategy.USER_IN_TOPIC` is mandatory for forum topics.** Without it, concurrent topic flows share state.
93. **Storage writes go to Redis — plan TTL.** `state_ttl=None` means forever. Stale state in Redis without cleanup = memory leak.

## aiogram misc

94. **Router can be `include_router`'d ONCE.** Second include raises `RuntimeError`.
95. **Parent router outer middleware is inherited by children.** Child can't "uninstall" parent's middleware.
96. **Outer middleware runs BEFORE filter matching.** Can short-circuit before any handler is considered.
97. **`propagate_event` stops on first non-UNHANDLED response.** Including `None`. To try the next handler in the same observer, `raise SkipHandler`.
98. **Sub-router order matters.** `include_router(a); include_router(b)` — a tried first. Content-filter sub-router must come AFTER command sub-router.
99. **`message.from_user` can be None** for channel posts, some service messages, anonymous admins. Use `event_from_user` from UserContextMiddleware for safety.
100. **`bot.session.middleware(mw)` applies to EVERY call** including aiogram-dialog internals. Central place for retry/logging.

## Miscellaneous

101. **`message_effect_id` list is undocumented.** Capture IDs from incoming user messages with effects, reuse.
102. **Custom emoji in bot messages** (Bot API 9.4+) require bot owner Premium.
103. **Paid broadcasts enable via @BotFather.** Not via API call.
104. **`ParseMode.HTML` is the default recommendation** over MarkdownV2 — less escape-prone.
105. **`protect_content=True` prevents forwarding/saving** — applies to every message sent with that flag.
106. **`disable_notification=True` sends silently** — no sound, no vibration.
107. **Video `cover` and `start_timestamp` (8.3+)** let you set a specific frame as the video's thumbnail.
108. **`sendChatAction("typing")` lasts ~5 seconds** or until you send a message. Don't call in a tight loop.
109. **`bot.send_media_group` returns `list[Message]`**, one per item. Storing IDs requires handling the list.
110. **`FSInputFile.chunk_size=65536` (default)** — if you need small-chunked uploads for progress reporting, lower it, but performance degrades.

## Checklists (9.1+)

111. **`sendChecklist` is Business-mode only initially**, broadens later. Verify version.
112. **`editMessageChecklist`** only edits the checklist, not surrounding text.
113. **`ChecklistTask.id` is your identifier** — use it in `ReplyParameters.checklist_task_id`.

## General advice

114. **Always `drop_pending_updates=True` on boot** — especially after crashes. Prevents replay of stale actions.
115. **Store bot username cached** from `get_me()` at startup. Don't call `get_me()` repeatedly.
116. **Log but never propagate sensitive data** (tokens, PII) in error handlers.
117. **Test at the boundary** — worst-case callback_data sizes, max-length usernames, 64-char deep links — unit tests catch these.
118. **Keep a feature-flag / version check** for new-ish features like `sendMessageDraft`, colored buttons. Graceful degradation wins.
