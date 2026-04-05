# Webapp Progress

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
