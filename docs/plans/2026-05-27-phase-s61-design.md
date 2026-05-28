# Phase S61 — Move shared code to libs + potential card re-render after webapp form save

## Problem 1: 35 cross-module imports `potential/ → call_bot/`

`potential/` imports models, errors, protocols, services from `call_bot/` in 35 places (grep-verified). This is a dependency direction violation — both domain modules should depend on `libs/`, not on each other.

### Current state (grep-verified)

| What | Defined in | Files | Import lines |
|---|---|---|---|
| `ContactNotFoundError` | `call_bot/errors.py` | 5 | 5 |
| `Contact` model | `call_bot/models/contact.py` | 4 | 4 |
| `ContactPhone` model | `call_bot/models/contact_phone.py` | 3 | 3 |
| Contact protocols (5 total) | `call_bot/repositories/protocols.py` | 8 | 10 |
| `ManagerRepository` (concrete) | `call_bot/repositories/manager_repo.py` | 4 | 4 |
| `MainMessageService` | `call_bot/services/main_message_service.py` | 6 | 6 |
| `RedisTraineeSession` | `call_bot/repositories/redis_session.py` | 2 | 2 |
| `AccessDeniedError` | `call_bot/errors.py` | 0 in potential | potential never imports it; move to libs for consistency |
| **Total** | | | **~35** |

### In scope vs out of scope

**In scope (27 imports):** errors, models, protocols, ManagerRepository — these are shared data types and interfaces. Both modules need them, they belong in `libs/`.

**Out of scope (8 imports):** `MainMessageService` (6) and `RedisTraineeSession` (2). These are call_bot **services** with complex internal dependencies (RedisTraineeSession, Bot, tab rendering). Moving them requires architectural redesign (extract Protocol to libs, keep impl in call_bot). Tracked for a future phase.

Remaining after this phase: 8 imports `potential/ → call_bot/` (down from 35).

### Fix: 4 moves

**Move 0 — Shared enums to `libs/models/enums.py`:**

`Contact` model imports `BloodType, City, ContactStatus, Disposition` from `call_bot/models/enums.py`. Moving Contact to `libs/` without moving these enums creates `libs/ → call_bot/` dependency. Must move first.

`libs/models/enums.py` already has `ManagerRole`. Add the 4 contact enums:

```python
# libs/models/enums.py — add:
class BloodType(StrEnum): ...    # move from call_bot/models/enums.py
class City(StrEnum): ...         # move from call_bot/models/enums.py
class ContactStatus(StrEnum): ... # move from call_bot/models/enums.py
class Disposition(StrEnum): ...  # move from call_bot/models/enums.py
```

`call_bot/models/enums.py` — keep call_bot-specific enums (`SipCause`, `CallError`, `CallResult`, `TrashReason`, all frozensets), add re-exports:
```python
from libs.models.enums import BloodType, City, ContactStatus, Disposition
# Keep SipCause, CallError, CallResult, TrashReason, frozensets here
```

**Move 1 — Errors to `libs/errors.py`:**

Add `ContactNotFoundError` and `AccessDeniedError` to existing `libs/errors.py`:

```python
# libs/errors.py — add after existing classes:
class ContactNotFoundError(BaseAppError):
    def __init__(self, *, contact_id: int) -> None:
        self.contact_id = contact_id
        super().__init__(f"Contact not found: {contact_id}")

class AccessDeniedError(BaseAppError):
    def __init__(self, *, contact_id: int) -> None:
        super().__init__(f"Access denied to contact {contact_id}")
        self.contact_id = contact_id
```

`call_bot/errors.py` — remove class definitions, add re-exports:
```python
from libs.errors import AccessDeniedError, ContactNotFoundError
# Keep CallBotError, BatchExhaustedError, UnitalkError, SipNotFoundError,
# SipNotReadyError, WrongPhoneError, PhoneValidationError here
```

**Move 2 — Models to `libs/models/`:**

Move `call_bot/models/contact.py` → `libs/models/contact.py`.
Fix import inside: `from call_bot.models.enums import ...` → `from libs.models.enums import ...`.

