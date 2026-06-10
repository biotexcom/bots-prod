# Webapp Progress

## W13: Add Contact Form — Create Mode (2026-04-14)
**Goal:** Mini App supports creating new contacts — trainee opens empty form, fills fields, POSTs to backend.
### Changed Files
| File | What changed |
|------|-------------|
| `src/i18n.js` | Added `TEXTS.create_button`, `ERRORS.name_required`, `ERRORS.phone_required_create` |
| `src/api/form.js` | Added `createContact(data)` — `POST /api/webapp/contact` with form data |
| `app.js` | Added `EMPTY_FORM` constant, `mode=create` URL param detection, create mode branch |
| `src/mount-form.js` | Accepts `mode` in deps, branches MainButton text (`create_button` vs `main_button`), branches save flow (`createContact` vs `updateForm`) |
| `src/ui/screens/edit.js` | Accepts `mode` in options, branches navbar title/save button text, adds create-mode validation (name required + at least 1 phone) |
| `tests/api-form.test.js` | Added `createContact` test (POST /contact with body) |
| `tests/i18n.test.js` | Updated to assert `create_button`, `name_required`, `phone_required_create` keys |
### Created Files
| File | Purpose |
|------|---------|
| `docs/webapp/add-contact.md` | Business logic spec for create mode |
| `docs/plans/2026-04-14-webapp-w13-add-contact-form.md` | Implementation plan (6 tasks) |
### How It Works
1. Trainee taps "+" button in batch → opens Mini App with `?mode=create`
2. `app.js` detects `mode=create`, mounts empty form (no API fetch)
3. Navbar: "Добавить анкету", save button: "Добавить", MainButton: "Добавить анкету"
4. User fills form, dirty tracking activates MainButton on first input
5. Validation: name required + at least one phone (stricter than edit mode)
6. Save: `POST /api/webapp/contact` → success overlay → close
### Key Decisions
- No new screens/components — reuses existing `createEditScreen` with `mode` parameter
- Validation branches: edit mode (optional name, existing phones) vs create mode (required name + phone)
- `EMPTY_FORM` constant — all nulls + empty phones array, typed as `FormDataResponse`
- Backend `POST /api/webapp/contact` is Phase 84 dependency — frontend built independently
### Test Results
- 320 tests pass, 0 failures
- 1 new test (`createContact` API call), 2 updated assertions (i18n keys)
- Biome: 0 new warnings
- Plan: `docs/plans/2026-04-14-webapp-w13-add-contact-form.md`
- Commit: 312ce66

