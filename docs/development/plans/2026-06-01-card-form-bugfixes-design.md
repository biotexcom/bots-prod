# Design — card/form bugfixes (3 fixes)

> Standalone batch. **Not** under the ad_whatsapp umbrella. Three independent
> fixes bundled into one phase:
> - **A** — clickable WhatsApp/Telegram icons + ⭐ primary in BOTH cards
>   (relocated from the deleted W4 design).
> - **B** — content-filter replies always Russian → resolve language per-user.
> - **C** — webapp form: the primary phone may only be Uzbek (+998).
>
> Replaces and deletes `docs/plans/2026-05-31-ad-whatsapp-w4-card-links-design.md`.

## 0. Why these three together

They are unrelated in code (different surfaces/layers) but small, and the owner
asked to batch them. Shared theme: trainee-facing phone/card correctness. Each
fix is testable and shippable on its own; the plan keeps them as separate task
groups.

---

## A — Clickable icons + ⭐ primary in both cards

### A.1 Problem (verified in code)

- Обзвон card (`call_bot/features/trainee/templates/contact_card.py:45-49`) renders
  ONLY `📞 <code>{phone}</code>` per line — **no ⭐ primary marker, no WhatsApp/
  Telegram icons at all**.
- Потенциальные card (`potential/features/potential_pipeline/render/phone_format.py`)
  renders ⭐ + **custom-emoji** 💬/📱 markers, but they are **not clickable** and
  there is no chat link.

### A.2 Fix

One shared phone-block formatter at **`libs/templates/phone_block.py`** (follows
`templates.md §12` — shared presentation lives in `libs/templates/`). Both cards
consume it; per-card duplicates are removed.
- Input: `list[ContactPhone]` (the single `libs/models/contact_phone.py` model;
  `call_bot/models/contact_phone.py` already re-exports it — no model split).
- Per line emits: `📞{number}` + `⭐` when `is_primary`, then chat icons.
- **⭐ and the messenger icons are INDEPENDENT flags, checked separately, and
  combine on one line.** `⭐`←`is_primary`, `💬`←`has_whatsapp`,
  `📱`/`@username`←`has_telegram`. A primary WhatsApp number renders
  `📞{number}⭐💬` in BOTH cards. Order: `⭐` → `💬` → `📱`/`@username`. ⭐ shows
  for ANY primary phone regardless of messenger flags.
- **Plain emoji inside `<a href>`** (NOT custom emoji): `<tg-emoji>` cannot nest
  in `<a href>` (confirmed in former W4 §2). So:
  - `has_whatsapp` → `<a href="https://wa.me/{digits}">💬</a>`
  - `has_telegram` + `telegram_username` → `@{username}` (Telegram auto-links it)
  - `has_telegram` + no username → `<a href="https://t.me/+{digits}">📱</a>`
  - no flag → no icon.
- The phone number text stays plain (selectable/copyable).
- HTML-escape at the embedding boundary; `parse_mode="HTML"` already in use on
  both card renders.
- Replaces: `phone_format.py` (Потенциальные) AND the phone lines in
  `contact_card.py` (Обзвон). After the change both cards render identically.

### A.3 Reuse (no new infra)

- Webapp re-render on flag toggle ALREADY exists: `call_bot/api/routes/webapp/
  form.py` PUT re-renders BOTH cards (`_try_rerender_card`→`render_card` line 103;
  `try_rerender_potential_card` line 111). `phone-edit-messaging.js` toggles
  `has_whatsapp`/`has_telegram`/`telegram_username`; backend persists them. So
  "set flag in form → save → icon appears" works in BOTH cards with zero new
  frontend code.
- `WHATSAPP_EMOJI_ID` / `TELEGRAM_EMOJI_ID` stay for the list-button BADGE only
  (different surface — out of scope here).

### A.4 ⭐ guarantees (answers the owner's question)

- After form save: `_validate_phones` enforces `exactly_one_primary`
  (`contact_form_service.py:217`) → always one primary → ⭐ in both cards.
- After a Telegram ad lead: `ad_telegram/repositories/ad_intake_repo.py:126`
  creates the phone with `is_primary=True` → ⭐ in both cards.
- Today the Обзвон card already computes the primary but draws no ⭐; this fix
  makes the marker appear.

### A.5 Edge cases

- **E12** — strip a leading `@` from `telegram_username` before building
  `@{username}`; HTML-escape username AND number inside `<a href>`.
- Phone with no flags → plain number only (no icon).
- `parked`/foreign contacts have no Обзвон card surface → links there are moot.

