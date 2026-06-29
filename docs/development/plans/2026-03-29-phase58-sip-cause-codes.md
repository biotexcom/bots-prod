# Phase 58: SIP Cause Codes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Map Unitalk `(state, cause)` composite key to card templates + call button visibility, replacing state-only mapping.

**Architecture:** `cause` flows from webhook → Redis → ContactState → templates/render. Composite key `(state, cause)` dict lookup replaces if-elif chain. No legacy fallback — `/start` before deploy clears Redis.

**Tech Stack:** Python 3.13, Pydantic v2, Redis (JSON blob), structlog, pytest-asyncio, FakeRedis

**Spec:** `docs/call/system/sip-cause-codes.md`

**Note:** Spec says `cause: int | SipCause | None` for Pydantic models, but Pydantic v2 always returns `int` in a union (doesn't auto-cast to IntEnum). Plan uses `cause: int | None` everywhere — deliberate simplification, not a gap.

---

## File Map

| Action | File | Responsibility |
|--------|------|----------------|
| Modify | `call_bot/models/enums.py` | +`SipCause(IntEnum)` 13 codes, +`BUSYOUT` in `CallResult` |
| Modify | `call_bot/models/unitalk.py` | +`cause: int \| None` on `CallData` + `HistoryCallEntry` |
| Modify | `call_bot/models/call_state.py` | +`cause: int \| None` on `ContactState` |
| Modify | `call_bot/repositories/redis_call_state.py` | `set_result()` +cause, `get_state()`/`get_batch_states()` read cause |
| Modify | `call_bot/features/trainee/templates/contact_card.py` | New texts, `(state,cause)` dispatch dict, icon changes |
| Modify | `call_bot/features/trainee/render.py` | `show_call` by `(state,cause)`, SIP_NOT_FOUND→no call |
| Modify | `call_bot/api/routes/unitalk.py` | `_KNOWN_COMBOS`, pass cause to `set_result()` |
| Modify | `.claude/rules/unitalk-api.md` | +cause in call states table |
| Modify | `.claude/rules/project-structure.md` | +SipCause in enums.py description |
| Test | `tests/call_bot/models/test_enums.py` | SipCause tests, BUSYOUT, member count |
| Test | `tests/call_bot/models/test_unitalk_models.py` | cause field parsing |
| Test | `tests/call_bot/models/test_call_state.py` | cause field on ContactState |
| Test | `tests/call_bot/repositories/test_redis_call_state.py` | cause in set_result/get_state/batch |
| Test | `tests/call_bot/features/trainee/test_templates.py` | composite key dispatch, new texts, icons |
| Test | `tests/call_bot/features/trainee/test_render.py` | show_call by (state,cause), SIP_NOT_FOUND |
| Test | `tests/call_bot/api/test_unitalk.py` | cause pass-through, _KNOWN_COMBOS logging |

---

## Composite Key Spec (reference for all tasks)

| # | state | cause | Icon | show_call | Template method |
|---|-------|-------|------|-----------|-----------------|
| 1 | ANSWER | 16 | ✅ | False | `call_result_reached(sec)` |
| 2 | NOANSWER | 16 | 📵 | True | `call_result_no_answer()` |
| 3 | BUSY | 17 | 📵 | True | `call_result_busy()` |
| 4 | FAIL | 41 | ⚠️ | True | `call_result_fail()` |
| 5 | FAIL | 1 | ❌ | False | `call_result_dead_number()` |
| 6 | NOMONEY | 16 | 🛑 | False | `call_result_nomoney()` |
| 7 | BUSYOUT | 16 | ⚠️ | True | `call_result_unknown()` |
| 8 | * | * | ⚠️ | True | `call_result_unknown()` + logger.error |

---

### Task 1: Enums — SipCause + BUSYOUT

**Files:**
- Modify: `call_bot/models/enums.py`
- Test: `tests/call_bot/models/test_enums.py`

- [ ] **Step 1: Write failing tests for SipCause**

```python
# tests/call_bot/models/test_enums.py — add to file

from call_bot.models.enums import SipCause


class TestSipCause:
    def test_has_13_members(self) -> None:
        assert len(SipCause) == 13

    def test_number_not_exists(self) -> None:
        assert SipCause.NUMBER_NOT_EXISTS == 1

    def test_normal_clearing(self) -> None:
        assert SipCause.NORMAL_CLEARING == 16

    def test_user_busy(self) -> None:
        assert SipCause.USER_BUSY == 17

    def test_temporary_failure(self) -> None:
        assert SipCause.TEMPORARY_FAILURE == 41

    def test_construct_from_int(self) -> None:
        assert SipCause(16) is SipCause.NORMAL_CLEARING

    def test_unknown_code_raises(self) -> None:
        with pytest.raises(ValueError):
            SipCause(999)

    def test_is_int(self) -> None:
        assert isinstance(SipCause.NORMAL_CLEARING, int)
```

- [ ] **Step 2: Write failing test for BUSYOUT**

```python
# tests/call_bot/models/test_enums.py — update TestCallResult

class TestCallResult:
    # ... existing tests ...

    def test_busyout_value(self) -> None:
        assert CallResult.BUSYOUT == "BUSYOUT"
        assert CallResult.BUSYOUT.value == "BUSYOUT"

    def test_has_exactly_seven_members(self) -> None:
        assert len(CallResult) == 7
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `pytest tests/call_bot/models/test_enums.py -v`
Expected: FAIL — `ImportError: cannot import name 'SipCause'`, `BUSYOUT` not found, member count 6≠7

- [ ] **Step 4: Implement SipCause and BUSYOUT**

```python
# call_bot/models/enums.py — add IntEnum import, SipCause class, BUSYOUT member

from enum import IntEnum, StrEnum

__all__ = ["BloodType", "CallResult", "CesareanCount", "City", "SipCause"]


class SipCause(IntEnum):
    """SIP cause codes (Q.850 standard)."""

    NUMBER_NOT_EXISTS = 1
    NORMAL_CLEARING = 16
    USER_BUSY = 17
    NO_ANSWER = 18
    NO_RESPONSE = 19
    CALL_REJECTED = 21
    OUT_OF_SERVICE = 27
    INVALID_FORMAT = 28
    NO_CHANNELS = 34
    NETWORK_DOWN = 38
    TEMPORARY_FAILURE = 41
    NETWORK_OVERLOAD = 42
    INTERWORKING = 127


class CallResult(StrEnum):
    """Call result from Unitalk API."""

    ANSWER = "ANSWER"
    NOANSWER = "NOANSWER"
    BUSY = "BUSY"
    FAIL = "FAIL"
    NOMONEY = "NOMONEY"
    BUSYOUT = "BUSYOUT"
    UNKNOWN = "UNKNOWN"
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/call_bot/models/test_enums.py -v`
Expected: all PASS

- [ ] **Step 6: Commit**

```bash
git add call_bot/models/enums.py tests/call_bot/models/test_enums.py
git commit -m "feat(enums): add SipCause IntEnum (13 Q.850 codes) + CallResult.BUSYOUT"
```

---

### Task 2: Unitalk Models — cause field

**Files:**
- Modify: `call_bot/models/unitalk.py`
- Test: `tests/call_bot/models/test_unitalk_models.py`

- [ ] **Step 1: Write failing tests for cause field**

```python
# tests/call_bot/models/test_unitalk_models.py — add tests

class TestCallDataCause:
    def test_cause_from_webhook(self) -> None:
        data = CallData.model_validate({
            "id": 1, "from": "10884", "to": ["+79991234567"],
            "secondsFullTime": 30, "secondsTalk": 10,
            "direction": "OUT", "state": "ANSWER", "cause": 16,
        })
        assert data.cause == 16

    def test_cause_null(self) -> None:
        data = CallData.model_validate({
            "id": 1, "from": "10884", "to": ["+79991234567"],
            "secondsFullTime": 0, "secondsTalk": 0,
            "direction": "OUT", "state": None, "cause": None,
        })
        assert data.cause is None

    def test_cause_missing_defaults_none(self) -> None:
        data = CallData.model_validate({
            "id": 1, "from": "10884", "to": ["+79991234567"],
            "secondsFullTime": 0, "secondsTalk": 0,
            "direction": "OUT",
        })
        assert data.cause is None


class TestHistoryCallEntryCause:
    def test_cause_from_api(self) -> None:
        entry = HistoryCallEntry.model_validate({
            "id": 1, "to": ["+79991234567"],
            "secondsFullTime": 30, "secondsTalk": 10,
            "date": "2026-03-29 10:00:00", "cause": 41,
        })
        assert entry.cause == 41

    def test_cause_missing_defaults_none(self) -> None:
        entry = HistoryCallEntry.model_validate({
            "id": 1, "to": ["+79991234567"],
            "secondsFullTime": 0, "secondsTalk": 0,
            "date": "2026-03-29 10:00:00",
        })
        assert entry.cause is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/models/test_unitalk_models.py::TestCallDataCause -v`
Expected: FAIL — `cause` field not found on model

- [ ] **Step 3: Add cause field to both models**

```python
# call_bot/models/unitalk.py

class CallData(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True)

    id: int
    state: str | None = None
    meta: str | None = None
    call_from: str = Field(alias="from")
    to: list[str]
    seconds_full_time: int = Field(alias="secondsFullTime")
    seconds_talk: int = Field(alias="secondsTalk")
    source: str | None = None
    direction: str
    cause: int | None = None


class HistoryCallEntry(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True)

    id: int
    state: str | None = None
    meta: str | None = None
    to: list[str]
    seconds_full_time: int = Field(alias="secondsFullTime")
    seconds_talk: int = Field(alias="secondsTalk")
    date: str
    cause: int | None = None
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/models/test_unitalk_models.py -v`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add call_bot/models/unitalk.py tests/call_bot/models/test_unitalk_models.py
git commit -m "feat(unitalk): add cause field to CallData and HistoryCallEntry"
```

---

### Task 3: ContactState — cause field

**Files:**
- Modify: `call_bot/models/call_state.py`
- Test: `tests/call_bot/models/test_call_state.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/call_bot/models/test_call_state.py — add tests

class TestContactStateCause:
    def test_default_is_none(self) -> None:
        state = ContactState()
        assert state.cause is None

    def test_with_int_value(self) -> None:
        state = ContactState(cause=16)
        assert state.cause == 16

    def test_immutable(self) -> None:
        state = ContactState(cause=16)
        with pytest.raises(AttributeError):
            state.cause = 17  # type: ignore[misc]

    def test_equality_with_cause(self) -> None:
        a = ContactState(result=CallResult.NOANSWER, cause=16)
        b = ContactState(result=CallResult.NOANSWER, cause=16)
        assert a == b

    def test_inequality_different_cause(self) -> None:
        a = ContactState(result=CallResult.FAIL, cause=41)
        b = ContactState(result=CallResult.FAIL, cause=1)
        assert a != b
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/models/test_call_state.py::TestContactStateCause -v`
Expected: FAIL — `TypeError: unexpected keyword argument 'cause'`

- [ ] **Step 3: Add cause field to ContactState**

```python
# call_bot/models/call_state.py

@dataclass(frozen=True, slots=True)
class ContactState:
    result: CallResult | None = None
    seconds_talk: int = 0
    started_at: float | None = None
    phone: str | None = None
    before_call_error: CallError | None = None
    lang: str = "ru"
    cause: int | None = None  # None only during CALLING (no result yet)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/models/test_call_state.py -v`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add call_bot/models/call_state.py tests/call_bot/models/test_call_state.py
git commit -m "feat(call_state): add cause field to ContactState"
```

---

### Task 4: RedisCallState — cause in set_result/get_state/get_batch_states

**Files:**
- Modify: `call_bot/repositories/redis_call_state.py`
- Test: `tests/call_bot/repositories/test_redis_call_state.py`

- [ ] **Step 1: Write failing tests for set_result with cause**

```python
# tests/call_bot/repositories/test_redis_call_state.py — add tests

class TestCauseField:
    async def test_set_result_stores_cause(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, "+79991234567", 1000.0)
        await store.set_result(TID, CID, "NOANSWER", 0, cause=16)
        state = await store.get_state(TID, CID)
        assert state.cause == 16

    async def test_set_result_null_cause(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, "+79991234567", 1000.0)
        await store.set_result(TID, CID, "ANSWER", 42)
        state = await store.get_state(TID, CID)
        assert state.cause is None

    async def test_cause_in_batch_states(self, store: RedisCallState) -> None:
        cid2 = 43
        await store.set_calling(TID, CID, "+79991234567", 1000.0)
        await store.set_result(TID, CID, "FAIL", 0, cause=41)
        await store.set_calling(TID, cid2, "+79990000000", 1000.0)
        await store.set_result(TID, cid2, "FAIL", 0, cause=1)
        states = await store.get_batch_states(TID, [CID, cid2])
        assert states[CID].cause == 41
        assert states[cid2].cause == 1

    async def test_cause_preserved_with_different_results(
        self, store: RedisCallState
    ) -> None:
        await store.set_calling(TID, CID, "+79991234567", 1000.0)
        await store.set_result(TID, CID, "BUSY", 0, cause=17)
        state = await store.get_state(TID, CID)
        assert state.result == CallResult.BUSY
        assert state.cause == 17

    async def test_legacy_data_without_cause(self, store: RedisCallState) -> None:
        """Simulate pre-Phase58 Redis data (no cause field)."""
        import json
        key = f"call:state:{TID}"
        data = {"result": "ANSWER", "seconds_talk": 42, "lang": "ru"}
        await store._redis.hset(key, str(CID), json.dumps(data))
        state = await store.get_state(TID, CID)
        assert state.result == CallResult.ANSWER
        assert state.cause is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/repositories/test_redis_call_state.py::TestCauseField -v`
Expected: FAIL — `set_result() got unexpected keyword argument 'cause'`

- [ ] **Step 3: Implement cause in RedisCallState**

Modify `set_result()`:
```python
@stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
async def set_result(
    self,
    telegram_id: int,
    contact_id: int,
    result: str,
    seconds_talk: int,
    *,
    cause: int | None = None,
) -> None:
    """Store call result for a contact. Clears calling flag."""
    existing = await self._get_raw(telegram_id, contact_id)
    data = {
        "started_at": existing.get("started_at"),
        "phone": existing.get("phone"),
        "result": result,
        "seconds_talk": seconds_talk,
        "before_call_error": existing.get("before_call_error"),
        "lang": existing.get("lang", "ru"),
        "cause": cause,
    }
    await self._save_raw(telegram_id, contact_id, data, clear_flag=True)
    logger.info(
        "call_state_result",
        telegram_id=telegram_id,
        contact_id=contact_id,
        result=result,
        cause=cause,
    )
```

Modify `get_state()` — add `cause=data.get("cause")` to ContactState constructor:
```python
return ContactState(
    result=_parse_call_result(data.get("result")),
    seconds_talk=data.get("seconds_talk", 0),
    started_at=data.get("started_at"),
    phone=data.get("phone"),
    before_call_error=(
        CallError(data["before_call_error"])
        if data.get("before_call_error")
        else None
    ),
    lang=data.get("lang", "ru"),
    cause=data.get("cause"),
)
```

Same change in `get_batch_states()` — add `cause=data.get("cause")` to ContactState constructor inside the loop.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/repositories/test_redis_call_state.py -v`
Expected: all PASS (both new and existing tests)

- [ ] **Step 5: Commit**

```bash
git add call_bot/repositories/redis_call_state.py tests/call_bot/repositories/test_redis_call_state.py
git commit -m "feat(redis): add cause to set_result/get_state/get_batch_states"
```

---

### Task 5: Templates — new texts + composite key dispatch

**Files:**
- Modify: `call_bot/features/trainee/templates/contact_card.py`
- Test: `tests/call_bot/features/trainee/test_templates.py`

- [ ] **Step 1: Write failing tests for new template texts**

```python
# tests/call_bot/features/trainee/test_templates.py — replace/update TestCallResultTemplates

class TestCallResultTextComposite:
    """call_result_text() with (state, cause) composite key."""

    def test_answer_16(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="ANSWER", seconds_talk=9, cause=16,
        )
        assert "✅" in text
        assert "9" in text

    def test_noanswer_16(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="NOANSWER", seconds_talk=0, cause=16,
        )
        assert "📵" in text
        assert "трубку" in text or "ko'tarmayapti" in text

    def test_busy_17(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="BUSY", seconds_talk=0, cause=17,
        )
        assert "📵" in text

    def test_fail_41(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="FAIL", seconds_talk=0, cause=41,
        )
        assert "⚠️" in text

    def test_fail_1(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="FAIL", seconds_talk=0, cause=1,
        )
        assert "❌" in text

    def test_nomoney_16(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="NOMONEY", seconds_talk=0, cause=16,
        )
        assert "🛑" in text

    def test_busyout_16(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="BUSYOUT", seconds_talk=0, cause=16,
        )
        assert "⚠️" in text

    def test_unknown_combo_fallback(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="XYZZY", seconds_talk=0, cause=999,
        )
        assert "⚠️" in text
```

- [ ] **Step 2: Write failing test for icon changes**

```python
class TestIconChanges:
    def test_call_error_no_sip_uses_stop_icon(self) -> None:
        text = ContactCardTemplates.call_error_no_sip()
        assert "🛑" in text
        assert "⚠️" not in text

    def test_call_result_nomoney_uses_stop_icon(self) -> None:
        text = ContactCardTemplates.call_result_nomoney()
        assert "🛑" in text
        assert "⚠️" not in text

    def test_call_result_dead_number_uses_x_icon(self) -> None:
        text = ContactCardTemplates.call_result_dead_number()
        assert "❌" in text

    def test_call_result_busy_uses_muted_icon(self) -> None:
        text = ContactCardTemplates.call_result_busy()
        assert "📵" in text
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `pytest tests/call_bot/features/trainee/test_templates.py::TestCallResultTextComposite -v`
Expected: FAIL — `call_result_text() got unexpected keyword argument 'cause'`, method `call_result_dead_number` not found

- [ ] **Step 4: Implement template changes**

Update `call_bot/features/trainee/templates/contact_card.py`:

1. Update `call_result_no_answer()` text:
```python
@staticmethod
def call_result_no_answer() -> str:
    return _t(
        ru="📵 Не берёт трубку",
        uz="📵 Telefon ko'tarmayapti",
    )
```

2. Update `call_result_busy()` text + icon:
```python
@staticmethod
def call_result_busy() -> str:
    return _t(
        ru="📵 Занято",
        uz="📵 Band",
    )
```

3. Update `call_result_fail()` text (now FAIL,41 = network):
```python
@staticmethod
def call_result_fail() -> str:
    return _t(
        ru="⚠️ Временный сбой сети, попробуйте позже",
        uz="⚠️ Vaqtinchalik tarmoq xatosi, keyinroq urinib ko'ring",
    )
```

4. Add `call_result_dead_number()` (FAIL,1):
```python
@staticmethod
def call_result_dead_number() -> str:
    return _t(
        ru="❌ Номер не существует или не обслуживается",
        uz="❌ Raqam mavjud emas yoki xizmat ko'rsatilmaydi",
    )
```

5. Update `call_result_nomoney()` text + icon:
```python
@staticmethod
def call_result_nomoney() -> str:
    return _t(
        ru="🛑 Деньги закончились, пополните баланс",
        uz="🛑 Pul tugadi, balansni to'ldiring",
    )
```

6. Update `call_error_no_sip()` icon:
```python
@staticmethod
def call_error_no_sip() -> str:
    return _t(
        ru="🛑 Ваш SIP номер не работает",
        uz="🛑 Sizning SIP raqamingiz ishlamayapti",
    )
```

7. Replace `call_result_text()` with composite-key dispatch:
```python
@staticmethod
def call_result_text(
    *, unitalk_state: str, seconds_talk: int, cause: int,
) -> str:
    """Map (state, cause) composite key to result text."""
    fn = _RESULT_BY_COMBO.get((unitalk_state, cause))
    if fn:
        return fn(seconds_talk)
    return ContactCardTemplates.call_result_unknown()
```

8. Add `Callable` import at file top (next to existing `from collections.abc import Callable`). Add dispatch dict after the class definition (same pattern as existing `_CALL_ERROR_MAP`):
```python
type _ResultFn = Callable[[int], str]

_RESULT_BY_COMBO: dict[tuple[str, int], _ResultFn] = {
    ("ANSWER", 16): lambda sec: ContactCardTemplates.call_result_reached(seconds_talk=sec),
    ("NOANSWER", 16): lambda _: ContactCardTemplates.call_result_no_answer(),
    ("BUSY", 17): lambda _: ContactCardTemplates.call_result_busy(),
    ("FAIL", 41): lambda _: ContactCardTemplates.call_result_fail(),
    ("FAIL", 1): lambda _: ContactCardTemplates.call_result_dead_number(),
    ("NOMONEY", 16): lambda _: ContactCardTemplates.call_result_nomoney(),
    ("BUSYOUT", 16): lambda _: ContactCardTemplates.call_result_unknown(),
}
```

- [ ] **Step 5: Update existing tests that assert old text/icons**

Exact tests that will break and how to fix:
- `test_call_result_nomoney` (line 196): change `assert "⚠️" in text` → `assert "🛑" in text`
- `test_call_result_text_nomoney` (line 201): change `assert "⚠️" in text` → `assert "🛑" in text`
- `test_call_result_text_answer` (line 184): add `cause=16` to call (now required)
- `test_call_result_text_busy` (line 190): add `cause=17` to call (now required)
- `test_call_result_text_unknown` (line 207): add `cause=0` to call, asserts "⚠️" (still correct)
- `test_call_error_no_sip_updated` (line 213): no change needed (asserts "SIP" in text, still true)

- [ ] **Step 6: Run tests to verify they pass**

Run: `pytest tests/call_bot/features/trainee/test_templates.py -v`
Expected: all PASS

- [ ] **Step 7: Commit**

```bash
git add call_bot/features/trainee/templates/contact_card.py tests/call_bot/features/trainee/test_templates.py
git commit -m "feat(templates): composite key (state,cause) dispatch + new texts and icons"
```

---

### Task 6: Render — show_call by composite key

**Files:**
- Modify: `call_bot/features/trainee/render.py`
- Test: `tests/call_bot/features/trainee/test_render.py`

- [ ] **Step 1: Write failing tests for show_call by composite key**

```python
# tests/call_bot/features/trainee/test_render.py — add/update tests

class TestFormatCardTextComposite:
    """show_call flag determined by (state, cause) composite key."""

    @pytest.mark.parametrize(
        "result, cause, expected_show_call",
        [
            (CallResult.ANSWER, 16, False),
            (CallResult.NOANSWER, 16, True),
            (CallResult.BUSY, 17, True),
            (CallResult.FAIL, 41, True),
            (CallResult.FAIL, 1, False),
            (CallResult.NOMONEY, 16, False),
            (CallResult.BUSYOUT, 16, True),
            (CallResult.UNKNOWN, 99, True),  # fallback
        ],
    )
    def test_show_call_by_composite_key(
        self, result: CallResult, cause: int, expected_show_call: bool,
    ) -> None:
        state = ContactState(result=result, seconds_talk=0, cause=cause)
        _, flags = format_card_text(
            phone="+79991234567", name=None, city=None, age=None,
            height=None, weight=None, children_count=None,
            cesarean_count=None, blood_type=None, state=state,
        )
        assert flags["show_call"] is expected_show_call
        assert flags["has_result"] is True
```

- [ ] **Step 2: Write failing test for SIP_NOT_FOUND show_call=False**

```python
class TestPreCallErrorShowCall:
    def test_sip_not_found_no_call_button(self) -> None:
        state = ContactState(before_call_error=CallError.SIP_NOT_FOUND)
        _, flags = format_card_text(
            phone="+79991234567", name=None, city=None, age=None,
            height=None, weight=None, children_count=None,
            cesarean_count=None, blood_type=None, state=state,
        )
        assert flags["show_call"] is False

    def test_sip_busy_still_shows_call_button(self) -> None:
        state = ContactState(before_call_error=CallError.SIP_BUSY)
        _, flags = format_card_text(
            phone="+79991234567", name=None, city=None, age=None,
            height=None, weight=None, children_count=None,
            cesarean_count=None, blood_type=None, state=state,
        )
        assert flags["show_call"] is True
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `pytest tests/call_bot/features/trainee/test_render.py::TestFormatCardTextComposite -v`
Expected: FAIL — NOMONEY shows `show_call=True` (currently allows retry), FAIL,1 shows `show_call=True`

- [ ] **Step 4: Implement show_call changes in render.py**

Add module-level constant and helper:
```python
# Combos where call button should NOT appear (spec: 📞=Нет)
_NO_CALL_COMBOS: frozenset[tuple[str, int]] = frozenset({
    ("ANSWER", 16),
    ("FAIL", 1),
    ("NOMONEY", 16),
})


def _show_call_after_result(state: str, cause: int) -> bool:
    """Determine if call button should appear after call result."""
    return (state, cause) not in _NO_CALL_COMBOS
```

Update `format_card_text()` DONE states section:
```python
# DONE states (result is set)
if state.result is not None:
    flags["has_result"] = True
    flags["result_text"] = ContactCardTemplates.call_result_text(
        unitalk_state=state.result.value,
        seconds_talk=state.seconds_talk,
        cause=state.cause,
    )
    flags["show_call"] = _show_call_after_result(state.result.value, state.cause)  # type: ignore[arg-type]
    return card_text, flags
```

Note: `state.cause` is `int | None` but guaranteed `int` when `result is not None` (webhook always sets cause). `# type: ignore` is acceptable here.

Update ERROR state section — add `CallError.SIP_NOT_FOUND` to no-call set:
```python
# ERROR state (before_call_error set, no result yet)
if state.before_call_error is not None:
    show_call = state.before_call_error not in (
        CallError.WRONG_PHONE,
        CallError.SIP_NOT_FOUND,
    )
    ...
```

- [ ] **Step 5: Update existing tests that assert old show_call behavior**

Exact tests that will break and how to fix:
- `test_error_sip_shows_call_button` (line 129): change `assert flags["show_call"] is True` → `is False`
- `test_result_nomoney_shows_call_button` (line 137): add `cause=16`, change `assert flags["show_call"] is True` → `is False`
- `test_result_unknown_shows_call_button` (line 145): add `cause=99`, keeps `show_call is True`
- `test_result_answer_no_call_button` (line 153): add `cause=16`, keeps `show_call is False`

- [ ] **Step 6: Run ALL render tests**

Run: `pytest tests/call_bot/features/trainee/test_render.py -v`
Expected: all PASS

- [ ] **Step 7: Commit**

```bash
git add call_bot/features/trainee/render.py tests/call_bot/features/trainee/test_render.py
git commit -m "feat(render): show_call by (state,cause) composite key + SIP_NOT_FOUND no call"
```

---

### Task 7: Webhook — _KNOWN_COMBOS + cause pass-through

**Files:**
- Modify: `call_bot/api/routes/unitalk.py`
- Test: `tests/call_bot/api/test_unitalk.py`

- [ ] **Step 1: Write failing tests for cause pass-through**

Uses existing sync `TestClient` + `_make_app()` pattern (NOT AsyncClient):

```python
# tests/call_bot/api/test_unitalk.py — add tests

class TestCausePassThrough:
    def test_stores_result_with_cause(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOANSWER", "cause": 16},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = client.post(
                    "/webhook/unitalk", json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            assert cs.set_result.call_args.kwargs["cause"] == 16

    def test_stores_null_cause(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "cause": None},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = client.post(
                    "/webhook/unitalk", json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            assert cs.set_result.call_args.kwargs.get("cause") is None
```

- [ ] **Step 2: Write failing tests for _KNOWN_COMBOS logging**

```python
class TestKnownCombos:
    def test_known_combo_no_error_log(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOANSWER", "cause": 16},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with (
                patch(_RENDER, new_callable=AsyncMock),
                patch("call_bot.api.routes.unitalk.logger") as mock_logger,
            ):
                client.post(
                    "/webhook/unitalk", json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            # Only "webhook_received", "webhook_call_end", "call_state_result",
            # "webhook_result_stored" — no "unknown_call_combo"
            error_calls = [
                c for c in mock_logger.error.call_args_list
                if c.args[0] == "unknown_call_combo"
            ]
            assert len(error_calls) == 0

    def test_unknown_combo_logs_error(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "XYZZY", "cause": 999},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with (
                patch(_RENDER, new_callable=AsyncMock),
                patch("call_bot.api.routes.unitalk.logger") as mock_logger,
            ):
                client.post(
                    "/webhook/unitalk", json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            error_calls = [
                c for c in mock_logger.error.call_args_list
                if c.args[0] == "unknown_call_combo"
            ]
            assert len(error_calls) == 1
            assert error_calls[0].kwargs["cause"] == 999

    def test_null_cause_skips_combo_check(self) -> None:
        """Webhook with cause=None: no unknown_call_combo log."""
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "cause": None},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with (
                patch(_RENDER, new_callable=AsyncMock),
                patch("call_bot.api.routes.unitalk.logger") as mock_logger,
            ):
                client.post(
                    "/webhook/unitalk", json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            error_calls = [
                c for c in mock_logger.error.call_args_list
                if c.args[0] == "unknown_call_combo"
            ]
            assert len(error_calls) == 0
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `pytest tests/call_bot/api/test_unitalk.py::TestCausePassThrough -v`
Expected: FAIL — `set_result()` called without `cause` kwarg

- [ ] **Step 4: Implement webhook changes**

Add `_KNOWN_COMBOS` at module level:
```python
_KNOWN_COMBOS: frozenset[tuple[str, int]] = frozenset({
    ("ANSWER", 16),
    ("NOANSWER", 16),
    ("BUSY", 17),
    ("FAIL", 41),
    ("FAIL", 1),
    ("NOMONEY", 16),
    ("BUSYOUT", 16),
})
```

Update `handle_call_end()` — extract cause and pass to `set_result()`:
```python
# After parsing meta, before set_result:
cause = payload.call.cause

# Update set_result call:
await call_state.set_result(
    telegram_id=telegram_id,
    contact_id=contact_id,
    result=payload.call.state,
    seconds_talk=payload.call.seconds_talk,
    cause=cause,
)

# After set_result, replace NOMONEY-only check with combo check:
if cause is not None and (payload.call.state, cause) not in _KNOWN_COMBOS:
    logger.error(
        "unknown_call_combo",
        state=payload.call.state,
        cause=cause,
        contact_id=contact_id,
    )

# Keep NOMONEY alert separately:
if payload.call.state == "NOMONEY":
    logger.error(
        "unitalk_nomoney",
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
```

Also update `webhook_call_end` log to include cause:
```python
logger.info(
    "webhook_call_end",
    contact_id=contact_id,
    telegram_id=telegram_id,
    unitalk_id=payload.call.id,
    unitalk_state=payload.call.state,
    seconds_talk=payload.call.seconds_talk,
    cause=cause,
)
```

- [ ] **Step 5: Update existing webhook tests**

1. Add `"cause": 16` to `VALID_PAYLOAD["call"]` dict (line 21-31)
2. `test_stores_result_in_call_state` (line 152): add `cause=16` to `assert_awaited_once_with()`
3. `test_nomoney_logs_error` (line 341): now NOMONEY payload has `cause=16` → ("NOMONEY", 16) IS in `_KNOWN_COMBOS` → `assert_called_once_with("unitalk_nomoney", ...)` still works because `unknown_call_combo` is NOT logged for known combos. But `logger.error` is called TWICE now (unitalk_nomoney + any other?). Actually no — NOMONEY,16 is known, so only `unitalk_nomoney` log. The `assert_called_once_with` will fail because logger.error is also called in other places. Change to: check that "unitalk_nomoney" appears in error calls list.
4. All payloads with `{**VALID_PAYLOAD["call"], "state": "BUSY"}` etc. will inherit `cause: 16`. This is fine — existing assertions check `result=` not `cause=`.

- [ ] **Step 6: Run ALL webhook tests**

Run: `pytest tests/call_bot/api/test_unitalk.py -v`
Expected: all PASS

- [ ] **Step 7: Commit**

```bash
git add call_bot/api/routes/unitalk.py tests/call_bot/api/test_unitalk.py
git commit -m "feat(webhook): pass cause to set_result + log unknown combos"
```

---

### Task 8: Rules Update

**Files:**
- Modify: `.claude/rules/unitalk-api.md`
- Modify: `.claude/rules/project-structure.md`

- [ ] **Step 1: Update unitalk-api.md**

Add `cause: int` column to the call states table. Add SIP cause codes reference section.

- [ ] **Step 2: Update project-structure.md**

Update `call_bot/models/enums.py` description to include `SipCause`.

- [ ] **Step 3: Commit**

```bash
git add .claude/rules/unitalk-api.md .claude/rules/project-structure.md
git commit -m "docs: update rules with cause field and SipCause enum"
```

---

## Post-Implementation Checklist

After all tasks, run the full cycle:

1. `/lint` — ruff + mypy + PyCharm diagnostics
2. `/test` — run full test suite
3. `/test-quality` — hypothesis + manual mutation analysis
4. `/audit` — complexity, dead code, security, typing, error handling
5. `/commit` — final commit if needed
6. `/progress` — update PROGRESS.md

## Pre-Mortem Considerations

1. **Deploy requires `/start`**: All trainees must do `/start` before deploy to clear Redis. Without this, old entries without `cause` will crash on `call_result_text(cause=int)`. Add to deploy checklist.

2. **Unknown cause codes**: Unitalk may introduce new cause codes. The fallback to `call_result_unknown()` handles this safely. `logger.error("unknown_call_combo")` alerts the team via Telegram error topic.

3. **SipCause enum vs raw int**: `ContactState.cause` is `int | None` (None only during CALLING state, always `int` after result). `SipCause` is used only as a reference/documentation enum, not for runtime parsing. Spec says `int | SipCause | None` but Pydantic v2 returns `int` in unions anyway.

4. **Backward-compatible API**: `set_result(cause=...)` is keyword-only with default `None`. All existing callers (webhook) work without changes until Task 7 updates them.
