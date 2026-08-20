---
name: building-telegram-bots
description: "Telegram bot development: Bot API and aiogram 3, the Mini App SDK, and this repo's mock Telegram server, split into parts. Use when writing handlers, middleware, filters, FSM, keyboards, forum topics, webhooks, callback queries, deep links, Stars payments, paid media, reactions, business mode, text streaming or rate limiting (telegram-features); when writing Mini App front-end code against window.Telegram.WebApp — MainButton, BackButton, CloudStorage, HapticFeedback, viewport and initData HMAC validation (telegram-webapp); and when writing handler tests with MockTelegramBot, FakeTelegramServer, UpdateBuilder or ChatState (mock-telegram-server). Also for debugging 'message is not modified', TelegramRetryAfter 429 flood limits, TelegramConflictError double polling and callback_data 64-byte limits. Reach for it even on a one-line handler or button change that seems too small to need it: version gates, middleware order and the 64-byte callback limit are where silent production bugs come from."
---

# Building Telegram Bots

A router, not a reference. Every part below is ≤250 lines and stands alone: open the ONE
its routing line names, not the group. Parts are terminal — none links to another.

Find a topic fast: `grep -il "<concept>" .claude/skills/building-telegram-bots/*.md`

## Parts

### Start here

- [bot.md](bot.md) — open first for any bot work: which library, which aiogram version, which send method, and the middleware-vs-filter execution order
- [bot-core-patterns.md](bot-core-patterns.md) — open when you want a working skeleton: Bot + Dispatcher + handler, CallbackData, colored buttons, LLM streaming
- [bot-gotchas.md](bot-gotchas.md) — open once end-to-end before shipping: the exhaustive surprise list
- [bot-donts.md](bot-donts.md) — open for the short do-NOT list and how to check the installed aiogram version

### aiogram framework

- [bot-aiogram-architecture.md](bot-aiogram-architecture.md) — open when designing router structure or debugging "why didn't my handler fire?": router tree, dispatcher, middleware surfaces, exact execution order
- [bot-aiogram-integrations.md](bot-aiogram-integrations.md) — open when wiring aiogram to something else: raw API calls for unsupported methods, Dishka DI, aiogram-dialog, scenes, aiohttp, long polling
- [bot-aiogram-application-patterns.md](bot-aiogram-application-patterns.md) — open when structuring a whole app, or when you need aiogram's own source files to debug
- [bot-filters.md](bot-filters.md) — open when writing filters: Command, StateFilter, magic `F`, custom BaseFilter, ChatMemberUpdated, exception filters
- [bot-fsm.md](bot-fsm.md) — open when a flow has steps: FSM states, FSMContext, FSMStrategy, storage backends, key builders, event isolation, scenes

### Messages, buttons, topics

- [bot-messages.md](bot-messages.md) — open when editing, deleting or reacting: time limits, setMessageReaction, LinkPreviewOptions, ReplyParameters, message effects
- [bot-message-formatting.md](bot-message-formatting.md) — open when sending albums or formatted text: media groups, parse modes, entities, length limits
- [bot-keyboards.md](bot-keyboards.md) — open when building keyboards: inline vs reply builders, every button field, colored buttons, switchInlineQueryChosenChat
- [bot-callback-data.md](bot-callback-data.md) — open when designing callback payloads and fighting the 64-byte budget
- [bot-callback-queries.md](bot-callback-queries.md) — open when a button must answer: answerCallbackQuery, CallbackAnswerMiddleware, middleware order with throttling
- [bot-forum-topics.md](bot-forum-topics.md) — open when working with topics: supergroup forums, channel Direct Messages topics, private-chat topics with the bot
- [bot-text-streaming.md](bot-text-streaming.md) — open when streaming LLM output: sendMessageDraft vs the edit loop, and the hybrid pattern
- [bot-commands-info.md](bot-commands-info.md) — open when setting the bot's commands, name, description or profile photo, with scopes and language codes
- [bot-commands-startup-and-menu.md](bot-commands-startup-and-menu.md) — open when commands do not refresh, or when wiring the menu button at startup: client caching, the startup pattern, managed bots
- [bot-deep-linking.md](bot-deep-linking.md) — open when building `t.me` start links: payload rules, group/app modes, referral attribution

### Errors, limits, delivery