Move `call_bot/models/contact_phone.py` → `libs/models/contact_phone.py`.
No internal imports to fix (uses only `datetime`, `structlog`, `pydantic`).

Re-export stubs in call_bot:
```python
# call_bot/models/contact.py
from libs.models.contact import Contact
__all__ = ["Contact"]

# call_bot/models/contact_phone.py
from libs.models.contact_phone import ContactPhone, primary_phone
__all__ = ["ContactPhone", "primary_phone"]
```

**Move 3 — Shared protocols to `libs/repositories/protocols.py`:**

Move **5** protocols that potential uses (not 3):
- `ContactByIdReader`
- `ContactPhoneReader`
- `ContactArchiveWriter`
- `ContactReturnToQueueWriter`
- `ContactInProgramWriter`

All 5 import `Contact` / `ContactPhone` / `asyncpg.Connection` — after Move 0+2 these resolve from `libs/`.

`libs/repositories/protocols.py` already has `ManagerAuthChecker`, `ManagerRoleReader`, `ManagerListReader`. Add the 5 contact protocols to the same file.

`call_bot/repositories/protocols.py` — remove moved protocols, add re-exports:
```python
from libs.repositories.protocols import (
    ContactArchiveWriter,
    ContactByIdReader,
    ContactInProgramWriter,
    ContactPhoneReader,
    ContactReturnToQueueWriter,
)
# Keep call_bot-specific protocols here: ContactBatchReader, ContactCallMarker,
# ContactAssignmentFetcher, ContactAssignmentReleaser, ContactPhoneChecker,
# ContactByIdAnyReader, ContactDispositionWriter, ContactFieldUpdater,
# ContactPhoneWriter, ContactCreator
```

**ManagerRepository** — concrete class stays in `call_bot/repositories/`. No new Protocol needed — `libs/repositories/protocols.py` already has:
- `ManagerAuthChecker` (has `get_by_telegram_id`) — used by `reassign_service.py`
- `ManagerRoleReader` (has `get_active_by_role`) — used by `transfer_flow.py`, `card.py`

`call_bot/providers/manager.py` already exposes `ManagerRepository` via `AnyOf[ManagerRepository, ManagerAuthChecker, ManagerRoleReader, ManagerListReader]` — Dishka resolves protocols automatically.

### Tests — NO changes needed

`tests/potential/` has ~70 imports from `call_bot.*` (Contact, enums, protocols, errors). All are handled by re-exports in `call_bot/` — tests continue importing from `call_bot.*` and work unchanged. Do NOT update test imports.

### Explicit import changes (27 lines in 19 files)

Note: `pp` below = `potential_pipeline` (all paths are under `potential/features/potential_pipeline/`).

**Errors (5 lines, 5 files):**

| File | Old | New |
|---|---|---|
| `potential/features/pp/handlers/archive/archive_flow.py:48` | `from call_bot.errors import ContactNotFoundError` | `from libs.errors import ContactNotFoundError` |
| `potential/features/pp/handlers/callback/return_flow.py:45` | `from call_bot.errors import ContactNotFoundError` | `from libs.errors import ContactNotFoundError` |
| `potential/features/pp/handlers/list.py:17` | `from call_bot.errors import ContactNotFoundError` | `from libs.errors import ContactNotFoundError` |
| `potential/features/pp/render/flow_screen.py:17` | `from call_bot.errors import ContactNotFoundError` | `from libs.errors import ContactNotFoundError` |
| `potential/services/safe_fetch.py:11` | `from call_bot.errors import ContactNotFoundError` | `from libs.errors import ContactNotFoundError` |

**Models (7 lines, 5 files):**

| File | Old | New |
|---|---|---|
| `potential/features/pp/handlers/archive/auto_criteria.py:15` | `from call_bot.models.contact import Contact` | `from libs.models.contact import Contact` |
| `potential/features/pp/render/formatting.py:9` | `from call_bot.models.contact import Contact` | `from libs.models.contact import Contact` |
| `potential/features/pp/render/formatting.py:10` | `from call_bot.models.contact_phone import ContactPhone` | `from libs.models.contact_phone import ContactPhone` |
| `potential/features/pp/render/phone_format.py:18` | `from call_bot.models.contact_phone import ContactPhone` | `from libs.models.contact_phone import ContactPhone` |
| `potential/features/pp/render/program_line.py:15` | `from call_bot.models.contact import Contact` | `from libs.models.contact import Contact` |
| `potential/models/card_data.py:8` | `from call_bot.models.contact import Contact` | `from libs.models.contact import Contact` |
| `potential/models/card_data.py:9` | `from call_bot.models.contact_phone import ContactPhone` | `from libs.models.contact_phone import ContactPhone` |

