# System — add-contact (➕ phone check + Mini App create)

Technical twin of `ai/surfaces/qa-assistant/call/skills/call-add-contact/SKILL.md`. Source of truth: `call_bot/` code.

## Screens ↔ files

| Surface | File |
|---|---|
| `[➕ Добавить анкету]` button on the batch keyboard | `call_bot/features/trainee/render_batch.py` (`build_batch_keyboard`), `templates/batch_list.py::btn_add_contact` |
| Phone-check flow (prompt, validation, ownership, free screen, cancel) | `call_bot/features/trainee/handlers/add_contact.py` |
| Reject-message template methods | `call_bot/features/trainee/templates/batch_list.py` (`phone_invalid`, `phone_unsupported_country`) |
| Phone parsing (single source) | `libs/common/phone.py::parse_phone_for_form` → `ParsedPhone \| PhoneFormError`; 7-country whitelist `SUPPORTED_COUNTRIES` + `SUPPORTED_COUNTRY_FLAGS` |
| Ownership lookup | `call_bot/repositories/contact_phone_repo.py::find_owner_by_phone` |
| Create endpoint | `call_bot/api/routes/webapp/contact.py` (`POST /api/webapp/contact`) |
| Create service + phone rules | `call_bot/services/contact_form_service.py` (`create_contact`, `normalize_phones`) |
| Insert | `call_bot/repositories/contact_repo.py` (lands `status='hot'`, `disposition='manually_added'`) |

## Entry — NOT a direct Mini App

The batch `[➕ Добавить анкету]` button is a **callback** (`TraineeAction(action="add_contact")`), not a `WebAppInfo`. `on_add_contact` → `handle_on_add_contact`:
- `state.set_state(AddContactSG.waiting_phone)`
- `session.save_adding_contact(telegram_id, True)` — sets the tab-block flag
- edits the main message to `phone_prompt()` + a single `[◀ Отмена]` row (`cancel_add` callback)
- `main_msg.sync_obzvon_anchor(telegram_id)` — repaints 💎/❓ red (see `system/tabs.md`)

(The older `?mode=create` direct-webapp entry described in the deleted `trainee/add-contact.md` is no longer how it works — the flow is callback-driven with a phone check first.)

## Phone input — `on_phone_input` (`AddContactSG.waiting_phone`, `F.text`)

1. `get_main_msg_id(tid)`; if absent → `state.clear()` + warn (`add_contact_no_main_msg`).
2. `classify_phone(raw)` (a thin wrapper over `parse_phone_for_form`) returns `ParsedPhone | PhoneFormError`. It accepts input with or without `+` and with spaces/dashes; it tries `parse_uz_phone` FIRST (so a bare local `901234567` is read as UZ, not `+90…` Turkey), else prepends `+` and parses generically. Two error branches:
   - `PhoneFormError.UNSUPPORTED_COUNTRY` (a valid number outside the 7) → `phone_unsupported_country()` + `logger.info("phone_rejected_unsupported_country", telegram_id, entered=raw)`
   - `PhoneFormError.INVALID` (unparseable / not a real number) → `phone_invalid()` + `logger.info("phone_rejected_invalid", telegram_id, entered=raw)`
3. On error: reply with the message, `schedule_delete(bot, tid, [msg_id, reply_id])` (default 3s autodelete of BOTH messages); the prompt stays. Return — FSM state preserved so she retries. (`entered` carries the full typed number — PII allowed in logs per `logging.md` §2.)
4. On success (`ParsedPhone`): `phone = parsed.e164.lstrip("+")` is the digit-only owner-lookup form; delete her message (suppressing `TelegramBadRequest`/`TelegramNotFound`); `find_owner_by_phone(phone)`; `state.clear()`. The split `parsed.national` + `parsed.iso` are carried into the create-button URL.

## Ownership — three branches

`find_owner_by_phone` returns `(owner_tid, owner_name) | None`:
- `owner is not None` and `owner_tid == tid` → `phone_own()` (`✅ Она уже в твоём списке`), `[◀ Отмена]` only.
- `owner is not None` and `owner_tid != tid` → `phone_taken(owner_name)` (`⚠️ Закреплён за {имя}`), `[◀ Отмена]` only.
- `owner is None` → `phone_free()` (`✅ Номер свободен`) + `[◀ Отмена] [➕ Создать анкету]`, the create button = `WebAppInfo(url=f"{webapp_url}/?phone={parsed.national}&country={parsed.iso}")` — so the Mini App opens with the country pre-selected and the local digits filled in (Bug 2).

This is the corrected count — the old flat spec knew only two outcomes (taken / free); `phone_own` is the third.

## Create — `POST /api/webapp/contact`

- Auth: `Authorization: tma <initData>` via `get_telegram_user` (HMAC-SHA-256).
- Body: `ContactCreateRequest` (`schemas.py`) — `name` required, `phones` 1+, optional `city/age/height/weight/children_count/cesarean_count/blood_type`.
- `contact_creator.create_contact(telegram_id=user.id, ...)` → insert with `status='hot'`, `assigned_to=telegram_id`, `disposition='manually_added'`, `pipeline_added_at=now()`, plus the derived `has_uz_phone`. Name is title-cased in the service.
- `normalize_phones(phones) -> (corrected_phones, has_uz_phone)`: `len ≤ 5` (`too_many_phones`); exactly one `is_primary` (`exactly_one_primary`); each phone parsed by `parse_phone_for_form` → `unsupported_country` (outside the 7) / `invalid_phone` (unparseable). It then enforces the **⭐-on-Uzbek invariant**: if any phone is Uzbek and the current ⭐ is missing or on a foreign number, the ⭐ moves to the first Uzbek number (a ⭐ already on an Uzbek number is respected); a foreign-only list keeps its ⭐ untouched. `has_uz_phone = any UZ`. It no longer rejects a foreign primary (the old `primary_must_be_uz` is gone).
- `create_contact_on_conn(..., has_uz_phone=...)` persists the flag in the same transaction as the phones + pipeline event.
- Errors → `HTTPException(422, detail=code)` (phone) / `500 db_error` (`asyncpg` failure). Returns `{"contact_id": N}`.
- After create: `_close_add_contact_block` — clears the add-contact flag, `sync_obzvon_anchor` (tabs blue), re-renders the batch list (best-effort; a `RedisError` is logged, not raised — `/start` recovers).

## Notes

- Google Sheets removed (S1a) — there is NO post-create side effect; the contact is persisted only in the database and surfaces at the next `🔄 Новый список`.
- It is never placed into the call batch — it goes straight to Потенциальные (`status='hot'`). A foreign-only contact (`has_uz_phone=false`) stays in Потенциальные but never enters the обзвон queue (the `assign_batch` filter excludes it) and shows no ⭐ on the potential card.
- `has_uz_phone` is a DERIVED boolean recomputed on every phone write (Phase B) — never a status. See `system/contact-phones.md` for the column, backfill, and the dial-guard.
- Cross-link: `system/contact-phones.md` (phone storage + dialability), `system/tabs.md` (the red-tab block), `system/batch-list.md` (the ➕ button placement), `system/calling.md` (the dial-guard popup).
