# System — add-contact (➕ phone check + Mini App create)

Technical twin of `docs/call/add-contact.md`. Source of truth: `call_bot/` code.

## Screens ↔ files

| Surface | File |
|---|---|
| `[➕ Добавить анкету]` button on the batch keyboard | `call_bot/features/trainee/render_batch.py` (`build_batch_keyboard`), `templates/batch_list.py::btn_add_contact` |
| Phone-check flow (prompt, validation, ownership, free screen, cancel) | `call_bot/features/trainee/handlers/add_contact.py` |
| Format-error template methods | `call_bot/features/trainee/templates/batch_list.py` |
| Ownership lookup | `call_bot/repositories/contact_phone_repo.py::find_owner_by_phone` |
| Create endpoint | `call_bot/api/routes/webapp/contact.py` (`POST /api/webapp/contact`) |
| Create service + phone rules | `call_bot/services/contact_form_service.py` (`create_contact`, `_validate_phones`) |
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
2. `_validate_phone(raw)` returns a bilingual error string or `None`. Order:
   - not `startswith("+")` → `phone_no_plus`
   - digits part not `isdigit()` → `phone_not_digits`
   - `len(digits) < 10 or > 15` → `phone_wrong_length`
   - `phonenumbers.parse` + `is_valid_number` fails (or `NumberParseException`) → `phone_invalid_country`
3. On error: reply with the message, `schedule_delete(bot, tid, [msg_id, reply_id])` (default 3s autodelete of BOTH messages); the prompt stays. Return — FSM state preserved so she retries.
4. On success: normalise `phone = raw.lstrip("+").replace(" ","").replace("-","")`; delete her message (suppressing `TelegramBadRequest`/`TelegramNotFound`); `find_owner_by_phone(phone)`; `state.clear()`.

## Ownership — three branches

`find_owner_by_phone` returns `(owner_tid, owner_name) | None`:
- `owner is not None` and `owner_tid == tid` → `phone_own()` (`✅ Она уже в твоём списке`), `[◀ Отмена]` only.
- `owner is not None` and `owner_tid != tid` → `phone_taken(owner_name)` (`⚠️ Закреплён за {имя}`), `[◀ Отмена]` only.
- `owner is None` → `phone_free()` (`✅ Номер свободен`) + `[◀ Отмена] [➕ Создать анкету]`, the create button = `WebAppInfo(url=f"{webapp_url}/?phone={phone}")`.

This is the corrected count — the old flat spec knew only two outcomes (taken / free); `phone_own` is the third.

## Create — `POST /api/webapp/contact`

- Auth: `Authorization: tma <initData>` via `get_telegram_user` (HMAC-SHA-256).
- Body: `ContactCreateRequest` (`schemas.py`) — `name` required, `phones` 1+, optional `city/age/height/weight/children_count/cesarean_count/blood_type`.
- `contact_creator.create_contact(telegram_id=user.id, ...)` → insert with `status='hot'`, `assigned_to=telegram_id`, `disposition='manually_added'`, `pipeline_added_at=now()`. Name is title-cased in the service.
- `_validate_phones`: `len ≤ 5` (`too_many_phones`); exactly one `is_primary` (`exactly_one_primary`); the primary must pass `parse_uz_phone` (`primary_must_be_uz`) — обзвон dials the primary and only Uzbek mobiles are dialable; per-phone `phonenumbers.parse` validity.
- Errors → `HTTPException(422, detail=code)` (phone) / `500 db_error` (`asyncpg` failure). Returns `{"contact_id": N}`.
- After create: `_close_add_contact_block` — clears the add-contact flag, `sync_obzvon_anchor` (tabs blue), re-renders the batch list (best-effort; a `RedisError` is logged, not raised — `/start` recovers).

## Notes

- Google Sheets removed (S1a) — there is NO post-create side effect; the contact is persisted only in the database and surfaces at the next `🔄 Новый список`.
- It is never placed into the call batch — it goes straight to Потенциальные (`status='hot'`).
- Cross-link: `system/contact-phones.md` (phone storage), `system/tabs.md` (the red-tab block), `system/batch-list.md` (the ➕ button placement).
