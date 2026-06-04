# Transfer error messages + normalizer language placement — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task (project rule: Execute runs in main context, no subagents). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix two independent потенциальные-pipeline bugs — (1) the Transfer flow reuses one "no managers" popup for three different outcomes and swallows real bugs with a broad `except`; (2) the shared text-input confirm step always stores the manager's note as Russian and always translates Russian→Uzbek, so an Uzbek manager's note lands in the wrong field and the Russian version is never produced.

**Architecture:** Bug 1 narrows the transfer handler's error surface by moving DB/target-missing failures into two domain exceptions raised by `ReassignService` (mirrors the existing `ArchiveWriteError` pattern), adds one honest bilingual popup, re-renders the main card only where the contact is still owned, and lets genuine bugs propagate to the error middleware. Bug 2 branches the source field + translate direction on the manager's UI language via `current_lang()` (the project's narrowing accessor, already used in sibling flows). No schema change, no Redis change.

**Tech Stack:** Python 3.13, aiogram 3.x, Dishka DI, asyncpg, structlog, pytest-asyncio, `libs.i18n` (`_t` / `current_lang`).

---

## Read before executing — skill audit trail (MANDATORY)

Skills **READ** in main context (Read tool) before writing this plan:
- `error-handling-patterns` — **read.** Core decision driver for Bug 1: handler error matrix (UserError → reply+return, no/low log; InfraError → reply + `logger.exception` + return; bugs NOT caught → propagate), narrow-try-scope, `raise X from e`, "exception type is the error code", anti-pattern `except Exception` masking bugs. Directly shapes the domain-exception + narrowed-`except` design.
- `python-testing-strategies` — **read.** Both bugs are handler/flow units: AsyncMock at the dependency boundary, async-generator fakes for `process_manager.send`, one-concept-per-test, ContextVar reset discipline for the `current_lang()` tests.
- `structured-logging` — **read.** Log-at-boundary, snake_case event names, level choice (`logger.warning` for the user-recoverable target-missing edge vs `logger.exception` for the infra write failure → error topic).
- `async-python-patterns` — **read.** `fire_and_forget_card_render` (strong-ref set + `add_done_callback`) reused for the :146 re-render; the Bug 2 translation streaming loop / `waiting_animation` task / `finally` draft-blank must stay structurally unchanged.
- `telegram-features` — **read (callback section).** `CallbackAnswerMiddleware(pre=True)` + `@flags.callback_answer(pre=False)` → set `callback_answer.text` (never call `callback.answer()`); `edit_message` semantics for the card re-render.

Skills **SKIPPED** (proof):
- `postgres-patterns` / `db-audit` — no schema/migration/query change; the reassign SQL is unchanged (only its exception wrapping moves). Out of scope per design §"Out of scope".
- `redis-patterns` — no Redis/TTL change (design §"Not in scope": the `:117` edge is not closed by TTL).
- `fastapi-patterns` — no API route touched (both bugs are aiogram handlers/flows).
- `docker-patterns` / `docker-networking-images` — no container/compose/lifecycle change.
- `python-performance` — no hot path, no data-structure choice; two branches and two `except` arms.
- `python-design-patterns` — no new abstraction/hierarchy beyond two exception subclasses that slot into the existing `BaseAppError` tree.
- `python-idioms` — trivial; covered by the explicit code blocks below.
- `redis-patterns`, `test-quality` (formal mutation pass) — deferred to the post-work `/test-quality` step; the per-task tests already include the false-green guard (a non-infra error must propagate).

---

## Spec re-review — "what outcome did we miss?" (MANDATORY before coding)

The transfer feature's full outcome set, after the fix:

| # | Outcome | Popup | Screen change |
|---|---|---|---|
| a | No OTHER active managers (`:54`) | `no_managers()` `Нет доступных менеджеров` / `Menejerlar yo'q` | none |
| b | Transfer succeeds | `success(name)` `✅ Передана → …` | edit → candidate list (contact gone) |
| c | `[◀ Назад]` (manager_id==0) | none | edit → main card |
| d | Stale card session, `opened_contact_id is None` (`:117`) | **new** honest popup | none (no `contact_id` to render) |
| e | Target manager deactivated mid-flight → `ReassignTargetMissingError` (`:146`) | **new** honest popup | re-render main card (contact still owned) |
| f | DB/infra write failure → `ReassignWriteError` (`:146`) | **new** honest popup | re-render main card; `logger.exception` → error topic |
| g | Unexpected bug (e.g. `TypeError`) | middleware generic reply | propagates → `TelegramErrorMiddleware` → error topic |

Nothing missing: (d)(e)(f) collapse to ONE honest "couldn't complete — reopen the card" popup (design decision: don't invent bespoke popups for rare edges); (g) is intentionally NOT a dedicated string (the middleware owns the generic surface). The manager spec needs the §2 "no managers" note split (a vs d/e/f) and one new RU/UZ row; the system spec needs the `ValueError`→domain-exception update + the three popup sites documented. Covered by Task 7.

For Bug 2 there is **no new manager-facing screen** — the note simply renders in the reader's language as it always should; the only spec change is the system reference (`system/llm-normalization.md`) describing which field stores the original vs the translation, keyed by the manager's UI language. Covered by Task 7.

---

## File Structure

| File | Change | Task |
|---|---|---|
| `potential/errors.py` | + `ReassignTargetMissingError(UserError)`, `ReassignWriteError(InfraError)` (+ `__all__`) | 1 |
| `potential/services/reassign_service.py` | raise the two domain errors instead of `ValueError` / leaking asyncpg | 1 |
| `tests/potential/services/test_reassign_service.py` | update unknown-manager test; add db-error-wrapped test | 1 |
| `potential/features/potential_pipeline/templates/transfer.py` | + `transfer_failed()` bilingual string | 2 |
| `tests/potential/features/potential_pipeline/templates/test_transfer_templates.py` | **create** — RU + UZ branch assertions | 2 |
| `potential/features/potential_pipeline/handlers/transfer_flow.py` | extract module-level `handle_transfer_cb` + `_rerender_main_card`; fix `:117` / `:146` / narrow `except` | 3, 4 |
| `tests/potential/features/potential_pipeline/handlers/test_transfer.py` | + direct-invocation tests (back, success, d/e/f/g sites) | 3, 4 |
| `libs/flows/text_input_cli.py` | branch source field + translate direction on `current_lang()`; import `current_lang` | 5 |
| `tests/libs/flows/test_text_input_cli.py` | + uz-manager + ru-manager prompt/field tests | 5 |
| `potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py` | `description_lang="ru"` → `current_lang()` (+ import) | 6 |
| `tests/potential/features/potential_pipeline/handlers/track_b/test_verdict_treatment_description_lang_driftlock.py` | **create** — source-grep drift-lock | 6 |
| `docs/potential/transfer.md` + `docs/potential/system/transfer.md` + `docs/potential/system/llm-normalization.md` + `docs/potential/system/normalizer/potential-normalizer-lifecycle.md` | spec sync | 7 |

---

### Task 1: Reassign domain exceptions + service raises them

**Files:**
- Modify: `potential/errors.py`
- Modify: `potential/services/reassign_service.py`
- Test: `tests/potential/services/test_reassign_service.py`

- [ ] **Step 1: Add the two exception classes**

In `potential/errors.py`, add to `__all__` (keep it sorted) the names `"ReassignTargetMissingError"` and `"ReassignWriteError"`, and append these classes (after the existing ones):

```python
class ReassignTargetMissingError(UserError):
    """Transfer target manager is no longer active — deactivated between the
    transfer screen render and the tap. User-recoverable: reopen the card and
    pick another manager. (Was a bare ``ValueError`` in ``ReassignService``.)"""


class ReassignWriteError(InfraError):
    """Reassign transaction (UPDATE contacts + INSERT contact_reassigned) failed —
    a DB/infra error. ``ReassignService`` wraps ``asyncpg`` at the OUTER boundary
    so the handler can show a bilingual toast without coupling to asyncpg
    specifics (same pattern as ``ArchiveWriteError``)."""
```

- [ ] **Step 2: Write the failing tests**

In `tests/potential/services/test_reassign_service.py`:

Replace the body of `test_reassign_unknown_manager_raises` so it expects the new error (keep the same arrange):

```python
from potential.errors import ReassignTargetMissingError, ReassignWriteError
# ...
    with pytest.raises(ReassignTargetMissingError, match="not found"):
        await service.reassign(
            contact_id=1, from_manager_id=10, to_manager_id=999
        )
```

Add a new test (mirror the arrange of an existing happy-path test; make the pool's transaction raise asyncpg):

```python
@pytest.mark.asyncio
async def test_reassign_wraps_db_error_as_reassign_write_error() -> None:
    import asyncpg

    manager = MagicMock()
    manager.pseudonym = "Мавлуда"
    manager_repo = AsyncMock()
    manager_repo.get_by_telegram_id.return_value = manager

    conn = AsyncMock()
    conn.execute.side_effect = asyncpg.PostgresError("boom")
    pool = MagicMock()
    pool.acquire.return_value.__aenter__.return_value = conn
    conn.transaction.return_value.__aenter__.return_value = None

    service = ReassignService(pool=pool, manager_repo=manager_repo, cache=MagicMock())

    with pytest.raises(ReassignWriteError):
        await service.reassign(contact_id=1, from_manager_id=10, to_manager_id=2)
```

> Note: match the exact `ReassignService` construction + mock-pool helpers already used by the happy-path tests in this file (e.g. `test_reassign_updates_db_and_writes_event`). Reuse their `pool`/`conn` fixture style verbatim rather than the sketch above if it differs.

- [ ] **Step 3: Run tests to verify they fail**

Run: `pytest tests/potential/services/test_reassign_service.py -v`
Expected: `test_reassign_unknown_manager_raises` FAILS (service still raises `ValueError`); `test_reassign_wraps_db_error...` FAILS (raw `asyncpg.PostgresError` escapes).

- [ ] **Step 4: Implement the service change**

In `potential/services/reassign_service.py`, add the import:

```python
from potential.errors import ReassignTargetMissingError, ReassignWriteError
```

Replace the `if manager is None:` raise:

```python
        if manager is None:
            logger.warning(
                "reassign_target_not_found",
                to_manager_id=to_manager_id,
                contact_id=contact_id,
            )
            raise ReassignTargetMissingError(
                f"Target manager {to_manager_id} not found"
            )
```

Wrap the transaction so asyncpg failures become `ReassignWriteError` (narrow try — only the DB block):

```python
        try:
            async with self._pool.acquire() as conn, conn.transaction():
                await conn.execute(
                    "UPDATE call_bot.contacts SET assigned_to = $1 WHERE id = $2",
                    to_manager_id,
                    contact_id,
                )
                payload = json.dumps(
                    {
                        "to_manager_id": to_manager_id,
                        "to_manager_name": name,
                    }
                )
                await conn.execute(
                    "INSERT INTO call_bot.candidate_events"
                    " (contact_id, event_type, payload, created_by)"
                    " VALUES ($1, 'contact_reassigned',"
                    " $2::jsonb, $3)",
                    contact_id,
                    payload,
                    from_manager_id,
                )
        except (asyncpg.PostgresError, asyncpg.InterfaceError) as e:
            raise ReassignWriteError("reassign transaction failed") from e
```

(`import asyncpg` is already present at the top of the file.)

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/potential/services/test_reassign_service.py -v`
Expected: all PASS (including the unchanged happy-path / cache-busting tests).

- [ ] **Step 6: Commit**

```bash
git add potential/errors.py potential/services/reassign_service.py tests/potential/services/test_reassign_service.py
git commit -m "fix(potential): reassign raises domain errors (target-missing / write-failed) not bare ValueError/asyncpg"
```

---

### Task 2: Honest "couldn't complete" transfer popup string

**Files:**
- Modify: `potential/features/potential_pipeline/templates/transfer.py`
- Test: `tests/potential/features/potential_pipeline/templates/test_transfer_templates.py` (create)

- [ ] **Step 1: Write the failing test**

Create `tests/potential/features/potential_pipeline/templates/test_transfer_templates.py`:

```python
"""Tests for TransferTemplates bilingual strings."""

from __future__ import annotations

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.transfer import (
    TransferTemplates,
)


def test_transfer_failed_ru() -> None:
    token = _lang_var.set("ru")
    try:
        assert TransferTemplates.transfer_failed() == (
            "⚠️ Не получилось. Открой карточку заново и попробуй ещё раз"
        )
    finally:
        _lang_var.reset(token)


def test_transfer_failed_uz() -> None:
    token = _lang_var.set("uz")
    try:
        assert TransferTemplates.transfer_failed() == (
            "⚠️ Bo'lmadi. Kartani qaytadan oching va yana urinib ko'ring"
        )
    finally:
        _lang_var.reset(token)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/potential/features/potential_pipeline/templates/test_transfer_templates.py -v`
Expected: FAIL — `AttributeError: ... has no attribute 'transfer_failed'`.

- [ ] **Step 3: Add the template method**

In `potential/features/potential_pipeline/templates/transfer.py`, add inside `TransferTemplates` (after `no_managers`):

```python
    @staticmethod
    def transfer_failed() -> str:
        return _t(
            ru="⚠️ Не получилось. Открой карточку заново и попробуй ещё раз",
            uz="⚠️ Bo'lmadi. Kartani qaytadan oching va yana urinib ko'ring",
        )
```

> UZ uses the ASCII apostrophe `'` (matching this file's existing `Menejerlar yo'q`), NOT the modifier letter `ʻ`. Both strings are < 200 chars (Telegram callback-answer popup limit). This string is authored here; the spec (Task 7) pulls it verbatim from THIS code.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/potential/features/potential_pipeline/templates/test_transfer_templates.py -v`
Expected: PASS (both branches).

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/templates/transfer.py tests/potential/features/potential_pipeline/templates/test_transfer_templates.py
git commit -m "feat(potential): add honest transfer-failed popup string (RU/UZ)"
```

---

### Task 3: Extract `handle_transfer_cb` to module level + `_rerender_main_card` helper (pure refactor)

This makes the callback body directly testable (mirrors `handlers.md §28` "module-level handler function extracted for direct test invocation") and DRYs the card re-render (used by the Back branch and, in Task 4, the two error branches — rule of three). **No behaviour change in this task.**

**Files:**
- Modify: `potential/features/potential_pipeline/handlers/transfer_flow.py`
- Test: `tests/potential/features/potential_pipeline/handlers/test_transfer.py`

- [ ] **Step 1: Write the failing tests (direct invocation of the extracted function)**

Append to `tests/potential/features/potential_pipeline/handlers/test_transfer.py`:

```python
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from potential.features.potential_pipeline.handlers import transfer_flow
from potential.features.potential_pipeline.handlers.transfer_flow import (
    handle_transfer_cb,
)
from potential.features.potential_pipeline.templates.transfer import (
    TransferTemplates,
)


def _cb(tid: int = 1, msg_id: int = 100) -> MagicMock:
    cb = AsyncMock()
    cb.from_user = MagicMock(id=tid)
    cb.bot = AsyncMock()
    cb.message = MagicMock(message_id=msg_id)
    return cb


def _deps(opened_contact_id):
    session = AsyncMock()
    session.get_ui_state.return_value = {"opened_contact_id": opened_contact_id}
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = MagicMock()
    reassigner = AsyncMock()
    list_fetcher = AsyncMock()
    main_msg = AsyncMock()
    settings = MagicMock()
    settings.call.webapp_url = "https://example/webapp"
    return session, card_fetcher, reassigner, list_fetcher, main_msg, settings


@pytest.mark.asyncio
async def test_back_button_rerenders_main_card() -> None:
    from potential.features.potential_pipeline.callbacks import TransferCb

    cb = _cb()
    ca = MagicMock()
    session, card_fetcher, reassigner, list_fetcher, main_msg, settings = _deps(55)

    with patch.object(
        transfer_flow, "fire_and_forget_card_render"
    ) as render:
        await handle_transfer_cb(
            cb,
            TransferCb(manager_id=0),
            ca,
            session=session,
            card_fetcher=card_fetcher,
            reassigner=reassigner,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
            settings=settings,
        )

    card_fetcher.fetch_card.assert_awaited_once_with(contact_id=55, telegram_id=1)
    render.assert_called_once()
    reassigner.reassign.assert_not_called()


@pytest.mark.asyncio
async def test_successful_transfer_sets_success_popup() -> None:
    from potential.features.potential_pipeline.callbacks import TransferCb

    cb = _cb()
    ca = MagicMock()
    session, card_fetcher, reassigner, list_fetcher, main_msg, settings = _deps(55)
    reassigner.reassign.return_value = "Мавлуда"

    with (
        patch.object(transfer_flow, "fetch_list_preserving_ui", new_callable=AsyncMock),
        patch.object(transfer_flow, "render_list", new_callable=AsyncMock),
    ):
        await handle_transfer_cb(
            cb,
            TransferCb(manager_id=2),
            ca,
            session=session,
            card_fetcher=card_fetcher,
            reassigner=reassigner,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
            settings=settings,
        )

    reassigner.reassign.assert_awaited_once_with(
        contact_id=55, from_manager_id=1, to_manager_id=2
    )
    assert ca.text == TransferTemplates.success("Мавлуда")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/potential/features/potential_pipeline/handlers/test_transfer.py -v`
Expected: FAIL — `ImportError: cannot import name 'handle_transfer_cb'`.

- [ ] **Step 3: Refactor — extract the helper and the handler body**

In `potential/features/potential_pipeline/handlers/transfer_flow.py`, add the imports needed for typing the extracted function (these symbols are already imported in the file):

Add a module-level re-render helper (after `show_transfer_screen`):

```python
async def _rerender_main_card(
    bot: Bot,
    *,
    tid: int,
    contact_id: int,
    msg_id: int,
    card_fetcher: CardFetcher,
    webapp_url: str,
) -> None:
    card = await card_fetcher.fetch_card(contact_id=contact_id, telegram_id=tid)
    fire_and_forget_card_render(
        bot,
        tid,
        card,
        msg_id=msg_id,
        webapp_url=webapp_url,
    )
```

Add `from aiogram import Bot` to the aiogram import block at the top (currently `from aiogram import Router, flags`):

```python
from aiogram import Bot, Router, flags
```

Add the module-level handler (move the closure body here verbatim, swapping `FromDishka[...]` for plain types and the `:120`/`:125` back branch to call the helper):

```python
async def handle_transfer_cb(
    callback: CallbackQuery,
    callback_data: TransferCb,
    callback_answer: CallbackAnswer,
    *,
    session: RedisPotentialSession,
    card_fetcher: CardFetcher,
    reassigner: ContactReassigner,
    list_fetcher: ListPageFetcher,
    main_msg: MainMessageService,
    settings: Settings,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None
    tid = callback.from_user.id
    msg_id = callback.message.message_id
    ui = await session.get_ui_state(tid)
    contact_id = ui["opened_contact_id"]
    if contact_id is None:
        logger.warning("pot_transfer_no_opened_contact", telegram_id=tid)
        callback_answer.text = TransferTemplates.no_managers()
        return

    if callback_data.manager_id == 0:
        await _rerender_main_card(
            callback.bot,
            tid=tid,
            contact_id=contact_id,
            msg_id=msg_id,
            card_fetcher=card_fetcher,
            webapp_url=settings.call.webapp_url,
        )
        return

    try:
        manager_name = await reassigner.reassign(
            contact_id=contact_id,
            from_manager_id=tid,
            to_manager_id=callback_data.manager_id,
        )
    except Exception:
        logger.exception(
            "transfer_failed",
            contact_id=contact_id,
            to_manager_id=callback_data.manager_id,
        )
        callback_answer.text = TransferTemplates.no_managers()
        return

    page_data = await fetch_list_preserving_ui(session, list_fetcher, tid, ui)
    await render_list(callback.bot, tid, page_data, msg_id=msg_id)
    await main_msg.set_anchor_block(tid, blocked_tabs=frozenset())
    callback_answer.text = TransferTemplates.success(manager_name)
    logger.info(
        "contact_transferred",
        contact_id=contact_id,
        from_tid=tid,
        to_tid=callback_data.manager_id,
        to_name=manager_name,
    )
```

> In THIS task keep the original behaviour EXACTLY: `:117` popup stays `no_managers()`, and `reassign(...)` keeps the original broad `try/except Exception:` → `no_managers()`. This is a pure structural move (the existing E2E/registration tests must still pass). Task 4 splits the popup and narrows the `except`.

Replace the closure in `create_transfer_router` with a thin delegating wrapper:

```python
    @router.callback_query(TransferCb.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_transfer_cb(
        callback: CallbackQuery,
        callback_data: TransferCb,
        callback_answer: CallbackAnswer,
        session: FromDishka[RedisPotentialSession],
        card_fetcher: FromDishka[CardFetcher],
        reassigner: FromDishka[ContactReassigner],
        list_fetcher: FromDishka[ListPageFetcher],
        main_msg: FromDishka[MainMessageService],
        settings: FromDishka[Settings],
    ) -> None:
        await handle_transfer_cb(
            callback,
            callback_data,
            callback_answer,
            session=session,
            card_fetcher=card_fetcher,
            reassigner=reassigner,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
            settings=settings,
        )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/potential/features/potential_pipeline/handlers/test_transfer.py tests/potential/features/potential_pipeline/test_register_all_track_b.py -v`
Then the broader potential suite to confirm no registration/E2E regression:
Run: `pytest tests/potential/features/potential_pipeline/ -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/handlers/transfer_flow.py tests/potential/features/potential_pipeline/handlers/test_transfer.py
git commit -m "refactor(potential): extract module-level handle_transfer_cb + _rerender_main_card helper"
```

---

### Task 4: Fix the three transfer error sites (`:117`, `:146`, narrow `except`)

**Files:**
- Modify: `potential/features/potential_pipeline/handlers/transfer_flow.py`
- Test: `tests/potential/features/potential_pipeline/handlers/test_transfer.py`

- [ ] **Step 1: Write the failing tests**

Append to `tests/potential/features/potential_pipeline/handlers/test_transfer.py`:

```python
from potential.errors import ReassignTargetMissingError, ReassignWriteError


@pytest.mark.asyncio
async def test_stale_session_shows_honest_popup_no_render() -> None:
    from potential.features.potential_pipeline.callbacks import TransferCb

    cb = _cb()
    ca = MagicMock()
    session, card_fetcher, reassigner, list_fetcher, main_msg, settings = _deps(None)

    with patch.object(transfer_flow, "fire_and_forget_card_render") as render:
        await handle_transfer_cb(
            cb,
            TransferCb(manager_id=2),
            ca,
            session=session,
            card_fetcher=card_fetcher,
            reassigner=reassigner,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
            settings=settings,
        )

    assert ca.text == TransferTemplates.transfer_failed()
    render.assert_not_called()
    card_fetcher.fetch_card.assert_not_called()
    reassigner.reassign.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "exc", [ReassignTargetMissingError("gone"), ReassignWriteError("db")]
)
async def test_reassign_failure_shows_honest_popup_and_rerenders(exc) -> None:
    from potential.features.potential_pipeline.callbacks import TransferCb

    cb = _cb()
    ca = MagicMock()
    session, card_fetcher, reassigner, list_fetcher, main_msg, settings = _deps(55)
    reassigner.reassign.side_effect = exc

    with patch.object(transfer_flow, "fire_and_forget_card_render") as render:
        await handle_transfer_cb(
            cb,
            TransferCb(manager_id=2),
            ca,
            session=session,
            card_fetcher=card_fetcher,
            reassigner=reassigner,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
            settings=settings,
        )

    assert ca.text == TransferTemplates.transfer_failed()
    card_fetcher.fetch_card.assert_awaited_once_with(contact_id=55, telegram_id=1)
    render.assert_called_once()


@pytest.mark.asyncio
async def test_unexpected_error_propagates_not_caught() -> None:
    from potential.features.potential_pipeline.callbacks import TransferCb

    cb = _cb()
    ca = MagicMock()
    session, card_fetcher, reassigner, list_fetcher, main_msg, settings = _deps(55)
    reassigner.reassign.side_effect = RuntimeError("bug")

    with pytest.raises(RuntimeError):
        await handle_transfer_cb(
            cb,
            TransferCb(manager_id=2),
            ca,
            session=session,
            card_fetcher=card_fetcher,
            reassigner=reassigner,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
            settings=settings,
        )
```

> The last test is the false-green guard: narrowing the `except` is the whole point — a bug must NOT be swallowed as "transfer failed".

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/potential/features/potential_pipeline/handlers/test_transfer.py -v -k "stale_session or reassign_failure or unexpected_error"`
Expected (against Task 3's code with the broad `except Exception`): `stale_session` FAILS (`:117` still returns `no_managers()`, not `transfer_failed()`); `reassign_failure` FAILS (broad except sets `no_managers()` and does NOT re-render); `unexpected_error` FAILS (broad except swallows the `RuntimeError` → no propagation). All three go green only after the narrowing in Step 3 — `unexpected_error` is the red→green proof that the `except` no longer masks bugs.

- [ ] **Step 3: Apply the three fixes in `handle_transfer_cb`**

(a) `:117` stale-session popup — change `no_managers()` → `transfer_failed()`:

```python
    if contact_id is None:
        logger.warning("pot_transfer_no_opened_contact", telegram_id=tid)
        callback_answer.text = TransferTemplates.transfer_failed()
        return
```

(b) `:146` — replace the broad `except Exception:` arm (from Task 3) with two narrow `except` arms (honest popup + re-render in both; differing log level per the handler matrix), letting everything else propagate:

```python
    try:
        manager_name = await reassigner.reassign(
            contact_id=contact_id,
            from_manager_id=tid,
            to_manager_id=callback_data.manager_id,
        )
    except ReassignTargetMissingError:
        # UserError — the target deactivated between render and tap. Recoverable;
        # warn (not error topic), show the honest popup, return to a clean card.
        logger.warning(
            "transfer_target_missing",
            contact_id=contact_id,
            to_manager_id=callback_data.manager_id,
        )
        callback_answer.text = TransferTemplates.transfer_failed()
        await _rerender_main_card(
            callback.bot,
            tid=tid,
            contact_id=contact_id,
            msg_id=msg_id,
            card_fetcher=card_fetcher,
            webapp_url=settings.call.webapp_url,
        )
        return
    except ReassignWriteError:
        # InfraError — DB/infra write failed. logger.exception → error topic.
        logger.exception(
            "transfer_failed",
            contact_id=contact_id,
            to_manager_id=callback_data.manager_id,
        )
        callback_answer.text = TransferTemplates.transfer_failed()
        await _rerender_main_card(
            callback.bot,
            tid=tid,
            contact_id=contact_id,
            msg_id=msg_id,
            card_fetcher=card_fetcher,
            webapp_url=settings.call.webapp_url,
        )
        return
```

Add the import near the top of the file:

```python
from potential.errors import ReassignTargetMissingError, ReassignWriteError
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/potential/features/potential_pipeline/handlers/test_transfer.py -v`
Expected: all PASS — `stale_session` (honest popup, no render), `reassign_failure` (both exc types → honest popup + render), `unexpected_error` (still propagates).

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/handlers/transfer_flow.py tests/potential/features/potential_pipeline/handlers/test_transfer.py
git commit -m "fix(potential): distinct honest transfer-failure popup + narrow except (bugs propagate)"
```

---

### Task 5: Bug 2 — confirm step places the note by the manager's UI language

**Files:**
- Modify: `libs/flows/text_input_cli.py`
- Test: `tests/libs/flows/test_text_input_cli.py`

- [ ] **Step 1: Write the failing tests**

Append to `tests/libs/flows/test_text_input_cli.py` (it already imports `handle_confirm_callback`, `CliSaveContext`, `StreamEvent`, `AsyncMock`, `MagicMock`, `AsyncIterator`):

```python
from libs.i18n import _lang_var


class TestConfirmLanguagePlacement:
    @pytest.mark.asyncio
    async def test_uz_manager_input_to_uz_field_translate_to_russian(self) -> None:
        captured: dict[str, str] = {}

        async def fake_send(tid: int, prompt: str) -> AsyncIterator[StreamEvent]:
            captured["prompt"] = prompt
            yield StreamEvent(kind="text", text="Доксициклин 14 дней.")
            yield StreamEvent(kind="end", text="Доксициклин 14 дней.")

        cb = AsyncMock()
        cb.from_user = MagicMock(id=42)
        state = AsyncMock()
        state.get_data.return_value = {
            "contact_id": 100,
            "cli_msg_ids": [1, 2],
            "last_normalized_text": "Doksiklin 14 kun.",
            "cli_start_time": 1000.0,
            "correction_count": 0,
            "entry_msg_id": 50,
        }
        bot = AsyncMock()
        pm = AsyncMock()
        pm.send = fake_send

        token = _lang_var.set("uz")
        try:
            result = await handle_confirm_callback(cb, state, bot, pm)
        finally:
            _lang_var.reset(token)

        assert result is not None
        assert result.full_uz == "Doksiklin 14 kun."
        assert result.full_ru == "Доксициклин 14 дней."
        assert "TRANSLATE TO RUSSIAN" in captured["prompt"]
        assert "Doksiklin 14 kun." in captured["prompt"]

    @pytest.mark.asyncio
    async def test_ru_manager_input_to_ru_field_translate_to_uzbek(self) -> None:
        captured: dict[str, str] = {}

        async def fake_send(tid: int, prompt: str) -> AsyncIterator[StreamEvent]:
            captured["prompt"] = prompt
            yield StreamEvent(kind="text", text="Doksiklin 14 kun.")
            yield StreamEvent(kind="end", text="Doksiklin 14 kun.")

        cb = AsyncMock()
        cb.from_user = MagicMock(id=42)
        state = AsyncMock()
        state.get_data.return_value = {
            "contact_id": 100,
            "cli_msg_ids": [1, 2],
            "last_normalized_text": "Доксициклин 14 дней.",
            "cli_start_time": 1000.0,
            "correction_count": 0,
            "entry_msg_id": 50,
        }
        bot = AsyncMock()
        pm = AsyncMock()
        pm.send = fake_send

        token = _lang_var.set("ru")
        try:
            result = await handle_confirm_callback(cb, state, bot, pm)
        finally:
            _lang_var.reset(token)

        assert result is not None
        assert result.full_ru == "Доксициклин 14 дней."
        assert result.full_uz == "Doksiklin 14 kun."
        assert "TRANSLATE TO UZBEK LATIN" in captured["prompt"]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/libs/flows/test_text_input_cli.py -v -k ConfirmLanguagePlacement`
Expected: `test_uz_manager...` FAILS — current code stores `full_ru="Doksiklin 14 kun."` (Uzbek in the Russian field) and the prompt is "TRANSLATE TO UZBEK LATIN".

- [ ] **Step 3: Implement the language branch**

In `libs/flows/text_input_cli.py`:

Add the import (near the other `libs.*` imports, e.g. after the `libs.flows.text_input_llm` import):

```python
from libs.i18n import current_lang
```

Replace the block at lines ~314–325 (`final_ru = last_text` … through `final_uz = ""`):

```python
    lang = current_lang()
    final_ru = "" if lang == "uz" else last_text
    final_uz = last_text if lang == "uz" else ""
    await state.set_state(NormalizerLockSG.waiting_translation)

    draft_id = random.randint(1, 2**31 - 1)
    translate_wait = asyncio.create_task(
        waiting_animation(bot, tid, draft_id),
    )
    if lang == "uz":
        translate_prompt = (
            "TRANSLATE TO RUSSIAN. Output ONLY the translation:\n" + last_text
        )
    else:
        translate_prompt = (
            "TRANSLATE TO UZBEK LATIN. Output ONLY the translation:\n" + last_text
        )
    translated = ""
    translate_error_text: str | None = None
```

In the streaming loop, write into `translated` instead of `final_uz`:

```python
        async for event in process_manager.send(tid, translate_prompt):
            if event.kind == "text":
                translated = event.text
            elif event.kind == "end":
                translated = event.text or translated
                break
            elif event.kind == "error":
                translate_error_text = event.text
                break
```

Change the empty-translation guard to test `translated` (the translated field, whichever language):

```python
    if translate_error_text is not None or not translated:
```

After the guard (just before the `duration = ...` / `logger.info("normalizer_confirmed", ...)` block), assign the translation into the correct field:

```python
    if lang == "uz":
        final_ru = translated
    else:
        final_uz = translated
```

Everything else — the `finally` draft-blank, the error path (`classify_error`, `stop_background`, banner + Cancel, `update_data`), the `normalizer_confirmed` log (`final_ru=final_ru, final_uz=final_uz`), and `CliSaveContext(full_ru=final_ru, full_uz=final_uz)` — is unchanged.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/libs/flows/test_text_input_cli.py -v`
Expected: all PASS — both new tests, AND the pre-existing `test_translates_and_returns_context` / error-path tests (they run at default lang `ru`, so the ru branch keeps their behaviour: input→`full_ru`, translation→`full_uz`, guard on the Uzbek translation).

- [ ] **Step 5: Commit**

```bash
git add libs/flows/text_input_cli.py tests/libs/flows/test_text_input_cli.py
git commit -m "fix(flows): place confirm note by manager UI language (uz note → full_uz, translate to RU)"
```

---

### Task 6: Bug 2 consistency — `verdict_treatment_flow` derives `description_lang`

The treatment confirm closure hardcodes `description_lang="ru"`; every sibling flow derives it (`other_cancel_flow.py:208` → `narrowed_lang = current_lang()`). Align it so the recorded `original_lang` metadata is correct for Uzbek managers.

**Files:**
- Modify: `potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py`
- Test: `tests/potential/features/potential_pipeline/handlers/track_b/test_verdict_treatment_description_lang_driftlock.py` (create)

> Why a source-grep drift-lock: `stage1_confirm` is an `@inject` closure inside `create_*_router()`; the track_b tests exercise routers by registration, not by invoking the closure with a full Dishka/Mock stack. The codebase's idiom for source-level handler contracts is a grep drift-lock (`testing.md §27`, `handlers.md §34/§35`). The behavioural correctness of `current_lang()` itself is covered by `tests/libs/i18n` and Task 5; this test only locks the call site against regressing back to a hardcoded literal.

- [ ] **Step 1: Write the failing test**

Create `tests/potential/features/potential_pipeline/handlers/track_b/test_verdict_treatment_description_lang_driftlock.py`:

```python
"""Drift-lock: verdict_treatment must derive description_lang, not hardcode 'ru'."""

from __future__ import annotations

import re
from pathlib import Path

_SRC = Path("potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py")


def test_description_lang_is_derived_not_hardcoded() -> None:
    text = _SRC.read_text(encoding="utf-8")
    assert 'description_lang="ru"' not in text
    assert 'description_lang="uz"' not in text
    assert re.search(r"description_lang=current_lang\(\)", text)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/potential/features/potential_pipeline/handlers/track_b/test_verdict_treatment_description_lang_driftlock.py -v`
Expected: FAIL — the file still contains `description_lang="ru"`.

- [ ] **Step 3: Apply the fix**

In `potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py`:

Ensure `current_lang` is imported. The file already imports `_lang_var`; add `current_lang` (find the existing `from libs.i18n import ...` line — if it imports only `_lang_var`, change it to `from libs.i18n import _lang_var, current_lang`; if there is no such line yet, add `from libs.i18n import current_lang` alongside the other `libs.*` imports).

Change line ~160:

```python
            description_lang=current_lang(),
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/potential/features/potential_pipeline/handlers/track_b/test_verdict_treatment_description_lang_driftlock.py tests/potential/features/potential_pipeline/handlers/track_b/ -q`
Expected: PASS (drift-lock green; no track_b regression).

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py tests/potential/features/potential_pipeline/handlers/track_b/test_verdict_treatment_description_lang_driftlock.py
git commit -m "fix(potential): derive description_lang from current_lang() in verdict_treatment (was hardcoded ru)"
```

---

### Task 7: Spec sync (final task) — manager + system specs match shipped code

**Files:**
- Modify: `docs/potential/transfer.md` (manager spec — source of the assistant Skill)
- Modify: `docs/potential/system/transfer.md`
- Modify: `docs/potential/system/llm-normalization.md`
- Modify: `docs/potential/system/normalizer/potential-normalizer-lifecycle.md`

> Spec sync touches `docs/potential/` ONLY — never `CLAUDE.md` / `.claude/rules/*`. Manager spec stays English prose + RU/UZ table; UZ verbatim from code.

- [ ] **Step 1: Manager spec `docs/potential/transfer.md`**

Replace the §2 bullet that currently reads:

```
- No managers available: a "no managers available" popup (see the §"All strings" table), no screen change. The same popup also appears if the card session has expired or the transfer otherwise cannot be completed — reopen the candidate from the list and try again.
```

with two distinct bullets:

```
- No managers available: when there is no OTHER active manager to receive her, a "no managers available" popup (see the §"All strings" table); no screen change.
- Could not complete: if the open card has gone stale, the chosen manager was just deactivated, or the hand-off otherwise fails to save, a "⚠️ couldn't complete — reopen the card" popup (see the §"All strings" table). The candidate is NOT moved; reopen her from the list and try again.
```

Add a row to the `## Все строки (RU / UZ)` table (after the `Нет доступных менеджеров` row):

```
| `⚠️ Не получилось. Открой карточку заново и попробуй ещё раз` | `⚠️ Bo'lmadi. Kartani qaytadan oching va yana urinib ko'ring` |
```

> Verify the RU/UZ are byte-identical to `TransferTemplates.transfer_failed()` in code (Task 2). Keep the file ≤ 500 lines and free of Cyrillic outside the RU/UZ table (drift-lock in Step 4).

- [ ] **Step 2: System spec `docs/potential/system/transfer.md`**

Update the `## Behaviour` step 1 line (currently "missing → `ValueError` + `reassign_target_not_found` WARN"):

```
1. Resolve the target via `ManagerAuthChecker.get_by_telegram_id`; missing → `ReassignTargetMissingError` (UserError) + `reassign_target_not_found` WARN (the screen pre-filters to active managers, so this is the deactivated-mid-flight race guard).
```

Add to step 2 a note that the transaction is wrapped:

```
2. One transaction (UPDATE contacts + INSERT `contact_reassigned`); any `asyncpg.PostgresError` / `InterfaceError` is caught at the outer boundary and re-raised as `ReassignWriteError` (InfraError) — same pattern as `ArchiveWriteError`.
```

Add a `## Error sites (handler)` subsection:

```
## Error sites (`handlers/transfer_flow.py::handle_transfer_cb`)

Module-level `handle_transfer_cb` (delegated to from the `@inject` `on_transfer_cb` wrapper) has three failure popups + a re-render helper `_rerender_main_card` (also used by the `[◀ Назад]` branch):

| Site | Condition | Popup | Re-render | Log |
|---|---|---|---|---|
| no-others | `show_transfer_screen` finds no OTHER active manager | `no_managers()` | no | — |
| stale session | `opened_contact_id is None` | `transfer_failed()` | no (no contact_id) | `pot_transfer_no_opened_contact` WARN |
| target missing | `reassign` → `ReassignTargetMissingError` | `transfer_failed()` | yes (contact still owned) | `transfer_target_missing` WARN |
| write failed | `reassign` → `ReassignWriteError` | `transfer_failed()` | yes | `transfer_failed` EXCEPTION → error topic |
| unexpected bug | any other exception | (middleware generic) | — | propagates → `TelegramErrorMiddleware` → error topic |

The `except` catches ONLY the two domain types; genuine bugs are never masked as "transfer failed".
```

- [ ] **Step 3: System spec `docs/potential/system/llm-normalization.md` + lifecycle**

In `docs/potential/system/llm-normalization.md`, under §"Flow (confirm-before-save)" (around the §37 "Nothing is written…" line), add:

```
**Language placement (confirm step).** `handle_confirm_callback` keys the stored fields off the manager's UI language (`current_lang()`): a Russian manager's note → `full_ru`, translated to `full_uz`; an Uzbek manager's note → `full_uz`, translated to `full_ru`. The empty-translation guard checks the translated field. (Before this fix the note was always stored as `full_ru` and always translated RU→UZ, so an Uzbek note landed in `full_ru` and the Russian field was never produced.) The compound flows pass the matching `original_lang` / `description_lang` via `current_lang()`. Known limitation: a manager who types in a language different from their Telegram UI is still placed by UI language (rare, accepted).
```

In `docs/potential/system/normalizer/potential-normalizer-lifecycle.md`, update the row 2 wording ("both `full_ru` (normalization) and `full_uz` (translation)") to:

```
| 2 | `confirm` | end of `handle_confirm_callback`, immediately before returning `CliSaveContext` — `stop_background(tid, reason="confirm")` | Killed ONLY after BOTH fields are captured: the original (in the manager's UI language) and its translation into the other language. Remaining steps (calendar + DB write) use no LLM. |
```

- [ ] **Step 4: Run the docs drift-lock + spec tests**

Run: `pytest tests/libs/docs/ -q`
Expected: PASS — no Cyrillic outside the RU/UZ tables in `docs/potential/transfer.md`; manager spec still ≤ 500 lines.

- [ ] **Step 5: Commit**

```bash
git add docs/potential/transfer.md docs/potential/system/transfer.md docs/potential/system/llm-normalization.md docs/potential/system/normalizer/potential-normalizer-lifecycle.md
git commit -m "docs(potential): sync transfer + llm-normalization specs with the two bugfixes"
```

---

## Final verification (after all tasks)

- [ ] Run the default scoped suite:

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: green (≈15s). If any pre-existing flaky test trips, re-run single-worker (`-p no:xdist`) to confirm it is environmental, not a regression.

---

## Deploy follow-up — NOT a code task

After this fix is **live on prod** (and only then — fixing the data under the buggy code risks re-corruption), perform the one-time manual backfill from the design (§"one-time prod data backfill"):
- 21 `call_bot.candidate_events` rows (ids `381, 383, 384, 390–393, 399–403, 409–411, 413–418`) currently hold Uzbek in `full_ru`. `full_uz` is already correct.
- Re-run the detection query first (`payload->>'full_ru' ~ '[A-Za-z]' AND payload->>'full_ru' !~ '[А-Яа-яЁё]'`) — the count may have grown until the fix shipped.
- Snapshot the old `full_ru` values (export the rows) for reversibility, then `UPDATE ... jsonb_set(payload, '{full_ru}', <manual Russian translation>)` per id. Translations are produced manually in-session (21 short notes; no script).

This is a deploy runbook item, executed by hand post-deploy — it is intentionally outside this PR.

---

## Self-review notes

- **Spec coverage:** every design item maps to a task — Bug 1 popups/narrow-except (Tasks 1–4, 7), Bug 2 field placement (Task 5) + track_b consistency (Task 6) + spec (Task 7), backfill (deploy follow-up, not code).
- **Type/name consistency:** `ReassignTargetMissingError` / `ReassignWriteError` defined in Task 1 and used identically in Tasks 4, 7; `transfer_failed()` defined in Task 2, used in Tasks 4, 7; `handle_transfer_cb` / `_rerender_main_card` defined in Task 3, used in Task 4; `current_lang()` (not `_lang_var.get()`) used in Tasks 5–6 to match the sibling-flow convention (`other_cancel_flow.py:208`).
- **False-green guard present:** `test_unexpected_error_propagates_not_caught` (Task 4) fails if the `except` is ever widened back to `Exception`.
- **No placeholders:** every code/test step shows the actual content.
