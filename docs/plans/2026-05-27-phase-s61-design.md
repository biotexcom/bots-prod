# Phase S61 — Move shared code to libs + potential card re-render after webapp form save

## Problem 1: 34 cross-module imports `potential/ → call_bot/`

`potential/` imports models, errors, protocols from `call_bot/` in 34 places. This is a dependency direction violation — both domain modules should depend on `libs/`, not on each other.

### Current state

| What | Defined in | Used by | Import count |
|---|---|---|---|
| `ContactNotFoundError`, `AccessDeniedError` | `call_bot/errors.py` | potential (5 files) | 5 |
| `Contact` model | `call_bot/models/contact.py` | potential (4 files) | 7 |
| `ContactPhone` model | `call_bot/models/contact_phone.py` | potential (3 files) | 7 |
| `ContactByIdReader`, `ContactPhoneReader`, `ContactArchiveWriter` protocols | `call_bot/repositories/protocols.py` | potential (4 files) | 16 |
| `ManagerRepository` | `call_bot/repositories/manager_repo.py` | potential (4 files) | 6 |

All of these are shared — both modules need them. They belong in `libs/`.

### Fix: 3 moves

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

`call_bot/errors.py` — re-export for backward compat:
```python
from libs.errors import AccessDeniedError, ContactNotFoundError

__all__ = [..., "ContactNotFoundError", "AccessDeniedError"]
# Remove class definitions, keep re-exports
```

Update 5 imports in `potential/`:
```
from call_bot.errors import ContactNotFoundError
→ from libs.errors import ContactNotFoundError
```

**Move 2 — Models to `libs/models/`:**

Move `call_bot/models/contact.py` → `libs/models/contact.py`
Move `call_bot/models/contact_phone.py` → `libs/models/contact_phone.py`

`call_bot/models/contact.py` — re-export:
```python
from libs.models.contact import Contact

__all__ = ["Contact"]
```

`call_bot/models/contact_phone.py` — re-export:
```python
from libs.models.contact_phone import ContactPhone

__all__ = ["ContactPhone"]
```

Update 7 imports in `potential/`:
```
from call_bot.models.contact import Contact
→ from libs.models.contact import Contact
```

**Move 3 — Shared protocols to `libs/repositories/protocols.py`:**

Move only the shared protocols (not all call_bot protocols):
- `ContactByIdReader`
- `ContactPhoneReader`
- `ContactArchiveWriter`

From `call_bot/repositories/protocols.py` → `libs/repositories/protocols.py` (new file).

`call_bot/repositories/protocols.py` — re-export:
```python
from libs.repositories.protocols import (
    ContactArchiveWriter,
    ContactByIdReader,
    ContactPhoneReader,
)
# Keep call_bot-specific protocols here
```

Update 16 imports in `potential/`.

**ManagerRepository** — stays in `call_bot/repositories/`. Create a Protocol in `libs/repositories/protocols.py`:
```python
class ManagerReader(Protocol):
    async def get_by_telegram_id(self, telegram_id: int) -> Manager | None: ...
    async def get_active_managers(self) -> list[Manager]: ...
```

`potential/` imports `ManagerReader` Protocol from `libs/`, not the concrete `ManagerRepository` from `call_bot/`.

### Result after Move 1+2+3

```
libs/
├── errors.py              ← ContactNotFoundError, AccessDeniedError (moved)
├── models/
│   ├── contact.py         ← Contact (moved)
│   └── contact_phone.py   ← ContactPhone (moved)
└── repositories/
    └── protocols.py       ← ContactByIdReader, ContactPhoneReader, ContactArchiveWriter, ManagerReader (moved)

call_bot/
├── errors.py              ← re-exports from libs + call_bot-specific errors
├── models/
│   ├── contact.py         ← re-exports from libs
│   └── contact_phone.py   ← re-exports from libs
└── repositories/
    ├── protocols.py       ← re-exports from libs + call_bot-specific protocols
    └── manager_repo.py    ← concrete implementation (stays)

potential/
└── (all 34 imports changed from call_bot.* → libs.*)
```

Dependency direction: `potential/ → libs/ ← call_bot/`. No cross-module imports.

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

**`call_bot/api/routes/webapp/form.py` — add to `update_form`:**

New DI parameters:
```python
pot_card_fetcher: FromDishka[PotCardFetcher] = ...,  # type: ignore[assignment]
pot_session: FromDishka[RedisPotentialSession] = ...,  # type: ignore[assignment]
```

New call after existing `_try_rerender_card`:
```python
await try_rerender_potential_card(
    user.id, contact_id, pot_card_fetcher, pot_session, bot,
    settings.call.webapp_url,
)
```

New imports:
```python
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import CardFetcher as PotCardFetcher
from potential.services.webapp_card_rerender import try_rerender_potential_card
```

### Effect

| Scenario | Before | After |
|---|---|---|
| Fill webapp from potential card (missing fields) | 🧪🥼🤒 stays red | 🧪🥼🤒 becomes blue (anketa complete) |
| Fill webapp from potential card (not on card) | No re-render | No re-render (check skipped) |
| Fill webapp from call_bot card | Re-renders call_bot card | Re-renders both cards |

### Files affected

| File | Change |
|---|---|
| `libs/errors.py` | Add `ContactNotFoundError`, `AccessDeniedError` |
| `libs/models/contact.py` | Move from `call_bot/models/` |
| `libs/models/contact_phone.py` | Move from `call_bot/models/` |
| `libs/repositories/protocols.py` | Move shared protocols from `call_bot/repositories/` |
| `call_bot/errors.py` | Remove class definitions, add re-exports |
| `call_bot/models/contact.py` | Replace with re-export |
| `call_bot/models/contact_phone.py` | Replace with re-export |
| `call_bot/repositories/protocols.py` | Remove shared protocols, add re-exports |
| `potential/` (34 files) | Change imports `call_bot.*` → `libs.*` |
| `potential/services/webapp_card_rerender.py` | New file |
| `call_bot/api/routes/webapp/form.py` | Add DI params + call |

## Scope

This phase needs a full design session to verify all 34 imports and ensure re-exports don't break existing call_bot consumers.
