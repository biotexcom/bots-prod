# Phase B — Phones & dialability — design (2026-06-02)

Self-contained design for ONE phase (split from the combined trainee-fixes draft).
**Scope:** Bug 1, Bug 2, and the `has_uz_phone` model — phone input + the "only an
Uzbek number is dialable" rule. Includes a **DB migration**, **webapp** changes,
**ad-intake**, and supersedes the W2 `parked` branch.
Phase A (card/normalizer fixes) is a SEPARATE design:
`docs/plans/2026-06-02-phaseA-card-normalizer-design.md`.

Specs (manager + system pair) are written/refreshed as the FINAL task of Execute.

Bugs/feature in this phase:
- **Bug 1** — accept a phone WITHOUT the leading «+».
- **Bug 2** — bot fills the webapp form in TWO fields (country + local), auto-detected,
  validated against the 7 supported countries.
- **Feature `has_uz_phone`** — only a contact with an Uzbek number is dialable;
  foreign-only contacts drop out of обзвон. Migration + queue filter + webapp + ad-intake.

⚠️ Bug 1 is the "+ optional" half of Bug 2's country logic — plan them together.

---

## Bug 1 — phone input: stop requiring the leading `+`

### Problem
In «➕ Добавить анкету» the phone-input validation rejects any number that
does not start with `+` and shows «⚠️ Номер должен начинаться с + / Raqam +
bilan boshlanishi kerak». Managers type `998500159215` without `+` and get
blocked. Evidence: screenshot 2026-06-02, input `998500159215` rejected.

### Decision
Accept both `+998500159215` and `998500159215` (same number, with/without `+`).
The bot prepends `+` itself when missing, then validates. The
«должен начинаться с +» message is removed (no longer a failure).

### Files
- `call_bot/features/trainee/handlers/add_contact.py:46` `_validate_phone` —
  replace the `if not raw.startswith("+"): return phone_no_plus()` early-return.
- `call_bot/features/trainee/templates/batch_list.py:96` `phone_no_plus()` —
  dead, remove.

