# Exception Hierarchy Design

## Contents

- [Design Principles](#design-principles)
- [Base Hierarchy Template](#base-hierarchy-template)

## Design Principles

### Exception type = error code

Callers branch on exception type via `except`, so the class hierarchy is the error taxonomy. No string codes, no enum codes — the type itself is the identifier.

```python
# Caller branches on TYPE, not on a string code
try:
    result = service.initiate_call(contact_id)
except WrongPhoneError:
    # user error — reply and return
except SipNotFoundError:
    # infra error — reply, log, return
```

### Two-branch hierarchy: UserError vs InfraError

Every application error falls into one of two categories based on **who is at fault** and **what to do about it**:

| Branch | Who's at fault | Handler action | Alert? |
|---|---|---|---|
| `UserError` | The user | Reply with explanation, `return` | No |
| `InfraError` | External system | Reply with generic message, `logger.error()` | Yes (Sentry) |

Bugs (`TypeError`, `KeyError`, `AttributeError`) are a third implicit category — they are **never caught** in handlers. They propagate to error middleware which logs them with full traceback.

### message attribute is mandatory

Every custom exception carries a `message: str` — a human-readable explanation of what went wrong. This is the text shown to the user (for UserError) or included in logs (for InfraError).

```python
class BaseAppError(Exception):
    def __init__(self, message: str, *, details: dict[str, object] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}
```

`details` is optional — use it when you need structured data for logging context (IDs, amounts, timestamps), but keep PII out.

### Flat over deep

Hierarchies deeper than 3 levels add complexity without benefit. Two levels is ideal (BaseAppError → UserError/InfraError → domain errors):

```
BaseAppError
├── UserError
│   ├── WrongPhoneError
│   ├── ImportValidationError
│   └── BatchExhaustedError
└── InfraError
    ├── UnitalkError
    │   ├── SipNotFoundError
    │   └── SipNotReadyError
    └── OcrApiError
```

A 3rd level (UnitalkError → SipNotFoundError) is justified only when callers sometimes catch the parent (`except UnitalkError`) and sometimes the child (`except SipNotFoundError`).

## Base Hierarchy Template

```python
from __future__ import annotations


class BaseAppError(Exception):
    """Base for all application errors. Never raise directly."""

    def __init__(self, message: str, *, details: dict[str, object] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class UserError(BaseAppError):
    """User mistake — catch in handler, reply, return. No alert."""


class InfraError(BaseAppError):
    """External system failure — catch in handler, reply, log. Sentry captures."""
```

### Adding domain errors

Each domain error extends UserError or InfraError:

```python
# call_bot/errors.py
class WrongPhoneError(UserError):
    """Phone number format is invalid."""

class BatchExhaustedError(UserError):
    """No more contacts in the current batch."""

class UnitalkError(InfraError):
    """Unitalk telephony API failure."""

class SipNotFoundError(UnitalkError):
    """SIP line not found in Unitalk."""

class SipNotReadyError(UnitalkError):
    """SIP line exists but not ready for calls."""
```

### Cross-module errors

Shared errors (used by multiple features) go in `libs/errors.py`. Feature-specific errors go in `<feature>/errors.py`. Import shared errors; don't re-export.
