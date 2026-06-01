# Phase 84 — Unitalk directCall error detection + trash PK collision — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task IN MAIN CONTEXT. The project development cycle (CLAUDE.md / `.claude/rules/development-plan.md`) **FORBIDS subagents in the Execute step** — ignore the writing-plans skill's "subagent-driven recommended" default. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix two independent call_bot production bugs in one phase — (A) Unitalk `directCall` errors returned as HTTP 200 + `{"status":"Error"}` are silently swallowed so the trainee sees "звоним…" instead of the real cause; (B) sending a contact to trash crashes with `UniqueViolationError` when its id already exists in `contacts_trash` (PK collision since migration 005).

**Architecture:** (A) Detect the Unitalk business error by reading the response **body** `status` field, not only the HTTP status code — the existing `_handle_api_error` → domain-exception → `CallService.call` → error-card chain is already correct; only the detection point is broken. (B) Give `contacts_trash` a surrogate primary key `trash_id`; keep `id` as the now **non-unique** original contact number; re-point the `contact_phones_trash` FK to `trash_id`. One SQL function (`move_to_trash`) feeds all three trash paths, so one migration fixes all of them.

**Tech Stack:** Python 3.13, aiogram 3.x, asyncpg + local Postgres, httpx + stamina, structlog, pytest-asyncio (auto mode, xdist `loadgroup`), real-Postgres repo tests via `run_migrations`.

---

## Phase-split decision (LOCKED)

**ONE phase, ONE plan, ONE post-work cycle, ONE deploy** — covering both Part A and Part B.

Rationale (decided at Plan step, recorded here):
- Both are small, surgical **call_bot** bugfixes touching different files (A: `unitalk_service.py` / render / templates; B: migration + 2 read queries). They are independent in code.
- **The intersection forces them to ship together.** Part A makes the `WrongPhoneError → move_to_trash(reason="dead_number")` path (`call_service.py:106-114`) reachable for the first time (today the 200 body is swallowed, so it never fires). That path calls the very `move_to_trash` function that Part B fixes. **Shipping A alone would introduce a NEW crash vector** — a WRONG_PHONE result on a contact whose id collides in `contacts_trash` would raise `UniqueViolationError`. Shipping A+B together makes the path reachable AND safe simultaneously.
- Single post-work cycle (`/lint → /test-quality → /audit → /pr-review-toolkit:review-pr → /commit`) and single migration deploy. The design's §B12 explicitly allows "if combined, add Part B steps to the same plan."

Execution order inside the phase: **Part A first** (no schema change, fastest feedback), **then Part B** (migration + reads), **then spec-sync** (final tasks). Tasks A* and B* do not share files, so order between them is flexible; spec-sync is always last.

---

## Read before executing — audit trail (MANDATORY)

Skills were read IN MAIN CONTEXT during the Plan step (subagents forbidden). Per-skill read/skip decision with justification:

**READ:**
- `postgres-patterns` — Part B writes migration 012 (surrogate identity PK, FK re-point, index on the now-non-unique column, `RETURNING`, idempotency guard). Confirms: §4 data types (`bigint GENERATED ALWAYS AS IDENTITY`), §2 index every FK/WHERE column (new `idx_contacts_trash_contact_number`), §13 catch specific asyncpg exceptions (`UniqueViolationError` in RED test), §24 NO `CREATE INDEX CONCURRENTLY` inside the migration transaction (plain `CREATE INDEX IF NOT EXISTS`).
- `python-testing-strategies` — both parts are TDD. Confirms: real-Postgres repo tests (mock nothing), `AsyncMock(spec=...)` at service boundary (mock `CallInitiator`/writer), factory `create_test_contact_pg`, parametrize edge cases. NOTE: project uses `asyncio_mode="auto"` (per `.claude/rules/testing.md`) — NO `@pytest.mark.asyncio` decorator needed; DB tests carry `pytestmark = [xdist_group("call_bot_db"), asyncio(loop_scope="session")]`.
- `error-handling-patterns` — Part A wraps `response.json()` in `try/except ValueError` → `raise UnitalkError(...) from exc` (chaining default `from e`, minimal try-scope, "no silent failure"); confirms domain exceptions stay OUT of the `@stamina.retry(on=...)` set so business errors are not retried; handler matrix for `WrongPhoneError`/`UnitalkError`.
- `test-quality` — the Part A bug WAS a test gap (tests asserted HTTP 400, prod returns 200, so the detect logic was never exercised — a classic surviving mutant). Plan pins the contract with a parametrized 200-body test and a fail-safe test (`!= "Error"`), so the `== "Error"` condition is mutation-resistant. Formal mutation analysis runs in post-work `/test-quality`.
- `structured-logging` — Part A adds `body_status` to the existing `unitalk_response` INFO event (structured kwarg, snake_case event name unchanged); preserves `unitalk_error_response` (warning, → error topic). No new flow → no new `*_started`/`*_completed` events required (drift-lock applies to flow modules, not repo methods). PII rule N/A (no new user-text logging).
- `telegram-features` — Part A touches the card keyboard (`show_back`). Confirmed: NO new Bot API method, NO new callback_data class, NO new update type → mock-parity (`/mock-sync`, `tests/mock_server/`) untouched. The back button uses the EXISTING `TraineeAction(action="back").pack()` (well under the 64-byte callback_data limit); `edit_message` already handles "message is not modified".

**SKIPPED (with proof):**
- `fastapi-patterns` — no FastAPI route / endpoint / `response_model` / `DishkaRoute` changed. `unitalk_service.py` is an httpx client, not a route; the Unitalk webhook route is untouched.
- `async-python-patterns` — no new concurrency: no new `fire_and_forget_*`, `TaskGroup`, `create_task`, or cancellation. `get_archive_history_by_contact` already runs inside the existing card TaskGroup; we change only its SQL.
- `python-design-patterns` — no new abstractions, class hierarchies, or strategy/factory introductions. Design §B5.1 explicitly rejects a `libs/` archive abstraction (YAGNI, single trash table).
- `python-layered-architecture` — no layer boundary moves; fixes stay within existing handler/service/repository layers. Cross-project `ContactArchiveWriter` Protocol signature is unchanged (Part B changes only the SQL behind it).
- `python-performance` — migration on tiny tables (~6.7k rows); new index covers both readers; no new O(n²), N+1, or hot-path data-structure change.
- `python-idioms` — no idiom-specific work; ruff/mypy in post-work `/lint` covers style.
- `docker-patterns`, `docker-networking-images`, `redis-patterns`, `middleware`, `mock-telegram-server` — no Docker/Redis/middleware/new-Telegram-API surface in scope.

---

## Pre-flight: facts re-verified against code on 2026-06-01

The executor MUST trust these (re-grepped during Plan; line numbers current as of 2026-06-01). If a line number drifted, re-grep before editing.

