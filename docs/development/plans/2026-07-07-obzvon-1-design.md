# obzvon-1 — design

> Phase **Обзвон-1** = seed parts **A + E + G**. No migration, no LLM, no external API —
> pure presentation + one handler split inside `apps/call_bot/`. Absorbs & supersedes the
> deleted Phase 83. Seed of record: `docs/development/plans/2026-07-07-obzvon-disposition-redesign-archive.md`
> (owner decisions closed there, §"Решения владельца"). Follow-ups Обзвон-2 (LLM triage «Другое» +
> migration + snooze) and Обзвон-3 (trash recovery) are OUT of this phase.

## 1. Problem

### Context
The обзвон "not-reached" card is noisy and unsafe. Three concrete defects, all confirmed against
code + 741 call recordings (`others/call-audio/`):

1. **"Unknown error" for real calls.** `call_result_text` falls back to `call_result_unknown()`
   ("⚠️ Неизвестная ошибка") for any `(state, cause)` not in a 7-entry dict
   (`contact_card.py:178-188`, `_RESULT_BY_COMBO:247`). Uzbek carriers emit many `FAIL/*` causes
   (18/27/28/31/65 …) we never enumerated → the trainee sees a scary "unknown error" for an
   ordinary un-reached call.
2. **Seven near-identical buttons.** The not-reached layout shows 7 buttons
   (`_NOT_REACHED_BUTTONS`, `render_card.py:202`); four of them (`no_answer`, `busy`, `phone_off`,
   `unavailable`) map to the *same* fate (`called`, +3-day return, +streak — `disposition.md`
   fate table) and are indistinguishable in practice (carrier prompts are heard in a jumble;
   `unitalk-api.md` "cause=16 is unreliable").
3. **No confirmation before an irreversible outcome.** A single tap applies immediately
   (`_on_disposition` → `apply_disposition`), including `move_to_trash` for `not_exists` /
   `wrong_number`. A mis-tap trashes a live lead with no undo on the card.

Cause-code reliability is settled: of 741 recordings only `FAIL/1` is a reliable "dead number"
(12/12); everything else the operator hears mixed. So auto-trash must be `FAIL/1`-only.

### Decision drivers (→ scoring criteria)
- **D1 Reliability** — never auto-trash a live number; only `FAIL/1` is auto-fatal.
- **D2 Safety** — every итог (especially trash) requires an explicit confirm tap.
- **D3 Clarity** — a bold state header + 4 buttons, not a plain line + 7 buttons.
- **D4 Durability** — an in-progress confirm survives a **board re-render** (duplicate/late
  webhook) AND a **bot restart** (Redis state rule, CLAUDE.md "During development").
- **D5 Reuse / YAGNI** — extend existing machinery; no new Redis key, no FSM, no new service.
- **D6 Backward-read** — retired dispositions stay readable in old DB rows and analytics.

### Success criteria
- An unseen `(state, cause)` renders "📞 Не дозвонилась" (not "Неизвестная ошибка"); a genuinely
  novel combo still emits `unknown_call_combo` to the error topic (visibility belt kept).
- Only `(FAIL, 1)` auto-trashes; every other outcome shows the not-reached layout with no auto-trash.
- Not-reached layout = 4 buttons; both layouts show a bold state header.
- Tapping any итог shows a confirm question + 2 blue buttons; the итог is written only on ✅.
- The pending confirm survives a concurrent card re-render and a bot restart.
- `busy`/`phone_off`/`unavailable` disappear from the UI but keep classifying old rows.
- Suite green (`pytest tests/apps/call_bot/ tests/libs/`), incl. UZ-branch + drift-lock updates.

### Out of scope
`other` / LLM triage / `snooze` / migration 021 / `contact_triage_events` (**Обзвон-2**); trash
recovery of ~3630 numbers (**Обзвон-3**); `already_client` (owner-deferred); any change to
`assign_batch` / `STREAK_DISPOSITIONS` / the `noanswer_streak` column; the call-button-reappear
logic (`_CALL_AFTER_DISPOSITIONS` / `_NO_CALL_COMBOS`) stays as-is.

