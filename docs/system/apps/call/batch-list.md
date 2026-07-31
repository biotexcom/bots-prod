# System — batch-list (the call list + /start)

Technical twin of `ai/surfaces/qa-assistant/call/skills/call-batch-list/SKILL.md`. Source of truth: `call_bot/` code.

## Screens ↔ files

| Surface | File |
|---|---|
| List render (text + keyboard + colours + number/📣 badge) | `features/trainee/render_batch.py` |
| Templates (header, empty, buttons, toasts) | `features/trainee/templates/batch_list.py` |
| List/card/next-batch handlers | `features/trainee/handlers/batch.py` |
| `/start` orchestration | `features/trainee/handlers/start.py` |
| Batch service | `services/batch_service.py` |
| Redis session | `repositories/redis_session.py` |
| Redis call-state | `repositories/redis_call_state.py` |

## Render — done == disposition

`render_batch_list` → `build_batch_content` → `format_batch_text` + `build_batch_keyboard`:
- **Single "done" predicate.** `_is_processed(state)` returns **`state.disposition is not None`** — nothing else. A call result alone (ANSWER/NOANSWER/…), a system error, or a wrong-phone before-call error never marks done; only a chosen outcome does. This is the one source of truth for: the header count, `contact_button_style`, the fresh-ad badge, and the `next_batch` unprocessed guard. A drift-lock (`tests/call_bot/features/trainee/test_done_definition_drift.py`) asserts it is defined exactly once and that `handlers/batch.py` has no inline duplicate.
- Header `batch_header(count=, processed=)`; `processed = sum(1 for cid in batch if _is_processed(states[cid]))`.
- `contact_button_style(state)` — explicit top-down precedence, first match wins: (1) `disposition is None` → `primary` (blue, covers not-called / calling / answered-without-outcome / not-reached-without-outcome / system error / SIP error); (2) `disposition in _TRASH_VALUES` → `danger` (red; `_TRASH_VALUES = frozenset(d.value for d in TRASH_DISPOSITIONS)`); (3) `result == ANSWER` → `success` (green, reached + kept); (4) else → `danger` (red, not reached + outcome). Resolves reached-but-trashed deterministically → red (the trash arm wins over the ANSWER arm).
- `state.disposition` (`call_bot/models/call_state.py`) is a `str | None` mirror of the chosen outcome, stored in the Redis call-state blob; render reads colour/done from Redis only, never the DB. Write path → `system/disposition.md`.

## Contact label (position number) + fresh-ad-lead badge + ordering

`build_batch_keyboard(..., fresh_ad_ids: frozenset[int])` emits one button per contact, 5 per row, via `enumerate(batch)` — there are exactly two label cases:
- a contact with `cid in fresh_ad_ids` → `text=TELEGRAM_ICON` (`📣`, `libs/common/channel_icons.py`), the fresh-ad badge — a **plain unicode** button label, no `icon_custom_emoji_id`;
- every other contact → `text=str(i + 1)`, its **1-based position** in the rendered batch order.

The badge condition no longer checks `_is_processed`: the `📣` badge **persists for the whole current list** (a called/outcome-set fresh lead keeps it), and only reverts to a position number when the list is rebuilt (`🔄 Новый список` / `/start`-after-rebuild recomputes `fresh_ad_ids`, which excludes a lead whose `ad_first_called_at` is set). `fresh_ad_ids` = `BatchService.fresh_ad_ids(contacts)` — `is_ad_source(c.source) and c.ad_first_called_at is None`, stored with the batch in Redis. Numbers are a clean tail because ad leads are a contiguous prefix (see ordering below). Colour still comes from `contact_button_style`; the number / badge never changes with colour. Tests: `test_render_batch_icon_and_button.py`, `test_badge_keyboard.py`.

**Ordering — fresh ad leads first.** The batch build is two-step (`batch_service.py`): the priority step runs ONLY for pool-flagged managers (AD4 gate a — `AdPoolSourcesReader.get_ad_pool_sources(tg)`; empty set skips the step) as `assign_priority_batch(tg, BATCH_SIZE, sources)` (migration 010) grabbing fresh ad leads first — `source = ANY(p_sources)`, `ad_first_called_at IS NULL`, `assigned_to IS NULL`, eligibility mirroring the recycle predicate, `ORDER BY id DESC` (newest interest first), `FOR UPDATE SKIP LOCKED` — then `assign_batch` fills the remaining slots with normal contacts (and itself excludes fresh ad leads — AD4 gate b, migration 016). `resume_batch` floats already-assigned fresh ad leads to the front (`ordered = fresh_ad + rest`) and renders at most `BATCH_SIZE` — the no-cap pinned pocket can exceed 10, the overflow stays `assigned` but unrendered until the next «Новый список». So fresh ad leads sit at the top of the rendered list, newest first.