(Folded into Bug 2's country logic — see below; Bug 1 is the "+ optional" half.)

---

## Bug 2 — bot fills the form in two fields (country + local), auto-detected

### How the form stores a phone
The webapp form holds a phone as TWO parts:
1. **Country** — a picker (flag + dial code) limited to **7 countries**:
   🇺🇿 +998, 🇰🇿 +7, 🇺🇦 +380, 🇲🇩 +373, 🇷🇺 +7, 🇹🇷 +90, 🇰🇬 +996
   (`webapp/src/i18n.js:148-154`, `webapp/src/phone-validation.js:3-12`).
2. **Local digits** — digits WITHOUT the country code. UZ expects exactly 9.

### Problem
The add-contact flow opens the form with `?phone=<full number>`
(`call_bot/.../add_contact.py:198`, `webapp/app.js:77`). It puts the WHOLE number
(`998500159215`, 12 digits) into the local-digits field with country hard-coded
`UZ` (`webapp/app.js:88-99`). The UZ field wants 9 digits → `phone_wrong_length`
→ cannot save. This is the screenshot error.

### Decision
The bot splits the entered number into **(country, local part)** via
`phonenumbers` and passes BOTH to the form (e.g. `?phone=500159215&country=UZ`):
- **Country field** is auto-selected from the dial code (998 → 🇺🇿, 7 → 🇰🇿/🇷🇺, …).
- **Local field** gets the number WITHOUT the country code (`500159215`).
So the form opens already correct; no manual fix, no "wrong length".

### Validation — two distinct messages (Variant A: whitelist + reject)
The 7 countries are the single supported set (bot + form + server). At entry:
1. **Invalid number** (junk / wrong length) → «⚠️ Неверный номер / Noto'g'ri raqam».
2. **Valid number but country not in the 7** (e.g. 🇩🇪 +49) → «⚠️ Этот код страны
   не поддерживается. Доступны: 🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬» / UZ equivalent.
On either, the bot does NOT open the form — the manager corrects the input.
Exact texts are template-level polish, finalised at implementation.

### Files
- `call_bot/features/trainee/handlers/add_contact.py` — `_validate_phone` +
  the webapp URL build (`:198`): detect country via `phonenumbers`, check it is
  one of the 7, pass `phone=<national>` + `country=<ISO>`.
- `webapp/app.js:77-99` — read the `country` param; use it instead of hard-coded
  `UZ`; put the local part into the digits field.
- Supported-country list — one shared source reused by bot, form, server.

## Feature — `has_uz_phone`: only an Uzbek number makes a contact dialable

### The one rule
Telephony dials the **primary** number (`card.py:110` → `primary_phone(...)`),
and only an Uzbek mobile is dialable. Therefore:
- A contact with **≥1 Uzbek** number is **dialable** → its primary is an Uzbek
  number → normal обзвон.
- A contact with **0 Uzbek** numbers (all foreign) is **not dialable** → never
  shown in the обзвон list. (No new status — see below.)

### `has_uz_phone` is a derived boolean, NOT a status
A new column `contacts.has_uz_phone boolean`. It is recomputed on EVERY phone
write by one shared function. Status (`new/assigned/called/hot/warm/...`) is
**never** touched — avoids the collision where a `warm` contact that loses its
Uzbek number would otherwise fall out of the Потенциальные list (which filters
`status IN ('hot','warm')`, `contact_potential_repo.py:26-27`).

### The shared function `normalize_phones(phones) -> (phones, has_uz_phone)`
Replaces `_validate_phones` (`call_bot/services/contact_form_service.py:192`).
Plain-language algorithm:
1. Validate every phone is a real number (any of the 7 countries), else reject.
   Keep the existing `phonenumbers.parse`/`is_valid` loop (`:209-218`).
   **Remove** the old `primary_must_be_uz` check (`:201-207`).
2. Find the Uzbek numbers (`parse_uz_phone(p) is not None`). `has_uz_phone` =
   "at least one Uzbek".
3. **Keep the dialed ⭐ on an Uzbek number** — the ONLY place the star moves:
   - If there IS an Uzbek number AND the current ⭐ is missing OR sits on a
     foreign number → set ⭐ on the first Uzbek number, clear it elsewhere.
   - If the ⭐ is already on an Uzbek number → leave it (respects the manager's
     choice between several Uzbek numbers).
   - If there is NO Uzbek number → leave the ⭐ wherever (default: the first
     number); it is never dialed anyway.
4. Return the corrected phones + `has_uz_phone`.

### Primary rule, in words (for the spec)
- One number → it is the primary (any country).
- Several numbers → the manager may make any of them primary (the form no longer
  blocks foreign).
- On save the server guarantees: **if an Uzbek number exists, the ⭐ ends up on
  an Uzbek number** (manager's Uzbek choice respected, else the first Uzbek).
  If no Uzbek exists, the ⭐ stays where the manager left it / first number.

### Cases where the server moves ⭐ to an Uzbek number
All reached through the form (create or edit):
1. Manager marked ⭐ on a foreign number while an Uzbek number is in the list.
2. No ⭐ marked at all, but an Uzbek number is in the list.
3. Manager **edited the digits** of the ⭐ Uzbek number into a foreign one, but
   another Uzbek number remains → ⭐ moves to that one.
NOT moved: ⭐ already on an Uzbek number (incl. choosing among several Uzbek);
or no Uzbek number at all.

### The 3 phone-write entry points (all call `normalize_phones`)
| Code | Surface | Manager action |
|---|---|---|
| `contact_form_service.create_contact:158` | POST form | ➕ Добавить анкету (from обзвон) |
| `contact_form_service.update_form:117` | PUT form | ✏️ Изменить — from обзвон AND from потенциальные (same endpoint) |
| `ad_telegram` `ad_intake_repo.replace_primary_phone_on_conn:120` | ad intake | заявка с рекламы (always one Uzbek → ⭐ on it) |

Points 1-2 also write `contacts.has_uz_phone` and persist the corrected ⭐.
Point 3: the public ad form already accepts ONLY Uzbek (`docs/ad_telegram/ad-intake.md` §4.3),
so an ad lead is always dialable; route it through the same helper for uniformity.

### Client changes (form no longer blocks foreign primary)
- `webapp/src/ui/screens/phone-edit.js:213-219` (`onDone`) — remove the
  `primary_must_be_uz` block.
- `webapp/src/ui/screens/phone-edit.js:258-264` (`onMakePrimary`) — remove the
  `currentCountry !== "UZ"` block.
Now ⭐ can be tapped on any number; the server fixes it on save.
The delete guards stay as-is (`phone-manager.js:62-66`): cannot delete the
primary, cannot delete the last phone — so a contact never reaches zero phones,
and the ONLY way to lose the last Uzbek is editing its digits into a foreign one.

### Server changes
- `contact_form_service.py:201-207` — drop `primary_must_be_uz`; the new
  function enforces the ⭐-on-Uzbek invariant instead of rejecting.
- Persist `has_uz_phone` on create (`contact_repo.create_contact_on_conn:500`
  gets the new column) and on update.

### Migration
- Add `contacts.has_uz_phone boolean NOT NULL DEFAULT false`, backfilled from
  existing phones (true where the contact has a `parse_uz_phone`-valid number).
  Backwards-read safe (new column, old code ignores it).

### Обзвон queue filter
- `db/migrations/call_bot/006_callback_recycle.sql` `assign_batch` — add
  `AND c.has_uz_phone = true` so non-dialable contacts are never handed out.
  (New migration `NNN_*.sql`; never edit an applied one.)

### Behaviour that does NOT change
- Manually-added woman → `hot` / Потенциальные (`contact_repo.py:516-527`), not
  обзвон, not archive — exactly as today. With an Uzbek number she can be sent to
  обзвон; with only foreign she stays in Потенциальные but cannot be dialed.
- Calling, dispositions, обзвон → Потенциальные, return-to-queue — unchanged.
- The ONLY new effect: a contact with no Uzbek number does not appear in обзвон.
- «↩️ Вернуть в обзвон» on a no-Uzbek contact is NOT blocked; it just won't show
  in обзвон (the filter excludes it) → it becomes an "invisible" contact (in DB,
  not in обзвон, not necessarily in Потенциальные). What to do with invisible
  contacts is deferred — future work, out of scope here.

---

## Edge cases / safety (verified against code)

### Dialing can never hit a foreign number
- Only `on_call` (`call_bot/.../handlers/card.py:92-110`) dials — it calls
  `primary_phone(data.phones)` → `call_service.direct_call`. Потенциальные never
  dial. **Add a guard:** in `on_call`, if `has_uz_phone` is false (or the primary
  is not Uzbek) → do NOT dial, show a popup. Belt-and-braces on top of the
  `assign_batch` filter (a parked contact is not in обзвон anyway, but a stale
  open card could still have a 📞 button).
- `primary_phone` (`libs/models/contact_phone.py:25`) returns the `is_primary`
  phone, else the first, else `""` (+ logs). Never crashes; a foreign primary
  would be returned only if the guard above were missing.

### Disposition ↔ `has_uz_phone` are independent (no race, no clobber)
- `apply_disposition` RPC (`contact_repo.py:258`) writes ONLY
  `status`/`disposition`/`disposition_at`/`noanswer_streak`. It does NOT touch
  phones or `has_uz_phone`.
- The form path writes ONLY name/age/phones/`has_uz_phone`, never
  status/disposition. Disjoint columns → the two row `UPDATE`s serialize in
  Postgres with no clobbering. No harmful race.
- Order-independent: disposition-then-edit or edit-then-disposition both end at
  `status='called'` (from disposition) + correct `has_uz_phone` (from the form).

### Disposition → ✏️ form button map (existing behaviour, unchanged)
`show_edit = call_state.answered AND disposition ∉ TRASH_DISPOSITIONS`
(`render_card.py:102`). Full map:
- **Trash** (`rejected`, `wrong_gender`, `not_exists`, `wrong_number`) →
  `move_to_trash`: contact LEAVES `contacts`. **✏️ not shown**; and a forced
  `GET/PUT /form/{id}` returns **404** `contact_not_found` (`form.py:51`) — clean,
  no crash. `has_uz_phone` N/A (row gone).
- **Pipeline** (`wants_program`→hot, `thinking`→warm) → ✏️ shown (answered).
- **Recall, answered** (`not_talked`, `no_audio`) → ✏️ shown.
- **Recall, not answered** (`no_answer`, `busy`, `phone_off`, `unavailable`,
  `blocked`) → ✏️ NOT shown.
- **Archive** happens only via the 5-no-answer streak (not a button); the call
  was not answered → ✏️ NOT shown.

### Archived contact + form
The form reads by id with NO status filter (`contact_repo.py:49`; `form.py` 404s
only when not found, 403 on access). So the form WORKS for an `archived` contact
if opened — `has_uz_phone` recomputes fine. Archived contacts stay out of обзвон
via the existing `candidate_events`/`contact_archived` check in `assign_batch`,
so `has_uz_phone` is moot for them, but nothing breaks.

### Потенциальные card ⭐ display (cosmetic)
`formatting.py` renders ⭐ on `is_primary`. When `has_uz_phone=false`, ⭐ would sit
on a foreign number, while `phones.md` §36 says ⭐ = Uzbek only. Not a crash — but
the renderer should hide ⭐ (or show none) when `has_uz_phone=false`.

### Existing data — no regression
Every current contact has a UZ primary (the old `primary_must_be_uz` rule), so the
backfill sets `has_uz_phone=true` for all of them → none drop out of обзвон.

---

## Impact on W2 (WhatsApp) — remove `parked`, reuse this model
- The W2 design (`docs/plans/2026-05-31-ad-whatsapp-w2-webhook-intake-design.md`)
  drafted a separate `parked` STATUS + migration 011 for foreign WhatsApp leads.
  **Drop it.** Do not add a `parked` status anywhere.
- WhatsApp intake MUST write phones through the SAME `normalize_phones` /
  `has_uz_phone` path as everything else: an Uzbek WhatsApp number → dialable
  (in обзвон), a foreign WhatsApp number → `has_uz_phone=false` → not in обзвон,
  the contact still lands in Потенциальные via its normal pipeline entry. One
  rule for the whole project, no WhatsApp-specific parked logic.
- When W2 is planned, update its design doc to point here instead of the
  `parked` status.

---

## Open / finalise at plan step
- Exact bilingual texts (unsupported-country, invalid-number).
- Single source for the 7-country list shared by bot + form + server.
- `normalize_phone` reuse in `libs/common/phone.py` vs new helper (DRY).
- Spec pair (manager + system) for the touched call surfaces — final task.

---

## Specs to sync — manager + system PAIR (FINAL task of Execute)
Per CLAUDE.md §SPEC SYNC. Refresh ALL of:

| Bug / feature | Manager spec(s) | System twin(s) | Delta |
|---|---|---|---|
| Bug 1 + Bug 2 | `docs/call/add-contact.md`, `docs/call/phones.md` | `docs/call/system/add-contact.md` (+ phones) | phone accepted WITHOUT `+`; bot auto-splits into country+local; 2 reject messages (invalid number / unsupported country with the 7-flag list) |
| `has_uz_phone` (lists/star) | `docs/call/phones.md`, `docs/call/obzvon-guide.md`, `docs/call/batch-list.md`, `docs/potential/list.md` | matching `system/` | only a contact with an Uzbek number is dialable; a foreign-only contact never appears in the обзвон batch/list; ⭐ always ends up on an Uzbek number when one exists; ⭐ display hidden in потенциальные list when no Uzbek number |
| `has_uz_phone` (dial guard) | `docs/call/calling.md` | `docs/call/system/calling.md` | NEW popup on the обзвон card: pressing `[📞 Позвонить]` on a contact with no Uzbek number does NOT dial → bilingual popup. ⚠️ `calling.md` is ALSO edited by Phase A (Bug 9 card layout) — coordinate so both deltas land |
| `has_uz_phone` (ad intake) | `docs/ad_telegram/ad-intake.md` | `docs/ad_telegram/system/ad-intake.md` | ad leads route through the shared `normalize_phones`; W2 `parked` status is DROPPED (see "Impact on W2" above) |
| webapp form | the webapp spec (under `docs/webapp/` — confirm exact file at plan) | its `system/` | form opens with country pre-selected + local digits; ⭐ tappable on any number (foreign no longer blocked); server fixes ⭐-on-Uzbek on save |

Note: there is NO standalone «contact card» spec in `docs/call/` — the обзвон card
LAYOUT is described in `docs/call/calling.md` (layout touched by Phase A's Bug 9). Phase B
does NOT change the card layout, but DOES add the dial-guard popup to `calling.md` (row
above) — so `calling.md` is touched by BOTH phases; coordinate.