**Protocols (10 lines, 8 files):**

| File | Old | New |
|---|---|---|
| `potential/providers/archive_service.py:17` | `from call_bot.repositories.protocols import ContactArchiveWriter` | `from libs.repositories.protocols import ContactArchiveWriter` |
| `potential/providers/callback_service.py:8` | `from call_bot.repositories.protocols import ContactReturnToQueueWriter` | `from libs.repositories.protocols import ContactReturnToQueueWriter` |
| `potential/providers/card_service.py:5` | `from call_bot.repositories.protocols import ContactByIdReader, ContactPhoneReader` | `from libs.repositories.protocols import ContactByIdReader, ContactPhoneReader` |
| `potential/providers/dif_service.py:8` | `from call_bot.repositories.protocols import ContactInProgramWriter` | `from libs.repositories.protocols import ContactInProgramWriter` |
| `potential/providers/finale_service.py:8` | `from call_bot.repositories.protocols import ContactInProgramWriter` | `from libs.repositories.protocols import ContactInProgramWriter` |
| `potential/services/archive_service.py:44` | `from call_bot.repositories.protocols import ContactArchiveWriter` | `from libs.repositories.protocols import ContactArchiveWriter` |
| `potential/services/callback_service.py:45` | `from call_bot.repositories.protocols import ContactReturnToQueueWriter` | `from libs.repositories.protocols import ContactReturnToQueueWriter` |
| `potential/services/card_service.py:9` | `from call_bot.repositories.protocols import ContactByIdReader, ContactPhoneReader` | `from libs.repositories.protocols import ContactByIdReader, ContactPhoneReader` |
| `potential/services/dif_service.py:15` | `from call_bot.repositories.protocols import ContactInProgramWriter` | `from libs.repositories.protocols import ContactInProgramWriter` |
| `potential/services/finale_service.py:48` | `from call_bot.repositories.protocols import ContactInProgramWriter` | `from libs.repositories.protocols import ContactInProgramWriter` |

**ManagerRepository → existing protocols (5 lines, 4 files):**

| File | Old | New |
|---|---|---|
| `potential/features/pp/handlers/card.py:12` | `from call_bot.repositories.manager_repo import ManagerRepository` | `from libs.repositories.protocols import ManagerRoleReader` |
| `potential/features/pp/handlers/transfer_flow.py:15` | `from call_bot.repositories.manager_repo import ManagerRepository` | `from libs.repositories.protocols import ManagerRoleReader` |
| `potential/providers/reassign_service.py:8` | `from call_bot.repositories.manager_repo import ManagerRepository` | `from libs.repositories.protocols import ManagerAuthChecker` |
| `potential/services/reassign_service.py:10` | `from call_bot.repositories.manager_repo import ManagerRepository` | `from libs.repositories.protocols import ManagerAuthChecker` |

Plus update type annotations in these files: `manager_repo: ManagerRepository` → `manager_repo: ManagerRoleReader` or `ManagerAuthChecker`.

Specifically:
- `card.py:431` — `FromDishka[ManagerRepository]` → `FromDishka[ManagerRoleReader]`
- `transfer_flow.py:45` — `manager_repo: ManagerRepository` → `manager_repo: ManagerRoleReader`
- `providers/reassign_service.py:20` — `manager_repo: ManagerRepository` → `manager_repo: ManagerAuthChecker`
- `services/reassign_service.py:21` — `manager_repo: ManagerRepository` → `manager_repo: ManagerAuthChecker`

### Out of scope (8 imports, 7 files)

These stay as `potential/ → call_bot/` imports — moving them requires extracting Protocols, which is a bigger refactoring:

