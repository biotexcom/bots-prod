# System — webapp edit-form (Mini App contact form)

Technical twin of `ai/surfaces/qa-assistant/webapp/skills/webapp-edit-form/SKILL.md`. Source of truth: `webapp/` (frontend) + `call_bot/` (backend). The webapp has its OWN i18n system (`webapp/src/i18n.js`, `t(ru, uz)` + exported dictionaries) — fully independent from the bot's `libs.i18n._t`. UZ strings in the manager spec come VERBATIM from the JS.

## Screens ↔ files

| Surface | File |
|---|---|
| Boot, URL params, mode dispatch, load error routing | `webapp/app.js` |
| Form mount, MainButton/BackButton wiring, save flow | `webapp/src/mount-form.js` |
| Form screen (navbar, 3 sections, dirty tracking, validate) | `webapp/src/ui/screens/edit.js` |
| Delegated keyboard/blur/input-filter events | `webapp/src/ui/screens/edit-events.js` |
| Detail pickers (city/blood/children/cesarean) + display helpers | `webapp/src/ui/screens/edit-pickers.js` |
| Phones section (rows, badges, footer counter, add link) | `webapp/src/ui/screens/edit-phones.js`, `edit-badges.js` |
| Phone edit/add screen | `webapp/src/ui/screens/phone-edit.js` (+ `phone-edit-messaging.js`, `phone-edit-actions.js`) |
| Loading skeleton / load error / success overlay / toast | `webapp/src/ui/components/ios-skeleton.js`, `ui/screens/load-error.js`, `success-overlay.js`, `ui/components/ios-toast.js` |
| Nav stack + edge swipe | `webapp/src/nav.js`, `nav-swipe.js` |
| Field validation rules | `webapp/src/validation.js` |
| Phone/username validation + per-country lengths | `webapp/src/phone-validation.js` |
| Phone masks/format/assemble/strip helpers | `webapp/src/utils/phone.js` |
| Phone list state (add/update/remove/primary/canDelete/canAdd/dirty) | `webapp/src/phone-manager.js` |
| Strings (LABELS, ERRORS, PHONE_ERRORS, TEXTS, CITIES, COUNTRY_CODES…) | `webapp/src/i18n.js` |
| API client (auth, timeout) + endpoints | `webapp/src/api/client.js`, `api/form.js`, `api/error.js` |
| Server: SSR page / form GET+PUT / create POST / error report | `call_bot/api/routes/webapp/{page,form,contact,error}.py` |

## Boot flow (`app.js`)

1. Global `error` + `unhandledrejection` listeners → `reportError()` (see §Error reporting).
2. `tg.ready()` + `tg.expand()`; `disableVerticalSwipes()` when Bot API ≥ 7.7; theme via `tg.colorScheme` → `data-theme` attr, re-applied on `themeChanged`.
3. `initLang()` — `initDataUnsafe.user.language_code === "uz" ? "uz" : "ru"`.
4. Nav stack created; edge-swipe-back enabled (20px trigger zone, 35% completion threshold).
5. URL params: `contact_id`, `mode`, `phone`, `country` (default `"UZ"`).
6. Mode dispatch, in order:
   - `mode === "create"` OR (`!contact_id` AND not dev) → create mode, `EMPTY_FORM` (+ prefilled primary phone row built via `assemblePhone(country, phone)` when `phone` param present, `id: -1`) — NO API fetch. See `system/add-contact.md`.
   - embedded `__DATA__` + `contact_id` → edit mode mounted instantly from SSR data (no fetch).
   - `contact_id` → skeleton + `GET /api/webapp/form/{id}` → mount, or load-error handling.
   - dev fallback → `MOCK_CONTACT`.

## SSR — embedded data (SHIPPED, not "future")