1. **`CardFlags.show_back` defaults to `True`** (`call_bot/models/render_flags.py:15`). **This corrects the design §6b premise.** The `before_call_error` branch (`render_card.py:127-134`) does NOT set `show_back`, so it already defaults to `True` → the "◀️ К списку" button **already renders on every error card today** (WRONG_PHONE = back-only because `show_call=False`; SIP/API = call+back). `docs/call/trainee/call.md:89-90` already documents this correctly. Therefore Task A4's `show_back=True` edit is **defensive explicitness only (a no-op functionally)** and its keyboard tests are **green-on-arrival lock tests**, NOT red→green. Keep them — they prevent a future default flip from silently re-creating a dead-end — but do not claim them as a bugfix.
2. **`CallError` enum** (`call_bot/models/enums.py:48-51`) already has `SIP_NOT_FOUND, SIP_BUSY, WRONG_PHONE, API_DOWN`. NO new enum values.
3. **`SIP_BUSY` has exactly one source**: `SipNotReadyError` at `call_service.py:86-92`. Rewriting `call_error_sip_busy` text is safe.
4. **`get_by_id_any` is TEST-ONLY** — grep confirms callers are only `protocols.py` (def), `contact_repo.py` (def), and `tests/call_bot/repositories/test_contact_repo_get_by_id_any.py`. No prod handler/service calls it. Part B's `ORDER BY` edit is a correctness guard, not a prod behaviour change.
5. **Exactly TWO readers of `contacts_trash` columns / `contact_trash_id`** (plus the `move_to_trash` function): `contact_phone_repo.py::get_archive_history_by_contact` (B4) and `contact_repo.py::get_by_id_any` (B5). `ContactTrash` model exists (`models/contact_trash.py`) and is constructed only in `tests/call_bot/models/test_contact_trash.py` — it is NEVER used to validate a real trash DB row in production, and Pydantic v2 ignores the unknown `trash_id` column, so **no model change is needed**.
6. **`move_to_trash` SQL function is the single write path** to trash, called by BOTH `ContactRepository.move_to_trash` (`contact_repo.py:341`, paths #1 call-button + #2 wrong-phone) and `ContactRepository.move_to_trash_on_conn` (`contact_repo.py:441`, path #3 Потенциальные). RPC signature `move_to_trash(p_contact_id, p_reason, p_by)` is UNCHANGED → both Python wrappers and all 3 paths fixed by replacing the function. Python handlers/services NOT touched.
7. **Test files that directly insert `contact_phones_trash` linked to the contact-number id** (break under the FK re-point, must be rewritten to capture `RETURNING trash_id`): `tests/call_bot/repositories/test_archive_history.py` (Task B4) and `tests/call_bot/scenarios/test_ad_priority_badge_e2e.py:91-100` (Task B6). `test_archive_repo_methods.py` and `test_archive_service_integration.py` only `SELECT ... WHERE id=$1` (contact number, preserved) and go through `move_to_trash` — they stay green.
8. **Migration runner**: `db/migrate.py` applies `db/migrations/call_bot/NNN_*.sql` in filename order, each file in one transaction under an advisory lock. Test DBs apply via `run_migrations(test_pool)` (idempotent) in session fixtures. Next free number is **012** (011 is the last).

---

## File structure map

**Part A — modify:**
- `call_bot/services/unitalk_service.py` — `direct_call`: detect body `status == "Error"` + JSON guard + `body_status` log field.
- `call_bot/features/trainee/templates/contact_card.py` — `call_error_sip_busy` RU/UZ text.
- `call_bot/features/trainee/render_card.py` — explicit `show_back=True` in the `before_call_error` branch (defensive).

**Part A — tests:**
- `tests/call_bot/services/test_unitalk_service.py` — 400→200 + body-status contract + non-JSON + no-status.
- `tests/call_bot/features/trainee/test_templates.py` — UZ branch of new `call_error_sip_busy`.
- `tests/call_bot/features/trainee/test_render.py` — keyboard lock tests (WRONG_PHONE=back-only; SIP/API=call+back).
- `tests/call_bot/services/test_call_service.py` — confirm SipNotReady→SIP_BUSY (no mark_called) + WrongPhone→move_to_trash.

**Part B — create:**
- `db/migrations/call_bot/012_trash_surrogate_key.sql` — surrogate PK + FK re-point + remap + new `move_to_trash`.

**Part B — modify:**
- `call_bot/repositories/contact_phone_repo.py` — `get_archive_history_by_contact` query (join/count by `trash_id`, LATERAL by contact number).
- `call_bot/repositories/contact_repo.py` — `get_by_id_any` trash fallback `ORDER BY trashed_at DESC LIMIT 1`.

**Part B — tests:**
- `tests/call_bot/repositories/test_contact_repo_disposition.py` — duplicate-id move_to_trash + phone isolation.
- `tests/call_bot/repositories/test_archive_history.py` — rewrite helpers to surrogate key + count-N test.
- `tests/call_bot/repositories/test_contact_repo_get_by_id_any.py` — newest-record-on-duplicate test.
- `tests/call_bot/scenarios/test_ad_priority_badge_e2e.py` — rewrite direct trash insert to surrogate key.
- `tests/potential/services/test_archive_service_integration.py` — archive on colliding id (path #3) stays green / add collision test.

**Spec-sync — modify (final tasks):**
- `docs/call/trainee/call.md` — SIP_BUSY text + non-technical "before-call error" note.
- `docs/potential/db-schema.md` — `contacts_trash` surrogate key + non-unique `id`.
- `docs/potential/terminal.md` — §1.5/§1.6 "archive is append-only journal, re-archive allowed".

---

# PART A — Unitalk directCall error detection

### Task A1: RED — flip Unitalk error tests to HTTP 200 + add body-status contract tests

**Files:**
- Test: `tests/call_bot/services/test_unitalk_service.py`

- [ ] **Step 1: Change the four error tests from HTTP 400 → HTTP 200**

In `test_sip_not_found`, `test_sip_not_ready`, `test_wrong_phone`, and `test_unknown_error_raises_unitalk_error`, change the first positional arg of `httpx.Response(...)` from `400` to `200`. Example for `test_sip_not_ready`:

```python
    async def test_sip_not_ready(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            json={"status": "Error", "message": "Sip not ready"},
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with pytest.raises(SipNotReadyError):
            await service.direct_call(sip="10001", number="+998901234567", meta="c_1")
```

Apply the identical `400 → 200` change to `test_sip_not_found`, `test_wrong_phone`, and `test_unknown_error_raises_unitalk_error`. Leave `test_5xx_raises_http_status_error` at `500` (unchanged) and `test_success` / `test_logs_call_initiation` at `200` (unchanged).

- [ ] **Step 2: Add a parametrized 200-body contract test + fail-safe tests**

Append to class `TestDirectCall`:

```python
    @pytest.mark.parametrize(
        ("message", "expected_exception"),
        [
            ("Sip not found", SipNotFoundError),
            ("Sip not ready", SipNotReadyError),
            ("Wrong phone", WrongPhoneError),
            ("Meta info is too big", UnitalkError),
        ],
    )
    async def test_http_200_error_body_raises_domain_exception(
        self, message: str, expected_exception: type[Exception]
    ) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            json={"status": "Error", "message": message},
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with pytest.raises(expected_exception):
            await service.direct_call(sip="10001", number="+998901234567", meta="c_1")

    async def test_http_200_success_body_does_not_raise(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            json={"status": "Success", "message": "Called"},
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        await service.direct_call(sip="10001", number="+998901234567", meta="c_1")
        client.post.assert_awaited_once()

    async def test_http_200_no_status_field_does_not_raise(self) -> None:
        # Fail-safe to success: an unexpected success shape (no "status" key)
        # must NOT be treated as an error (detect "== Error", never "!= Success").
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            json={"message": "Called"},
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        await service.direct_call(sip="10001", number="+998901234567", meta="c_1")
        client.post.assert_awaited_once()

    async def test_http_200_non_json_body_raises_unitalk_error(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            text="<html>gateway</html>",
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with pytest.raises(UnitalkError):
            await service.direct_call(sip="10001", number="+998901234567", meta="c_1")
```

Add `UnitalkError` to the module import at the top (currently `from call_bot.errors import SipNotFoundError, SipNotReadyError, WrongPhoneError`):

```python
from call_bot.errors import (
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
```

(Remove the now-redundant local `from call_bot.errors import UnitalkError` inside `test_unknown_error_raises_unitalk_error`.)

- [ ] **Step 3: Run the tests to verify they FAIL (RED)**

Run: `pytest tests/call_bot/services/test_unitalk_service.py -v`
Expected: `test_sip_not_found`, `test_sip_not_ready`, `test_wrong_phone`, `test_unknown_error_raises_unitalk_error`, `test_http_200_error_body_raises_domain_exception[*]`, and `test_http_200_non_json_body_raises_unitalk_error` **FAIL** — current `direct_call` only branches on HTTP `>= 400`, so a 200 returns without raising (`DID NOT RAISE`). `test_http_200_success_body_does_not_raise` and `test_http_200_no_status_field_does_not_raise` PASS (already success on current code). This RED state reproduces the production bug.

### Task A2: GREEN — detect Unitalk error by body status

**Files:**
- Modify: `call_bot/services/unitalk_service.py:100-117` (inside `direct_call`)

- [ ] **Step 1: Replace the post-response detection block**

Replace lines 109-117 (the `if response.status_code >= 400:` block and the `logger.info("unitalk_response", ...)` call) with body-status detection + a JSON guard. The full method tail becomes:

```python
        if response.status_code >= 500:
            logger.warning(
                "unitalk_server_error",
                status=response.status_code,
                body=response.text,
                sip=sip,
            )
            response.raise_for_status()

        try:
            data = response.json()
        except ValueError as exc:
            # Success body is always JSON in prod (verified live). Guard the
            # rare non-JSON case so JSONDecodeError doesn't escape unhandled
            # past CallService.call (error-handling.md §3 — no silent failure).
            raise UnitalkError(
                f"Unitalk non-JSON response: {response.status_code}"
            ) from exc

        if response.status_code >= 400 or data.get("status") == "Error":
            _handle_api_error(response, sip=sip, number=number)

        logger.info(
            "unitalk_response",
            status=response.status_code,
            body_status=data.get("status"),
            sip=sip,
            meta=meta,
        )
```

Notes (do not deviate):
- Detection is strictly `data.get("status") == "Error"` — NOT `!= "Success"` (fail-safe to success on unexpected shapes).
- The `>= 500` guard stays BEFORE `response.json()` (5xx bodies may be non-JSON; `raise_for_status` exits first).
- `_handle_api_error` is unchanged — it re-reads `response.json()` (httpx caches the body, safe) and logs `unitalk_error_response` (warning).
- `UnitalkError` is already imported in the module.

- [ ] **Step 2: Run the tests to verify they PASS (GREEN)**

Run: `pytest tests/call_bot/services/test_unitalk_service.py -v`
Expected: ALL tests PASS, including `test_logs_call_initiation` (it asserts `resp_call.kwargs["status"] == 200`; the added `body_status` kwarg does not break that assertion).

- [ ] **Step 3: Commit**

```bash
git add call_bot/services/unitalk_service.py tests/call_bot/services/test_unitalk_service.py
git commit -m "fix(call): detect Unitalk directCall error in HTTP 200 body status"
```

### Task A3: SIP_BUSY text → "Линия не в сети" (owner-approved final text)

**Files:**
- Modify: `call_bot/features/trainee/templates/contact_card.py:97-102`
- Test: `tests/call_bot/features/trainee/test_templates.py`

- [ ] **Step 1: Write/extend the UZ-branch test (RED)**

In `tests/call_bot/features/trainee/test_templates.py`, add a test asserting the new RU + UZ text (mirror the existing `_lang_var.set(...)` pattern used in the file):

```python
    def test_call_error_sip_busy_ru(self) -> None:
        from call_bot.features.trainee.templates.contact_card import (
            ContactCardTemplates,
        )

        token = _lang_var.set("ru")
        try:
            text = ContactCardTemplates.call_error_sip_busy()
        finally:
            _lang_var.reset(token)
        assert text == (
            "🛑 Линия не в сети — проверьте, что в софтфоне выбрана ваша "
            "линия и стоит статус «В сети»"
        )

    def test_call_error_sip_busy_uz(self) -> None:
        from call_bot.features.trainee.templates.contact_card import (
            ContactCardTemplates,
        )

        token = _lang_var.set("uz")
        try:
            text = ContactCardTemplates.call_error_sip_busy()
        finally:
            _lang_var.reset(token)
        assert text == (
            "🛑 Liniya tarmoqda yo'q — softfonda o'z liniyangiz tanlangani "
            "va «Tarmoqda» holati turganini tekshiring"
        )
```

(If a `call_error_sip_busy` test already exists, update its expected strings instead of duplicating.)

- [ ] **Step 2: Run to verify it fails (RED)**

Run: `pytest tests/call_bot/features/trainee/test_templates.py -k sip_busy -v`
Expected: FAIL — current text is "⚠️ Линия занята, попробуйте через пару минут".

- [ ] **Step 3: Update the template text**

Replace `call_error_sip_busy` (`contact_card.py:97-102`):

```python
    @staticmethod
    def call_error_sip_busy() -> str:
        return _t(
            ru=(
                "🛑 Линия не в сети — проверьте, что в софтфоне выбрана ваша "
                "линия и стоит статус «В сети»"
            ),
            uz=(
                "🛑 Liniya tarmoqda yo'q — softfonda o'z liniyangiz tanlangani "
                "va «Tarmoqda» holati turganini tekshiring"
            ),
        )
```

- [ ] **Step 4: Run to verify it passes (GREEN)**

Run: `pytest tests/call_bot/features/trainee/test_templates.py -k sip_busy -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/templates/contact_card.py tests/call_bot/features/trainee/test_templates.py
git commit -m "fix(call): reword SIP_BUSY card text to 'линия не в сети' (RU/UZ)"
```

### Task A4: Make the error-card back button explicit + keyboard lock tests

> **Defensive, not a bugfix.** `CardFlags.show_back` already defaults to `True`, so error cards already render "◀️ К списку" today. This task makes the intent explicit in the `before_call_error` branch and locks the keyboard with tests so a future default flip can't silently re-create a dead-end. The tests are **green-on-arrival** (they pass before the code edit) — that is expected; they are characterization/lock tests, not red→green.

**Files:**
- Modify: `call_bot/features/trainee/render_card.py:126-134`
- Test: `tests/call_bot/features/trainee/test_render.py`

- [ ] **Step 1: Add keyboard lock tests**

In `tests/call_bot/features/trainee/test_render.py`, class `TestBuildCardKeyboard`, add:

```python
    def test_wrong_phone_error_card_has_back_only(self) -> None:
        # WRONG_PHONE: no call button, only "◀️ К списку".
        _, flags = format_card_text(
            _make_contact(),
            ContactState(before_call_error=CallError.WRONG_PHONE),
        )
        kb = build_card_keyboard(42, flags)
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        assert len(buttons) == 1
        assert buttons[0].callback_data == TraineeAction(action="back").pack()

    def test_sip_error_card_has_call_and_back(self) -> None:
        # SIP_NOT_FOUND / SIP_BUSY / API_DOWN: call + back.
        _, flags = format_card_text(
            _make_contact(),
            ContactState(before_call_error=CallError.SIP_NOT_FOUND),
        )
        kb = build_card_keyboard(42, flags)
        datas = [btn.callback_data for row in kb.inline_keyboard for btn in row]
        assert TraineeAction(action="call", contact_id=42).pack() in datas
        assert TraineeAction(action="back").pack() in datas
```

Add `TraineeAction` to the test imports if not already present:

```python
from call_bot.features.trainee.callbacks import TraineeAction
```

- [ ] **Step 2: Run the lock tests (green-on-arrival)**

Run: `pytest tests/call_bot/features/trainee/test_render.py -k "error_card" -v`
Expected: PASS (back button already present via the `show_back=True` default). This documents current behaviour before we make it explicit.

- [ ] **Step 3: Make `show_back` explicit in the `before_call_error` branch**

In `render_card.py`, the `before_call_error` branch (currently 126-134) becomes:

```python
    # ERROR state (before_call_error set, no result yet)
    if call_state.before_call_error is not None:
        return card_text, CardFlags(
            has_result=True,
            result_text=ContactCardTemplates.call_error_text(
                call_state.before_call_error.value,
            ),
            show_call=call_state.before_call_error != CallError.WRONG_PHONE,
            show_back=True,  # explicit: every before-call error keeps an exit to the list
        )
```

- [ ] **Step 4: Re-run the lock tests + full render module**

Run: `pytest tests/call_bot/features/trainee/test_render.py -v`
Expected: PASS (behaviour identical; the assertion is now pinned).

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/render_card.py tests/call_bot/features/trainee/test_render.py
git commit -m "test(call): lock error-card keyboard (WRONG_PHONE=back-only, SIP=call+back) + explicit show_back"
```

### Task A5: Confirm CallService.call error mapping (now reachable in prod)

**Files:**
- Test: `tests/call_bot/services/test_call_service.py`

- [ ] **Step 1: Verify existing coverage, add what is missing**

Grep the file for existing coverage:

Run: `grep -n "SipNotReadyError\|SIP_BUSY\|WrongPhoneError\|move_to_trash\|mark_called" tests/call_bot/services/test_call_service.py`

If a test asserting "SipNotReady → `ContactState(before_call_error=CallError.SIP_BUSY)` and NO `mark_called`" is absent, add it. If a test asserting "WrongPhone → `move_to_trash(contact_id, trash_reason="dead_number", trashed_by=0)` + `before_call_error=WRONG_PHONE`" is absent, add it. Use the file's existing fixture style (it builds `CallService` with `AsyncMock` deps). Concrete tests to add (adapt fixture/helper names to the file's conventions):

```python
    async def test_sip_not_ready_maps_to_sip_busy_no_mark_called(
        self, call_service, mock_call_initiator, mock_call_marker, mock_manager_reader
    ) -> None:
        mock_manager_reader.get_by_telegram_id.return_value = _manager_with_sip("10001")
        mock_call_initiator.direct_call.side_effect = SipNotReadyError(sip="10001")

        state = await call_service.call(telegram_id=5, contact_id=7, phone="+998901112233")

        assert state.before_call_error == CallError.SIP_BUSY
        mock_call_marker.mark_called.assert_not_called()

    async def test_wrong_phone_moves_to_trash_dead_number(
        self,
        call_service,
        mock_call_initiator,
        mock_disposition_writer,
        mock_manager_reader,
    ) -> None:
        mock_manager_reader.get_by_telegram_id.return_value = _manager_with_sip("10001")
        mock_call_initiator.direct_call.side_effect = WrongPhoneError(phone="bad")

        state = await call_service.call(telegram_id=5, contact_id=7, phone="bad")

        assert state.before_call_error == CallError.WRONG_PHONE
        mock_disposition_writer.move_to_trash.assert_awaited_once_with(
            7, trash_reason="dead_number", trashed_by=0
        )
```

(`_manager_with_sip` / fixture names: match what already exists in the file. Import `SipNotReadyError`, `WrongPhoneError`, `CallError` if not already imported.)

- [ ] **Step 2: Run to verify PASS**

Run: `pytest tests/call_bot/services/test_call_service.py -v`
Expected: PASS (these assert already-correct `CallService.call` behaviour that Part A's detect fix now makes reachable in production).

- [ ] **Step 3: Commit (only if tests were added)**

```bash
git add tests/call_bot/services/test_call_service.py
git commit -m "test(call): cover SipNotReady→SIP_BUSY and WrongPhone→trash now-reachable paths"
```

---

# PART B — trash PK collision (surrogate `trash_id`)

### Task B1: RED — `move_to_trash` twice on the same contact id

**Files:**
- Test: `tests/call_bot/repositories/test_contact_repo_disposition.py` (class `TestMoveToTrash`)

- [ ] **Step 1: Add the duplicate-id test**

Append to class `TestMoveToTrash`:

```python
    async def test_move_to_trash_duplicate_contact_id_creates_second_record(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """A contact whose id already exists in contacts_trash must still
        archive — archive is an append-only journal (one contact, many rows).
        Before migration 012 this raised UniqueViolationError (the prod bug)."""
        contact = await create_test_contact_pg(test_pool, name="Collide")
        # Pre-seed a trash row that already occupies this contact's id.
        await test_pool.execute(
            "INSERT INTO call_bot.contacts_trash (id, name, trash_reason, trashed_by)"
            " VALUES ($1, 'Old', 'rejected', 1)",
            contact.id,
        )

        # Must NOT raise.
        await repo.move_to_trash(
            contact.id, trash_reason="wrong_gender", trashed_by=100
        )

        rows = await test_pool.fetch(
            "SELECT id, trash_reason FROM call_bot.contacts_trash WHERE id = $1",
            contact.id,
        )
        assert len(rows) == 2  # two archive records sharing the same contact number
        assert {r["trash_reason"] for r in rows} == {"rejected", "wrong_gender"}
        # The live contact is deleted.
        assert (
            await test_pool.fetchrow(
                "SELECT id FROM call_bot.contacts WHERE id = $1", contact.id
            )
            is None
        )
```

The pre-seed `INSERT` uses only `(id, name, trash_reason, trashed_by)` — valid on BOTH the current schema (id is PK) and the post-012 schema (id non-unique). No phones, so it works pre-012 too.

- [ ] **Step 2: Run to verify it FAILS (RED)**

Run: `pytest tests/call_bot/repositories/test_contact_repo_disposition.py -k duplicate_contact_id -v`
Expected: FAIL — `asyncpg.exceptions.UniqueViolationError: duplicate key value violates unique constraint "contacts_trash_pkey"`. This reproduces the Sabina production crash. (Migration 012 does not exist yet, so `run_migrations` applies nothing new.)

### Task B2: GREEN — migration 012 (surrogate key + FK re-point + new `move_to_trash`)

**Files:**
- Create: `db/migrations/call_bot/012_trash_surrogate_key.sql`

- [ ] **Step 1: Write the migration**

Create `db/migrations/call_bot/012_trash_surrogate_key.sql` with exactly:

```sql
-- 012_trash_surrogate_key.sql
-- Bug fix: contacts_trash.id was the PRIMARY KEY holding the preserved contact
-- id (since 005). Re-archiving a contact whose id already exists in trash ->
-- UniqueViolation -> trash-disposition buttons crash. Archive must be an
-- append-only journal: one contact may be archived many times (same or
-- different reasons; analytics group by contact number + date/reason).
-- Give contacts_trash a surrogate PK (trash_id); keep `id` as the now
-- NON-UNIQUE original contact number; re-point contact_phones_trash FK to
-- trash_id. Idempotent (guard on trash_id column existence).
SET search_path = call_bot, public;

DO $$
DECLARE
    v_fk_name text;
BEGIN
    -- Idempotency guard.
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'call_bot'
          AND table_name = 'contacts_trash'
          AND column_name = 'trash_id'
    ) THEN
        RETURN;
    END IF;

    -- 1. Drop FK contact_phones_trash.contact_trash_id -> contacts_trash.id
    --    (auto-named by Postgres; look up dynamically, like migration 005).
    SELECT conname INTO v_fk_name
    FROM pg_constraint
    WHERE conrelid = 'call_bot.contact_phones_trash'::regclass
      AND contype = 'f'
      AND confrelid = 'call_bot.contacts_trash'::regclass;
    IF v_fk_name IS NOT NULL THEN
        EXECUTE format(
            'ALTER TABLE call_bot.contact_phones_trash DROP CONSTRAINT %I',
            v_fk_name
        );
    END IF;

    -- 2. Drop old PK on id (the preserved contact number).
    ALTER TABLE call_bot.contacts_trash DROP CONSTRAINT contacts_trash_pkey;

    -- 3. Add surrogate identity + make it PK (IDENTITY backfills existing rows
    --    with unique sequential values; implies NOT NULL).
    ALTER TABLE call_bot.contacts_trash
        ADD COLUMN trash_id bigint GENERATED ALWAYS AS IDENTITY;
    ALTER TABLE call_bot.contacts_trash
        ADD CONSTRAINT contacts_trash_pkey PRIMARY KEY (trash_id);

    -- 4. Index the now-non-unique contact number (read paths still query it:
    --    get_by_id_any WHERE id=$1; candidate_events join e.contact_id=ct.id).
    CREATE INDEX IF NOT EXISTS idx_contacts_trash_contact_number
        ON call_bot.contacts_trash (id);

    -- 5. Remap phones. contact_trash_id currently holds the contact number
    --    (== old contacts_trash.id, which is UNIQUE today because it was the
    --    PK) -> set it to the matching surrogate. 1:1, unambiguous.
    UPDATE call_bot.contact_phones_trash cpt
    SET contact_trash_id = ct.trash_id
    FROM call_bot.contacts_trash ct
    WHERE cpt.contact_trash_id = ct.id;

    -- 6. Re-add FK to the surrogate.
    ALTER TABLE call_bot.contact_phones_trash
        ADD CONSTRAINT contact_phones_trash_contact_trash_id_fkey
        FOREIGN KEY (contact_trash_id)
        REFERENCES call_bot.contacts_trash (trash_id) ON DELETE CASCADE;
END
$$;

-- 7. Replace move_to_trash: id is no longer a key (gets the contact number,
--    duplicates allowed); link phones to the generated trash_id. Body is
--    otherwise identical to the live 007 version (keeps source +
--    ad_first_called_at). CREATE OR REPLACE is idempotent.
CREATE OR REPLACE FUNCTION call_bot.move_to_trash(
    p_contact_id bigint,
    p_reason text,
    p_by bigint
) RETURNS void
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
DECLARE
    v_contact call_bot.contacts%ROWTYPE;
    v_trash_id bigint;
BEGIN
    SELECT * INTO v_contact FROM call_bot.contacts WHERE id = p_contact_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Contact % not found', p_contact_id;
    END IF;

    INSERT INTO call_bot.contacts_trash (
        id, name, city, age, height, weight,
        children_count, cesarean_count, blood_type,
        trash_reason, trashed_by, last_call_status, last_call_cause,
        source, ad_first_called_at
    ) VALUES (
        v_contact.id, v_contact.name, v_contact.city,
        v_contact.age, v_contact.height, v_contact.weight,
        v_contact.children_count, v_contact.cesarean_count,
        v_contact.blood_type,
        p_reason, p_by, v_contact.last_call_status, v_contact.last_call_cause,
        v_contact.source, v_contact.ad_first_called_at
    )
    RETURNING trash_id INTO v_trash_id;

    INSERT INTO call_bot.contact_phones_trash (
        contact_trash_id, phone, country_code, is_primary,
        has_telegram, telegram_username, has_whatsapp, created_at
    )
    SELECT
        v_trash_id, phone, country_code, is_primary,
        has_telegram, telegram_username, has_whatsapp, created_at
    FROM call_bot.contact_phones
    WHERE contact_id = p_contact_id;

    DELETE FROM call_bot.contacts WHERE id = p_contact_id;
END;
$$;
```

- [ ] **Step 2: Run the RED test to verify it now PASSES (GREEN)**

Run: `pytest tests/call_bot/repositories/test_contact_repo_disposition.py -k duplicate_contact_id -v`
Expected: PASS (`run_migrations` in the session fixture applies 012; the two-row archive succeeds).

- [ ] **Step 3: Run the existing move_to_trash + disposition tests**

Run: `pytest tests/call_bot/repositories/test_contact_repo_disposition.py tests/call_bot/repositories/test_archive_repo_methods.py tests/call_bot/repositories/test_migration_005.py -v`
Expected: PASS. (`test_move_to_trash_deletes_and_inserts` and `test_contacts_trash_id_has_no_identity` still hold — `id` keeps no identity; the surrogate `trash_id` carries it.)

- [ ] **Step 4: Commit**

```bash
git add db/migrations/call_bot/012_trash_surrogate_key.sql tests/call_bot/repositories/test_contact_repo_disposition.py
git commit -m "fix(db): add contacts_trash surrogate key (012) — allow re-archive, fix trash-button crash"
```

### Task B3: Phone isolation under duplicate contact id

**Files:**
- Test: `tests/call_bot/repositories/test_contact_repo_disposition.py` (class `TestMoveToTrash`)

- [ ] **Step 1: Add the phone-isolation test**

```python
    async def test_move_to_trash_links_phones_to_own_surrogate(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """Two archive records sharing the same contact number keep their phones
        separated by surrogate trash_id (no cross-linking)."""
        # Pre-seed an older trash record (own surrogate) with phone Q.
        old_trash_id = await test_pool.fetchval(
            "INSERT INTO call_bot.contacts_trash (id, name, trash_reason, trashed_by)"
            " VALUES ($1, 'Old', 'rejected', 1) RETURNING trash_id",
            555_001,
        )
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones_trash"
            " (contact_trash_id, phone, country_code, is_primary)"
            " VALUES ($1, '998900000Q01', 'UZ', true)",
            old_trash_id,
        )

        # Live contact with the SAME id and a DIFFERENT phone P.
        contact = await create_test_contact_pg(test_pool, name="Dup")
        await test_pool.execute(
            "UPDATE call_bot.contacts SET id = $1 WHERE id = $2",
            555_001,
            contact.id,
        )
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones"
            " (contact_id, phone, country_code, is_primary)"
            " VALUES (555001, '998900000P01', 'UZ', true)",
        )

        await repo.move_to_trash(555_001, trash_reason="wrong_gender", trashed_by=100)

        # Old record still owns Q; the new record owns P. No mixing.
        old_phones = await test_pool.fetch(
            "SELECT phone FROM call_bot.contact_phones_trash WHERE contact_trash_id = $1",
            old_trash_id,
        )
        assert [r["phone"] for r in old_phones] == ["998900000Q01"]
        new_trash_id = await test_pool.fetchval(
            "SELECT trash_id FROM call_bot.contacts_trash"
            " WHERE id = 555001 AND trash_reason = 'wrong_gender'"
        )
        new_phones = await test_pool.fetch(
            "SELECT phone FROM call_bot.contact_phones_trash WHERE contact_trash_id = $1",
            new_trash_id,
        )
        assert [r["phone"] for r in new_phones] == ["998900000P01"]
```

(Setting a contact's id via UPDATE is safe in a test — `contacts.id` is a plain identity column and the value 555001 is far above test sequence values; `cleanup_pg` deletes everything afterwards.)

- [ ] **Step 2: Run to verify PASS**

Run: `pytest tests/call_bot/repositories/test_contact_repo_disposition.py -k links_phones_to_own_surrogate -v`
Expected: PASS.

- [ ] **Step 3: Commit**

```bash
git add tests/call_bot/repositories/test_contact_repo_disposition.py
git commit -m "test(db): verify trash phones isolate by surrogate trash_id under duplicate id"
```

### Task B4: Rewrite `get_archive_history_by_contact` query + its test helpers

**Files:**
- Modify: `call_bot/repositories/contact_phone_repo.py:50-77` (the SQL) + docstring (37-48)
- Test: `tests/call_bot/repositories/test_archive_history.py` (rewrite helpers + add count-N test)

- [ ] **Step 1: Rewrite the test helpers to the surrogate key + add a count test (RED)**

In `tests/call_bot/repositories/test_archive_history.py`, replace `_trash_record` and the two inline trash inserts so they capture `RETURNING trash_id` and link phones to it. New `_trash_record`:

```python
async def _trash_record(
    pool: asyncpg.Pool,
    contact_number: int,
    phone: str,
    reason: str,
    trashed_at: str | None = None,
) -> int:
    """Insert a trash record (surrogate trash_id) + one linked phone.

    `contact_number` is the original contact id stored in the now-non-unique
    `id` column (matched by the archive-history join via phone, and by the
    candidate_events LATERAL via e.contact_id = ct.id). Returns trash_id.
    """
    trash_id: int = await pool.fetchval(
        "INSERT INTO call_bot.contacts_trash"
        " (id, name, trash_reason, trashed_by, trashed_at)"
        " VALUES ($1, 'Old', $2, 1, COALESCE($3::timestamptz, now()))"
        " RETURNING trash_id",
        contact_number,
        reason,
        trashed_at,
    )
    await pool.execute(
        "INSERT INTO call_bot.contact_phones_trash"
        " (contact_trash_id, phone, country_code, is_primary)"
        " VALUES ($1, $2, 'UZ', true)",
        trash_id,
        phone,
    )
    return trash_id
```

Update all `_trash_record(...)` callers to pass the contact number positionally (the existing `_TRASH_ID_BASE + N` values become the contact-number argument). For the two tests with inline inserts (`test_shared_multi_phone_archive_counts_once`, `test_newest_row_event_wins_over_older_obzvon`), replace each inline `INSERT INTO contacts_trash (id, ...)` + `INSERT INTO contact_phones_trash (contact_trash_id, ...)` pair with a `RETURNING trash_id` capture, e.g.:

```python
    trash_id = await test_pool.fetchval(
        "INSERT INTO call_bot.contacts_trash"
        " (id, name, trash_reason, trashed_by, trashed_at)"
        " VALUES ($1, 'Old', 'rejected', 1, '2026-05-10 10:00+00')"
        " RETURNING trash_id",
        _TRASH_ID_BASE + 20,
    )
    for ph in (p1, p2):
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones_trash"
            " (contact_trash_id, phone, country_code, is_primary)"
            " VALUES ($1, $2, 'UZ', false)",
            trash_id,
            ph,
        )
