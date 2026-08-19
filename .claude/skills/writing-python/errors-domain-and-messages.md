# Domain errors, the handler matrix and error messages

## Contents

- [Domain Error Examples](#domain-error-examples)
- [Handler Error Matrix (Detailed)](#handler-error-matrix-detailed)
- [Error Messages](#error-messages)

## Domain Error Examples

### OCR pipeline errors

```python
# libs/ocr/errors.py
from libs.errors import InfraError, UserError

class OcrApiError(InfraError):
    """AWS Textract or Gemini API failure."""

class OcrExtractionError(UserError):
    """Could not extract passport data from image."""
```

### Service raising domain errors

```python
class UnitalkService:
    __slots__ = ("_client",)

    async def direct_call(self, sip: str, phone: str) -> None:
        try:
            response = await self._client.post("/phones/directCall", json={...})
        except httpx.HTTPError as e:
            raise UnitalkError(f"API call failed: {e}") from e

        data = response.json()
        if "Sip not found" in data.get("message", ""):
            raise SipNotFoundError("SIP line not registered")
        if "Sip not ready" in data.get("message", ""):
            raise SipNotReadyError("SIP line is busy")
        if "Wrong phone" in data.get("message", ""):
            raise WrongPhoneError(f"Invalid phone number")
```

Notice: the service parses API responses and translates them into domain exceptions. The handler never sees raw API responses.

## Handler Error Matrix (Detailed)

### Handler rules

1. **UserError** — catch, reply with `e.message`, `return`. No logging needed.
2. **InfraError** — catch, reply with generic message, `logger.error()`. Sentry captures via LoggingIntegration. Optionally re-raise for middleware.
3. **Bugs** — don't catch. Error middleware catches, `logger.exception()`, Sentry captures.

### Complete handler example

```python
async def on_call_impl(
    callback: CallbackQuery,
    contact_id: int,
    call_service: CallInitiator,
) -> None:
    try:
        await call_service.initiate_call(contact_id)
    except WrongPhoneError as e:
        # UserError: reply, return
        await callback.answer(e.message, show_alert=True)
        return
    except SipNotFoundError:
        # InfraError: reply generic, log
        await callback.answer("SIP line unavailable", show_alert=True)
        logger.error("sip_not_found", contact_id=contact_id)
        return
    except UnitalkError as e:
        # InfraError (parent): reply generic, log
        await callback.answer("Telephony service unavailable", show_alert=True)
        logger.error("unitalk_error", error=e.message, contact_id=contact_id)
        return
    # TypeError, KeyError, etc. — NOT caught. Middleware handles.
    await callback.answer("Call initiated")
```

### Middleware error handling

Error middleware sits at the outermost layer and catches everything that handlers don't:

```python
class TelegramErrorMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        try:
            return await handler(event, data)
        except Exception:
            logger.exception("unhandled_error")
            # Sentry captures via LoggingIntegration
            # Don't re-raise — user doesn't see a crash
```

This is the ONE place where `except Exception` is appropriate — at the system boundary, as a catch-all safety net.

## Error Messages

### What makes a good error message

A useful error message answers three questions:
1. **What happened?** — "Phone number format is invalid"
2. **Why?** — "Expected 10-12 digits, got 5"
3. **What to do?** — "Enter phone number with country code"

```python
# Bad — tells nothing
raise UserError("Error")

# Bad — tells what, but not why or how to fix
raise UserError("Invalid phone number")

# Good — what + why + fix
raise WrongPhoneError("Phone number must be 10-12 digits with country code")
```

### For InfraError — include context for debugging

InfraError messages are for developers, not users. Include identifiers and state:

```python
raise UnitalkError(
    f"directCall failed with status {response.status_code}",
    details={"sip": sip, "contact_id": contact_id},
)
```

### Never include PII in error messages

No phone numbers, names, or emails in messages or details. Use IDs only:

```python
# BAD — PII in error
raise UserError(f"Contact {contact.full_name} ({contact.phone}) not found")

# GOOD — ID only
raise ContactNotFoundError(f"Contact not found", details={"contact_id": contact_id})
```