## 2. Decision

Three independent slices; only the confirm mechanism (G) had a real design fork.

### 2.1 A — state-aware result text + widened known-combos
`call_result_text` keeps the explicit dict for the *special* combos and gains a **state-aware
fallback** instead of a blanket "unknown": any `NOANSWER` / `BUSY` / `FAIL` (except `FAIL/1`) →
"📞 Не дозвонилась"; `FAIL/1` → "❌ не существует" (the only auto-trash); `ANSWER` → reached;
`NOMONEY`/`BUSYOUT`/`UNKNOWN`/else → the existing unknown text. `_KNOWN_COMBOS` gains the seen
`FAIL/*` causes so `unknown_call_combo` stops firing on them, while a truly novel combo still logs
(belt). This is the whole of "A" — no cause-code business logic beyond text + logging.

### 2.2 E — 7→4 merge, reuse `no_answer`, retire three to LEGACY
`_NOT_REACHED_BUTTONS` drops to `[no_answer, blocked, not_exists, wrong_number]`. The merged
button **reuses the existing `no_answer` disposition** (identical fate) — no new enum value, no
`assign_batch`/STREAK change. `busy`/`phone_off`/`unavailable` are removed from the UI but stay in
the `Disposition` enum with a LEGACY comment (backward-read, D6): old rows still classify, a stale
cached keyboard that emits one still applies correctly. `btn_no_answer` is relabelled
"📵 Не дозвонилась / Bog'lana olmadi" (this label is also the "Выбранный статус:" text via the
shared `_SELECTED_TEXT` map → updates for free).

