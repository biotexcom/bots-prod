# Phase 18: UnitalkService — API Client + Provider

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Create an HTTP API client for Unitalk telephony that initiates direct calls via `POST /phones/directCall`.

**Architecture:** `UnitalkService` wraps `httpx.AsyncClient` with stamina retry. Injected via Dishka APP scope. Depends on `CallInitiator` protocol for inversion. Errors mapped from Unitalk response strings to `UnitalkError` hierarchy.

**Tech Stack:** httpx, stamina, Dishka, structlog.

---

### Task 1: Add `httpx` explicit dependency

**Files:**
- Modify: `pyproject.toml:6-18`

**Step 1: Add httpx to dependencies**

```toml
dependencies = [
    "aiogram>=3.25.0",
    "aiogram-dialog>=2.5.0",
    "dishka>=1.8.0",
    "httpx>=0.28.0",
    "pydantic>=2.12.5",
    "phonenumbers>=8.13.0",
    "pydantic-settings>=2.13.1",
    "redis>=5.0.0",
    "stamina>=25.2.0",
    "structlog>=25.5.0",
    "supabase>=2.28.0",
    "cachetools>=5.5.2",
]
```

httpx is already installed as transitive dependency of supabase, but must be explicit since UnitalkService depends on it directly.

**Step 2: Sync**

Run: `uv sync`
Expected: no new downloads (already installed)

**Step 3: Verify**

Run: `python -c "import httpx; print(httpx.__version__)"`
Expected: `0.28.1` or higher

**Step 4: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "feat(phase18): add httpx explicit dependency"
```

---

### Task 2: Add UnitalkError hierarchy to errors.py

**Files:**
- Modify: `call_bot/errors.py:41` (append after `ImportValidationError`)
- Test: `tests/test_errors.py`

**Step 1: Write failing tests**

Create `tests/test_errors.py`:

```python
"""Tests for UnitalkError hierarchy."""

from call_bot.errors import (
    CallBotError,
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)


class TestUnitalkErrorHierarchy:
    def test_unitalk_error_is_call_bot_error(self) -> None:
        err = UnitalkError("test")
        assert isinstance(err, CallBotError)

    def test_sip_not_found_error(self) -> None:
        err = SipNotFoundError(sip="10001")
        assert isinstance(err, UnitalkError)
        assert err.sip == "10001"
        assert "10001" in err.message

    def test_sip_not_ready_error(self) -> None:
        err = SipNotReadyError(sip="10001")
        assert isinstance(err, UnitalkError)
        assert err.sip == "10001"
        assert "10001" in err.message

    def test_wrong_phone_error(self) -> None:
        err = WrongPhoneError(phone="+998901234567")
        assert isinstance(err, UnitalkError)
        assert err.phone == "+998901234567"
        assert "+998901234567" in err.message
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_errors.py -v`
Expected: FAIL — `ImportError: cannot import name 'UnitalkError'`

**Step 3: Add error classes to errors.py**

Append after `ImportValidationError` in `call_bot/errors.py`:

```python
class UnitalkError(CallBotError):
    """Base exception for Unitalk telephony errors."""


class SipNotFoundError(UnitalkError):
    """SIP line not found in Unitalk system."""

    def __init__(self, *, sip: str) -> None:
        self.sip = sip
        super().__init__(f"SIP not found: {sip}")


class SipNotReadyError(UnitalkError):
    """SIP line is offline or busy."""

    def __init__(self, *, sip: str) -> None:
        self.sip = sip
        super().__init__(f"SIP not ready: {sip}")


class WrongPhoneError(UnitalkError):
    """Invalid phone number format."""

    def __init__(self, *, phone: str) -> None:
        self.phone = phone
        super().__init__(f"Wrong phone: {phone}")
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_errors.py -v`
Expected: ALL PASS (4 tests)

**Step 5: Commit**

```bash
git add call_bot/errors.py tests/test_errors.py
git commit -m "feat(phase18): add UnitalkError hierarchy"
```

---

### Task 3: Add CallInitiator protocol

**Files:**
- Modify: `call_bot/services/protocols.py:42` (append after `ManagerReader`)
- Test: `tests/services/test_protocols.py`

**Step 1: Write failing test**

Create `tests/services/test_protocols.py`:

```python
"""Tests for service protocols — structural subtyping checks."""

