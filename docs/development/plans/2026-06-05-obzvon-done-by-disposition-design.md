# Обзвон — «готово = выбран итог» (design)

Date: 2026-06-05
Project: call_bot (обзвон / trainee dialing flow)
Status: design (awaiting plan)

## Problem

A girl who was **called but has no disposition (итог)** silently disappears from the
trainee's call list and becomes unreachable through обзвон. Concrete prod case:
Baxtiniso (8384) — `ANSWER`, no disposition → fell out of the queue, итог can never be set.

Root causes (current code):
- `_is_processed` (`call_bot/features/trainee/render_batch.py:21`) treats a contact as
  **done by any real call result**, NOT by disposition. So ANSWER/NOANSWER without итог
  already count as "processed" → green/red button + «Новый список» appears.
- `/start` runs `reconcile` (`call_bot/services/batch_service.py:182`) which flips
  `assigned → called` for any contact with a Redis call result, then rebuilds the queue
  from `get_assigned_contacts` = **`status='assigned'` only**
  (`call_bot/repositories/contact_repo.py:208`). Every `called` contact (incl.
  called-without-итог) is dropped from the rebuilt list.

## Core principle (locked)

**Готово (processed) = a disposition (итог) is set.** No other exception.
- Wrong phone (битый номер) is NOT a special "done without итог" — it now gets a real
  итог automatically (bot sends it to trash), so the rule stays uniform everywhere.

## New behaviour (full)

### 1. Definition of "done"
- A contact is **done** iff it has a disposition (итог) in its `ContactState`.
- Single source of truth: ONE predicate — extend the existing `_is_processed(state)` in
  `call_bot/features/trainee/render_batch.py`. New body, exactly:
  `done == state.disposition is not None`.
  (Drop the old `before_call_error == WRONG_PHONE` branch — wrong phone now produces a real
  disposition via auto-trash, §6, so it is covered by the disposition check.)
- Used by ALL three consumers — button colour, "all done" flag (`format_batch_text`),
  and the «Обновить» server guard (`handlers/batch.py::on_new_batch`). No duplicated inline
  `state.result` / `state.disposition` check anywhere else (drift-lock test).

### 2. Button colour (`contact_button_style`, explicit precedence — no ambiguity)
Evaluate top-down, first match wins:
1. `state.disposition is None` → 🔵 **primary (blue)** — no итог yet (covers: not called /
   calling / answered-without-итог / not-reached-without-итог / system error / SIP error).
2. `state.disposition` in `TRASH_DISPOSITIONS` → 🔴 **danger (red)** (incl. wrong-phone
   auto-trash → `wrong_number`).
3. `state.result == CallResult.ANSWER` → 🟢 **success (green)** (reached + итог).
4. otherwise → 🔴 **danger (red)** (not reached + итог).
- Rule of thumb: blue until итог; once итог is set, red unless she was actually reached and
  not trashed (then green). This resolves "reached-but-trashed" deterministically → red.

### 3. List & `/start`
- The list = a fixed set of contact ids in **Redis** (`call:session:{tid}` → `batch`
  field). It is **stable**: nobody falls out on its own.
- "Batch exists" = the `batch` hash field is **present** in Redis (even when it holds an
  empty list — that is the "all closed, waiting for «Обновить»" screen). "No batch" = the
  field is absent (never started / after a hard reset).
- `/start` (simplified):
  1. clean old chat messages + send a fresh screen (unchanged hygiene)
  2. batch field present → **just re-render it** (read `batch` ids + states from Redis;
     `build_batch_content`); absent → build the first batch from DB via the existing
     `load_batch` path, then persist + render.
  - `/start` does NOT touch DB (no reconcile, no rebuild) and does NOT change an existing
    list — even called-without-итог ids stay.
- `reconcile` is **removed**. Scope (grep `reconcile` to confirm all refs):
  - remove the call in `handlers/start.py` (currently `batch_service.reconcile(...)`)
  - remove `BatchService.reconcile` (`services/batch_service.py`)
  - remove `reconcile` from the `BatchFetcher` protocol (`services/protocols.py`) and any
    DI/provider wiring that references it
  - drop `BatchService` deps that become unused ONLY after removal (verify: `_call_marker`
    / `_assignment_fetcher` may still be used by `resume_batch`/`get_batch` — keep those)
  - Rationale: call results land via webhook; итог lands synchronously on click; the list
    no longer derives from DB status; a missed result self-heals (the girl stays
    blue/без-итога until the trainee sets one).