`GET /webapp?contact_id={id}` (`call_bot/api/routes/webapp/page.py`) replaces the `<!--__DATA__-->` marker in `webapp/index.html` with `<script id="__DATA__" type="application/json">{FormResponse JSON}</script>` (with `</` escaped to prevent `</script>` injection). The frontend parses it and skips the GET round-trip. Graceful degradation: missing/invalid `contact_id`, `ContactNotFoundError`, or ANY service error → plain HTML served (frontend falls back to API fetch); errors are logged (`webapp_page_data_error` → error topic). The bot's ✏️ button must therefore pass `contact_id` in the page URL. The old flat-spec "Future optimization: SSR pre-render" section described this as unimplemented — it shipped (no caching layer though: data is fetched per page load, not cached by contact).

## Load error routing (`app.js handleLoadError`)

- 401 → `tg.showAlert("Session expired")` (code literal, English both languages) → `tg.close()`.
- 403 / 404 → `tg.showAlert(err.detail)` (server-provided text) → `tg.close()`.
- Anything else (network, 5xx, timeout) → load-error screen (`TEXTS.load_error` + `TEXTS.retry`); retry pops to root and re-runs `loadAndMount`.

## Visual implementation (iOS grouped table)

- 3 sections on `--ios-bg-grouped` gray: Personal Info (4 input cells), Details (4 picker cells), Phones. White cards, 10px radius, 13px uppercase section headers, hairline dividers, 44px touch targets.
- `--ios-*` CSS custom properties mapped from `var(--tg-theme-*)` — auto dark/light.
- Font Inter (deliberate, see `system/design-decisions.md`), 17px body, 16px minimum on inputs (blocks iOS auto-zoom); desktop adaptation via `@media (hover: hover)`.
- Input cells: 29x29 colored square icon + label (fixed 115px) + left-aligned inline input; empty shows placeholder `необязательно`/`ixtiyoriy` (NOT an em dash — see design-decisions).
- Picker cells: value + chevron; tap pushes a fullscreen picker (`pushPicker`), checkmark on current, select auto-pops; 350ms cubic-bezier slide, -30% parallax (dimming overlay removed — design-decisions).
- Numeric inputs `inputmode="numeric"`; phone input `inputmode="tel"`; `enterkeyhint` next/done chain (Enter moves focus through name→age→height→weight).
- BackButton auto-managed by the nav stack: hidden at root from the stack's POV, but `mount-form.js` re-shows it at root with a close handler; a MutationObserver re-shows BackButton + (if dirty) MainButton after every pop back to root.

## Placeholders

The real placeholders are the inline `t("необязательно","ixtiyoriy")` (all four text inputs) and `t("обязательно","majburiy")` (phone number field). The unused `PLACEHOLDERS` and `FIELD_ICONS` dictionaries in `webapp/src/i18n.js` were dead code (nothing in `src/` read them) and were REMOVED on 2026-06-11 — field icons come from `webapp/src/ui/icons.js`.

## Field validation (`validation.js` + `edit-events.js`)

- Rules: name — empty OK, else 3–100 chars, `^[a-zA-Zа-яёА-ЯЁ\s]+$`, not both Cyrillic AND Latin, ≤ 3 words; age 0–100, height 0–250, weight 0–200, integers (`not_integer` for non-digits). Error KEYS map to `ERRORS` in `i18n.js`.
- Input filtering (on `input`): numeric fields strip non-digits; name strips everything but letters/spaces. Errors clear as soon as the value becomes valid.
- Blur (delegated `focusout`): `validateField` → section-level error `"{LABELS[name]}: {ERRORS[key]}"` (label prefix ONLY on blur) + `aria-invalid`.
- Submit (`edit.js validate()`): `validateAll` → section error WITHOUT label prefix, focus + smooth scroll to first bad field, error haptic. Create-mode extra checks: `name_required`, `phone_required_create` (see `system/add-contact.md`).
- Title Case applied at payload build (`getFormData` → `toTitleCase`): trim, collapse spaces, capitalize each word.
- Pickers can't produce validation errors (closed lists): city 14 (RU values stored in DB — `City` enum; UZ display via `CITIES_RU`→`CITIES_UZ` index mapping), blood 9 (`Не знаю` displayed as `Bilmayman` via `BLOOD_TYPE_DISPLAY_UZ`), children 0–10, cesarean 0–5. Backend re-validates enums/ranges → 422.

