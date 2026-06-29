# Phase 54: Unitalk Webhook Payload Fix
## Goal
Fix `CallData` Pydantic model to accept nullable fields from Unitalk webhooks. Currently `state`, `meta`, `source` are required `str` — but Unitalk sends `null` for these fields in some cases (documented: `state: null` for CALL_NEW/CALL_REDIRECT events). This causes Pydantic validation error → FastAPI returns 422 → webhook result lost → poller falls back to 60s silence timeout.
## Root Cause
Unitalk webhook JSON example (from their docs):
```json
{
  "event": "CALL_END",
  "call": {
    "state": "ANSWER",     // Can be null for CALL_NEW/CALL_REDIRECT
    "meta": "some info",   // Can be null if not set via API
    "source": "REGULAR",   // May be missing in older payloads
    ...
  }
}
```
Our `CallData` model requires all three as `str` (non-nullable). `HistoryCallEntry` already handles this correctly: `state: str | None = None`, `meta: str | None = None`.
## Changes
### 1. Model — make fields nullable
**File:** `call_bot/models/unitalk.py`
```python
# Before:
state: str
meta: str
source: str

# After:
state: str | None = None
meta: str | None = None
source: str | None = None
```
### 2. Handler — guard against None meta/state
**File:** `call_bot/api/routes/unitalk.py`
**Problem:** `_parse_meta(payload.call.meta)` calls `meta.split(":")` — crashes on `None`. Also `call_state.set_result(result=payload.call.state)` expects `str`, not `None`.
**Fix:** After the `event != "CALL_END"` check, add early return for missing meta/state:
```python
# After line 54 (event check):
if not payload.call.meta or not payload.call.state:
    logger.warning(
        "webhook_incomplete",
        meta=payload.call.meta,
        state=payload.call.state,
    )
    return Response(status_code=200)
```
This logs the incomplete webhook (for debugging) and returns 200 (no retry from Unitalk). The `_parse_meta` type signature changes to accept `str` (already guaranteed non-None after the guard).
### 3. Tests — update model tests + add null field tests
**File:** `tests/call_bot/models/test_unitalk_models.py`
- Remove `test_rejects_missing_meta` (meta is now optional)
- Add `test_accepts_null_state` — payload with `"state": null` parses OK
- Add `test_accepts_null_meta` — payload with `"meta": null` parses OK
- Add `test_accepts_null_source` — payload with `"source": null` parses OK
**File:** `tests/call_bot/api/test_unitalk.py`
- Add `test_incomplete_webhook_null_meta_returns_200` — sends payload with `"meta": null` → 200, no `set_result` called
- Add `test_incomplete_webhook_null_state_returns_200` — sends payload with `"state": null` → 200, no `set_result` called
## File Summary
| Action | File |
|--------|------|
| Edit | `call_bot/models/unitalk.py` — 3 fields nullable |
| Edit | `call_bot/api/routes/unitalk.py` — null guard after event check |
| Edit | `tests/call_bot/models/test_unitalk_models.py` — update/add null tests |
| Edit | `tests/call_bot/api/test_unitalk.py` — add null meta/state tests |
## Scope
Bugfix. ~15 lines changed. Minimal cycle: /lint → /test → /commit.
**Rules to update after:** `unitalk-api.md` — add note that webhook fields can be null.