from call_bot.services.protocols import CallInitiator


class _FakeCallInitiator:
    async def direct_call(self, *, sip: str, number: str, meta: str) -> None:
        pass


class _BadCallInitiator:
    async def direct_call(self, sip: str) -> None:  # wrong signature
        pass


class TestCallInitiatorProtocol:
    def test_valid_implementation(self) -> None:
        assert isinstance(_FakeCallInitiator(), CallInitiator)

    def test_invalid_implementation(self) -> None:
        assert not isinstance(_BadCallInitiator(), CallInitiator)
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/services/test_protocols.py -v`
Expected: FAIL — `ImportError: cannot import name 'CallInitiator'`

**Step 3: Add protocol to protocols.py**

Append after `ManagerReader` in `call_bot/services/protocols.py`:

```python
@runtime_checkable
class CallInitiator(Protocol):
    """Initiates a phone call via telephony API."""

    async def direct_call(self, *, sip: str, number: str, meta: str) -> None: ...
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/services/test_protocols.py -v`
Expected: ALL PASS (2 tests)

**Step 5: Commit**

```bash
git add call_bot/services/protocols.py tests/services/test_protocols.py
git commit -m "feat(phase18): add CallInitiator protocol"
```

---

### Task 4: Create UnitalkService

**Files:**
- Create: `call_bot/services/unitalk_service.py`
- Test: `tests/services/test_unitalk_service.py`

**Step 1: Write failing tests**

Create `tests/services/test_unitalk_service.py`:

```python
"""Tests for UnitalkService."""

from unittest.mock import AsyncMock, patch

import httpx
import pytest

from call_bot.errors import SipNotFoundError, SipNotReadyError, WrongPhoneError
from call_bot.services.unitalk_service import UnitalkService


def _make_service(
    client: httpx.AsyncClient | None = None,
    api_url: str = "https://api.unitalk.cloud/api",
    api_token: str = "test-token",
) -> UnitalkService:
    """Create UnitalkService with defaults for testing."""
    return UnitalkService(
        client=client or AsyncMock(spec=httpx.AsyncClient),
        api_url=api_url,
        api_token=api_token,
    )