## Phones

- Row display: `formatPhone(phone, country_code)` with per-country `FORMAT_MASKS` (UZ `[2,3,2,2]` → `+998 90 123-45-67`, MD/KG 3-group, RU/KZ/TR `[3,3,2,2]`); star + T/W badges are standalone SVGs (design-decisions). Footer: `{n} из 5` / `5 tadan {n} ta` (word order differs per language; the broken `{n} ta 5` was fixed 2026-06-11) + add link, link hidden when `phoneManager.canAdd()` is false (5 max).
- Input mask: `applyPhoneMask` re-formats digits on every input AND after a country switch.
- Blur + Done validation: `validatePhoneNumber(digits, country)` → `phone_required` / `phone_digits_only` / `phone_wrong_length` (exact `PHONE_LENGTHS` per country: UZ 9, KZ 10, UA 9, MD 8, RU 10, TR 10, KG 9). Username (only when Telegram toggle on AND non-empty): `^[a-zA-Z0-9_]+$`, 5–32.
- Toggles: 51x31 iOS switch, no squeeze, haptic `impactOccurred("medium")`, click only on the control (design-decisions). Telegram ON reveals the `@`-prefixed username cell; OFF hides it but PRESERVES the typed value; payload sends `telegram_username` only when the toggle is on (trimmed, `null` if empty).
- Delete: `tg.showConfirm` when Bot API ≥ 6.2, plain delete otherwise (localhost); heavy haptic on confirm.
- Make Primary: re-validates digits first (avoids a server 400 → generic toast), then saves payload with `is_primary: true` and pops; `phone-manager` moves the star.
- Action buttons always rendered in edit mode, `opacity 0.3` + `pointer-events:none` when disabled: Make Primary disabled if already primary; Delete disabled if primary or the only phone.

## Phone star — client vs server (Phase B)

- **Client no longer blocks a foreign primary.** `phone-edit.js` previously rejected a non-UZ primary in TWO places — `onDone` and `onMakePrimary` (both showed `PHONE_ERRORS.primary_must_be_uz`). Phase B removed BOTH; the `primary_must_be_uz` entry was deleted from `PHONE_ERRORS`. Only the per-country digit/length check remains client-side.
- **Server fixes the star.** `PUT /api/webapp/form/{contact_id}` → `contact_form_service.update_form` → `normalize_phones(phones) -> (corrected_phones, has_uz_phone)`:
  - 8-country whitelist via `parse_phone_for_form` → 422 `unsupported_country` / `invalid_phone`.
  - ⭐-on-Uzbek invariant: moves the star to the first Uzbek number when the current star is missing or foreign and any Uzbek number exists; respects a star already on an Uzbek number; leaves a foreign-only list untouched.
  - `has_uz_phone` persisted on the contact in the same update; drives the обзвон queue filter + the potential-card ⭐ gating.
- Phone rules enforced client-side via `phone-manager.js`: max 5, first added auto-primary, `canDelete` false for primary/only. Server re-checks: `too_many_phones`, `exactly_one_primary`.
- DB stores full international format (`+998901234567`); `country_code` ISO alpha-2.

## Country picker (drill-down, depth 3)

`form → phone → country` push navigation; options from `COUNTRY_CODES` (8 countries incl. 🇬🇪 GE, RU/UZ names + dial + flag), circle SVG flag assets `assets/flags/{iso}.svg`. No native `<select>`. The 8-country list is duplicated in `COUNTRY_CODES` and `PHONE_LENGTHS`; drift-locked against Python `SUPPORTED_COUNTRIES` by `tests/libs/core/test_country_source_drift.py` (see `system/add-contact.md`).

## Save flow (`mount-form.js`)

