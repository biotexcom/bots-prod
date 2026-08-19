# E2E scenarios and the MockTelegramBot architecture

## Contents

- [5. E2E: Scenarios](#5-e2e-scenarios)
- [MockTelegramBot Architecture](#mocktelegrambot-architecture)

## 5. E2E: Scenarios

### ScenarioProvider (`tests/scenarios/conftest.py`)

```python
class ScenarioProvider(Provider):
    """Real services + real repos + mocked external APIs."""
    scope = Scope.APP

    def __init__(self, db: DbClient, ai_mock: AIService) -> None:
        super().__init__()
        self._db = db
        self._ai_mock = ai_mock

    # ── Real repositories (backed by the real DB) ──
    @provide
    def contact_repo(self) -> ContactRepository:
        return ContactRepository(self._db)

    @provide
    def deal_repo(self) -> DealRepository:
        return DealRepository(self._db)

    # ── Real services (use real repos) ──
    @provide
    def contact_service(self, contact_repo: ContactRepository) -> ContactService:
        return ContactService(contact_repo)

    # ── Mocked external services ──
    @provide
    def ai_service(self) -> AIService:
        return self._ai_mock


async def create_scenario_dispatcher(db, ai_mock) -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())
    for r in _TOP_ROUTERS:
        r._parent_router = None
    for r in _TOP_ROUTERS:
        dp.include_router(r)

    container = make_async_container(ScenarioProvider(db, ai_mock))
    setup_dishka(container=container, router=dp, auto_inject=True)
    await dp.emit_startup()
    return dp


@pytest.fixture(autouse=True)
async def auto_cleanup_db(cleanup_db):
    """Automatically clean database before/after each scenario test."""
    yield
```

### Test example

```python
@pytest.mark.asyncio
async def test_full_onboarding_flow(db, gemini_mock):
    """User goes through: /start -> enters name -> enters phone -> gets confirmation."""
    # Arrange
    manager = await create_test_manager(db)
    gemini_mock.extract_name.return_value = "Alice Smith"
    dp = await create_scenario_dispatcher(db, gemini_mock)

    async with MockTelegramBot(dp, user_id=12345) as bot:
        # Act — multi-step flow
        await bot.send_message("/start")
        bot.assert_message_contains("Enter your name")

        await bot.send_message("Alice Smith")
        bot.assert_message_contains("Enter phone")

        await bot.send_message("+79001234567")

        # Assert — end state
        bot.assert_message_contains("Registration complete")

        # Verify DB state
        repo = ContactRepository(db)
        contact = await repo.get_by_phone("+79001234567")
        assert contact is not None
        assert contact.name == "Alice Smith"
```

**Key patterns:**
- Real services + real repos + real DB — only external APIs mocked
- MockTelegramBot drives multi-step user flow
- Assert both bot responses AND database state
- `auto_cleanup_db` ensures clean slate per test
- ScenarioProvider wires real dependency graph (services get real repos)

---

## MockTelegramBot Architecture

```
┌─────────────────┐     feed_update()      ┌────────────┐
│ MockTelegramBot  │ ──────────────────────>│ Dispatcher  │
│                  │                        │  (real)     │
│  UpdateBuilder   │                        │  Routers    │
│  (creates Update)│                        │  Handlers   │
└─────────────────┘                        └─────┬──────┘
                                                  │ bot.send_message()
                                                  v
┌─────────────────┐     HTTP to localhost   ┌────────────┐
│   ChatState     │ <──────────────────────│ FakeTelegram│
│ (tracks msgs,   │     stores result      │   Server    │
│  edits, deletes)│                        │  (aiohttp)  │
└─────────────────┘                        └────────────┘
```

**Components:**
- **FakeTelegramServer** — aiohttp app that handles Bot API methods (`sendMessage`, `editMessageText`, `deleteMessage`, etc.), stores results in ChatState
- **UpdateBuilder** — creates properly structured `aiogram.Update` objects for messages, callbacks, photos, videos
- **ChatState** — in-memory store of all messages (sent, edited, deleted), supports conversation history and forum topics
- **TrackedRequest** — records every API call the bot makes (method, params) for fine-grained assertions

**Two variants:**
- `MockTelegramBot` — full integration: Dispatcher + FakeTelegramServer + ChatState. For handler/scenario tests.
- `MockBot` — lightweight: just FakeTelegramServer + real Bot instance. For service/worker tests that call `bot.send_message()`.
