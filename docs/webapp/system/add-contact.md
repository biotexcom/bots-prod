# System — webapp add-contact (Mini App create form)

Technical twin of `docs/webapp/add-contact.md`. Source of truth: `webapp/` (frontend) + `call_bot/` (backend).

## Entry + prefill (Phase B)

- The bot's add-contact flow validates the typed number with `parse_phone_for_form` and opens the create button as `WebAppInfo(url=f"{webapp_url}/?phone={parsed.national}&country={parsed.iso}")` (`call_bot/features/trainee/handlers/add_contact.py`). See `docs/call/system/add-contact.md`.
- `webapp/app.js` reads `params.get("phone")` and `params.get("country")` (`prefillCountry` defaults to `"UZ"`). Create mode is entered via `mode === "create"` OR `(!contactId && !IS_DEV)`.
- The prefilled phone row is built as `phone: assemblePhone(prefillCountry, prefillPhone)` (full international form, e.g. `+998901234567`), `country_code: prefillCountry`, `is_primary: true`. `assemblePhone` lives in `webapp/src/utils/phone.js`.

## Country source (single, drift-locked)

- The 7 supported countries are duplicated in `webapp/src/i18n.js` (`COUNTRY_CODES`) and `webapp/src/phone-validation.js` (`PHONE_LENGTHS`). A drift-lock test (`tests/libs/common/test_country_source_drift.py`) asserts both equal Python `SUPPORTED_COUNTRIES` (`libs/common/phone.py`) — JS cannot import Python, so the lists can never silently diverge.

## Create contract — `POST /api/webapp/contact`

- Body: `name` (required), `phones` (1–5), optional fields; same shape as the PUT update.
- `contact_form_service.create_contact` → `normalize_phones(phones)` (whitelist + ⭐-on-Uzbek + `has_uz_phone`) → insert with `status='hot'`, `disposition='manually_added'`, `assigned_to=user.id`, `has_uz_phone`. Returns `{contact_id}`.
- 422 detail codes: `too_many_phones` / `exactly_one_primary` / `invalid_phone` / `unsupported_country` (Phase B). The client maps each to `PHONE_ERRORS[code]` in `webapp/src/i18n.js`.

## Cross-links

`docs/webapp/system/edit-form.md` (shared phone form), `docs/call/system/add-contact.md` (bot side), `docs/call/system/contact-phones.md` (dialability model).
