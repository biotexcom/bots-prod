# Обзвон — карточка читает итог из Redis (один источник правды) (design)

Date: 2026-06-08
Project: call_bot (обзвон / trainee dialing flow)
Status: design (awaiting plan)

## Problem

A trainee's call list freezes on a batch that can never be marked done, and one
girl's card shows no 📞 and no way to set an итог. Concrete prod case: Sabina
(tg 8542208463) — batch `[7805, 7807]`, 7807 stuck; same divergence found on
trainees 8600100901 (6 contacts) and 8922646511 (7 contacts) → **systemic**.

**Root cause (confirmed in code):** the card and the batch list read the итог
(disposition) from **two different stores**, and a re-call desyncs them:

1. When the trainee **re-calls** a contact that already has an итог,
   `RedisCallState.set_calling` (`call_bot/repositories/redis_call_state.py:97`)
   resets `disposition` to `None` in Redis — but the **DB keeps the old итог**.
2. The card renders the итог from the **DB**
   (`build_card_content` → `format_card_text(..., data.contact.disposition)`,
   `call_bot/features/trainee/render_card.py:278`). With a DB итог present, the
   card draws the "done" view (selected итог + ↩️ Назад, **no disposition
   buttons**) — so the trainee can never re-set the итог.
3. The «Новый список» refresh guard reads готово from **Redis**
   (`_is_processed(state)` → `state.disposition is not None`,
   `call_bot/features/trainee/render_batch.py:34`). With Redis итог `None`, the
   contact counts as **not processed** → guard blocks the refresh
   (`handlers/batch.py:105`) → list frozen.

Two sources of truth for the same fact (итог) that drift on re-call = deadlock.
Every other итог writer (manual disposition click, wrong-phone auto-trash at
`call_bot/services/call_service.py:116`) **mirrors** the итог into Redis
correctly — only the re-call path breaks the link. **This is NOT a TTL/expiry
issue**; the desync happens instantly on re-call.

## Core principle (locked)

**Redis `ContactState` is the single source of truth for what the obzvon UI
renders. The DB stays the durable business record, never read back for the
in-session card/list render.**

- The card stops reading `contact.disposition` for the готово/итог decision and
  reads `call_state.disposition` — the same field the batch list already uses.
- This fixes the deadlock *by design*: a re-call clears Redis итог → the card
  sees "fresh call result, no итог yet" → shows disposition buttons again → the
  trainee re-sets the итог → Redis+DB re-converge → готово.
- The DB итог keeps being written (status, pipeline, streak, analytics) — it is
  simply not a render input.

## New behaviour (full)

### 1. Card итог source = Redis
- `build_card_content` (`render_card.py:278`) passes
  `selected_disposition(data.call_state)` instead of `data.contact.disposition`.
  `selected_disposition(state)` is the single accessor (see §3) returning
  `Disposition | None` (converts the stored str). All downstream branches in
  `format_card_text` (selected-итог text, `show_call` after итог, `show_edit`,
  trash check) are unchanged — only the value's *origin* changes.

### 2. Disposition handler patches `call_state`, not `contact`
- `_on_disposition` (`handlers/disposition.py`) currently builds the immediate
  post-итог render via `replace(data, contact=patched_contact)`. After the fix
  the card reads `call_state.disposition`, so it MUST patch the call_state:
  `replace(data, call_state=replace(data.call_state, disposition=disposition))`.
  The Redis write (`call_state.set_disposition`) is unchanged — only the
  in-memory render copy changes. (The `contact` patch becomes dead for render;
  drop it.)

### 3. Extract the "ContactState → UI semantics" into one module (Variant B)
New module `call_bot/features/trainee/call_state_view.py` — pure functions over
`ContactState`, no I/O. It owns the single definition of every render decision
derived from call state, so card and list can never diverge again:

- `selected_disposition(state) -> Disposition | None` — **the source-of-truth
  accessor** (`Disposition(state.disposition) if state.disposition else None`).
- `is_processed(state) -> bool` — готово (moved verbatim from `render_batch`).
- `button_style(state) -> str` — list button colour (moved from `render_batch`).
- `show_call_after_disposition(disp) -> bool` + `_CALL_AFTER_DISPOSITIONS`
  (moved from `render_card`).
- `show_call_after_result(state) -> bool` + `_NO_CALL_COMBOS` (moved from
  `render_card`).

`render_card.py` and `render_batch.py` import from this module; their local
copies of the constants/predicates are removed. Behaviour is byte-identical —
this is a co-location refactor plus the §1 origin change.

### 4. Drift-lock test
Source-grep test (`tests/call_bot/features/trainee/`) asserting that neither
`render_card.py` nor `render_batch.py` reads `contact.disposition` /
`.contact.disposition` for the готово/итог decision — the одно-source rule
cannot silently regress. (Mirrors the existing `_is_processed` drift-lock
philosophy.)