class TestDirectCall:
    @pytest.mark.asyncio
    async def test_success(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            json={"status": "Success", "message": "Called"},
            request=httpx.Request("POST", "https://api.unitalk.cloud/api/phones/directCall"),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        await service.direct_call(sip="10001", number="+998901234567", meta="contact_123")

        client.post.assert_awaited_once()
        call_args = client.post.call_args
        assert "/phones/directCall" in call_args.args[0]
        assert call_args.kwargs["params"]["sip"] == "10001"
        assert call_args.kwargs["params"]["number"] == "+998901234567"
        assert call_args.kwargs["params"]["meta"] == "contact_123"
        assert "Authorization" in call_args.kwargs["headers"]

    @pytest.mark.asyncio
    async def test_sip_not_found(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            400,
            json={"status": "Error", "message": "Sip not found"},
            request=httpx.Request("POST", "https://api.unitalk.cloud/api/phones/directCall"),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with pytest.raises(SipNotFoundError) as exc_info:
            await service.direct_call(sip="10001", number="+998901234567", meta="c_1")

        assert exc_info.value.sip == "10001"

    @pytest.mark.asyncio
    async def test_sip_not_ready(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            400,
            json={"status": "Error", "message": "Sip not ready"},
            request=httpx.Request("POST", "https://api.unitalk.cloud/api/phones/directCall"),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with pytest.raises(SipNotReadyError):
            await service.direct_call(sip="10001", number="+998901234567", meta="c_1")

    @pytest.mark.asyncio
    async def test_wrong_phone(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            400,
            json={"status": "Error", "message": "Wrong phone"},
            request=httpx.Request("POST", "https://api.unitalk.cloud/api/phones/directCall"),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with pytest.raises(WrongPhoneError) as exc_info:
            await service.direct_call(sip="10001", number="invalid", meta="c_1")

        assert exc_info.value.phone == "invalid"

    @pytest.mark.asyncio
    async def test_unknown_error_raises_unitalk_error(self) -> None:
        from call_bot.errors import UnitalkError

        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            400,
            json={"status": "Error", "message": "Meta info is too big"},
            request=httpx.Request("POST", "https://api.unitalk.cloud/api/phones/directCall"),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with pytest.raises(UnitalkError):
            await service.direct_call(sip="10001", number="+998901234567", meta="x" * 1001)

    @pytest.mark.asyncio
    async def test_5xx_raises_http_status_error(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            500,
            text="Internal Server Error",
            request=httpx.Request("POST", "https://api.unitalk.cloud/api/phones/directCall"),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with pytest.raises(httpx.HTTPStatusError):
            await service.direct_call(sip="10001", number="+998901234567", meta="c_1")

    @pytest.mark.asyncio
    async def test_logs_call_initiation(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            json={"status": "Success", "message": "Called"},
            request=httpx.Request("POST", "https://api.unitalk.cloud/api/phones/directCall"),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with patch("call_bot.services.unitalk_service.logger") as mock_logger:
            await service.direct_call(sip="10001", number="+998901234567", meta="contact_5")

        mock_logger.info.assert_called_once()
        call_kwargs = mock_logger.info.call_args
        assert call_kwargs.args[0] == "call_initiated"
        assert call_kwargs.kwargs["sip"] == "10001"
        assert call_kwargs.kwargs["meta"] == "contact_5"
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/services/test_unitalk_service.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.services.unitalk_service'`

**Step 3: Write UnitalkService implementation**

Create `call_bot/services/unitalk_service.py`:

```python
"""Unitalk telephony API client — initiates direct calls."""

from typing import Any

import httpx
import stamina
import structlog

from call_bot.errors import (
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)

logger = structlog.get_logger(__name__)

_ERROR_MAP: dict[str, type[UnitalkError]] = {
    "Sip not found": SipNotFoundError,
    "Sip not ready": SipNotReadyError,
    "Wrong phone": WrongPhoneError,
}


class UnitalkService:
    """Initiates calls via Unitalk directCall API."""

    __slots__ = ("_api_token", "_api_url", "_client")

    def __init__(
        self,
        client: httpx.AsyncClient,
        api_url: str,
        api_token: str,
    ) -> None:
        self._client = client
        self._api_url = api_url.rstrip("/")
        self._api_token = api_token

    @stamina.retry(
        on=(httpx.HTTPStatusError, httpx.ConnectError),
        attempts=3,
        timeout=30,
    )
    async def direct_call(
        self,
        *,
        sip: str,
        number: str,
        meta: str,
    ) -> None:
        """Initiate a direct call from SIP line to phone number.

        Args:
            sip: Manager's SIP line (e.g. "10001").
            number: Contact phone in E.164 format (e.g. "+998901234567").
            meta: Opaque string returned in webhook (e.g. "contact_123").

        Raises:
            SipNotFoundError: SIP line does not exist in Unitalk.
            SipNotReadyError: SIP line is offline or busy.
            WrongPhoneError: Phone number format is invalid.
            UnitalkError: Unknown Unitalk business error.
            httpx.HTTPStatusError: 5xx server error (after retries exhausted).
        """
        response = await self._client.post(
            f"{self._api_url}/phones/directCall",
            params={"sip": sip, "number": number, "meta": meta},
            headers={"Authorization": self._api_token},
        )

        if response.status_code >= 500:
            response.raise_for_status()

        if response.status_code >= 400:
            self._handle_api_error(response, sip=sip, number=number)

        logger.info("call_initiated", sip=sip, meta=meta)

    def _handle_api_error(
        self,
        response: httpx.Response,
        *,
        sip: str,
        number: str,
    ) -> None:
        """Map Unitalk error response to domain exception."""
        data: dict[str, Any] = response.json()
        message = data.get("message", "")

        error_cls = _ERROR_MAP.get(message)
        if error_cls is SipNotFoundError or error_cls is SipNotReadyError:
            raise error_cls(sip=sip)
        if error_cls is WrongPhoneError:
            raise error_cls(phone=number)

        raise UnitalkError(message or f"Unitalk API error: {response.status_code}")
```

Key design points:
- `stamina.retry` on the method — retries only on 5xx / network errors. Business errors (4xx) raise immediately because `_handle_api_error` raises before `raise_for_status()`
- `_ERROR_MAP` dict dispatch — avoids if/elif chain, easy to extend
- `__slots__` — consistent with project pattern
- `_handle_api_error` is sync (no I/O) — keeps `direct_call` focused on HTTP
- Logs `sip` + `meta` (no phone — PII)

**Step 4: Run tests to verify they pass**

Run: `pytest tests/services/test_unitalk_service.py -v`
Expected: ALL PASS (7 tests)

**Step 5: Commit**

```bash
git add call_bot/services/unitalk_service.py tests/services/test_unitalk_service.py
git commit -m "feat(phase18): implement UnitalkService with stamina retry"
```

---

### Task 5: Create UnitalkProvider

**Files:**
- Create: `call_bot/providers/unitalk.py`
- Test: `tests/providers/test_unitalk_provider.py`

**Step 1: Write failing test**

Create `tests/providers/` directory if needed, then `tests/providers/test_unitalk_provider.py`:

```python
"""Tests for UnitalkProvider — DI wiring."""

import pytest
from dishka import make_async_container

from call_bot.config import Settings
from call_bot.services.protocols import CallInitiator
from call_bot.services.unitalk_service import UnitalkService


class _FakeInfraProvider:
    """Minimal Settings provider for testing."""

    pass


@pytest.mark.asyncio
async def test_provides_unitalk_service(monkeypatch: pytest.MonkeyPatch) -> None:
    """UnitalkProvider registers UnitalkService as CallInitiator."""
    from dishka import Provider, Scope, provide

    from call_bot.providers.unitalk import UnitalkProvider

    class TestInfra(Provider):
        scope = Scope.APP

        @provide
        def settings(self) -> Settings:
            return Settings(
                _env_file=None,
                bot_token="test",
                supabase_url="https://test.supabase.co",
                supabase_key="test-key",
                owner_group_id=-1001234567890,
                owner_thread_id=1,
            )  # type: ignore[call-arg]

    container = make_async_container(TestInfra(), UnitalkProvider())
    async with container() as request:
        service = await request.get(CallInitiator)
        assert isinstance(service, UnitalkService)

    await container.close()


@pytest.mark.asyncio
async def test_provides_unitalk_service_directly(monkeypatch: pytest.MonkeyPatch) -> None:
    """Can also resolve as UnitalkService directly."""
    from dishka import Provider, Scope, provide

    from call_bot.providers.unitalk import UnitalkProvider

    class TestInfra(Provider):
        scope = Scope.APP

        @provide
        def settings(self) -> Settings:
            return Settings(
                _env_file=None,
                bot_token="test",
                supabase_url="https://test.supabase.co",
                supabase_key="test-key",
                owner_group_id=-1001234567890,
                owner_thread_id=1,
            )  # type: ignore[call-arg]

    container = make_async_container(TestInfra(), UnitalkProvider())
    async with container() as request:
        service = await request.get(UnitalkService)
        assert isinstance(service, UnitalkService)

    await container.close()
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/providers/test_unitalk_provider.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.providers.unitalk'`

**Step 3: Write UnitalkProvider**

Create `call_bot/providers/unitalk.py`:

```python
"""Unitalk DI provider — httpx client + UnitalkService."""

from collections.abc import AsyncIterable

import httpx
from dishka import AnyOf, Provider, Scope, provide

from call_bot.config import Settings
from call_bot.services.protocols import CallInitiator
from call_bot.services.unitalk_service import UnitalkService


class UnitalkProvider(Provider):
    """APP scope: httpx.AsyncClient and UnitalkService."""

    @provide(scope=Scope.APP)
    async def httpx_client(self) -> AsyncIterable[httpx.AsyncClient]:
        """Long-lived httpx client with connection pooling."""
        async with httpx.AsyncClient() as client:
            yield client

    @provide(scope=Scope.APP)
    def unitalk_service(
        self,
        client: httpx.AsyncClient,
        settings: Settings,
    ) -> AnyOf[UnitalkService, CallInitiator]:
        """UnitalkService exposed as both concrete and protocol type."""
        return UnitalkService(
            client=client,
            api_url=settings.unitalk_api_url,
            api_token=settings.unitalk_api_token,
        )
```

Key design points:
- APP scope — one httpx client for the app lifetime (connection pooling)
- `async with` + `yield` — proper cleanup on shutdown
- `AnyOf` — resolvable as `UnitalkService` or `CallInitiator`
- Auto-discovered by `get_all_providers()` — no registration needed

**Step 4: Run tests to verify they pass**

Run: `pytest tests/providers/test_unitalk_provider.py -v`
Expected: ALL PASS (2 tests)

**Step 5: Verify auto-discovery picks up new provider**

Run: `python -c "from call_bot.providers import get_all_providers; providers = get_all_providers(); print([type(p).__name__ for p in providers])"`
Expected: output includes `'UnitalkProvider'`

**Step 6: Commit**

```bash
git add call_bot/providers/unitalk.py tests/providers/test_unitalk_provider.py
git commit -m "feat(phase18): add UnitalkProvider with httpx client lifecycle"
```

---

### Task 6: Verify full test suite + lint

**Files:** none (verification only)

**Step 1: Run full test suite**

Run: `pytest tests/ -v --tb=short`
Expected: ALL PASS

**Step 2: Run ruff + mypy**

Run: `ruff check . && mypy .`
Expected: no errors

If mypy complains about stamina decorator typing, add `# type: ignore[misc]` on the `@stamina.retry` line.

**Step 3: Fix any issues found**

Address lint/type errors if any.

---

### Task 7: Update rules — architecture.md + error-handling.md

**Files:**
- Modify: `.claude/rules/architecture.md` (Project Structure section)
- Modify: `.claude/rules/error-handling.md` (error hierarchy)

**Step 1: Update architecture.md Project Structure**

Add new files to the structure tree:

```
  services/
    protocols.py                 # ContactReader, ContactWriter, ManagerReader, CallInitiator (Protocol)
    ...
    unitalk_service.py           # UnitalkService(httpx.AsyncClient) — direct_call()
  ...
  providers/
    ...
    unitalk.py                   # UnitalkProvider (APP: httpx.AsyncClient + UnitalkService)
```

**Step 2: Update error-handling.md**

Add to rule 1 hierarchy description:

```
`CallBotError` → `UnitalkError` → `SipNotFoundError`, `SipNotReadyError`, `WrongPhoneError`
```

**Step 3: Commit**

```bash
git add .claude/rules/architecture.md .claude/rules/error-handling.md
git commit -m "docs(phase18): update rules for UnitalkService and error hierarchy"
```

---

## Summary of changes

| File | Change |
|---|---|
| `pyproject.toml` | Add `httpx>=0.28.0` explicit dependency |
| `call_bot/errors.py` | Add `UnitalkError`, `SipNotFoundError`, `SipNotReadyError`, `WrongPhoneError` |
| `call_bot/services/protocols.py` | Add `CallInitiator` protocol |
| `call_bot/services/unitalk_service.py` | NEW: `UnitalkService` with `direct_call()` + stamina retry |
| `call_bot/providers/unitalk.py` | NEW: `UnitalkProvider` (APP scope, httpx + service) |
| `tests/test_errors.py` | NEW: error hierarchy tests |
| `tests/services/test_protocols.py` | NEW: CallInitiator protocol tests |
| `tests/services/test_unitalk_service.py` | NEW: UnitalkService unit tests (7 tests) |
| `tests/providers/test_unitalk_provider.py` | NEW: DI wiring tests |
| `.claude/rules/architecture.md` | Updated Project Structure |
| `.claude/rules/error-handling.md` | Updated error hierarchy |

## Post-plan cycle

After all tasks complete: `/lint` → `/test` → `/test-quality` → `/audit` → `/commit` → `/progress`