## Single next_batch button — one handler, three branches

The two former buttons (`new_batch` shown only when all-done, `refresh_batch` shown only on the empty screen) are merged into **one** `next_batch` action, rendered **always** at the bottom of the list (populated path in `build_batch_keyboard`, empty path in `empty_batch_content`), label `btn_new_batch()` (`🔄 Новый список`).

**Part C — red until the batch is done.** `_next_batch_button(*, locked=False, attention=False)` styles `danger` when `locked or attention`, else `primary`. `build_batch_keyboard` computes `attention = any(not is_processed(states.get(cid, _DEFAULT_STATE)) for cid in batch)` over the RENDERED batch (a short <10 batch counts only its own members; an AD4 over-cap pocket counts only the rendered 10) and passes it; `empty_batch_content` leaves `attention=False` (blue when not locked). The lock wins (§"Obzvon-lock gate"): `locked=True` → red regardless. Tests: `test_render_batch_icon_and_button.py`.

`handle_next_batch` (`handlers/batch.py`, extracted module-level for direct test; the registered `on_next_batch` is a thin `@inject` wrapper) dispatches on the Redis batch state and emits `next_batch_started`, then either `next_batch_blocked` (unprocessed branch) or exactly one `next_batch_completed` with a `branch`:
- **unprocessed** — `batch` non-empty and `not all(_is_processed(...))` → `callback_answer.text = must_process_all_first()` (`⚠️ Сначала обработай все контакты`), no mutation, and the dedicated `next_batch_blocked` event (Part C §13; replaced the former `next_batch_completed` + `branch="blocked_unprocessed"` — mirror of `obzvon_lock_blocked`, releases nothing).
- **all processed** (`is_release = bool(batch)`) → `release_and_get_batch` (releases assigned `status→new`, hands out the next 10 from the cursor), `call_state.reset`, persist + render, `branch="released_new"`. When the all-done gate passes there are no un-called `assigned` contacts left, so the release step releases nothing — effectively "fetch new + overwrite the Redis batch + reset call state".
- **empty** (`batch` empty) → `load_batch`; on `BatchExhaustedError` → `batch_empty()` toast + `branch="still_empty"`; else persist + render (no `call_state.reset`), `branch="loaded"`.

Both branches re-render via `render_batch_list` only when `main_msg_id is not None`. Drift-lock for both flow events + branch labels: `tests/call_bot/services/test_next_batch_logging.py`. The removed `new_batch`/`refresh_batch` callback data on a stale (pre-deploy) keyboard simply matches no handler → harmless no-op (`CallbackAnswerMiddleware(pre=True)` still answers); `/start` re-renders with the single button.

## Obzvon-lock gate (Feature 2) — `locked` render flag + toast-block

A discipline gate locks the **entire** obzvon when the trainee's potential roster is dirty. The verdict lives in `potential/` and is consumed here ONLY through the libs Protocol `ObzvonGateReader` (`libs/repositories/protocols.py`, methods `is_obzvon_locked` + `recompute`) — no `call_bot → potential` gate import (drift-lock `tests/potential/services/test_obzvon_gate_logging.py::test_call_bot_consumes_gate_only_via_libs_protocol`). The full gate computation, Redis cache, and triggers live in `docs/system/apps/potential/obzvon-gate.md`.

**Render.** `build_batch_keyboard` / `build_batch_content` / `empty_batch_content` / `render_batch_list` / `fire_and_forget_batch_render` take `locked: bool = False`. When `locked`, every button's `style` is forced to `danger` — contacts (`_style(state)` overrides `contact_button_style`), `➕ Добавить анкету`, and the `next_batch` footer button — overriding the F1 status colour; the position numbers / `📣` badge are unchanged. Tests: `test_render_batch_locked.py`.

**Read on entry (O(1), no fold).** Every obzvon-list entry reads the Redis-cached flag and renders `locked=`:
- `/start` (`handle_cmd_start`, injects `ObzvonGateReader`) — all three render branches pass `locked=`;
- tab-switch to obzvon (`TabRenderCoordinator._fetch_batch`, gate injected into the coordinator) passes `locked=`;
- back-to-list (`handle_on_back`) passes `locked=` to `fire_and_forget_batch_render`.