### 4. «Обновить / Новый список» (the only place the list changes)
Two existing handlers stay, both overwrite the Redis `batch` and both gate on the new
`_is_processed`:
- `on_new_batch` (button «Новый список», shown only when **all done**): server guard
  re-checks `all(_is_processed)` → fetch a fresh set from DB → reset call state →
  overwrite `batch` in Redis → re-render.
  - Note: when the all-done gate passes, there are **no un-called `assigned` contacts left**
    (a never-called contact has no итог → cannot be done), so the legacy "release old
    `assigned`" step releases nothing — `on_new_batch` is effectively "fetch new +
    overwrite Redis". Done contacts are already `called`/`hot`/`warm`/trashed in DB and
    simply drop out when the Redis batch is overwritten (no release needed).
- `on_refresh_batch` (button «🔄 Обновить» on the empty screen): just fetch the next batch
  + overwrite Redis + re-render (nothing to release).
- No commit-checkpoint needed here (§5 makes итог writes synchronous, so DB is already up
  to date before «Обновить» can be pressed).

### 5. Disposition (итог) persistence — synchronous + Redis mirror
- On итог click:
  1. write to DB **synchronously** (today's `apply_disposition` — full transactional
     logic: hot/warm + pipeline entry, or trash, or plain called+disposition)
  2. **mirror the итог into Redis call state** (new field on `ContactState` +
     `RedisCallState.set_disposition`) — so the list renders colour/«готово» from Redis
     only, no DB read in render
  3. fire-and-forget re-render (unchanged)
- DB write is single-digit ms; render is already background → screen stays instant.
- No background write / no «Обновить» commit-checkpoint / no crash-recovery machinery:
  the итог is in DB before the handler returns, so there is no lost-write hole. If DB is
  down, `apply_disposition` raises → handler surfaces a bilingual error (as today for
  `PipelineEntryWriteError`) → итог not counted as done → trainee retries. No silent loss.
- Redis blob field discipline (`RedisCallState`): `set_disposition` writes the
  `disposition` field; `set_result`/`set_error` must **carry forward** the existing
  `disposition` (read `existing.get("disposition")`); `set_calling` **clears** it
  (`disposition=None`) so a re-call (the `_CALL_AFTER_DISPOSITIONS` whitelist) puts her
  back "in work" → blue until a new итог.

### 6. Wrong phone → auto-trash (reuse existing path)
- When the trainee presses 📞 on a contact with an invalid stored number (the existing
  `WRONG_PHONE` before-call detection in `handlers/card.py::on_call`), the bot
  **automatically**:
  1. calls the **existing** `move_to_trash` RPC with reason `wrong_number` (the same path
     the manual «неверный номер» итог already uses — no new trash code)
  2. **mirrors the итог into Redis**: `call_state.set_disposition(tid, cid, "wrong_number")`
     so `_is_processed` → done and the colour rule (§2.2) → red
  3. shows a short bilingual toast ("неверный номер → в корзину") — not silent
- Rendering after auto-trash: the id stays in the Redis `batch`, so the list still draws her
  (red, done) from Redis only — no DB read. The DB row is now in `contacts_trash`; if the
  card is reopened it raises `ContactNotFoundError`, already handled gracefully. She leaves
  on the next «Обновить».
- This removes the "wrong phone has no итог" edge entirely: it now has a (bot-set) итог, so
  §1's `done == disposition is not None` needs no WRONG_PHONE special case.
- Note on the "bot never acts on its own" principle: acceptable here because there is no
  judgement to take from the trainee — the number is objectively unusable.

### 7. Pre-existing behaviour kept (NOT changed in this phase)
- System errors (NOMONEY/BUSYOUT) — blue, not done; resolve when a real call succeeds and
  the trainee sets an итог. Already blocks «Новый список» today — unchanged.

### 8. One-time data recovery (NOT in this phase — done manually)
- Already-stuck contacts (Baxtiniso & co: `called` + disposition NULL) returned to a
  workable state by hand on prod. Not part of the code/design.

## Edge cases (verified)
- Click итог then immediately `/start` or tab-switch → just a Redis re-render; no race
  (reconcile removed; DB write already committed synchronously).
- Done girl stays visible in the stable list (her colour) until «Обновить»; a
  wants_program girl is already in Потенциальные by then — acceptable (list = work window).