### 5. Existing stuck trainees self-heal on deploy
After this ships, opening a currently-stuck contact's card reads
`call_state.disposition = None` + a real call result (NOANSWER/FAIL, not a
system error) → the card shows disposition buttons again → the trainee re-sets
the итог → 🔄 unblocks. So the manual Redis reset (data op) is only an **interim
relief before deploy**, not a required migration. (Sabina already reset; the
other two heal on deploy or can be reset for immediate relief — operational
choice, not part of this phase.)

## Edge cases (verified against code)

1. **Re-call after итог** → `set_calling` clears Redis итог → card shows
   disposition buttons (THE FIX). ✓
2. **Itог just picked** → handler patches `call_state` (§2) so the immediate
   render shows готово. ✓
3. **Webhook `CALL_END` after итог, no re-call** → `set_result` preserves the
   existing `disposition` (`redis_call_state.py:130`) → card готово. ✓
4. **Webhook / webapp-form render** → both fetch fresh `CardData` via
   `get_card_data` (call_state from Redis) and funnel through
   `build_card_content` → covered by §1, no separate итог read. ✓
5. **`on_call` CALLING state** → `replace(data, call_state=new_state)`,
   итог `None`, `started_at` set → CALLING branch, итог not shown. ✓
6. **Trash / hot / warm dispositions** → mirrored via `set_disposition`; contact
   leaves the obzvon list on next `/start` (status no longer `assigned`). ✓
7. **Wrong-phone auto-trash** → already mirrors `WRONG_NUMBER` into Redis
   (`call_service.py:116`) — consistent with the new rule. ✓
8. **Redis lost (TTL 7d / flush)** → empty `ContactState` → card shows the
   initial 📞 view. Cannot surface a wrong итог because `resume_batch` only
   resumes `status='assigned'` (un-called) contacts; a `called`+итог contact is
   never re-listed after a Redis-loss `/start`. Self-heals. (Side-check only —
   NOT the bug.) ✓

## Files affected (call_bot only)
- `call_bot/features/trainee/call_state_view.py` — **new** module (§3).
- `call_bot/features/trainee/render_card.py` — read итог from call_state (§1);
  import predicates/constants from `call_state_view`; drop local copies.
- `call_bot/features/trainee/render_batch.py` — import `is_processed` /
  `button_style` from `call_state_view`; drop local copies.
- `call_bot/features/trainee/handlers/disposition.py` — patch `call_state` for
  the post-итог render (§2).
- `tests/call_bot/features/trainee/` — drift-lock (§4) + behaviour tests
  (re-call → buttons reappear; готово consistency; webhook-preserve).

No DB schema change. No migration. No Redis schema change (`disposition` field
already exists in the blob and in `ContactState`). No change to services other
than the handler render copy.

## Reuse / architecture
- `call_state_view.py` is the cohesive home for "ContactState → UI", consumed by
  both renderers (DRY, single source of truth). Pure functions → trivially unit
  tested, no DI, no I/O — easy future debugging/extension.
- No new abstraction layers, no speculative generality (YAGNI): it only
  consolidates logic that already exists in two files plus the one origin fix.
- Type boundary: `ContactState.disposition` is `str | None`; the accessor
  converts to `Disposition` so `format_card_text` keeps its `Disposition | None`
  signature and mypy stays clean.

## Spec sync (finalised as the LAST task of Execute — UPDATE existing pairs)
This changes observable behaviour (a re-called girl regains disposition buttons
instead of freezing). Update the existing обзвон card pair — do NOT create new
files:
- Manager spec (`docs/call/<card-feature>.md`): add the outcome "после повторного
  звонка по той же девушке снова появляются кнопки итога" to the relevant
  card-result section; RU/UZ строки taken verbatim from code, no new strings
  expected.
- System spec (`docs/call/system/<card-feature>.md`): document "card renders
  готово/итог from Redis `ContactState` only; DB is the durable record, not a
  render input; `call_state_view` is the single decision module" + the
  re-call→clears-итог flow + the drift-lock.
- Confirm the exact existing pair filenames during Plan (likely the card /
  disposition spec from the call-skills-rewrite phase).

## Out of scope
- The ad-lead-on-non-ad-trainee anomaly (8412/Nigina assigned to Sabina though
  `receives_ad_leads=false`) — separate issue, left as-is per owner.
- Manual Redis reset of the other stuck trainees — operational, not code (they
  self-heal on deploy per §5).
- Any change to DB itог semantics, streak, pipeline, or the refresh guard logic
  itself.

## Testing notes (for the plan)
- Unit (`call_state_view`): `is_processed`, `button_style`, `show_call_*`,
  `selected_disposition` — parametrized over итог values + call results
  (including the no_answer/unavailable/phone_off/busy and FAIL/1 cases from prod).
- Handler-integration (MockTelegramBot): call → итог → готово shown; **re-call →
  disposition buttons reappear** (the regression that proves the deadlock is
  gone); webhook `CALL_END` after итог preserves готово.
- Drift-lock: source-grep render files for `contact.disposition`.
- All existing card/batch render tests must stay green (behaviour byte-identical
  except the re-call case).
