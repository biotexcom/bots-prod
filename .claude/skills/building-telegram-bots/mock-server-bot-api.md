# MockBot — Lightweight Test Client

For unit-testing services or workers that call `bot.send_message()` directly, without going through the dispatcher.

## Usage

```python
from tests.mock_server import MockBot

async with MockBot() as mock:
    # Pass mock.bot to your service
    service = NotificationService(bot=mock.bot)
    await service.notify_user(chat_id=123, text="Hello")

    # Verify API calls via tracker
    sent = mock.get_sent_messages()
    assert len(sent) == 1
    assert sent[0].data["text"] == "Hello"
    assert sent[0].data["chat_id"] == 123
```

## API

### Constructor
No parameters — creates its own `FakeTelegramServer` internally.

### Properties
| Property | Type | Description |
|----------|------|-------------|
| `mock.bot` | `Bot` | Real aiogram `Bot` instance pointing to fake server |
| `mock.tracker` | `RequestTracker` | All API calls recorded |
| `mock.chat_state` | `ChatState` | Stateful message storage |

### Tracker Methods
| Method | Returns |
|--------|---------|
| `mock.get_sent_messages()` | `list[TrackedRequest]` — all `sendMessage` calls |
| `mock.get_deleted_messages()` | `list[TrackedRequest]` — all `deleteMessage` calls |
| `mock.get_edit_message_text_requests()` | `list[TrackedRequest]` — all `editMessageText` calls |
| `mock.get_callback_answers()` | `list[TrackedRequest]` — all `answerCallbackQuery` calls |
| `mock.clear()` | Resets everything |

### TrackedRequest Fields
```python
@dataclass
class TrackedRequest:
    method: str              # "sendMessage", "editMessageText", etc.
    data: dict[str, Any]     # raw API parameters
```

Access parameters via `request.data`:
```python
sent = mock.get_sent_messages()
assert sent[0].data["chat_id"] == 123
assert sent[0].data["text"] == "Hello"
assert sent[0].data.get("reply_markup") is not None
```

## When to Use MockBot vs MockTelegramBot

| | MockBot | MockTelegramBot |
|---|---------|----------------|
| **Purpose** | Test code that calls `bot.*` directly | Test handlers via dispatcher |
| **DI** | Manual — pass `mock.bot` | Dishka — MockHolder + TestProvider |
| **User simulation** | No — you call `bot.send_message()` yourself | Yes — `await bot.send_message("/start")` |
| **Dispatcher** | Not involved | Required — creates and feeds Updates |
| **Use case** | Services, workers, background tasks | Handler tests, E2E flows |