### A.6 Canonical line format + phone format (RESOLVES current divergences)

The fresh session MUST implement EXACTLY this; the two cards currently differ and
both converge here.
- **Stored phone format is NOT guaranteed** — do NOT assume a leading `+`.
  Verified: there is NO Pydantic validator on `ContactPhone.phone` (the
  "digits-only by validator" comments in `potential/.../phone_format.py` and
  `formatting.py:227` are STALE/inaccurate). Real fixtures hold BOTH
  `+998901234567` and `998901234567`; the webapp sends `+998…` (`assemblePhone`),
  intake stores `normalize_phone` (E.164 `+…`), but CSV-imported rows may lack
  the `+`. Therefore the formatter MUST be format-agnostic:
  - display text = the phone AS-IS (whatever is stored — do not add/remove `+`),
    HTML-escaped;
  - href digits = `re.sub(r"\D", "", phone)` (strips `+`, spaces, anything) →
    `https://wa.me/{digits}` (e.g. `wa.me/998901234567`, never `wa.me/+…` which
    is invalid);
  - `t.me` href (no username) = `https://t.me/+{digits}` — ALWAYS prefix `+`
    explicitly to the stripped digits (never rely on the stored `+`).
- **Exact per-line shape** (icons inline, in this order):
  marker block = `⭐`(if primary) `💬`(wa link, if has_whatsapp) Telegram-part(if
  has_telegram): `@{username}` (single `<a href="https://t.me/{username}">
  @{username}</a>`, leading `@` stripped from the stored value first) when
  `telegram_username` set, ELSE `📱`(t.me/+digits link).
- **Line ordering + the `📞` rule (CANONICAL — both cards converge here, they
  differ TODAY):** primary phone first, then the rest in original order; if no
  primary, all in original order with the first as anchor. The ANCHOR line is
  `📞{phone}{markers}`; every CONTINUATION line is `   {phone}{markers}` (3-space
  indent, NO `📞`). This matches Потенциальные's current `format_phones_block`.
  It CHANGES Обзвон, which today prints `📞` on every line — that is intended.
- Empty/`None` phones → return `""` (both call sites already guard, but the
  shared formatter must be safe on empty input).
- **This SUPERSEDES Потенциальные's current layout**, which puts `@username` on
  its OWN indented line and only for the PRIMARY phone (`header.py:114` +
  `_primary_username`). New behaviour: `@username` is INLINE and PER-PHONE (read
  from each `phone.telegram_username`). **Delete `_primary_username`**; the shared
  formatter reads the per-phone field. This is an intentional, minor behaviour
  change — confirm it reads acceptably on a real card during review.
- **Обзвон card gains @username + icons it never had** (today `contact_card`
  takes no username and renders none). VERIFIED: Обзвон `CardData.phones` is
  `list[ContactPhone]` from `contact_phones` (`card_data.py:25`) — flags present,
  no widening needed.
- Both card renders use `parse_mode="HTML"` — VERIFIED: Потенциальные
  `main_card.py:372`, Обзвон `main_message_service.py:234`. Keep HTML; escape
  username + phone at the `<a>` boundary.

---

## B — Content-filter replies always Russian (libs-wide)

### B.1 Problem (verified in code)

`ContentRule.error_msg` and `ContentFilterMiddleware._default_msg` are plain
`str`, resolved ONCE at startup by calling a `_t(ru, uz)` template method inside
`setup()` / `create_dp`. At that moment `_lang_var` is the default `"ru"` (no
user context). The resolved Russian string is frozen into the rule. At runtime
`_block()` sends that frozen string, ignoring the per-user `_lang_var` that
`LangMiddleware` set. **Every Uzbek user always sees Russian** on every
content-filter block, across ALL surfaces.

Frozen sites (all must change):
| Site | Frozen call |
|---|---|
| `main.py:86` | `default_msg=ContentFilterTemplates.use_menu_buttons()` |
| `call_bot/features/trainee/handlers/__init__.py:53` | `send_text()` |
| `potential/.../handlers/__init__.py` (×3) | `send_text()`, `translation_in_progress()` ×2 |
| `ad_telegram/features/intake/__init__.py:54,62,76` | `send_text_formal()`, `use_menu_buttons()`, `post_submit_hint()` |

Audit confirms this is the ONLY class of the bug: no module-level `_t(`
constants; `archive.py:53` already uses a deferred `lambda:`; all other
`Templates.method()` calls run inside per-request renders/handlers where
`_lang_var` is correctly set.

