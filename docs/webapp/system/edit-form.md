# System — webapp edit-form (Mini App phone + field editor)

Technical twin of `docs/webapp/edit-form.md`. Source of truth: `webapp/` (frontend) + `call_bot/` (backend).

## Phone star — client vs server (Phase B)

- **Client no longer blocks a foreign primary.** `webapp/src/ui/screens/phone-edit.js` previously rejected a non-UZ primary in TWO places — the `onDone` block and the `onMakePrimary` block (both showed `PHONE_ERRORS.primary_must_be_uz`). Phase B removed BOTH; the `primary_must_be_uz` entry was deleted from `PHONE_ERRORS` in `webapp/src/i18n.js`. Only the per-country digit/length check (`validatePhoneNumber` → `PHONE_LENGTHS`) remains client-side.
- **Server fixes the star.** `PUT /api/webapp/form/{contact_id}` → `contact_form_service.update_form` → `normalize_phones(phones) -> (corrected_phones, has_uz_phone)`:
  - 7-country whitelist via `parse_phone_for_form` → 422 `unsupported_country` / `invalid_phone`.
  - ⭐-on-Uzbek invariant: moves the star to the first Uzbek number when the current star is missing or foreign and any Uzbek number exists; respects a star already on a Uzbek number; leaves a foreign-only list untouched.
  - `has_uz_phone` persisted on the contact in the same update; drives the обзвон queue filter + the potential-card ⭐ gating.

## Country picker (drill-down, depth 3)

- `form → phone → country` push navigation; options from `COUNTRY_CODES` (`webapp/src/i18n.js`), 7 countries. No native `<select>`. Drift-locked against `SUPPORTED_COUNTRIES` (see `system/add-contact.md`).

## Save → re-render

- On success `PUT /api/webapp/form/{contact_id}` re-renders the обзвон card AND (if open) the potential card. The potential card's ⭐ is gated on `has_uz_phone` (`potential/.../render/formatting.py`).

## Cross-links

`docs/webapp/system/add-contact.md`, `docs/call/system/contact-phones.md` (dialability model + ⭐-on-Uzbek invariant), `docs/call/system/calling.md` (dial guard).