```

`_archive_event(...)` is UNCHANGED in signature but its argument is now the **contact number** (the value passed as `id`), which is exactly what the LATERAL join `e.contact_id = m.contact_number` expects — update its callers to pass the contact number (same `_TRASH_ID_BASE + N` value used for the matching `_trash_record`). Add one explicit count test:

```python
async def test_same_number_archived_three_times_counts_three(
    test_pool: asyncpg.Pool,
) -> None:
    repo = ContactPhoneRepository(test_pool)
    phone = "998906660001"
    cid = await _live_contact_with_phone(test_pool, phone)
    contact_number = _TRASH_ID_BASE + 40
    await _trash_record(test_pool, contact_number, phone, "rejected")
    await _trash_record(test_pool, contact_number, phone, "wrong_gender")
    await _trash_record(test_pool, contact_number, phone, "not_exists")  # newest

    history = await repo.get_archive_history_by_contact(cid)
    assert history is not None
    assert history.count == 3
    assert history.reason == "not_exists"
```

- [ ] **Step 2: Run to verify RED**

Run: `pytest tests/call_bot/repositories/test_archive_history.py -v`
Expected: FAIL — the production query still joins `ct.id = cpt.contact_trash_id`, but after migration 012 `contact_trash_id` holds a `trash_id`, so the join matches nothing → `history is None` / wrong counts.

- [ ] **Step 3: Rewrite the production query**

In `contact_phone_repo.py`, replace the SQL in `get_archive_history_by_contact` (50-77) with the surrogate-key version:

```python
        row = await self._pool.fetchrow(
            """WITH matched AS (
                   SELECT DISTINCT ct.trash_id,
                          ct.id AS contact_number,
                          ct.trash_reason,
                          ct.trashed_at
                   FROM call_bot.contact_phones cp
                   JOIN call_bot.contact_phones_trash cpt ON cpt.phone = cp.phone
                   JOIN call_bot.contacts_trash ct ON ct.trash_id = cpt.contact_trash_id
                   WHERE cp.contact_id = $1
               )
               SELECT m.trash_reason,
                      m.trashed_at,
                      ce.reason_code,
                      ce.full_ru,
                      ce.full_uz,
                      count(*) OVER () AS total
               FROM matched m
               LEFT JOIN LATERAL (
                   SELECT e.payload->>'reason_code' AS reason_code,
                          e.payload->>'full_ru'     AS full_ru,
                          e.payload->>'full_uz'     AS full_uz
                   FROM call_bot.candidate_events e
                   WHERE e.contact_id = m.contact_number
                     AND e.event_type = 'contact_archived'
                   ORDER BY e.created_at DESC
                   LIMIT 1
               ) ce ON true
               ORDER BY m.trashed_at DESC
               LIMIT 1""",
            contact_id,
        )