| File | Import | Why out of scope |
|---|---|---|
| `potential/features/pp/handlers/archive/archive_flow.py:49` | `MainMessageService` | Service with complex deps (RedisTraineeSession, Bot, tab rendering) |
| `potential/features/pp/handlers/callback/return_flow.py:46` | `MainMessageService` | Same |
| `potential/features/pp/handlers/card.py:13` | `MainMessageService` | Same |
| `potential/features/pp/handlers/list.py:19` | `MainMessageService` | Same |
| `potential/features/pp/handlers/track_d/fly_ok_picker.py:16` | `MainMessageService` | Same |
| `potential/features/pp/handlers/transfer_flow.py:16` | `MainMessageService` | Same |
| `potential/features/pp/handlers/list.py:18` | `RedisTraineeSession` | call_bot-specific Redis session, potential only uses `get_main_msg_id()` |
| `potential/features/pp/handlers/search.py:23` | `RedisTraineeSession` | Same |

### Result after Move 0+1+2+3

```
libs/
├── errors.py              ← + ContactNotFoundError, AccessDeniedError
├── models/
│   ├── enums.py           ← + BloodType, City, ContactStatus, Disposition (existing: ManagerRole)
│   ├── manager.py         ← (already here)
│   ├── contact.py         ← Contact (moved from call_bot/)
│   └── contact_phone.py   ← ContactPhone + primary_phone (moved from call_bot/)
└── repositories/
    └── protocols.py       ← + ContactByIdReader, ContactPhoneReader, ContactArchiveWriter,
                              ContactReturnToQueueWriter, ContactInProgramWriter
                              (existing: ManagerAuthChecker, ManagerRoleReader, ManagerListReader)

call_bot/
├── errors.py              ← re-exports ContactNotFoundError, AccessDeniedError + call_bot-specific errors
├── models/
│   ├── enums.py           ← re-exports 4 shared enums + call_bot-specific enums (SipCause, CallResult, etc.)
│   ├── contact.py         ← re-exports Contact
│   └── contact_phone.py   ← re-exports ContactPhone, primary_phone
└── repositories/
    ├── protocols.py       ← re-exports 5 shared protocols + call_bot-specific protocols (10 remain)
    └── manager_repo.py    ← concrete implementation (stays, already exposed via AnyOf)

potential/
└── (27 imports changed from call_bot.* → libs.*; 8 MainMessageService/RedisTraineeSession stay)
```

Dependency direction: `potential/ → libs/ ← call_bot/` for shared types. 8 remaining `potential/ → call_bot/` imports tracked for future phase.

---

## Problem 2: Potential card not re-rendered after webapp form save

When trainee fills webapp form (height, weight, cesarean, etc.) from the potential card, the 🧪🥼🤒 button stays red until manual re-open. The form save endpoint only re-renders the call_bot card.

### Fix

After Move 1+2+3, `form.py` can cleanly import from both modules via `libs/`.

**New file: `potential/services/webapp_card_rerender.py`**

```python
"""Re-render potential card after webapp form save."""

from __future__ import annotations

import asyncio

import structlog
from aiogram import Bot

from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)


async def try_rerender_potential_card(
    telegram_id: int,
    contact_id: int,
    card_fetcher: CardFetcher,
    session: RedisPotentialSession,
    bot: Bot,
    webapp_url: str,
) -> None:
    try:
        async with asyncio.timeout(10):
            msg_id, ui = await session.get_handler_state(telegram_id)
            if msg_id is None or ui["opened_contact_id"] != contact_id:
                return
            card = await card_fetcher.fetch_card(contact_id, telegram_id)
            fire_and_forget_card_render(
                bot, telegram_id, card, msg_id=msg_id, webapp_url=webapp_url,
            )
    except Exception:
        logger.exception(
            "form_rerender_potential_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
```

**`call_bot/api/routes/webapp/form.py` — before/after for `update_form`:**

