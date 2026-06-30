# System — webapp add-contact (Mini App create form)

Technical twin of `ai/surfaces/qa-assistant/webapp/skills/webapp-add-contact/SKILL.md`. Source of truth: `webapp/` (frontend) + `call_bot/` (backend). Shares almost everything with the edit form — see `docs/system/apps/webapp/edit-form.md`; this file covers only the create-mode specifics.

## Entry + prefill (Phase B)

- The bot's add-contact flow validates the typed number with `parse_phone_for_form` and opens the create button as `WebAppInfo(url=f"{webapp_url}/?phone={parsed.national}&country={parsed.iso}")` (`call_bot/features/trainee/handlers/add_contact.py`). See `docs/system/apps/call/add-contact.md`.
- `webapp/app.js` reads `params.get("phone")` and `params.get("country")` (`prefillCountry` defaults to `"UZ"`). Create mode is entered via `mode === "create"` OR `(!contactId && !IS_DEV)` — no `contact_id` param exists because the contact doesn't yet.
- No API fetch on load: `EMPTY_FORM` is mounted directly; when a `phone` param is present the phones list starts with ONE row `{id: -1, phone: assemblePhone(prefillCountry, prefillPhone), country_code: prefillCountry, is_primary: true}` (`assemblePhone` in `webapp/src/utils/phone.js` builds the full international form, e.g. `+998901234567`).
- Prefill is the INITIAL state, so the form starts non-dirty: MainButton stays hidden and the navbar add button disabled until the manager changes something.

## Create-mode UI deltas (`edit.js` with `mode: "create"`)

- Navbar title `t("Добавить анкету", "Anketa qo'shish")`, navbar button `t("Добавить", "Qo'shish")`; MainButton text `TEXTS.create_button` (same `Добавить анкету` pair).
- `validate()` adds two create-only gates after the shared field checks: empty trimmed name → `ERRORS.name_required` on section 1; `phoneManager.getPhones().length === 0` → `ERRORS.phone_required_create` on section 3. Both focus/scroll + error haptic, same as field errors.

## Country source (single, drift-locked)

- The 7 supported countries are duplicated in `webapp/src/i18n.js` (`COUNTRY_CODES`) and `webapp/src/phone-validation.js` (`PHONE_LENGTHS`). A drift-lock test (`tests/libs/common/test_country_source_drift.py`) asserts both equal Python `SUPPORTED_COUNTRIES` (`libs/common/phone.py`) — JS cannot import Python, so the lists can never silently diverge.

## Create contract — `POST /api/webapp/contact`

- Body: `name` (required), `phones` (1–5), optional fields; same shape as the PUT update.
- Auth: `get_telegram_user` from initData → `assigned_to = user.id`.
- `contact_form_service.create_contact` → `normalize_phones(phones)` (whitelist + ⭐-on-Uzbek + `has_uz_phone`) → insert with `status='hot'`, `disposition='manually_added'`, `assigned_to=user.id`, `has_uz_phone`. Returns `{contact_id}`.
- 422 detail codes: `too_many_phones` / `exactly_one_primary` / `invalid_phone` / `unsupported_country` (Phase B). The client maps each to `PHONE_ERRORS[code]` in `webapp/src/i18n.js` for the save-error toast.

## Cross-links

`docs/system/apps/webapp/edit-form.md` (shared form behaviour, save flow, API layer), `docs/system/apps/call/add-contact.md` (bot side: ➕ flow, ownership check, after-save placement), `docs/system/apps/call/contact-phones.md` (dialability model).