- [bot-error-handling.md](bot-error-handling.md) — open when Telegram returns an error: the full exception tree, HTTP status mapping, every 400 error string, 401/403/404/409/413/429
- [bot-error-matrix-and-limits.md](bot-error-matrix-and-limits.md) — open when deciding what to catch and what to retry: the error matrix plus the rate-limit quick reference
- [bot-retry-and-recovery.md](bot-retry-and-recovery.md) — open when calls fail transiently: 5xx and network errors, the retry decision matrix, stamina, the global error handler
- [bot-rate-limits.md](bot-rate-limits.md) — open when you need the actual numbers: send limits, answer windows, batch and length limits, file sizes, 429 handling
- [bot-throttling.md](bot-throttling.md) — open when users double-click or a broadcast floods: TTLCache dedup, aiolimiter broadcast pacing
- [bot-retry-middleware.md](bot-retry-middleware.md) — open when retry belongs at the session layer: centralized retry middleware, per-handler flags, per-chat write budgets
- [bot-webhooks.md](bot-webhooks.md) — open when setting up delivery: setWebhook, secret_token, allowed_updates, FastAPI and aiohttp integration
- [bot-webhook-operations.md](bot-webhook-operations.md) — open when a webhook misbehaves: timeouts, switching from polling, getWebhookInfo, signals, debugging silence

### Payments, media, business

- [bot-stars-payments.md](bot-stars-payments.md) — open when charging Stars: sendInvoice, createInvoiceLink, the invoice lifecycle, refunds, balance
- [bot-stars-gifts-and-broadcast.md](bot-stars-gifts-and-broadcast.md) — open when gifting Premium or paying for broadcast reach, plus the end-to-end implementation pattern
- [bot-paid-media.md](bot-paid-media.md) — open when putting media behind a paywall: sendPaidMedia, InputPaidMedia, the purchase update
- [bot-gifts-stories.md](bot-gifts-stories.md) — open when sending gifts or posting stories, including unique gifts and bot-owned gifts
- [bot-business-mode.md](bot-business-mode.md) — open when the bot acts for a business account: business_connection_id, BusinessBotRights, account management

### Mini Apps (bot side and front end)

- [bot-mini-apps.md](bot-mini-apps.md) — open for the BOT half of a Mini App: answerWebAppQuery, setChatMenuButton, web_app_data, initData HMAC validation
- [bot-mini-app-links.md](bot-mini-app-links.md) — open for direct-link Mini Apps (`startapp`), fullscreen, home screen, biometrics, prepared messages
- [miniapp.md](miniapp.md) — open for the FRONT-END half: the lifecycle, MainButton, BackButton, sendData, CloudStorage, haptics, popups
- [miniapp-theme-and-viewport.md](miniapp-theme-and-viewport.md) — open when the app looks wrong: theme variables, viewport height instead of 100vh, fullscreen, feature detection, event cleanup
- [miniapp-api-reference.md](miniapp-api-reference.md) — open when you need the exact SDK surface: WebApp properties and methods
- [miniapp-api-components.md](miniapp-api-components.md) — open when using an SDK object: BottomButton, BackButton, SettingsButton, haptics, the three storages, biometrics, sensors, location
- [miniapp-api-events-and-types.md](miniapp-api-events-and-types.md) — open when subscribing to SDK events or checking a payload's type
- [miniapp-auth-validation.md](miniapp-auth-validation.md) — open when validating initData: HMAC-SHA-256, Ed25519, auth_date expiry, the Python implementation
- [miniapp-auth-fastapi.md](miniapp-auth-fastapi.md) — open when that validation must become a FastAPI dependency
- [miniapp-platform-gotchas.md](miniapp-platform-gotchas.md) — open when it breaks on one platform only: iOS, Android and desktop WebView differences
- [miniapp-sdk-pitfalls.md](miniapp-sdk-pitfalls.md) — open when the SDK misbehaves: lifecycle mistakes, MainButton pitfalls, sendData limitations
- [miniapp-storage-and-events.md](miniapp-storage-and-events.md) — open when state or listeners leak: CloudStorage vs localStorage, handler leaks, initData mistakes, debugging setup
- [miniapp-version-history.md](miniapp-version-history.md) — open when checking which Bot API version added a Mini App feature

### Testing bots (this repo's mock server)

- [mock-server.md](mock-server.md) — open when writing a handler test: MockTelegramBot quick start and the MockHolder + TestProvider DI setup
- [mock-server-topics-and-coverage.md](mock-server-topics-and-coverage.md) — open when testing forum topics, when a mock call fails, or before running `/mock-sync`
- [mock-server-api-coverage.md](mock-server-api-coverage.md) — open to check whether the mock serves a method, or to add one
- [mock-server-bot-api.md](mock-server-bot-api.md) — open when choosing between MockBot and MockTelegramBot

### Beyond the Bot API

- [bot-alt-libraries.md](bot-alt-libraries.md) — open when the Bot API cannot do it: MTProto libraries, hybrid patterns, files over the size cap
- [bot-api-versions.md](bot-api-versions.md) — open to look up which Bot API version added a feature, and which aiogram release carries it
