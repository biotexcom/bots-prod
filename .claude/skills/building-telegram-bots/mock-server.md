# Mock Telegram Server

## Contents

- [When to Use What](#when-to-use-what)
- [MockTelegramBot — Quick Start](#mocktelegrambot-quick-start)
- [DI Setup Pattern (MockHolder + TestProvider)](#di-setup-pattern-mockholder-testprovider)

A stateful fake Telegram Bot API server for fast, deterministic integration testing of aiogram bots. No network, no real Telegram — tests run in milliseconds.

Located at `tests/mock_server/` in the project.

## When to Use What

| Component | Purpose | When |
|-----------|---------|------|
| **MockTelegramBot** | Full E2E handler tests | Testing handlers with dispatcher, DI, middleware |
| **MockBot** | Lightweight service tests | Testing services/workers that call `bot.send_message()` directly |
| **MockHolder + TestProvider** | DI setup for handler tests | Mocking repositories, services, Redis for Dishka injection |

## MockTelegramBot — Quick Start

```python
from tests.mock_server import MockTelegramBot

async with MockTelegramBot(dp) as bot:
    # Simulate user sending /start
    await bot.send_message("/start")

    # Check bot response
    last = bot.get_last_bot_message()
    assert last is not None
    assert "Инструкция" in last.text

    # Click inline button by visible text
    await bot.click_button_by_text("Понятно")

    # Verify bot edited/sent new message
    bot.assert_last_bot_message_contains("Батч")
```

### Constructor

```python
MockTelegramBot(
    dispatcher: Dispatcher,          # required — aiogram dispatcher to feed updates into
    user_id: int = 123456789,        # test user ID
    chat_id: int | None = None,      # defaults to user_id
    chat_type: str = "private",      # "private" or "supergroup" (for forum topics)
    message_thread_id: int | None = None,  # forum topic thread ID
    language_code: str = "ru",       # wired into UpdateBuilder — drives LangMiddleware
)
```

### User Actions

| Method | Simulates |
|--------|-----------|
| `await bot.send_message("text")` | User types text |
| `await bot.send_photo(file_id, caption)` | User sends photo |
| `await bot.send_video(file_id, caption, duration)` | User sends video |
| `await bot.send_video_note(file_id, duration)` | User sends round video |
| `await bot.send_document(file_id, file_name, mime_type)` | User sends file |
| `await bot.click_button("callback_data")` | User clicks button by callback_data |
| `await bot.click_button_by_text("Button Text")` | User clicks button by visible text (preferred) |
| `await bot.click_button_at(row, col)` | User clicks button by grid position (0-indexed) |

`click_button_by_text` searches all bot messages (newest first) for matching button text. Raises `ButtonNotFoundError` if not found. Prefer this over raw `click_button("callback_data")` — it's more readable and doesn't couple tests to implementation details.

### Inspecting Bot Responses (ChatState-based — preferred)

| Method | Returns |
|--------|---------|
| `bot.get_conversation()` | All messages (user + bot) in order |
| `bot.get_bot_messages()` | Only bot responses |
| `bot.get_user_messages()` | Only user messages |
| `bot.get_last_bot_message()` | Latest bot `StoredMessage` or `None` |
| `bot.get_message(message_id)` | Specific message by ID |
| `bot.get_message_count()` | Total message count |

`get_conversation()`, `get_bot_messages()`, `get_user_messages()`, and `get_message_count()` accept `include_deleted: bool = False` to include soft-deleted messages. `get_last_bot_message()` and `get_message(message_id)` do not take this parameter.

### Inspecting Bot Responses (Tracker-based — legacy)

| Method | Returns |
|--------|---------|
| `bot.get_sent_messages()` | All `sendMessage` API calls as `TrackedRequest` |
| `bot.get_edited_messages()` | All `editMessageText` calls |
| `bot.get_deleted_messages()` | All `deleteMessage` calls |
| `bot.get_callback_answers()` | All `answerCallbackQuery` calls |
| `bot.get_last_text()` | Text from last `sendMessage` |

**When to use which:** ChatState tracks the *result* (what the conversation looks like). Tracker tracks the *API calls* (what the bot did). Use ChatState for "what did the user see?" assertions. Use Tracker for "did the bot call deleteMessage?" assertions.

### Assertion Helpers

```python
bot.assert_message_sent()                          # at least one message sent
bot.assert_message_contains("text")                # last message contains text
bot.assert_last_bot_message_contains("text")       # last BOT message contains text
bot.assert_last_bot_message_has_button("Понятно")  # button exists
bot.assert_last_bot_message_has_NO_button("Звонок") # button does NOT exist
bot.assert_keyboard_has_button("text")             # button in last message keyboard
bot.assert_callback_answered()                     # callback was answered
bot.assert_message_deleted(message_id)             # message was deleted
bot.assert_message_edited(message_id)              # message was edited
bot.assert_conversation_length(5)                  # exact message count
```

### StoredMessage Fields

```python
msg = bot.get_last_bot_message()
msg.message_id          # int
msg.text                # str | None
msg.reply_markup        # dict | None (inline_keyboard / keyboard)
msg.photo               # list | None
msg.video               # dict | None
msg.document            # dict | None
msg.is_deleted          # bool
msg.edited_at           # float | None (set on edit)
msg.created_at          # float (unix timestamp)
msg.message_thread_id   # int | None (forum topic)
msg.has_inline_keyboard()           # bool
msg.get_button_callback_data("Btn") # str | None
msg.get_button_at(row, col)         # dict | None
```

## DI Setup Pattern (MockHolder + TestProvider)

Every handler test needs mocked dependencies injected via Dishka. The pattern:

```python
class MockHolder:
    def __init__(self) -> None:
        self.batch_service = AsyncMock(spec=BatchService)
        self.session = AsyncMock(spec=RedisTraineeSession)
        self.call_state = AsyncMock(spec=RedisCallState)
        self.manager_auth = AsyncMock(spec=ManagerAuthChecker)
        # Set sensible defaults
        self.manager_auth.get_by_telegram_id.return_value = _make_manager()
        self.call_state.has_active_call.return_value = False

class _MockProvider(Provider):
    scope = Scope.REQUEST
    def __init__(self, holder: MockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def batch_service(self) -> AnyOf[BatchService, BatchFetcher]:
        return self._holder.batch_service
    # ... one @provide per protocol

@pytest_asyncio.fixture
async def dp(holder: MockHolder, storage: MemoryStorage):
    dp = Dispatcher(storage=storage)
    dp.include_router(setup_feature())
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()
```

Then in tests:
```python
async def test_something(dp: Dispatcher, holder: MockHolder):
    holder.call_state.has_active_call.return_value = True  # arrange
    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/start")                    # act
        bot.assert_last_bot_message_contains("Дождитесь")   # assert
    holder.session.reset.assert_not_awaited()               # verify mock calls
```