- "Dead" card (girl trashed / unassigned elsewhere) lingers until «Обновить»; if opened →
  `ContactNotFoundError` already handled gracefully → list does not break.
- First-ever `/start` (no Redis batch) → builds the first batch.

## Files affected (call_bot only)
- `models/call_state.py` — add `disposition: str | None` to `ContactState`.
- `repositories/redis_call_state.py` — `set_disposition` + read/write the new field in
  `set_result`/`set_error`/`get_state`/`get_batch_states` blobs.
- `features/trainee/render_batch.py` — change `_is_processed` body to
  `state.disposition is not None`; update `contact_button_style` (§2 precedence). Note a
  4th consumer of `_is_processed` here: the fresh-ad 📱 icon (`build_batch_keyboard`,
  `cid in fresh_ad_ids and not _is_processed(...)`) — now the icon shows until итог (intended).
- `features/trainee/handlers/disposition.py` — after `apply_disposition`, mirror итог into
  Redis.
- `features/trainee/handlers/card.py` (on_call) — wrong phone → auto `move_to_trash` +
  mirror + toast (reuse existing trash path).
- `features/trainee/handlers/start.py` — drop `reconcile`; re-render existing batch instead
  of rebuild; build only when no batch exists.
- `services/batch_service.py` — remove `reconcile` (and its now-unused wiring); `/start`
  path no longer rebuilds.
- Tests mirrored under `tests/call_bot/...` + a drift-lock test that "done" has ONE
  definition (no duplicated inline checks).

## Reuse / architecture
- Nothing goes to `libs/` — the обзвон list/«готово»/coloured-queue is обзвон-specific;
  Потенциальные has its own list (`compute_card_mode`). Extracting now = speculative
  abstraction (rule of three not met). Out of scope.
- Reuse the existing `move_to_trash` RPC for wrong-phone auto-trash (no new trash code).
- Keep "done" as a single function used by colour + all-done + guard (drift-locked).

## Spec sync (finalised as the LAST task of Execute — UPDATE existing pairs, no new files)
- `docs/call/batch-list.md` + `docs/call/system/batch-list.md` — new "done = итог" rule,
  blue-until-итог colours, stable list, simplified `/start`, «Обновить» gating.
- `docs/call/disposition.md` + `docs/call/system/disposition.md` — итог mirrored to Redis;
  wrong-phone → auto-trash.
- `docs/call/calling.md` + system, `docs/call/refresh.md` + system — touch where wrong
  phone / `/start` / «Обновить» behaviour is described.
- Manager specs stay English prose + RU/UZ string tables (UZ verbatim from `templates`);
  drift-lock for Cyrillic-outside-tables applies.

## Manager spec — draft (behaviour, non-technical)
- Список не меняется сам: кого взяли — те и есть, обзвоненные остаются в списке.
- Кнопка синяя, пока не выбран итог разговора; после итога — цвет результата.
- «Обновить список» появляется, только когда у всех выбран итог; приносит следующих.
- /start просто перерисовывает текущий список (или приносит первый, если списка нет).
- Неверный номер уходит в корзину сам, менеджеру показывается короткое уведомление.
(Every on-screen RU/UZ string sourced verbatim from `templates/*.py` at finalize time.)

## System spec — draft (technical)
- "done" predicate (single source), colour map, ContactState.disposition + Redis mirror.
- `/start` flow (re-render vs build-if-empty), `reconcile` removal.
- «Обновить»/«Новый список» fetch+overwrite-Redis (release is a no-op once all-done),
  all-done gate (button visibility + server guard).
- Disposition write path (sync DB + Redis mirror), error surface on DB failure.
- Wrong-phone → `move_to_trash(wrong_number)` reuse + Redis mirror + toast.

## Out of scope
- Merging обзвон/Потенциальные lists; any `libs/` extraction.
- Changing the wrong-phone CARD layout beyond the auto-trash trigger.
- The one-time data recovery of already-stuck contacts (manual).

## Testing notes (for the plan)
- Unit: done-predicate truth table (итог set / not set / trashed / system error / calling).
- Handler: итог click mirrors to Redis + DB; wrong-phone press auto-trashes + toast.
- `/start`: existing batch re-rendered unchanged (called-without-итог stays); empty → built.
- «Обновить»: blocked while any contact has no итог; releases + fetches when all done.
- Drift-lock: single "done" definition; reconcile removed.
