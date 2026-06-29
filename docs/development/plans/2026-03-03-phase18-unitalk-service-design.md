# Phase 18: UnitalkService — Design

## Goal
HTTP API client for Unitalk telephony. Single method `direct_call()` — initiates a call from manager's SIP line to contact's phone. Result arrives asynchronously via webhook (Phase 21).

## Architecture
```
Handler (Phase 20)
  → CallInitiator (Protocol)
    → UnitalkService (httpx.AsyncClient + stamina retry)
      → POST /phones/directCall
```

## Components

### UnitalkService
- **File:** `services/unitalk_service.py`
- **Constructor:** `(client: httpx.AsyncClient, api_url: str, api_token: str)`
- **Method:** `async def direct_call(*, sip: str, number: str, meta: str) -> None`
- **Retry:** stamina — 3 attempts, exponential backoff, only on `httpx.HTTPStatusError` (5xx) + `httpx.ConnectError`
- **Timeout:** `asyncio.timeout(10)` per HTTP call
- **Error mapping:** dict dispatch `{"Sip not found": SipNotFoundError, ...}`

### CallInitiator Protocol
- **File:** `services/protocols.py`
- **Interface:** `async def direct_call(*, sip: str, number: str, meta: str) -> None`

### UnitalkProvider
- **File:** `providers/unitalk.py`
- **Scope:** APP (long-lived httpx client with connection pooling)
- **Provides:** `httpx.AsyncClient` (yield for cleanup) + `UnitalkService` as `AnyOf[UnitalkService, CallInitiator]`

### Error Hierarchy
- **File:** `errors.py`
- `UnitalkError(CallBotError)` — base for telephony errors
- `SipNotFoundError(UnitalkError)` — SIP line not found (keyword-only: `sip: str`)
- `SipNotReadyError(UnitalkError)` — SIP line offline/busy (keyword-only: `sip: str`)
- `WrongPhoneError(UnitalkError)` — invalid phone format (keyword-only: `phone: str`)

## Decisions
| Decision | Choice | Rationale |
|----------|--------|-----------|
| Return type | `None` | Success = no exception. Real result via webhook |
| HTTP client | httpx APP scope + yield | Connection pooling, proper cleanup |
| Retry library | stamina | Already in project, auto-disabled in tests |
| Error location | `errors.py` | Consistent with existing hierarchy |
| Intermediate base | `UnitalkError` | Phase 20 catches all telephony errors with one `except` |

## Non-goals (deferred)
- Webhook handling (Phase 21)
- UI integration (Phase 20)
- Call status tracking (Phase 21)