Each entry also fires `fire_and_forget_recompute(gate, telegram_id, rerender)` (`features/trainee/gate_recompute.py`, strong-ref set + done-callback, drained in mock-server `_drain_all_renders`) with a `rerender` closure built by `make_obzvon_rerender(bot, session, call_state, settings)` (`services/lock_sweep.py`). The recompute runs the shared `recompute_and_rerender`: it reads the previous cached flag, recomputes, and **re-renders the list the moment the flag flips** (`new != previous`) — so the self-heal is now visible on the SAME entry (fix in the potential pipeline → switch to Call → repaints blue immediately), not only on the next entry / nightly sweep. The tab-switch fires the recompute AFTER `render_main` (so the guard reads the post-render session); `/start` and `handle_on_back` fire after their render. The rerender is guarded by `obzvon_list_rerender_target` (only on the obzvon LIST with a live main message). Tests: `test_gate_recompute.py`.

**Toast-block actions.** Every obzvon **content** action checks the cached flag at the top and returns a toast (`BatchListTemplates.obzvon_locked()` = `⚠️ В Потенциальных есть девушки без задачи. Назначь действие — и обзвон разблокируется` / `⚠️ Potensiallarda vazifasiz qizlar bor. Harakat tayinlang — qo'ng'iroq ochiladi`) + `logger.info("obzvon_lock_blocked", surface=…)` when locked, doing nothing else:
- `handle_on_contact` (surface `on_contact`) — card does NOT open;
- `handle_on_call` (surface `on_call`) — defensive (edge e: lock flipped while a card was open) — does NOT dial;
- `handle_on_add_contact` (surface `add_contact`) — flow does NOT start;
- `handle_next_batch` (surface `next_batch`) — no release/load, before its own `next_batch_started`.

The tab-switch handler is NOT guarded — the tab row must stay usable so the trainee can reach the potential pipeline. Tests: `test_obzvon_lock_block.py`, `test_obzvon_entry_locked.py`.

## /start — re-render-or-build (no DB, no reconcile)

`cmd_start` (`handlers/start.py`, `@router.message(CommandStart())`): drain legacy anchor → batch-delete tracked message ids in chunks of 100 (suppress `TelegramBadRequest`/`TelegramNotFound`; `TelegramForbiddenError` propagates) → clear `current_contact_id` + `adding_contact` flags → then **re-render-or-build**:
- `get_batch(telegram_id)` returns `list[int] | None`. **Present** (the `batch` hash field exists, even an empty `[]` = "all closed" screen) → re-render only: read states via `get_batch_states`, read `batch_ad_fresh`, `build_batch_content`, `install_main`. Logs `trainee_started` with `rebuilt=False`. **No DB read, no mutation** — the batch is a stable id set; even a called-without-outcome id stays.
- **Absent** (`None`; first `/start` ever, or after a hard reset) → build the first batch: `get_last_contact_id` → `load_batch` (`resume_batch` for returning, else `calc_start_position` + `get_batch`) → `persist_batch_result` → render. `BatchExhaustedError` → `empty_batch_content` (🔄 screen), logs `trainee_started_empty`. Success logs `trainee_started` with `rebuilt=True`.

`reconcile` is **removed** entirely (predicate, `BatchService.reconcile`, the `BatchFetcher` Protocol method, and the now-dead `call_marker` constructor dep on `BatchService`). Rationale: call results land via webhook and outcome lands synchronously on click, so the list no longer derives from DB status; a missed result self-heals (the girl stays blue/без-outcome until the trainee sets one). Detail engine → `system/batch-distribution.md`.

**Priority.** `start_router` is included FIRST in `register_all` (before tab-switch, add-contact, batch/card/disposition), and commands starting with `/` bypass `ContentFilterMiddleware` (see `system/access.md`). So `/start` is matched in any FSM state and is never blocked — the recovery path out of any stuck screen. The empty-screen retry is now the same single `next_batch` callback (no separate batch-level refresh button); it re-renders the current message and does not rebuild the anchor. (The in-call card `🔄 Обновить` refresh button is a different surface — see `system/refresh.md`.)

## Tapping a trashed contact

A batch button whose contact was trashed stays in the Redis batch list until the next batch. Tapping it → `ContactCardTemplates.contact_not_found()` popup (`Контакт удалён или не найден` / `Kontakt o'chirilgan yoki topilmadi`); the card fetch finds nothing in `contacts`. See `system/access.md`.

## Cross-links

- Colour/processed rules per result → `system/sip-cause-codes.md`.
- Distribution engine, lazy timers → `system/batch-distribution.md`.
- Disposition write path (sync DB + Redis mirror) → `system/disposition.md`.
- Redis fields and lifecycle → `system/redis-keys.md`.
- Obzvon-lock gate computation, cache, triggers, nightly sweep → `docs/system/apps/potential/obzvon-gate.md`.