Before:
```python
@router.put("/form/{contact_id}")
async def update_form(
    contact_id: int,
    body: FormUpdateRequest,
    user: TelegramUser = _get_user,
    form_writer: FromDishka[FormWriter] = ...,  # type: ignore[assignment]
    card_fetcher: FromDishka[CardDataFetcher] = ...,  # type: ignore[assignment]
    bot: FromDishka[Bot] = ...,  # type: ignore[assignment]
    settings: FromDishka[Settings] = ...,  # type: ignore[assignment]
) -> dict[str, bool]:
    # ... form_writer.update_form(...) unchanged ...

    await _try_rerender_card(
        user.id, contact_id, card_fetcher, bot, settings,
    )
    return {"ok": True}
```

After:
```python
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import CardFetcher as PotCardFetcher
from potential.services.webapp_card_rerender import try_rerender_potential_card

@router.put("/form/{contact_id}")
async def update_form(
    contact_id: int,
    body: FormUpdateRequest,
    user: TelegramUser = _get_user,
    form_writer: FromDishka[FormWriter] = ...,  # type: ignore[assignment]
    card_fetcher: FromDishka[CardDataFetcher] = ...,  # type: ignore[assignment]
    bot: FromDishka[Bot] = ...,  # type: ignore[assignment]
    settings: FromDishka[Settings] = ...,  # type: ignore[assignment]
    pot_card_fetcher: FromDishka[PotCardFetcher] = ...,  # type: ignore[assignment]
    pot_session: FromDishka[RedisPotentialSession] = ...,  # type: ignore[assignment]
) -> dict[str, bool]:
    # ... form_writer.update_form(...) unchanged ...

    await _try_rerender_card(
        user.id, contact_id, card_fetcher, bot, settings,
    )
    await try_rerender_potential_card(
        user.id, contact_id, pot_card_fetcher, pot_session,
        bot, settings.call.webapp_url,
    )
    return {"ok": True}
```

Changes: +2 DI params, +1 call, +3 imports. `_try_rerender_card` and business logic unchanged.

### Effect

| Scenario | Before | After |
|---|---|---|
| Fill webapp from potential card (missing fields) | 🧪🥼🤒 stays red | 🧪🥼🤒 becomes blue (anketa complete) |
| Fill webapp from potential card (not on card) | No re-render | No re-render (check skipped) |
| Fill webapp from call_bot card | Re-renders call_bot card | Re-renders both cards |

### Files affected

**libs/ — add code (7 files):**

| File | Change |
|---|---|
| `libs/models/enums.py` | Add `BloodType`, `City`, `ContactStatus`, `Disposition` (keep existing `ManagerRole`) |
| `libs/models/contact.py` | New file — move `Contact` class from `call_bot/models/contact.py`, fix enum import |
| `libs/models/contact_phone.py` | New file — move `ContactPhone` + `primary_phone` from `call_bot/models/contact_phone.py` |
| `libs/models/__init__.py` | Add re-exports for `Contact`, `ContactPhone` |
| `libs/errors.py` | Add `ContactNotFoundError`, `AccessDeniedError` classes |
| `libs/repositories/protocols.py` | Add 5 protocols: `ContactByIdReader`, `ContactPhoneReader`, `ContactArchiveWriter`, `ContactReturnToQueueWriter`, `ContactInProgramWriter` |
| `potential/services/webapp_card_rerender.py` | New file — `try_rerender_potential_card()` |

**call_bot/ — replace with re-exports (4 files):**

| File | Change |
|---|---|
| `call_bot/models/enums.py` | Remove 4 enum classes, add re-exports from `libs.models.enums` |
| `call_bot/errors.py` | Remove `ContactNotFoundError`, `AccessDeniedError` classes, add re-exports from `libs.errors` |
| `call_bot/models/contact.py` | Replace with re-export from `libs.models.contact` |
| `call_bot/models/contact_phone.py` | Replace with re-export from `libs.models.contact_phone` |
| `call_bot/repositories/protocols.py` | Remove 5 shared protocols, add re-exports from `libs.repositories.protocols` |

**potential/ — change imports (19 files):**
See «Explicit import changes» table above — 27 import lines across 19 files, each line listed with file path, line number, old→new.

**form.py — new feature (1 file):**

| File | Change |
|---|---|
| `call_bot/api/routes/webapp/form.py` | +2 DI params, +1 call, +3 imports (see before/after above) |