```

Update the docstring (37-48): the `matched` CTE now de-duplicates by `DISTINCT ct.trash_id` (each archival is its own record — that is the true archive count); the LATERAL keys `candidate_events` by the preserved contact number (`ct.id`), not the trash key. The returned fields and `ArchiveHistory(...)` construction are unchanged.

- [ ] **Step 4: Run to verify GREEN**

Run: `pytest tests/call_bot/repositories/test_archive_history.py -v`
Expected: PASS (all existing tests + the new count-3 test).

- [ ] **Step 5: Commit**

```bash
git add call_bot/repositories/contact_phone_repo.py tests/call_bot/repositories/test_archive_history.py
git commit -m "fix(call): archive-history query joins by trash_id, counts distinct archivals"
```

### Task B5: `get_by_id_any` deterministic newest trash record

**Files:**
- Modify: `call_bot/repositories/contact_repo.py:75-83` (trash fallback query)
- Test: `tests/call_bot/repositories/test_contact_repo_get_by_id_any.py`

- [ ] **Step 1: Add a duplicate-number test (RED)**

Append to `tests/call_bot/repositories/test_contact_repo_get_by_id_any.py`:

```python
    async def test_returns_newest_trash_record_on_duplicate_number(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """When a contact number has several archive records, return the newest
        (deterministic, not arbitrary)."""
        number = 777_001
        await test_pool.execute(
            "INSERT INTO call_bot.contacts_trash"
            " (id, name, trash_reason, trashed_by, trashed_at)"
            " VALUES ($1, 'Older', 'rejected', 1, '2026-05-01 10:00+00')",
            number,
        )
        await test_pool.execute(
            "INSERT INTO call_bot.contacts_trash"
            " (id, name, trash_reason, trashed_by, trashed_at)"
            " VALUES ($1, 'Newer', 'wrong_gender', 1, '2026-05-20 10:00+00')",
            number,
        )

        result = await repo.get_by_id_any(number)

        assert result is not None
        assert result.name == "Newer"
```

(Match the test class/fixtures already in the file; if it uses module-level functions instead of a `repo` fixture, mirror that — instantiate `ContactRepository(test_pool)`.)

- [ ] **Step 2: Run to verify RED**

Run: `pytest tests/call_bot/repositories/test_contact_repo_get_by_id_any.py -k newest_trash_record -v`
Expected: FAIL or flaky — current trash fallback has no `ORDER BY`, so `fetchrow` returns an arbitrary of the two duplicate rows.

- [ ] **Step 3: Add `ORDER BY trashed_at DESC LIMIT 1`**

In `contact_repo.py`, the trash fallback `fetchrow` (75-83) becomes:

```python
        trash_row = await self._pool.fetchrow(
            """SELECT
                   id, name, city, age, height, weight,
                   children_count, cesarean_count, blood_type,
                   last_call_status, trashed_at
               FROM call_bot.contacts_trash
               WHERE id = $1
               ORDER BY trashed_at DESC
               LIMIT 1""",
            contact_id,
        )
```

- [ ] **Step 4: Run to verify GREEN + the existing file**

Run: `pytest tests/call_bot/repositories/test_contact_repo_get_by_id_any.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add call_bot/repositories/contact_repo.py tests/call_bot/repositories/test_contact_repo_get_by_id_any.py
git commit -m "fix(call): get_by_id_any returns newest trash record for duplicate contact number"
```

### Task B6: Fix the remaining trash-insert test + path-#3 collision + full-suite green

**Files:**
- Test: `tests/call_bot/scenarios/test_ad_priority_badge_e2e.py:91-100`
- Test: `tests/potential/services/test_archive_service_integration.py`

- [ ] **Step 1: Rewrite the direct trash insert in the AD-priority E2E**

In `tests/call_bot/scenarios/test_ad_priority_badge_e2e.py`, the block (≈91-100) that inserts a `contacts_trash` row with explicit `id` then a `contact_phones_trash` row with `contact_trash_id = <that id>` must capture the surrogate:

```python
    # Trashed record sharing the phone (surrogate trash_id; id keeps the
    # original contact number, now non-unique).
    trash_id = await test_pool.fetchval(
        "INSERT INTO call_bot.contacts_trash (id, name, trash_reason, trashed_by) "
        "VALUES ($1, 'Архивная', 'rejected', 1) RETURNING trash_id",
        <existing_id_value>,
    )
    await test_pool.execute(
        "INSERT INTO call_bot.contact_phones_trash "
        "(contact_trash_id, phone, country_code, is_primary) "
        "VALUES ($1, $2, 'UZ', true)",
        trash_id,
        <existing_phone_value>,
    )
```

(Keep the existing id/phone values the test already uses — only the FK target changes from the contact-number id to `trash_id`.)

- [ ] **Step 2: Add a path-#3 (Потенциальные) collision test**

In `tests/potential/services/test_archive_service_integration.py`, add a test that archives a candidate whose id already exists in `contacts_trash` and asserts success (no `UniqueViolationError`). Mirror the file's existing setup (it already queries `contacts_trash WHERE id=$1`):

```python
    async def test_archive_succeeds_when_contact_id_already_in_trash(
        self, ...  # use the file's existing fixtures (archive_service, test_pool, contact factory)
    ) -> None:
        contact = await create_test_contact_pg(test_pool, name="DupArchive")
        await test_pool.execute(
            "INSERT INTO call_bot.contacts_trash (id, name, trash_reason, trashed_by)"
            " VALUES ($1, 'Old', 'archived_by_manager', 1)",
            contact.id,
        )

        await archive_service.archive(  # use the real method name/signature in the file
            contact_id=contact.id, ...
        )

        rows = await test_pool.fetch(
            "SELECT trash_id FROM call_bot.contacts_trash WHERE id = $1", contact.id
        )
        assert len(rows) == 2  # journal: pre-seeded + the new archival
```

(Adapt the `archive_service.archive(...)` call and fixture names to what the integration test file already uses — read it first and match exactly.)

- [ ] **Step 3: Run the full call_bot + potential suite**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/`
Expected: PASS (~15s). If any other test directly inserts `contact_phones_trash.contact_trash_id` pointing at a contact-number id, apply the same `RETURNING trash_id` rewrite. (Grep guard: `grep -rn "contact_phones_trash" tests/` — known offenders are handled in B4/B6; `test_migrate*.py` use isolated temp migrations and are unaffected.)

- [ ] **Step 4: Commit**

```bash
git add tests/call_bot/scenarios/test_ad_priority_badge_e2e.py tests/potential/services/test_archive_service_integration.py
git commit -m "test(db): migrate remaining trash inserts to surrogate key + cover path-3 collision"
```

---

# SPEC SYNC (FINAL tasks — MANDATORY, `docs/<project>/` only)

> Per CLAUDE.md: business specs describe 100% of behaviour FOR A NON-TECHNICAL READER (manager/owner) — no code, no variable names, no DB columns, no programming terms. Targets were located by grep during Plan; update exactly these. NEVER touch `CLAUDE.md` or `.claude/rules/*`.

### Task S1: Spec-sync Part A — `docs/call/trainee/call.md`

**Files:**
- Modify: `docs/call/trainee/call.md`

- [ ] **Step 1: Update the SIP_BUSY card text and add a non-technical timing note**

In the "Ошибки ДО звонка (CallError)" section (≈ line 119) and the button table (≈ lines 87-90):
- Replace the SIP_BUSY card text "Линия занята, попробуйте через пару минут" with the new wording: **«🛑 Линия не в сети — проверьте, что в софтфоне выбрана ваша линия и стоит статус "В сети"»** (and its UZ equivalent if the file shows UZ).
- Add one plain-language sentence for the manager/owner: these error messages appear on the card **instantly** when "Позвонить" is pressed and the call never started (unlike the result shown after a call finishes). No HTTP/JSON/code terms.
- Confirm the button rows still read: WRONG_PHONE → only "◀️ К списку"; SIP/телефония errors → "📞 Позвонить" + "◀️ К списку" (these rows are already present and correct — verify wording, do not regress).

Do NOT touch the "after the call" result sections (нет денег / занято / не берёт трубку и т.д.). Note: this file currently contains some technical identifiers (e.g. `before_call_error == WRONG_PHONE`); a full de-technicalization rewrite is OUT OF SCOPE for this bugfix — only the SIP_BUSY text + the timing note are required.

- [ ] **Step 2: Commit**

```bash
git add docs/call/trainee/call.md
git commit -m "docs(call): sync trainee call spec — SIP 'линия не в сети' + before-call timing note"
```

### Task S2: Spec-sync Part B — `docs/potential/db-schema.md` + `docs/potential/terminal.md`

**Files:**
- Modify: `docs/potential/db-schema.md`
- Modify: `docs/potential/terminal.md`

- [ ] **Step 1: Update `db-schema.md` (the schema reference — its existing style lists tables/keys, so DB terms are allowed here)**

Find the `contacts_trash` references (≈ lines 48, 274, 286). Add/adjust a `contacts_trash` description:
- `contacts_trash` now has a surrogate primary key `trash_id` (`bigint identity`).
- The `id` column holds the **original contact number** and is **no longer unique** — one contact may have several archive rows (append-only journal; analytics group by number + date + reason).
- `contact_phones_trash.contact_trash_id` now references `trash_id`.
- Rationale one-liner: re-archiving a contact whose number already existed in trash previously crashed (PK collision); the surrogate key removes the crash.
- Optional correctness fix while here: line ≈286 states `UPDATE contacts SET status='archived', archived_at=now()` — there is NO `archived_at` column (file's own line ≈41/67 confirm it was never added). Correct it to `UPDATE contacts SET status='archived'` to remove the pre-existing inaccuracy.

- [ ] **Step 2: Update `terminal.md` §1.5/§1.6 (non-technical, RU/UZ, STRICT-RULE style of the file)**

In §1.5 "What happens after archive" and §1.6 "Archive event", add a plain-language point: a candidate can be sent to archive **more than once**; each send is a separate record and the previous ones are kept (for reason/date analytics). The "🗂 Ранее была в архиве (N раз)" counter shows the true number of separate archivals. If anything in the file implies "archive happens only once", reconcile it. No DB/code terms in this file.

- [ ] **Step 3: Commit**

```bash
git add docs/potential/db-schema.md docs/potential/terminal.md
git commit -m "docs(potential): sync archive spec — append-only journal, surrogate trash key"
```

---

## Post-work (CLEAN session, strict order — see development-plan.md)

After Execute, hand off → `/clear` → run in a fresh session, in this exact order, no skips, no parallel:
1. `/lint` — ruff + mypy + PyCharm diagnostics. Fix all.
2. `/test-quality` — hypothesis + manual mutation analysis (pay attention to the `data.get("status") == "Error"` condition — a `==`→`!=` mutant must be killed by `test_http_200_no_status_field_does_not_raise` + the parametrized contract test).
3. `/audit` — complexity, dead code, security, typing, error handling.
4. `/pr-review-toolkit:review-pr` — subagents REQUIRED here (only step allowed). If unavailable, SKIP + report (do NOT self-review).
5. `/commit`.

Test scope during Execute: `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s).

## Phase completion (do at the very end of the phase, NOT during Plan)

When the phase is fully done and merged, **delete the Phase 84 row from the backlog table in `.claude/rules/development-plan.md`** (the ONLY allowed edit to that file — removing a finished phase's row). Do not touch it before then.

## Deploy

`git merge master → main` after a clean audit. Migration 012 applies on the new container's startup (single process, stop-old → start-new; backwards-read safe per database.md §19 — `id` is preserved, old code keeps reading `contacts_trash.id`).

---

## Self-review (run against the design + spec)

- **Spec coverage:** Part A §4 detect → A1/A2; §5 test-gap → A1; §6 SIP_BUSY text → A3; §6b back button → A4 (corrected to defensive + lock tests); §5 call_service coverage → A5; §7 spec-sync → S1. Part B §B6 migration → B2; §B7.1 archive-history query → B4; §B7.2 get_by_id_any → B5; §B8 tests #1-#7 → B1/B3/B4/B5/B6; §B9 spec-sync → S2. All covered.
- **Placeholder scan:** the only non-literal fills are A5 fixture names, B6's `<existing_id_value>`/`archive_service.archive(...)` — each explicitly instructs "match the file's existing conventions; read it first". These are deliberate (the surrounding test files own those names) and bounded, not open TODOs.
- **Type/name consistency:** `move_to_trash(contact_id, *, trash_reason, trashed_by)` (repo) vs `move_to_trash(p_contact_id, p_reason, p_by)` (RPC) — signatures unchanged, verified against `contact_repo.py:341` and migration 007. `CallError` values, `TraineeAction(action=...)`, `CardFlags(show_back=...)`, `ArchiveHistory(...)` fields all match the current code re-verified on 2026-06-01.
