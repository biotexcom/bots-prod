# Phase 16 — Integration + Smoke Tests: Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Verify the assembled bot works as a whole — all features coexist, access control works, routing doesn't conflict.

**Architecture:** Delete orphaned `admin_upload` test artifacts, add full-wiring smoke tests through `create_dp()` for both topic and manager flows, verify access control middleware in assembled app, update architecture docs.

**Tech Stack:** pytest, pytest-asyncio, MockTelegramBot, Dishka DI mocks

---

### Task 1: Delete orphaned admin_upload tests and references

**Files:**
- Delete: `tests/features/test_admin_upload.py`
- Delete: `tests/features/admin_upload/test_templates.py`
- Delete: `tests/features/admin_upload/__init__.py`
- Delete: `tests/filters/test_roles.py`
- Delete: `tests/filters/__init__.py`
- Modify: `tests/features/test_discovery.py`
- Modify: `tests/test_main.py`

**Step 1: Delete orphaned test files**

```bash
rm tests/features/test_admin_upload.py
rm -r tests/features/admin_upload/
rm tests/filters/test_roles.py
rm tests/filters/__init__.py
rmdir tests/filters/
```

**Step 2: Update test_discovery.py**

Remove `admin_upload` import and assertions. Change router count from 3 to 2. Remove `TestAdminUploadSetup` class.

```python
"""Tests for feature auto-discovery via auto_discover()."""

from aiogram import Router

from call_bot.features import auto_discover
from call_bot.features.trainee import setup as setup_manager


class TestAutoDiscover:
    def test_returns_list(self) -> None:
        routers = auto_discover()
        assert isinstance(routers, list)

    def test_all_items_are_routers(self) -> None:
        routers = auto_discover()
        for r in routers:
            assert isinstance(r, Router)

    def test_finds_all_features(self) -> None:
        routers = auto_discover()
        names = [r.name for r in routers]
        assert "trainee" in names
        assert "topic" in names

    def test_exactly_two_routers(self) -> None:
        routers = auto_discover()
        assert len(routers) == 2

    def test_returns_fresh_instances(self) -> None:
        """Each call to auto_discover creates new router instances."""
        first = auto_discover()
        second = auto_discover()
        for r1, r2 in zip(first, second, strict=True):
            assert r1 is not r2


class TestManagerSetup:
    def test_returns_router(self) -> None:
        router = setup_manager()
        assert isinstance(router, Router)

    def test_has_name(self) -> None:
        router = setup_manager()
        assert router.name == "trainee"

    def test_fresh_instance_each_call(self) -> None:
        r1 = setup_manager()
        r2 = setup_manager()
        assert r1 is not r2
```

**Step 3: Update test_main.py**

Remove `test_includes_admin_router` test.

**Step 4: Verify all tests collect and pass**

```bash
python -m pytest tests/ --co -q  # 0 collection errors
python -m pytest tests/features/test_discovery.py tests/test_main.py -v
```

**Step 5: Commit**

```
fix: remove orphaned admin_upload tests (feature replaced by topic in Phase 13)
```

---

### Task 2: Full-wiring smoke tests — topic flow

Add topic smoke tests to `tests/test_integration_smoke.py` using `create_dp()`.

**Files:**
- Modify: `tests/test_integration_smoke.py`

**Step 1: Add TopicFlow test class**

Add to `test_integration_smoke.py` after existing `TestAdminFlow`:

```python
OWNER_GROUP_ID = -1001234567890
OWNER_THREAD_ID = 42


def _topic_bot_kwargs() -> dict[str, Any]:
    return {
        "chat_id": OWNER_GROUP_ID,
        "chat_type": "supergroup",
        "message_thread_id": OWNER_THREAD_ID,
        "user_id": OWNER_ID,
    }


class TestTopicFlow:
    @pytest.mark.asyncio
    async def test_upload_csv_via_topic(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Owner clicks upload in topic → sends CSV → result shown."""
        holder.import_service.import_csv.return_value = ImportResult(
            total=20, imported=18, skipped=2
        )

        async with MockTelegramBot(dp, **_topic_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )
            await bot.send_document(file_name="contacts.csv", mime_type="text/csv")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "18" in last.text
```

Also add `ImportService` to `MockHolder` and `_MockProvider` if not already present (it is — verify).

Add `from typing import Any` to imports.

**Step 2: Run test**

```bash
python -m pytest tests/test_integration_smoke.py::TestTopicFlow -v
```

**Step 3: Commit**

```
test: add topic flow smoke test through full wiring
```

---

### Task 3: Full-wiring smoke tests — access control

**Files:**
- Modify: `tests/test_integration_smoke.py`

**Step 1: Add access control tests**