### 2.3 F — bold state header
In the buttons-shown state (result set, no итог yet) the plain result line is **replaced** by a
bold header: not-reached → "**📞 Не дозвонилась — выберите причину**", answered →
"**✅ Дозвонилась (N сек)**" (icon 📞 ≠ the button's 📵, per seed §E). State-2 (итог chosen) keeps
its "**Результат звонка:** …" section, now fed by the state-aware combo text from 2.1.

### 2.4 G — confirm via pending итог on the `ContactState` Redis blob (the fork)

| Option | D4 reload-safe | D4 restart-safe | D5 reuse | Verdict |
|---|---|---|---|---|
| **A. Stateless callback round-trip** (pending lives only in the ✅ button's `callback_data`) | ✗ lost on any re-render | ✓ (button persists) but moot | highest (0 storage) | **rejected** — a duplicate/late `CALL_END` re-render silently drops the confirm; cannot be made to survive |
| **B. Pending итог on `ContactState` blob** (Redis) | ✓ render re-derives confirm | ✓ Redis survives restart | high (+1 field, setter cloned from `set_disposition`) | **CHOSEN** |
| C. New Redis key / FSM preconfirm | ✓ | ✓ | low (new key/cleanup, or FSM on a callback-only surface) | rejected — heavier, off-pattern |

**Why B.** The обзвон card already derives *everything* from the Redis `ContactState` blob
(`disposition.md` "Render source of truth"), so the confirm belongs there too: any re-render
(`render_if_active` on a duplicate webhook, `/start`, opening the card again) re-reads the blob and
redraws the confirm; a bot restart is identical (blob is external). Reuse is a one-field extension:
`set_pending_disposition` is a line-for-line clone of `set_disposition` (:177), and the existing
blob-clear discipline (`set_calling`/`set_result`/`set_error` list fields explicitly) is where
pending is cleared. The ✅ path reuses `_on_disposition` unchanged. `libs/flows/preconfirm.py` was
evaluated and rejected: it is an aiogram-FSM flow, but the trainee surface is deliberately
callback-only (`handlers/__init__.py`) — bolting FSM on is heavier and off-pattern.

**Flow.** Tap итог → `disp_ask` writes `pending_disposition` + re-renders → confirm card
("«label»?" bold + [✅ Да / 🗑 Да, в корзину] [◀ Нет], all `primary`). ✅ → existing `disposition`
apply path (which clears pending). ◀ Нет → `disp_back` clears pending + re-renders the button list.
Nothing is written to DB until ✅ (partial-flow safety). A genuinely *new* result (`set_result`)
clears pending, so a stale confirm for an old result is correctly dropped.

## 3. Changes — overview

| № | What changes | Files |
|---|---|---|
| 1 | State-aware fallback in `call_result_text`; remap not-reached combos to a new "📞 Не дозвонилась" text; `FAIL/41` no longer "оборвался" | `features/trainee/templates/contact_card.py` |
| 2 | Widen `_KNOWN_COMBOS` (FAIL 18/27/28/31/65); keep novel-combo belt | `api/routes/call_end.py` |
| 3 | `_NOT_REACHED_BUTTONS` → 4 (`no_answer`, `blocked`, `not_exists`, `wrong_number`) | `features/trainee/render_card.py` |
| 4 | Relabel `btn_no_answer` → "📵 Не дозвонилась / Bog'lana olmadi" | `features/trainee/templates/disposition.py` |
| 5 | LEGACY comment on `Disposition.BUSY/PHONE_OFF/UNAVAILABLE` (keep in enum) | `libs/models/enums.py` |
| 6 | Bold state header in buttons-shown state (answer + not-reached variants) | `features/trainee/templates/contact_card.py`, `features/trainee/render_card.py` |
| 7 | `ContactState.pending_disposition: str \| None = None` | `models/call_state.py` |
| 8 | `set_pending_disposition` (clone of `set_disposition`); clear pending in `set_calling`/`set_result`/`set_error`/`set_disposition`; read in `get_state`/`get_batch_states` | `repositories/redis_call_state.py` |
| 9 | Render branch: `pending_disposition` set → confirm flags; `build_card_keyboard` builds the 2-button confirm kb; itog buttons emit `disp_ask` | `features/trainee/render_card.py`, `models/render_flags.py` |
| 10 | Handlers `disp_ask` (write pending + render) and `disp_back` (clear pending + render); ✅ reuses existing `disposition` apply handler | `features/trainee/handlers/disposition.py` |
| 11 | Confirm templates: `confirm_question(disp)`, `btn_confirm_yes`, `btn_confirm_yes_trash`, `btn_confirm_no` | `features/trainee/templates/disposition.py` (or `contact_card.py`) |
| 12 | Tests + drift-locks: `test_render_disposition.py` (counts 7→4, `"disposition"`→`"disp_ask"`), `test_disposition_handler.py`, `test_render_card_primary.py`, `test_templates.py`, `test_disposition_templates.py`; new confirm-flow + restart-survives + UZ-branch tests | `tests/apps/call_bot/...` |
| 13 | Knowledge-sync (Execute, docs of shipped code): `docs/system/apps/call/disposition.md` (4 buttons, LEGACY, confirm step), `sip-cause-codes.md` (state-aware default); manager skill `ai/surfaces/qa-assistant/call/skills/call-disposition/SKILL.md` | docs + skill |

## 4. Detail

### 4.1 (№1) State-aware result text
`contact_card.py`:
- Add `call_result_not_reached()` → `_t(ru="📞 Не дозвонилась", uz="📞 Bog'lana olmadi")`.
- `_RESULT_BY_COMBO`: keep `("ANSWER",16)→reached`, `("FAIL",1)→dead_number`, `("NOMONEY",16)→nomoney`,
  `("BUSYOUT",16)→busyout`. Remap `("NOANSWER",16)` and `("BUSY",17)` → `not_reached`; drop
  `("FAIL",41)→dropped` (now handled by the fallback as not-reached).
- `call_result_text` fallback (replaces `return call_result_unknown()`):
  ```
  fn = _RESULT_BY_COMBO.get((unitalk_state, cause))
  if fn: return fn(seconds_talk)
  if unitalk_state in {"NOANSWER", "BUSY", "FAIL"}:  # FAIL/1 already caught above
      return ContactCardTemplates.call_result_not_reached()
  if unitalk_state == "ANSWER":
      return ContactCardTemplates.call_result_reached(seconds_talk=seconds_talk)
  return ContactCardTemplates.call_result_unknown()
  ```
- `call_result_busy` / `call_result_no_answer` / `call_result_dropped` become unused by the combo
  map (may retain for tests/history); flag as such — do not delete blindly (grep callers in Execute).

### 4.2 (№2) `_KNOWN_COMBOS`
`call_end.py`: add `("FAIL",18),("FAIL",27),("FAIL",28),("FAIL",31),("FAIL",65)` to the frozenset.
`_check_alerts` logic is unchanged: `cause is not None and (state,cause) not in _KNOWN_COMBOS` still
fires `logger.error("unknown_call_combo")` for a truly novel combo (visibility belt intact). Card
text is already sane for those via 4.1, so a novel combo is logged *and* renders normally.

### 4.3 (№3, №4, №5) 7→4 merge + LEGACY
- `render_card.py::_NOT_REACHED_BUTTONS = [(NO_ANSWER, btn_no_answer), (BLOCKED, btn_blocked),
  (NOT_EXISTS, btn_not_exists), (WRONG_NUMBER, btn_wrong_number)]`.
- `disposition.py::btn_no_answer` → `_t(ru="📵 Не дозвонилась", uz="📵 Bog'lana olmadi")`. The
  `_SELECTED_TEXT["no_answer"]` map already points at `btn_no_answer` → State-2 text updates for free.
- `enums.py` — comment above the three members:
  `# LEGACY (since 2026-07): not written from the UI after the "Не дозвонилась" merge; DO NOT`
  `# DELETE — old DB rows/analytics carry them and assign_batch/STREAK still classify them.`
  `NOT_REACHED_DISPOSITIONS` / `STREAK_DISPOSITIONS` frozensets keep all members (classify old rows).

### 4.4 (№6) Bold header
`contact_card.py`: add `header_not_reached()` → `_t(ru="<b>📞 Не дозвонилась — выберите причину</b>",
uz="<b>📞 Bog'lana olmadi — sababni tanlang</b>")` and `header_answered(seconds)` →
`_t(ru=f"<b>✅ Дозвонилась ({seconds} сек)</b>", uz=f"<b>✅ Javob berdi ({seconds} sek)</b>")`.
Card is HTML (`infra.py:93` bot default `parse_mode=HTML`; `edit_message.py:31` default HTML), so `<b>`
renders. In `render_card.py::format_card_text`, the buttons-shown branch sets `result_text` to
`header_answered(seconds_talk)` (answer) or `header_not_reached()` (not-reached) instead of the plain
combo text. State-1 shows the bold header above the buttons; the combo text stays in State-2 only.

### 4.5 (№7, №8) Blob field + discipline
`call_state.py`: `pending_disposition: str | None = None` (beside `disposition`).

`redis_call_state.py` — blob-clear discipline table (the single correctness-critical spot):

| Method | pending_disposition |
|---|---|
| `set_pending_disposition(tid, cid, disp \| None)` **(new)** | set to `disp` (or None to clear); mutate-pattern clone of `set_disposition` |
| `set_calling` (:92 dict) | `None` — a (re-)call wipes any pending confirm |
| `set_result` (:120 dict) | `None` — a fresh result drops a stale confirm |
| `set_error` (:148 dict) | `None` |
| `set_disposition` (:186 apply) | `None` — итог now final, confirm consumed |
| `get_state` (:201) / `get_batch_states` (:236) | `data.get("pending_disposition")` |

Restart-safety falls out for free: the blob lives in Redis hash `call:state:{tid}`; the next render
after restart re-reads it and redraws the confirm.

### 4.6 (№9) Render branch + flags
`render_flags.py::CardFlags`: add `confirm_disposition: Disposition | None = None`.
`render_card.py::format_card_text`, inside `if call_state.result is not None:` and after the
`disposition is not None` (State-2) return, BEFORE the `not in SYSTEM_ERRORS` block:
```
if call_state.result not in SYSTEM_ERRORS:
    pending = <Disposition|None from call_state.pending_disposition, defensive parse>
    if pending is not None:                      # confirm card
        return card_text, CardFlags(
            has_result=True,
            result_text=ContactCardTemplates.confirm_question(pending),  # bold "«label»?"
            confirm_disposition=pending,
            show_back=False,
        )
    is_answer = call_state.result == CallResult.ANSWER               # buttons card
    return card_text, CardFlags(
        has_result=True,
        result_text=(header_answered(seconds) if is_answer else header_not_reached()),
        show_disposition=True,
        disposition_type="answer" if is_answer else "not_reached",
        show_back=False,
    )
```
Parse `pending_disposition` via the same defensive `Disposition(raw)` / `ValueError→None` guard as
`selected_disposition` (a corrupt blob self-heals to the buttons card, never crashes).

`build_card_keyboard`: when `flags.confirm_disposition` → build the confirm keyboard:
row1 = [✅ Да | 🗑 Да, в корзину] (trash iff `confirm_disposition in TRASH_DISPOSITIONS`) with
`TraineeAction(action="disposition", contact_id, value=confirm_disposition)` — the **existing apply
action**; row2 = [◀ Нет] with `TraineeAction(action="disp_back", contact_id)`. All `style="primary"`.

`build_disposition_keyboard`: itog buttons now emit `action="disp_ask"` (was `"disposition"`).
Callback budget: `trainee:disp_ask:{id}:{value}` ≈ 38 bytes ≤ 64 (shorter than today's `disposition`).

### 4.7 (№10) Handlers
`handlers/disposition.py`:
- **`disp_ask`** (new, `TraineeAction.filter(F.action == "disp_ask")`): fetch card data (same
  `card_fetcher` + `except* ContactNotFoundError` guard as `_on_disposition`) → `await
  call_state.set_pending_disposition(tid, contact_id, value)` → `fire_and_forget_render` with
  `replace(data, call_state=replace(data.call_state, pending_disposition=value))` (immediate confirm,
  mirrors the existing post-итог patch at `disposition.py:82`).
- **`disp_back`** (new, `F.action == "disp_back"`): `set_pending_disposition(tid, contact_id, None)`
  → fetch → render (buttons card).
- **✅ / 🗑** reuse the existing `on_disposition` (`F.action == "disposition"`) — unchanged; its
  `set_disposition` now also clears pending. The only other emitter of `action="disposition"` was
  `build_disposition_keyboard`, which now emits `disp_ask`, so `disposition` fires only from confirm-✅.
- Behavioural logs (logging.md §4): `disp_ask` emits e.g. `disposition_confirm_shown`
  (contact_id, disposition); `disp_back` emits `disposition_confirm_cancelled`. Raw button capture
  is already handled centrally by `BehaviourLogMiddleware`.

### 4.8 (№11) Confirm templates
`DispositionTemplates`: `confirm_question(disposition)` → bold `f"<b>«{label}»?</b>"` where `label`
is the disposition's own button text via `_SELECTED_TEXT` (reuse); `btn_confirm_yes()` → "✅ Да /
✅ Ha"; `btn_confirm_yes_trash()` → "🗑 Да, в корзину / 🗑 Ha, savatga"; `btn_confirm_no()` →
"◀ Нет / ◀ Yo'q". Every method has a UZ branch + a `_lang_var.set("uz")` test (templates.md §11).

### 4.9 (№12, №13) Tests + knowledge-sync
Drift-locks to update: `test_render_disposition.py` (`build_disposition_keyboard_not_reached`
7→4; `"disposition" in callback_data` → `"disp_ask"`). New tests: confirm shows on `disp_ask`;
✅ applies + clears pending; ◀ Нет clears pending → buttons; **pending survives a re-render**
(render again from the same blob → still confirm); **pending survives "restart"** (re-read blob via a
fresh `RedisCallState` → still confirm); trash confirm shows 🗑 label; state-aware text for an unseen
`FAIL/99`; UZ branches. Knowledge-sync files are edited in Execute (they document shipped code).

## 5. Grill results

Pre-mortem ("3 months later, this failed — why?") + red-team:

- **Duplicate/late `CALL_END` while confirm is up.** `render_if_active` calls `set_result` (same
  result) → per 4.5 `set_result` clears pending → confirm is dropped back to the buttons card. Safe
  (nothing applied, re-tappable) and arguably correct ("state refreshed"). *Accepted.* If we later
  want confirm to survive an identical re-store, `set_result` would carry pending forward when the
  result is unchanged — deliberately NOT done now (keeps the clear rule simple; a genuine new result
  must drop the stale confirm). Documented as accepted behaviour.
- **Stale cached keyboard after deploy.** An on-screen pre-deploy card still emits
  `action="disposition"` directly from an itog button → applies immediately, **skipping confirm**,
  one time, for cards already open at deploy. No crash, correct итог. *Accepted* (transient, self-heals
  on next render). Same class: a stale keyboard emitting `busy`/`phone_off`/`unavailable` still
  applies (LEGACY kept) → 3-day/streak fate, correct. *This is exactly why 4.3 keeps them in the enum.*
- **Corrupt `pending_disposition` blob.** Defensive `Disposition(raw)`/`ValueError→None` (4.6) →
  falls through to the buttons card; never crashes the render (mirrors `selected_disposition`).
- **Confirm on a pipeline итог (`wants_program`/`thinking`).** ✅ runs the existing atomic
  `_apply_pipeline_disposition`; confirm only gates the trigger, the transaction is untouched. A
  `PipelineEntryWriteError` still surfaces the bilingual popup + `logger.exception` (no silent
  failure). *Unchanged.*
- **Inversion (what guarantees failure?).** Storing pending anywhere but the render's source-of-truth
  blob (a second Redis key / FSM / callback-only) would reintroduce a "which store wins on re-render"
  race — precisely what B avoids by having one source. *Not doing it.*
- **`show_call`/streak drift.** `no_answer` stays in `_CALL_AFTER_DISPOSITIONS` (`call_state_view.py:87`)
  → 📞 still reappears; STREAK/assign unchanged. Verified, no change needed.
- **Prerequisite feasibility.** No migration, no external setup, no owner-side dependency — all in
  `apps/call_bot/` + one `libs/models/enums.py` comment. Feasible within appetite.

## 6. Self-review
Author self-review (main context, no subagent) passed: no duplication (confirm reuses the apply
path + blob discipline; header/text are single templates); single source of truth for pending (the
`ContactState` blob) — no contention/SPOF added; no section contradictions (combo remap in 4.1 aligns
with header wording in 4.4 and fate table unchanged); scope is one medium phase (A+E+G, no migration),
not over-large; every card state (buttons / confirm / applied / system-error / calling / initial)
covered; assumptions verified against read code (`parse_mode=HTML`, Redis blob restart-safety, sole
emitter of `action="disposition"`, callback byte budget). Fixed inline while drafting: dropped the
round-trip render-parameter approach in favour of the blob field (removes 4-function parameter
threading).

## 7. Out of scope
See §1 "Out of scope". Restated: `other`/LLM/snooze/migration (Обзвон-2), trash recovery (Обзвон-3),
`already_client`, and any change to `assign_batch`/STREAK/`noanswer_streak` or the call-reappear rules.