- Dirty tracking: `createDirtyTracker(initialValues)` diff + `phoneManager.isDirty()`; checked on `input`/`change`. Controls BOTH the navbar save button (`disabled` attr) and MainButton visibility. MainButton text set once at mount: `TEXTS.main_button` (edit) / `TEXTS.create_button` (create); hidden until dirty.
- MainButton is hidden while a phone-edit/picker screen is pushed; restored on pop if dirty.
- Save: `validate()` → `setDisabled(true)` (CSS `form-disabled` dim + pointer-events) + `MainButton.showProgress(false)` + `BackButton.hide()`. **No "Saving…" text swap** — native spinner only (the old flat spec's `Сохранение...`/`Saqlanmoqda...` strings never existed in code).
- Success: success haptic → overlay (green ✓ + `TEXTS.success`) → `tg.close()` after 500ms.
- Failure: re-enable form, `hideProgress` + re-show MainButton/BackButton, toast (`ios-toast`, default **2000ms** auto-hide — the old flat spec said 3s). 422 → `PHONE_ERRORS[err.detail]` specific message, fallback `TEXTS.save_error`.
- Edit saves `PUT /api/webapp/form/{contact_id}`; create `POST /api/webapp/contact` (see `system/add-contact.md`).

## API layer

- `apiCall` (`api/client.js`): `AbortSignal.timeout(10_000)` merged with caller signal; `Authorization: tma {initData}` header when running inside Telegram; non-OK → `ApiError(status, body.detail ?? "HTTP {status}")`.
- `GET /api/webapp/form/{id}` → form data (all nullable fields + `phones[]` with `id`, `phone`, `country_code`, `is_primary`, `has_telegram`, `telegram_username`, `has_whatsapp`).
- `PUT /api/webapp/form/{id}` → `{ok: true}`; `POST /api/webapp/contact` → `{contact_id}`.

## Error reporting

`reportError` (`api/error.js`): window-level `error`/`unhandledrejection` → `POST /api/webapp/error` `{message ≤2000, stack ≤10000, url, contact_id}`; 5s same-message dedup; fire-and-forget. Server side: auth via initData, 10/min per-user `TTLCache` rate limit, `logger.error("webapp_error")` → error topic (`call_bot/api/routes/webapp/error.py`).

## Bot integration

- ✏️ button appears on the call card after CALL_ANSWER and stays for ANSWER results (see `docs/system/apps/call/calling.md`); URL carries `contact_id` so the page SSR-embeds data.
- After PUT, the backend re-renders the обзвон card AND (if open on the same contact) the potential card; the potential ⭐ is gated on `has_uz_phone` (see `docs/system/apps/potential/main-card.md`).
- If CALL_END arrives while the form is open, the bot stores the result and shows disposition buttons after the Mini App closes.

## Spec↔code drift fixed in the 2026-06-11 docs pass

- Add-phone link UZ is `Telefon qo'shish` (spec previously claimed `Raqam qo'shish`), and the RU is `Добавить телефон` (not "Add Phone" semantics of an old layout).
- Saving state has NO text swap (native `showProgress` spinner only); `Сохранение...`/`Saqlanmoqda...` never existed.
- Toast auto-hide is 2s (spec said 3s).
- Placeholders are `необязательно`/`обязательно` words, not em dash (em-dash claim predated design-decisions).
- SSR/embedded-data is shipped (spec had it as "future optimization").
- Navbar carries its own save/add button (mirrors MainButton), disabled until dirty — was missing from the spec.

## Cross-links

`docs/system/apps/webapp/add-contact.md` (create mode), `docs/system/apps/webapp/design-decisions.md` (owner-approved iOS-spec deviations), `docs/system/apps/call/contact-phones.md` (dialability model + ⭐-on-Uzbek invariant), `docs/system/apps/call/calling.md` (✏️ availability, dial guard), `docs/system/apps/potential/main-card.md` (potential card re-render + ⭐ gating).
