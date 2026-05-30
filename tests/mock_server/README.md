# Mock Telegram Server

Stateful fake Telegram Bot API server for fast, deterministic integration testing.

## Version compatibility

Mock supports the **Bot API 9.5 surface** used by aiogram 3.25–3.27.

| Method group | State | Validation |
|---|---|---|
| `sendMessage` / `editMessageText` | Stateful | text ≤ 4096, parse_mode HTML allowlist, callback_data ≤ 64 bytes |
| `sendMessageDraft` (9.5+ text streaming) | Stateful (per `draft_id`, not a real message) | text ≤ 4096, parse_mode HTML allowlist |
| `editMessageReplyMarkup` | Stateful | callback_data ≤ 64 bytes |
| `sendPhoto` / `sendVideo` / `sendVideoNote` / `sendDocument` / `sendMediaGroup` | Stateful | caption ≤ 1024, parse_mode HTML allowlist, callback_data ≤ 64 bytes |
| `editMessageCaption` / `editMessageMedia` | Stateful | (same caption rules) |
| `deleteMessage` / `deleteMessages` | Stateful | — |
| `createForumTopic` / `editForumTopic` / `closeForumTopic` / `reopenForumTopic` | Stateful | — |
| `pinChatMessage` | Stateful | — |
| `setMyName` / `setMyDescription` / `setMyShortDescription` | Stateful (per-language) | — |
| `getMyName` / `getMyDescription` / `getMyShortDescription` | Stateful (reads BotProfile) | — |
| `answerCallbackQuery` / `getFile` / `getMe` / `setMyCommands` / `deleteMyCommands` / `setWebhook` / `deleteWebhook` / `getUpdates` / `sendChatAction` | Stateless | — |

## Out of scope

- Bot API 9.6 managed-bots
- Sticker / animation / voice / audio / location / venue / contact / poll
- `forwardMessage` / `copyMessage`
- Chat administration (ban / restrict / promote)

If production code starts using one of these, add a handler in `tests/mock_server/methods/` and re-route in `server.py::_route_method`.

## Validators

Pure functions in `tests/mock_server/validators.py`. Each returns `ValidationError | None`. The route layer constructs the 400 response; aiogram's session translates 400 → `TelegramBadRequest` for the test code to catch via `pytest.raises`.

| Validator | Limit | Telegram error string |
|---|---|---|
| `validate_callback_data_size` | 64 UTF-8 bytes | `Bad Request: BUTTON_DATA_INVALID` |
| `validate_text_length` | 4096 chars | `Bad Request: MESSAGE_TOO_LONG` |
| `validate_caption_length` | 1024 chars | `Bad Request: MEDIA_CAPTION_TOO_LONG` |
| `validate_html_parse_mode` | Telegram HTML allowlist | `Bad Request: can't parse entities` |

HTML allowlist: `b`, `strong`, `i`, `em`, `u`, `ins`, `s`, `strike`, `del`, `code`, `pre`, `a`, `tg-emoji`, `tg-spoiler`, `blockquote`. Entity refs: `&lt;`, `&gt;`, `&amp;`, `&quot;`, numeric `&#NNN;` / `&#xHEX;`.

## Helpers

See `tests/mock_server/helpers.py` for the public assertion helper API (Phase S8 Task 2). Each helper has a meta-test in `tests/mock_server/tests/test_helpers.py`.