### B.2 Fix

Defer resolution to send time.
- `ContentRule.error_msg: str` → `error_msg: Callable[[], str]`.
- `ContentFilterMiddleware._default_msg: str` → `Callable[[], str]`;
  `__init__(default_msg: Callable[[], str])`.
- `_block(event, msg_factory)` calls `msg_factory()` inside the request, where
  `LangMiddleware` (on `dp.update.outer_middleware`, runs before message dispatch)
  has set `_lang_var`.
- All 7 registration sites drop the `()` and pass the method reference
  (`ContentFilterTemplates.send_text`, etc.).
- `register()` idempotency/conflict check still works: a `frozen` dataclass
  comparing two `ContentRule`s with the SAME staticmethod reference is equal
  (function identity); divergent registrations still raise `ValueError`.

### B.3 Tests

- Regression: register a rule, `_lang_var.set("uz")`, drive a blocked message →
  assert the Uzbek text is sent; `_lang_var.set("ru")` → Russian.
- Update EVERY test that constructs `ContentRule(` or `ContentFilterMiddleware(`
  for the callable signature — verified grep, 7 files (NOT 3):
  `tests/libs/middleware/test_content_filter.py`, `_no_state.py`, `_register.py`,
  `_global.py`; `tests/libs/common/test_discovery_async.py`;
  `tests/ad_telegram/features/intake/test_flow.py`,
  `test_content_rules_drift.py`.
- Check the two drift-lock tests (`tests/libs/middleware/test_content_filter_drift
  .py` if present, and `tests/ad_telegram/.../test_content_rules_drift.py`): if
  they assert `error_msg` is a `str` or compare resolved text, switch them to
  assert the registered state set / callable identity, not a resolved string.
- Deferral only fixes language IF the template method body uses `_t(ru, uz)`.
  Confirm all 7 referenced methods are `_t`-based (`use_menu_buttons`,
  `send_text`, `send_text_formal`, `translation_in_progress`,
  `AdIntakeTemplates.post_submit_hint` — ALL verified `_t`-based, so deferral
  fixes the language for every site).
- `register()` idempotency note: `potential/.../handlers/__init__.py` builds ONE
  `ContentRule` instance and reuses it across several `register()` calls (same
  object → equal); `ad_telegram` builds a fresh `ContentRule` per loop iteration
  with the SAME staticmethod reference (equal by value). Both stay idempotent
  after the switch to `Callable`. Add a test asserting re-register with the same
  method reference does NOT raise.

---

## C — Webapp form: primary phone must be Uzbek

### C.0 INVARIANT (business rule the whole phase upholds)

**A contact has EXACTLY ONE primary phone, and the primary phone's
`country_code` MUST be `"UZ"`.** ⭐ marks exactly that one number.
- "exactly one" — already enforced by `_validate_phones` (`exactly_one_primary`,
  `contact_form_service.py:217`).
- "UZ only" — added by Feature C (client guard + server guard below).
- **`_validate_phones` is the single chokepoint for BOTH webapp write paths**
  (verified: called at `contact_form_service.py:136` create AND `:177` update).
  So adding the UZ guard there covers create + update in one place — no extra
  edit in `contact.py`/`form.py` needed. The intake path hardcodes
  `country_code="UZ", is_primary=True` (`ad_intake_repo.py:126`), so it already
  complies. No other write path sets `is_primary`.
- Renderer (A) trusts the invariant: it draws ⭐ on every `is_primary` phone.
  Because exactly one phone is primary, exactly one ⭐ appears. No renderer-side
  dedup needed; the guarantee lives at the write boundary.

### C.1 Problem

The form has a country picker (`phone-edit.js` `currentCountry`, dial codes,
flags). A non-UZ number can be made primary today. Обзвон dials the primary
number, and only UZ mobiles are dialable — a foreign primary is undialable.

### C.2 Fix — two layers (defense in depth)

**Client** (`webapp/src/ui/screens/phone-edit.js`):
- In `onMakePrimary()` and in `onDone()` when `is_primary` is true → if
  `currentCountry !== "UZ"` → `phoneSection.showError(PHONE_ERRORS.primary_must_be_uz[lang])`
  + `HapticFeedback.notificationOccurred("error")` + `return` (same inline-error
  UX as the existing `phone_wrong_length` path). Do NOT save/pop.
- New bilingual key in `webapp/src/i18n.js` `PHONE_ERRORS`:
  - `primary_must_be_uz` → RU «Основной номер — только узбекский (+998)»
    / UZ «Asosiy raqam faqat o'zbek (+998)».