```python
UNKNOWN_USER_ID = 777888999


def _make_deactivated_manager() -> Manager:
    return Manager(
        id=2,
        telegram_id=UNKNOWN_USER_ID,
        name="Deactivated",
        real_name=None,
        role=ManagerRole.MANAGER,
        is_active=False,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class TestAccessControl:
    @pytest.mark.asyncio
    async def test_unknown_user_blocked(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Unknown user sends /start → ManagerAccessMiddleware blocks."""
        holder.manager_reader.get_by_telegram_id.side_effect = lambda tid: (
            _make_owner() if tid == OWNER_ID else None
        )

        async with MockTelegramBot(dp, user_id=UNKNOWN_USER_ID) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            # Should get access denied, not dialog
            if last is not None and last.text is not None:
                assert "Контакты для обзвона" not in last.text
            # batch_service should NOT be called
            holder.batch_service.get_batch.assert_not_called()

    @pytest.mark.asyncio
    async def test_deactivated_manager_blocked(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Deactivated trainee sends /start → blocked with message."""
        holder.manager_reader.get_by_telegram_id.side_effect = lambda tid: (
            _make_owner() if tid == OWNER_ID
            else _make_deactivated_manager() if tid == UNKNOWN_USER_ID
            else None
        )

        async with MockTelegramBot(dp, user_id=UNKNOWN_USER_ID) as bot:
            await bot.send_message("/start")

            holder.batch_service.get_batch.assert_not_called()

    @pytest.mark.asyncio
    async def test_non_owner_topic_blocked(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Non-owner clicks topic menu → blocked."""
        non_owner_kwargs = {
            "chat_id": OWNER_GROUP_ID,
            "chat_type": "supergroup",
            "message_thread_id": OWNER_THREAD_ID,
            "user_id": UNKNOWN_USER_ID,
        }

        async with MockTelegramBot(dp, **non_owner_kwargs) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )

            answers = bot.get_callback_answers()
            # Should get access denied popup
            assert len(answers) >= 1
            holder.import_service.import_csv.assert_not_called()
```

**Step 2: Run tests**

```bash
python -m pytest tests/test_integration_smoke.py::TestAccessControl -v
```

**Step 3: Commit**

```
test: add access control smoke tests through full wiring
```

---

### Task 4: Full-wiring smoke tests — /help and content filter

**Files:**
- Modify: `tests/test_integration_smoke.py`

**Step 1: Add /help and junk message tests**

```python
class TestManagerCommands:
    @pytest.mark.asyncio
    async def test_help_command(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/help returns instruction text."""
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/help")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "/start" in last.text

    @pytest.mark.asyncio
    async def test_junk_message_after_start(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Manager sends junk text after /start → ContentFilterMiddleware blocks."""
        holder.batch_service.get_batch.return_value = [
            _make_contact(1, "+79001111111", "Anna"),
        ]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.send_message("random junk text")

            # The junk should not break the dialog
            # Last bot message should be a filter reply, not an error
            last = bot.get_last_bot_message()
            assert last is not None
```

**Step 2: Run tests**

```bash
python -m pytest tests/test_integration_smoke.py::TestManagerCommands -v
```

**Step 3: Commit**

```
test: add /help and content filter smoke tests
```

---

### Task 5: Cross-flow coexistence test

**Files:**
- Modify: `tests/test_integration_smoke.py`

**Step 1: Add cross-flow test**

```python
class TestCrossFlowCoexistence:
    @pytest.mark.asyncio
    async def test_topic_and_manager_in_same_dispatcher(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Both flows work in same Dispatcher without routing conflicts."""
        # Setup: owner uploads CSV via topic
        holder.import_service.import_csv.return_value = ImportResult(
            total=10, imported=10, skipped=0
        )
        holder.batch_service.get_batch.return_value = [
            _make_contact(1, "+79001111111", "Anna"),
        ]

        # Flow 1: Owner uses topic
        async with MockTelegramBot(dp, **_topic_bot_kwargs()) as owner_bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await owner_bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )
            await owner_bot.send_document(
                file_name="contacts.csv", mime_type="text/csv"
            )

            holder.import_service.import_csv.assert_called_once()

        # Flow 2: Manager uses private chat
        async with MockTelegramBot(dp) as manager_bot:
            await manager_bot.send_message("/start")

            last = manager_bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            holder.batch_service.get_batch.assert_called()
```

**Step 2: Run test**

```bash
python -m pytest tests/test_integration_smoke.py::TestCrossFlowCoexistence -v
```

**Step 3: Commit**

```
test: add cross-flow coexistence test (topic + manager in same dispatcher)
```

---

### Task 6: Update architecture.md

**Files:**
- Modify: `.claude/rules/architecture.md`

**Step 1: Update project structure section**

Remove `admin_upload` and `filters/roles.py` from the project structure tree. Ensure it matches the actual filesystem:
- `features/` contains only `manager/` and `topic/`
- No `filters/` directory
- Verify all paths listed actually exist

**Step 2: Commit**

```
docs: update architecture.md — remove deleted admin_upload and filters
```

---

### Task 7: Final verification

**Step 1: Run full test suite**

```bash
python -m pytest tests/ -v
```

All tests must pass, 0 collection errors.

**Step 2: Run post-work sequence**

```
/lint → /test → /test-quality → /audit → /commit → /progress
```