## Infrastructure (2026-04-04)
- Biome 2.4.10 installed (~/.local/bin/biome)
- jsconfig.json — JSDoc type checking enabled (checkJs + strict)
- biome.json — linter + formatter configured
- Directory structure created (src/api, src/state, src/ui/screens, src/ui/components, css, assets)
- Path-scoped rules: .claude/rules/webapp.md (loads only for webapp/** files)
- 8 skills ready: frontend-design, vanilla-js-modern, webapp-styles, telegram-webapp, mobile-form-ux, js-performance, webapp-architecture, webapp-testing

## W1: Scaffold + Form UI (2026-04-04)
- index.html — entry point loading Telegram SDK + app.js ESM
- CSS: base.css (Telegram theme vars, spacing system, reset), form.css (iOS-style grouped sections), phone.css (phone list, bottom sheet, toggles), skeleton.css (shimmer animation)
- Components: field.js (text input), select-field.js (native select), phone-list.js (event delegation), phone-sheet.js (bottom sheet edit/add with country select + toggles), skeleton.js (shimmer), toast.js (error toast)
- edit.js screen: 2 sections (8 contact fields + phone list), bottom sheet integration
- app.js boot: Telegram SDK lifecycle (ready → expand → disableVerticalSwipes), initLang, mount with mock data
- i18n.js: bilingual labels, placeholders, validation errors, cities (14), blood types (9), country codes (7)
- Tests: 11 passing (mock data structure + i18n coverage)
- Audit: 5 issues found and fixed (unused AbortController, aria-describedby, inline styles, transition shorthand)
- Spec: docs/webapp/edit-form.md (visual design section added)
- Plan: docs/plans/2026-04-04-webapp-w1-scaffold-form-ui.md

## W2: Validation + i18n (2026-04-05)
**Goal:** Add on-blur and on-submit field validation with bilingual error messages, dirty tracking, and form data collection.
### Created Files
| File | Purpose |
|------|---------|
| `src/validation.js` | Pure validation functions: `validateField(name, value)` dispatches to `validateName` (3-100 chars, letters+spaces, no mixed alphabets, max 3 words) and `validateInteger` (range check). `validateAll(fields)` returns `[{name, errorKey}]`. `toTitleCase(value)` capitalizes each word. Returns error keys matching `i18n.js` ERRORS. |
| `src/form-tracker.js` | `createDirtyTracker(initial)` — snapshots initial form values, returns `isDirty(current)` and `getChanges(current)` comparing by string equality per key. |
| `tests/validation.test.js` | 36 tests: name (12 cases incl. boundary 3 chars, mixed alphabets, dots), age/height/weight (boundary min/max, non-integer, decimal), validateAll (3 cases), toTitleCase (6 cases). |
| `tests/form-state.test.js` | 6 tests: isDirty (match, changed, reverted, any-field), getChanges (diff, empty). |
### Changed Files
| File | What changed |
|------|-------------|
| `src/ui/components/field.js` | Added `showError(msg)` — sets error text, unhides error div, sets `aria-invalid="true"` + `.invalid` class. Added `clearError()` — reverses all. Added `role="alert"` on error element. Removed unused AbortController (dead code). |
| `src/ui/screens/edit.js` | Added `focusout` event delegation on `formBody` — validates text fields on blur via `validateField()`, resolves error message via `ERRORS[key][getLang()]`. Added `input` handler — clears error when user fixes invalid field. Added `validate()` — runs `validateAll()`, shows errors, focuses first invalid + `scrollIntoView` + haptic feedback. Added `isDirty()`, `getFormData()` (numeric conversion, empty→null, Title Case on name), `setDisabled()`. Changed weight field `enterkeyhint` from "next" to "done" (last text input). |
| `css/form.css` | Added `.field-input.invalid { color: var(--destructive) }` — red text for invalid inputs. |
| `.claude/rules/webapp.md` | Added `validation.js`, `form-tracker.js` to project structure + updated descriptions for `field.js`, `edit.js`, test files. |
### How It Works
1. User edits a text field (name/age/height/weight) and blurs → `focusout` fires → `validateField(name, value)` checks rules → returns error key or null
2. If error: `field.showError(ERRORS[key][lang])` shows bilingual message below field, sets `aria-invalid` + red text color
3. If user starts typing in an invalid field → `input` handler re-validates → clears error as soon as input becomes valid
4. On submit (W3 will call `validate()`): all text fields checked at once, errors shown, first invalid focused with `scrollIntoView({ block: "center" })` + haptic feedback
5. `isDirty()` compares current form values against initial snapshot (string equality) — W3 uses this for MainButton show/hide
6. `getFormData()` converts strings to proper types: numeric fields → `Number()` or `null`, name → `toTitleCase()` or `null`, dropdowns → value or `null`
### Bugs Found and Fixed
- **`getFormData` "0" bug:** Truthy check `v.age ? Number(v.age) : null` converted `"0"` (falsy) to `null`. Fixed with strict `v.age !== ""` check for all 5 numeric fields.
- **`role="alert"` missing:** Error div lacked `role="alert"` — screen readers wouldn't announce errors. Fixed.
- **`enterkeyhint="next"` on last field:** Weight (last text input) showed "Next" keyboard button instead of "Done". Fixed to `enterkeyhint="done"`.
- **Dead AbortController in field.js:** Controller created but signal never attached to any listener. Removed.
### Test Results
- 56 tests passing (36 validation + 6 dirty tracking + 11 W1 + 3 boundary)
- Biome clean (17 files checked)
- Plan: docs/plans/2026-04-04-webapp-w2-validation.md
- Commits: 586239a..09b1d16

## W3: Telegram SDK + API Client (2026-04-05)
**Goal:** Connect edit form to real API with Telegram SDK integration, loading/error/success states.
### Created Files
| File | Purpose |
|------|---------|
| `src/api/client.js` | `apiCall(path, opts)` — fetch wrapper with `Authorization: tma ${initData}` header, 10s timeout via AbortController, `ApiError` class (extends Error, `status` + `detail`). Reads `initData` at call time (not module load) to avoid stale reference. |
| `src/api/form.js` | `getForm(contactId)` → GET `/form/{id}`, `updateForm(contactId, data)` → PUT `/form/{id}` with JSON body. JSDoc `FormDataResponse` typedef matches backend `FormResponse`. |
| `src/ui/screens/load-error.js` | Factory `createLoadError(onRetry)` → `{ el, destroy }`. Centered ⚠️ icon + bilingual error message + retry button (`{ once: true }` click). |
| `src/ui/screens/success-overlay.js` | Factory `createSuccessOverlay(onDone)` → `{ el, destroy }`. Green ✓ circle + "Сохранено"/"Saqlandi" text. Timer fires `onDone` after 500ms. `destroy()` cancels timer. |
| `css/states.css` | Load-error + success-overlay styles. Uses TG theme vars, 44px touch targets, composite-only `fade-in` animation. |
| `tests/api-client.test.js` | 7 tests: auth header, JSON success, 4xx detail, 5xx fallback, timeout/abort, PUT body, ApiError class. |
| `tests/api-form.test.js` | 2 tests: GET + PUT URL/method/body. |
| `tests/load-error.test.js` | 3 tests: structure, click listener, destroy. |
| `tests/success-overlay.test.js` | 3 tests: structure, 500ms callback, destroy cancellation. |
### Changed Files
| File | What changed |
|------|-------------|
| `app.js` | Full rewrite (22→199 lines). Parse `contact_id` from URL query params. Dev mode: no contact_id + IS_DEV → MOCK_CONTACT fallback. Prod boot: skeleton → `getForm()` → mount form or show error. Error handling: 401 → alert+close, 403/404 → alert+close, network → load-error with retry. MainButton: hidden until `isDirty()` (input/change event delegation), click → validate → save. Save: `setDisabled` + `showProgress` → API call → success overlay (0.5s → close) or toast (3s auto-hide). BackButton: always visible → `tg.close()`. Phones passthrough (strip `id` for PhoneInput schema). Named SDK handlers for cleanup (offClick). Overlay/toast tracked for cleanup in dev mode. |
| `src/i18n.js` | Added `TEXTS` export with 5 bilingual keys: main_button, load_error, retry, save_error, success. |
| `index.html` | Added `states.css` link. |
| `tests/i18n.test.js` | Added 2 tests for TEXTS (key completeness + non-empty strings). |
| `.claude/rules/webapp.md` | Updated project structure: added api/ dir, new screens, states.css, test files, updated descriptions. |
### How It Works
1. `app.js` boots: Telegram lifecycle (ready → expand → disableVerticalSwipes) before any async
2. Parse `contact_id` from `?contact_id=N` URL param. Dev fallback to mock data
3. Show shimmer skeleton → `getForm(contactId)` via API client
4. On success: mount edit screen, wire MainButton (hidden until dirty), BackButton (close)
5. User edits → `input`/`change` event delegation checks `isDirty()` → show/hide MainButton
6. MainButton click → `validate()` → save: disable form + progress spinner → `updateForm()` API call
7. Save success → haptic feedback → green ✓ overlay → 0.5s → `tg.close()`
8. Save error → re-enable form + red toast (auto-hide 3s) → user can retry
9. Load error → ⚠️ screen with retry button → re-fetches on click
### Test Results
- 73 tests passing (15 new + 58 existing)
- Biome clean (34 files checked, 0 errors)
- Plan: docs/plans/2026-04-05-webapp-w3-sdk-api-client.md
- Commits: ec6e339..0d39f83

## W4: Phone Management (2026-04-05)
**Goal:** Make phone list fully interactive — add, edit, delete, make primary — with validation, dirty tracking, and API integration.
### Created Files
| File | Purpose |
|------|---------|
| `src/utils/phone.js` | Shared phone helpers: findCountry, formatPhone, assemblePhone, stripDialCode. Extracted from duplicated code in phone-list + phone-sheet. |
| `src/phone-validation.js` | Pure validation: `validatePhoneNumber(digits, countryCode)` checks required/digits-only/length per country (7 countries). `validateUsername(value)` checks 5-32 chars, `[a-zA-Z0-9_]`. Returns error keys matching `PHONE_ERRORS`. |
| `src/phone-manager.js` | `createPhoneManager(phones)` — mutable phone array with business rules: max 5, auto-primary first, can't delete primary/only, isDirty via JSON snapshot comparison, getPayload strips IDs. Temp negative IDs for new phones. |
| `src/ui/components/toggle-row.js` | Extracted from phone-sheet: iOS-style toggle switch with `isChecked()` getter. |
| `src/ui/screens/edit-phones.js` | Phone section orchestrator: wires manager + list + sheet. Dispatches `change` event (bubbles) on any mutation for dirty tracking. Returns `{ el, isDirty, getPayload, destroy }`. |
| `tests/phone-validation.test.js` | 17 tests: phone number (required, digits-only, length per country) + username (chars, boundary 5/32). |
| `tests/phone-manager.test.js` | 23 tests: add (auto-primary, max 5), remove (primary/only guards), canDelete, makePrimary, update, isDirty (add/remove/primary/update + add-then-remove inversion), getPayload (no id). |
| `tests/phone-utils.test.js` | 8 tests: findCountry, formatPhone, assemblePhone, stripDialCode. |
### Changed Files
| File | What changed |
|------|-------------|
| `src/i18n.js` | Added `PHONE_ERRORS` export: 6 bilingual messages (phone_required, phone_digits_only, phone_wrong_length, username_invalid_chars, username_too_short, username_too_long). |
| `src/ui/components/phone-list.js` | Full rewrite: shared phone utils, `rerender(phones)` method, DocumentFragment for batch DOM insertion, single event delegation for rows + add button. |
| `src/ui/components/phone-sheet.js` | Full rewrite: callbacks (onSave/onStar/onDelete/onAdd/onClose), inline validation with error display, `getValue()` assembles full phone, input filters (digits-only, valid username chars), canDelete/canMakePrimary control button visibility, `inputmode="numeric"`, `enterkeyhint`, `aria-describedby`. |
| `src/ui/screens/edit.js` | Replaced inline phone orchestration with `createPhoneSection()`. `isDirty()` includes `phoneSection.isDirty()`. `getFormData()` includes `phones: phoneSection.getPayload()`. Reduced from 301 to 237 lines. |
| `app.js` | Removed `phonesPayload` passthrough — `getFormData()` now returns phones. Reduced from 217 to 206 lines. |
| `css/phone.css` | Added `.sheet-error` style for inline validation errors. |
| `.claude/rules/webapp.md` | Updated project structure with all W4 files. |
### How It Works
1. `edit.js` creates `phoneSection = createPhoneSection(data.phones)` which internally wires phone-manager + phone-list + phone-sheet
2. User taps phone row → sheet opens in edit mode (prefilled). Overlay close validates → saves changes. Star button → make primary. Delete → remove.
3. User taps "Add" → sheet opens empty. Add button validates → adds phone (auto-primary if first). Cancel → close.
4. After any phone mutation: manager updates state → phone-list re-renders via DocumentFragment → `change` event dispatched (bubbles to app.js checkDirty) → MainButton shows
5. On submit: `getFormData()` returns `{ ...fields, phones: manager.getPayload() }` — phones without IDs, ready for API
6. Validation: digits-only + length per country code (frontend). `phonenumbers` library (backend). Username: 5-32 chars, `[a-zA-Z0-9_]`
### Audit Findings Fixed
- `inputmode="numeric"` on phone input (was `"tel"` showing non-digit keys)
- `enterkeyhint="next"/"done"` on sheet inputs
- `aria-describedby` linking inputs to error elements
- DocumentFragment for batch DOM insertion in phone-list rerender
- Defensive copy in `getPhones()` (prevents external mutation)
- isDirty add+remove inversion test (state returns to original)
### Test Results
- 121 tests passing (48 new + 73 existing)
- Biome clean (42 files checked, 1 pre-existing CSS warning)
- Plan: docs/plans/2026-04-05-webapp-w4-phone-management.md
- Commits: 03d46db..7564104

## W5: iOS Redesign (2026-04-05)
**Goal:** Full visual redesign to look like native iOS Settings.app. Business logic untouched — only CSS, components, screens, navigation, app.js rewritten.
### New Files
| File | Purpose |
|------|---------|
| `css/ios.css` | Single CSS file (819 lines) replacing 5 old files. Full iOS token system (`--ios-*` vars), Inter font, 44px cells, 10px radius sections, 0.33-0.5px Retina separators, toggle (51x31), push/pop animations (350ms cubic-bezier), dark mode, reduced motion, desktop adaptation (38px cells at >431px). |
| `src/nav.js` | `createNavStack(container)` — push/pop with 350ms slide animations, -30% parallax, 7% dimming, scroll save/restore, BackButton integration, `enableEdgeSwipe()` (20px zone, 35% threshold). |
| `src/ui/icons.js` | SVG paths + colors for 10 fields. 29x29 colored squares with 18x18 white SVGs (Heroicons-style). `createIcon(name)`, `createAddPhoneIcon()`. |
| `src/ui/components/ios-cell.js` | Base cell row: label + value + icon + chevron, pressed states, variants (static/input/action/centered). |
| `src/ui/components/ios-input-cell.js` | Inline right-aligned input cell with em dash placeholder, caret tint color. |
| `src/ui/components/ios-toggle.js` | 51x31 toggle switch with squeeze effect and haptic feedback. |
| `src/ui/components/ios-picker.js` | `pushPicker()` — drill-down fullscreen checkmark list, 150ms auto-pop, AbortController cleanup. |
| `src/ui/components/ios-navbar.js` | Cancel/Title/Done navigation bar, sticky positioning. |
| `src/ui/components/ios-section.js` | Section wrapper with header + error slot, `showError()`/`clearError()`. |
| `src/ui/components/ios-skeleton.js` | Shimmer skeleton matching 3-section layout (4+4+2 rows). |
| `src/ui/components/ios-toast.js` | Backdrop-blur pill toast, slide-down animation, auto-hide. |
| `src/ui/screens/phone-edit.js` | Push screen: navbar Cancel/Done, country picker (nested depth 3), phone input, Telegram/WhatsApp toggles, Make Primary/Delete actions. |
| `tests/nav.test.js` | 12 tests: push/pop/popToRoot/destroy, depth, BackButton, haptic. |
| `tests/icons.test.js` | 15 tests: ICONS map, createIcon, createAddPhoneIcon. |
| `tests/ios-picker.test.js` | 8 tests: selection, checkmark, auto-pop, nav integration. |
| `tests/phone-edit.test.js` | 12 tests: edit mode (prefill, actions), add mode (defaults). |
### Rewritten Files
| File | What changed |
|------|-------------|
| `app.js` | Nav stack boot, theme switching (`data-theme` + `themeChanged`), skeleton → API → form, phone-edit wiring (onPhoneTap/onPhoneAdd), MainButton dirty tracking, BackButton via MutationObserver, save flow with success overlay/toast. |
| `src/ui/screens/edit.js` | 3 iOS sections: Personal Info (4 `createInputCell` with icons), Details (4 `createCell` → `pushPicker`), Phones (phone rows + Add Phone). Section-level validation. |
| `src/ui/screens/load-error.js` | iOS class names (`ios-load-error`), same API. |
| `src/ui/screens/success-overlay.js` | iOS class names (`ios-success-overlay`), same API. |
| `index.html` | Inter font (Google Fonts) + single `css/ios.css`, `class="app-root"` on #app. |
### Deleted Files (13)
- CSS: `base.css`, `form.css`, `phone.css`, `skeleton.css`, `states.css`
- Components: `field.js`, `select-field.js`, `phone-list.js`, `phone-sheet.js`, `toggle-row.js`, `skeleton.js`, `toast.js`
- Screens: `edit-phones.js`
### Architecture Changes
- **Native `<select>` → drill-down pickers**: All 4 dropdowns (city, blood_type, children_count, cesarean_count) now push fullscreen checkmark lists via nav stack
- **Bottom sheet → push screen**: Phone edit/add is a nav stack push (depth 2-3) instead of overlay sheet
- **5 CSS files → 1**: All styling in `ios.css` with CSS custom properties
- **Inter font**: Google Fonts with system-ui fallback (SF Pro on iOS)
### Test Results
- 168 tests passing (47 new + 121 existing updated)
- Biome: 2 intentional CSS `!important` warnings (reduced-motion override)
- Design spec: docs/plans/2026-04-05-webapp-ios-redesign-design.md
- Commit: ef2052a

## W5 Polish + Audit (2026-04-06)
**Goal:** Visual polish to match iOS Contacts + full 9-skill audit + bot fixes.
### Visual Polish
- Navbar on main screen (title + Save) and picker screens (Back + title)
- Section spacing fixed (appendTo instead of wrapper div)
- Input text left-aligned with fixed 115px label (iOS Contacts style)
- Icons removed from input cells, kept on pickers/phones
- Placeholder "необязательно" on empty fields
- T/W badges: standalone SVG icons (Telegram blue, WhatsApp green)
- Star: Phosphor Fill SVG gold, no emoji
- All field icons: Phosphor Fill (solid white on colored squares)
- Circle flag SVGs for country picker (7 countries)
- Phone format by country mask (90 123-45-67)
- Toggle: no squeeze, click only on toggle itself, CSS calc sizing
- Action buttons (Make Primary / Delete): always visible, disabled by state
- Phone input: blur validation, auto-format mask, "обязательно" placeholder
- Username: @ prefix + placeholder, value preserved on toggle off
- Input filtering: name letters only, numeric fields digits only
- Error messages with field name prefix
- Город → Область label
- Desktop: comprehensive media query (gap, padding, toggle, radius, font 16px)
- Chevron: Heroicons SVG 14x20, stroke-width 2.5
- Separators: lighter (opacity 0.12)
- Dimming overlay removed (was causing flash)
### Bot Fixes
- Server-side guard on new_batch: blocks if not all contacts processed
- _edit_or_send: delete + resend on "message is not modified" (was silent return)
### 9-Skill Audit
- 32 issues found: 6 critical, 8 high, 11 medium, 7 low
- W6 (styles) partially done: font 16px, footer-header gap, removed font-feature-settings
- W7-W10 phases planned in webapp-dev-plan.md
- Design decisions documented in docs/webapp/system/design-decisions.md
### Test Results
- 173 tests passing
- Biome: 2 intentional CSS !important warnings
### Commits
- ef2052a..0d98312 (20+ commits)

## W7: Architecture Refactor (2026-04-06)
**Goal:** Split large files to stay under 200-line limit. Pure refactor — no behavior changes, all 173 tests pass.
### Created Files
| File | Purpose |
|------|---------|
| `src/nav-swipe.js` (150 lines) | `enableEdgeSwipe(container, onPop)` — iOS edge swipe back gesture. Extracted from nav.js with its own `DURATION`, `EDGE_ZONE`, `SWIPE_THRESHOLD` constants. Touch handlers: start (20px zone), move (parallax + finger tracking), end (35% threshold → complete or snap-back). |
| `src/mount-form.js` (159 lines) | `mountForm(deps, data)` — wires edit screen with MainButton/BackButton/save flow. Receives `{ tg, nav, navContainer, contactId }` deps object. Contains: phone tap/add handlers, MainButton dirty tracking, BackButton root-close via MutationObserver, save flow (disable → API → success overlay or error toast). |
| `src/ui/screens/edit-badges.js` (59 lines) | `createPhoneBadges(phone)` — creates star/Telegram/WhatsApp SVG badge container. Returns HTMLElement with badges or null if none. |
| `src/ui/screens/edit-pickers.js` (105 lines) | `displayCity(value)`, `displayBloodType(value)` — i18n display helpers. `createPickerOpeners(nav, currentValues, cells)` — returns 4 picker opener functions that push drill-down lists and update cell values on selection. |
| `src/ui/screens/edit-phones.js` (102 lines) | `createPhoneSection(phones, callbacks, signal)` — creates phone section with rows, badges, footer (count + add link), `rerenderPhones()`, and `destroyPhoneCells()`. |
| `src/ui/screens/edit-events.js` (89 lines) | `wireFormEvents(container, textFields, section1, signal)` — 4 delegated event handlers: focusin (keyboard scroll), keydown (enterkeyhint next), focusout (blur validation), input (error clear + character filtering). |
| `src/ui/screens/phone-edit-actions.js` (47 lines) | `createActionButtons(opts, components)` — Make Primary (tint) + Delete (destructive) section buttons with disabled styling (opacity 0.3 + pointer-events none). |
| `src/ui/screens/phone-edit-messaging.js` (67 lines) | `createMessagingSection(opts, components)` — Telegram toggle + username input (@ prefix) + WhatsApp toggle. Initial visibility based on Telegram state. |
### Changed Files
| File | Before → After | What changed |
|------|----------------|-------------|
| `app.js` | 260 → 111 | Extracted `mountForm` to `mount-form.js`. Split imports: `enableEdgeSwipe` from `nav-swipe.js`. Removed 7 imports only used by mountForm. Call sites pass deps object. |
| `src/nav.js` | 332 → 186 | Removed `enableEdgeSwipe()` function and `EDGE_ZONE`/`SWIPE_THRESHOLD` constants. Only `createNavStack` remains. |
| `src/ui/screens/edit.js` | 514 → 268 | Imports from 4 new modules. Badge SVG replaced with `createPhoneBadges()`. Pickers delegated to `createPickerOpeners()`. Phone section delegated to `createPhoneSection()`. Events delegated to `wireFormEvents()`. |
| `src/ui/screens/phone-edit.js` | 329 → 268 | Messaging section delegated to `createMessagingSection()`. Action buttons delegated to `createActionButtons()`. |
| `css/ios.css` | — | Biome formatting: removed 2 extra blank lines. |
| `.claude/rules/webapp.md` | — | Updated project structure with all new files and descriptions. |
### Deleted
- `src/state/` — empty directory removed.
### Test Results
- 173 tests passing (unchanged)
- Biome clean (2 pre-existing CSS !important warnings)
- Commit: 59b93cb

## W8: Performance / Cleanup (2026-04-06)
**Goal:** Fix memory leaks, replace deprecated patterns, optimize animations.
### Changed Files
| File | What changed |
|------|-------------|
| `src/ui/screens/phone-edit.js` | Added AbortController with signal to `input` (auto-format mask) and `focusout` (blur validation) listeners on phoneInput. `destroy()` now calls `controller.abort()` — fixes memory leak when phone-edit screen is closed. |
| `src/phone-manager.js` | Replaced dead typedef import `{import("./ui/components/phone-list.js").PhoneData}` (phone-list.js deleted in W5) with inline PhoneData typedef. |
| `app.js` | Captured `enableEdgeSwipe()` return as `_swipe` (was discarded). Added comment documenting `themeChanged` listener is permanent (page destroyed on Mini App close). |
| `src/api/client.js` | Replaced manual `AbortController` + `setTimeout` + `clearTimeout` + `try/finally` with `AbortSignal.timeout(10_000)`. Added defensive `AbortSignal.any()` merging when callers pass their own signal. 6 lines of boilerplate removed. |
| `src/ui/screens/load-error.js` | Added AbortController for retry button listener. `destroy()` calls `ac.abort()` before DOM removal. |
| `src/nav-swipe.js` | Added `SNAP_BACK_DURATION = 200` constant. Snap-back animation now 200ms (was 350ms) — snappier feel matching iOS behavior. |
| `css/ios.css` | Removed permanent `will-change: transform` from `.ios-screen`. Added it to 4 animation classes (`--push-enter`, `--push-exit`, `--pop-enter`, `--pop-exit`) — GPU memory freed when screens are idle. |
| `tests/api-client.test.js` | Replaced old timeout hack test with 2 cleaner tests: signal propagation via `AbortSignal.any()` and `fetch` always receives AbortSignal. |
| `tests/load-error.test.js` | Added assertions for AbortSignal on listener and abort in destroy. |
### Test Results
- 175 tests passing (173 → 175, +2 API client tests)
- Biome clean (2 pre-existing CSS !important warnings)
- Commit: 49dbf91

## W9: UX / Accessibility (2026-04-06)
**Goal:** Fix visible UX bugs and add accessibility attributes.
### Changed Files
| File | What changed |
|------|-------------|
| `src/ui/screens/success-overlay.js` | Replaced Unicode `\u2713` with SVG `<path d="M5 13l4 4L19 7">`. CSS (`stroke:#fff, fill:none, stroke-width:3`) now applies — white checkmark on green circle renders correctly. |
| `app.js` | Added `window.addEventListener("error")` and `unhandledrejection` at top of file. Logs to console.error with `[webapp]` prefix — visible in remote DevTools. |
| `src/ui/screens/phone-edit.js` | Removed blocking `confirm()` fallback in `onDeletePhone`. On localhost / old SDK, delete executes immediately (user already tapped red Delete button). |
| `src/ui/components/ios-input-cell.js` | Added `aria-invalid="false"` initial attribute on all input elements. |
| `src/ui/screens/edit-events.js` | In focusout handler: `input.setAttribute("aria-invalid", ...)` toggles on validation. In input handler: resets to `"false"` when error clears. |
| `src/ui/screens/edit.js` | Set `section1.error.id = "section1-error"`. All 4 text inputs get `aria-describedby="section1-error"` — screen readers link to section error element. Weight inputmode changed from `"decimal"` to `"numeric"`. |
| `tests/success-overlay.test.js` | Updated: added `createElementNS`/`setAttribute`/`getAttribute` to DOM shim. Asserts SVG child instead of textContent. |
### Test Results
- 175 tests passing (unchanged)
- Commit: 43a3ed1

## W10: Tests (2026-04-06)
**Goal:** Cover 11 untested source files + create shared DOM shim.
### Created Files
| File | Purpose |
|------|---------|
| `tests/helpers/dom-shim.js` | Shared DOM shim: `setupDom()` (createElement, classList, events with AbortSignal, querySelector, DocumentFragment), `setupTelegram()` (mock WebApp with HapticFeedback, BackButton, MainButton), `setupRequestAnimationFrame()`, `setupTimers()` (mock setTimeout with flush), `findByClass()`/`findAllByClass()` helpers. |
| `tests/ios-cell.test.js` | 17 tests: element type (div vs button), className variants, icon, label/value, chevron, setValue, onClick, destroy. |
| `tests/ios-input-cell.test.js` | 20 tests: cell classes, label+for, input attributes (name, id, inputmode, enterkeyhint, autocomplete, aria-invalid), placeholder, values, destroy. |
| `tests/ios-toggle.test.js` | 11 tests: cell classes, isChecked/setChecked, onChange event, haptic feedback, destroy. |
| `tests/ios-section.test.js` | 12 tests: header/section/error classes, role=alert, showError/clearError, appendTo order, destroy. |
| `tests/ios-navbar.test.js` | 13 tests: title, left/right buttons, click handlers, setRightEnabled, destroy. |
| `tests/ios-skeleton.test.js` | 11 tests: 3 sections (4+4+2 rows), cell/shimmer classes, 10 circle elements, destroy. |
| `tests/ios-toast.test.js` | 8 tests: class, text, role/aria-live, body append, visible class, destroy. |
| `tests/nav-swipe.test.js` | 11 tests: 3 passive listeners, edge zone filtering, screen count check, swipe complete (35%+), snap-back (<35%), vertical swipe cancel, destroy, finger tracking + parallax. |
### Changed Files
| File | What changed |
|------|-------------|
| `tests/phone-utils.test.js` | +30 tests: `applyPhoneMask` (22 tests — all 7 countries, progressive partial input, edge cases) + `getPhonePlaceholder` (8 tests — all countries + unknown fallback). |
| `.claude/rules/webapp-dev-plan.md` | Removed completed W1-W9 phase descriptions, replaced with reference to PROGRESS.md. |
### Test Results
- 309 tests passing (175 → 309, +134 new)
- Biome clean
- Commit: 32b0998

## W11: Performance — Self-hosted Fonts + Modulepreload + Inline Critical CSS (2026-04-10)
**Goal:** Reduce first paint time 3-6x by eliminating render-blocking resources (Google Fonts cross-origin, ESM waterfall, full CSS load).
### Created Files
| File | Purpose |
|------|---------|
| `fonts/inter-cyrillic.woff2` (19KB) | Self-hosted Inter variable font, cyrillic subset (Russian). `font-weight: 400 700`. |
| `fonts/inter-latin.woff2` (48KB) | Self-hosted Inter variable font, latin subset. |
| `fonts/inter-latin-ext.woff2` (85KB) | Self-hosted Inter variable font, latin-ext subset (Uzbek extended chars). |
### Changed Files
| File | What changed |
|------|-------------|
| `css/ios.css` | Added `@font-face` declarations (section 0) for 3 Inter subsets with `font-display: optional` + `unicode-range`. Added `content-visibility: auto` + `contain-intrinsic-size: auto 200px` on `.ios-section` — browser skips layout/paint for offscreen sections. |
| `index.html` | Removed Google Fonts `<link>` (2 preconnect + 1 CSS). Added inline `<style>` (~2KB critical CSS for skeleton). Full `ios.css` loaded async via `media="print" onload="this.media='all'"`. Added `<link rel="preconnect" href="https://telegram.org">`. Added 35 `<link rel="modulepreload">` tags for all ESM modules. |
| `dev.html` | Fixed references to obsolete CSS files (base.css etc.) → `ios.css`. Added `class="app-root"` on #app. |
### Performance Impact
| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| First Paint (skeleton) | 450-850ms | 100-150ms | 3-6x faster |
| Time to Interactive (form) | 900-1800ms | 350-700ms | 2.5-3x faster |
Key wins: eliminated 2 DNS lookups (Google Fonts), flattened 5-level ESM waterfall into 1 parallel fetch, skeleton renders without waiting for 22KB CSS.
### Test Results
- 315 tests passing (309 → 315, +6 from prior session)
- Biome clean
- Commits: 9bff835

## W12: Frontend Performance — Code Splitting + Embedded Data Support (2026-04-10)
**Goal:** Code splitting (defer parse/compile of unused modules), client-side support for server-embedded data, navbar save button disabled until dirty.
### Created Files
| File | Purpose |
|------|---------|
| `tests/app-boot.test.js` | 4 tests: `parseEmbeddedData()` — valid JSON, missing element, invalid JSON, empty textContent. Uses DOM shim `getElementById`. |
### Changed Files
| File | What changed |
|------|-------------|
| `index.html` | Added `<!--__DATA__-->` marker for server-side data injection (Phase 81). Removed 6 modulepreload links for code-split modules (phone-edit, phone-edit-actions, phone-edit-messaging, success-overlay, load-error, ios-toast). |
| `app.js` | Added embedded data check: reads `#__DATA__` element, parses JSON, passes directly to `mountForm()` skipping skeleton + API fetch. Fallback to existing `loadAndMount()` if no embedded data. Removed static import of `createLoadError` → dynamic `import()`. `showLoadError()` now async. |
| `src/mount-form.js` | Removed 3 static imports (`createToast`, `pushPhoneEdit`, `createSuccessOverlay`). `onPhoneTap`/`onPhoneAdd` → `async` with `await import("./ui/screens/phone-edit.js")`. `save()` → dynamic imports for success overlay and toast. `checkDirty()` now also toggles `screen.saveBtn.disabled`. |
| `src/ui/screens/edit.js` | `saveBtn.disabled = true` at creation (starts greyed out). `saveBtn` exposed in return object. JSDoc updated: `onPhoneTap`/`onPhoneAdd` callbacks now `void | Promise<void>`. |
| `css/ios.css` | Added `.ios-navbar__btn:disabled { opacity: 0.3; pointer-events: none }`. |
| `tests/helpers/dom-shim.js` | Added `getElementById(id)` method — walks DOM tree by `id` attribute. |
### How It Works
1. Server (Phase 81, future) injects `<script id="__DATA__" type="application/json">{...}</script>` at `<!--__DATA__-->` marker
2. `app.js` boot checks `document.getElementById("__DATA__")` → if present, parses JSON and calls `mountForm()` directly (no skeleton, no fetch)
3. If no embedded data → existing flow: skeleton → `getForm()` API call → mount
4. Push screens (phone-edit, success-overlay, toast, load-error) loaded via dynamic `import()` on first use — defers parse/compile until needed
5. Navbar "Сохранить" button starts `disabled=true` (opacity 0.3). `checkDirty()` toggles both navbar button and MainButton together
### Test Results
- 319 tests passing (315 → 319, +4 new)
- Biome clean (2 pre-existing CSS !important warnings)
- Commits: 2a78906..e761ea2