**Server** (`call_bot/services/contact_form_service.py::_validate_phones`):
- After the `exactly_one_primary` check, if the primary phone's
  `country_code != "UZ"` → `raise PhoneValidationError("primary_must_be_uz")`.
- `form.py` PUT already maps `PhoneValidationError`→HTTP 422 (line 98); applies to
  the `contact.py` create path too — add the same guard there if it shares
  `_validate_phones` (verify during planning).

### C.3 Error-display recap (answers the owner's question)

The webapp form is ONE Mini App shared by both Обзвон and Потенциальные (keyed by
`contact_id`; save re-renders both cards). The error appears **inline in the
form**, identical regardless of which card opened it — there is no per-section
difference.

### C.4 Tests

- Service: primary with `country_code="RU"` → `PhoneValidationError
  ("primary_must_be_uz")`; primary `UZ` + non-primary `RU` → OK.
- Frontend (if a JS test harness exists for `phone-validation`): the new guard
  path; otherwise covered by manual checklist + the server test.

---

## Files affected (for the plan's File Map)

- NEW `libs/templates/phone_block.py` — shared formatter (A).
- EDIT `potential/features/potential_pipeline/render/header.py` — call the shared
  formatter; **delete `_primary_username`** and the separate `@username` line (A.6).
- EDIT/DELETE `potential/features/potential_pipeline/render/phone_format.py` —
  replaced by the shared formatter (delete once `header.py` no longer imports it).
- EDIT `call_bot/features/trainee/templates/contact_card.py` — phone lines via
  shared formatter (A); `contact_card()` already receives `list[ContactPhone]`.
- EDIT `libs/middleware/dialog/content_filter.py` — callable `error_msg`/
  `_default_msg` (B).
- EDIT `main.py`, `call_bot/.../handlers/__init__.py`,
  `potential/.../handlers/__init__.py`, `ad_telegram/.../intake/__init__.py` — drop
  `()` at 7 registration sites (B).
- EDIT `webapp/src/ui/screens/phone-edit.js`, `webapp/src/i18n.js` — primary-UZ
  guard + error text (C).
- EDIT `call_bot/services/contact_form_service.py` — server primary-UZ guard (C).
- Tests mirroring each (A formatter unit + both-cards-identical; B regression +
  the 7 ContentRule/ContentFilterMiddleware test files listed in B.3 + drift-lock
  checks; C service + frontend/manual).

## Spec sync (phase's FINAL task — `docs/<project>/` only)

- A test note: include a `is_primary=True` + `has_whatsapp=True` case asserting
  `⭐` and `💬` coexist in the same line, in both cards.
- A → Обзвон card spec under `docs/call/trainee/` (locate the card-screen spec
  file) + `docs/potential/main-card.md` (Потенциальные card). NOTE: `docs/
  selection/` does NOT exist — the potential card spec is `docs/potential/main-
  card.md`. Non-technical RU/UZ — tap 💬/📱 next to a number to open the WhatsApp/
  Telegram chat; the number is plain copyable text; the icon shows when WhatsApp/
  Telegram is marked; ⭐ marks the primary (Uzbek) number.
- B → wherever the content-filter reply language is described (grep `docs/` for
  the "use the menu buttons" / "send text" wording): it now follows the user's
  language (RU/UZ). If undocumented, add a short note in the relevant feature
  spec.
- C → the webapp-form spec (in `docs/call/` — the form is opened from the Обзвон
  card; locate the existing form/Mini-App spec): the primary number must be
  Uzbek (+998); show the new error text RU/UZ; describe where it appears (inline
  in the form).

## Backlog / cleanup — ALREADY DONE in the design session (do NOT redo)

- ✅ Deleted `docs/plans/2026-05-31-ad-whatsapp-w4-card-links-design.md`.
- ✅ In `.claude/rules/development-plan.md`: removed the **W4** row, retitled the
  ad_whatsapp section to "3 phases, W1→W2→W3", added the `card-form-bugfixes`
  row in the call_bot table. (Owner explicitly authorized editing the governance
  file, as with `trainee-ui-bugfixes`.)
- The Plan/Execute sessions MUST NOT touch the governance file again except the
  mandated row-removal at phase completion.

## Open items

- Confirm on a real client that plain-emoji-in-`<a>` renders clickable in both
  cards (standard HTML link — expected yes).
- The `@username` layout change (inline + per-phone, A.6) is a deliberate visual
  change to the Потенциальные card — eyeball it on a real card during review.
