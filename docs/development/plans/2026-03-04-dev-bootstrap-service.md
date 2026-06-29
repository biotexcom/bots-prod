# Dev Bootstrap Service — Seed Managers + Menu Lifecycle

**Goal:** Service that auto-seeds managers into DB and sends menu on startup, cleans up on shutdown. For dev/manual testing.

**Architecture:** Follows `WebhookResultStore` pattern — service takes `AsyncClient` directly, APP scope. Generic `ManagerSeed` dataclass — any number of managers, any roles. Adding a new bot = new `.env` with different telegram_ids.

**Tech Stack:** Supabase upsert, Dishka APP scope, aiogram Bot for menu cleanup

---

## Task 1: Add env variables and Settings fields

**Files:**
- Modify: `.env.test`
- Modify: `call_bot/config.py`

**Step 1: Add to `.env.test`**

```env
OWNER_TELEGRAM_ID=999999999
TRAINEE_TELEGRAM_ID=7172139170
TRAINEE_SIP_LINE=
```

**Step 2: Add to `Settings` in `call_bot/config.py`**

```python
owner_telegram_id: int | None = None
trainee_telegram_id: int | None = None
trainee_sip_line: str | None = None
```

**Verify:** `pytest tests/ -x -q` — no Settings loading errors.

---

## Task 2: Create DevBootstrapService

**Files:**
- Create: `call_bot/services/dev_bootstrap.py`

**Step 1: Write the service**

```python
"""Dev bootstrap — seeds managers into DB for dev/test mode."""

from dataclasses import dataclass
from typing import Any

import structlog
from supabase import AsyncClient

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ManagerSeed:
    """One manager to seed into DB."""

    telegram_id: int
    name: str
    role: str
    sip_line: str | None = None


class DevBootstrapService:
    """Seeds managers on startup, removes on shutdown.

    Pattern: like WebhookResultStore(Redis) — takes AsyncClient directly.
    """

    __slots__ = ("_client", "_seeded_tg_ids")

    def __init__(self, client: AsyncClient) -> None:
        self._client = client
        self._seeded_tg_ids: list[int] = []

    async def seed_managers(self, managers: list[ManagerSeed]) -> None:
        """Upsert managers into public.managers. Idempotent."""
        for m in managers:
            row: dict[str, Any] = {
                "telegram_id": m.telegram_id,
                "name": m.name,
                "role": m.role,
                "is_active": True,
            }
            if m.sip_line:
                row["sip_line"] = m.sip_line
            await self._client.table("managers").upsert(
                row, on_conflict="telegram_id"
            ).execute()
            self._seeded_tg_ids.append(m.telegram_id)
        logger.info("dev_managers_seeded", count=len(managers))

    async def cleanup_managers(self) -> None:
        """Delete seeded managers by telegram_id."""
        if not self._seeded_tg_ids:
            return
        await (
            self._client.table("managers")
            .delete()
            .in_("telegram_id", self._seeded_tg_ids)
            .execute()
        )
        logger.info("dev_managers_cleaned", count=len(self._seeded_tg_ids))
        self._seeded_tg_ids.clear()
```

**Verify:** `ruff check call_bot/services/dev_bootstrap.py && mypy call_bot/services/dev_bootstrap.py`

---

## Task 3: Create DevBootstrapProvider

**Files:**
- Create: `call_bot/providers/dev_bootstrap.py`

```python
"""Dev bootstrap DI provider — APP scope."""

from dishka import Provider, Scope, provide

from call_bot.services.dev_bootstrap import DevBootstrapService
from supabase import AsyncClient


class DevBootstrapProvider(Provider):
    """APP scope: DevBootstrapService."""

    @provide(scope=Scope.APP)
    def dev_bootstrap(self, client: AsyncClient) -> DevBootstrapService:
        """DevBootstrapService — reuses Supabase client from InfraProvider."""
        return DevBootstrapService(client)
```

Auto-discovered by `get_all_providers()` — no edits to `__init__.py`.

**Verify:** `ruff check call_bot/providers/dev_bootstrap.py && mypy call_bot/providers/dev_bootstrap.py`

---

## Task 4: Modify provide_menu to return message_id

**Files:**
- Modify: `call_bot/features/topic/provide_menu.py`

**Before:**
```python
async def provide_menu(bot: Bot) -> None:
    await bot.send_message(...)
```

**After:**
```python
async def provide_menu(bot: Bot) -> int:
    """Send the topic menu. Returns sent message_id for cleanup."""
    sent = await bot.send_message(...)
    logger.info(...)
    return sent.message_id
```

**Verify:** `mypy call_bot/features/topic/provide_menu.py`

---

## Task 5: Hook bootstrap into main.py lifecycle

**Files:**
- Modify: `main.py`

**Step 1: Add imports and seed builder**

```python
from call_bot.services.dev_bootstrap import DevBootstrapService, ManagerSeed

def _build_manager_seeds(settings: Settings) -> list[ManagerSeed]:
    seeds: list[ManagerSeed] = []
    if settings.owner_telegram_id:
        seeds.append(ManagerSeed(
            telegram_id=settings.owner_telegram_id,
            name="Owner",
            role="owner",
        ))
    if settings.trainee_telegram_id:
        seeds.append(ManagerSeed(
            telegram_id=settings.trainee_telegram_id,
            name="Trainee",
            role="trainee",
            sip_line=settings.trainee_sip_line,
        ))
    return seeds
```

**Step 2: Modify startup/shutdown in `main()`**

```python
seeds = _build_manager_seeds(settings)
bootstrap: DevBootstrapService | None = None
menu_msg_id: int | None = None

async def _on_startup() -> None:
    nonlocal bootstrap, menu_msg_id
    if seeds:
        bootstrap = await container.get(DevBootstrapService)
        await bootstrap.seed_managers(seeds)
    menu_msg_id = await provide_menu(bot)
    await _setup_bot_info(bot)

async def _on_shutdown() -> None:
    if bootstrap:
        await bootstrap.cleanup_managers()
    if menu_msg_id:
        with contextlib.suppress(TelegramAPIError):
            await bot.delete_message(settings.owner_group_id, menu_msg_id)

dp.startup.register(_on_startup)
dp.shutdown.register(_on_shutdown)
```

**Verify:**
1. `ruff check main.py && mypy main.py`
2. `pytest -x -q` — full test suite
3. Manual: set real BOT_TOKEN → run bot → check DB for managers + menu in topic → Ctrl+C → verify cleanup
