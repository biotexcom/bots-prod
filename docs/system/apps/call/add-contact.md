# System — add-contact (➕ phone check + Mini App create/adopt)

Technical twin of `ai/surfaces/qa-assistant/call/skills/call-add-contact/SKILL.md`. Source of truth: `apps/call_bot/` code.

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| `[➕ Добавить анкету]` button on the batch keyboard | `apps/call_bot/features/trainee/render_batch.py::build_batch_keyboard`, `features/trainee/templates/batch_list.py::btn_add_contact` |
| Phone-check flow (prompt, validation, decision, cancel) | `apps/call_bot/features/trainee/handlers/add_contact.py` |
| The post-phone DECISION (six branches) | `apps/call_bot/services/add_contact_screen.py::AddContactScreenService.decide` |
| Reject-message templates | `apps/call_bot/features/trainee/templates/batch_list.py` (`phone_invalid`, `phone_unsupported_country`) |
| Branch texts | `features/trainee/templates/batch_list.py` (`phone_call_in_progress`, `phone_own`, `phone_taken`, `phone_in_program`, `phone_free`) |
| History block | `apps/call_bot/features/trainee/templates/history.py::render_history_block` + `HistoryTemplates` |
| Phone parsing (single source) | `libs/core/phone.py::parse_phone_for_form` → `ParsedPhone \| PhoneFormError`; 8-country whitelist `SUPPORTED_COUNTRIES` + `SUPPORTED_COUNTRY_FLAGS` |
| Live-card lookup | `apps/call_bot/repositories/contact_phone_repo.py::find_live_cards_by_digits` |
| History query | `apps/call_bot/repositories/contact_phone_repo.py::get_phone_history` |
| Create endpoint | `apps/call_bot/api/routes/webapp/contact.py` (`POST /api/webapp/contact`) |
| Create/adopt service | `apps/call_bot/services/manual_add_service.py::ManualAddService.create_contact` |
| Merge helpers | `apps/call_bot/services/adopt.py` (`merge_phones`, `merged_fields`) |
| Phone rules (cap, ⭐-on-Uzbek) | `apps/call_bot/services/contact_form_service.py::normalize_phones` |
| Insert / adopt writes | `apps/call_bot/repositories/contact_repo.py` (`create_contact_on_conn`, `update_fields_on_conn`, `mark_adopted_on_conn`, `get_for_update_on_conn`) |
| Silent hand-over of a taken card | `apps/call_bot/services/take_replace_service.py::TakeReplaceService` |

## Entry — NOT a direct Mini App

The batch `[➕ Добавить анкету]` button is a **callback** (`TraineeAction(action="add_contact")`), not a `WebAppInfo`. `on_add_contact` → `handle_on_add_contact`:
- `state.set_state(AddContactSG.waiting_phone)`
- `session.save_adding_contact(telegram_id, True)` — sets the tab-block flag
- edits the main message to `phone_prompt()` + a single `[◀ Отмена]` row (`cancel_add` callback)
- `main_msg.sync_obzvon_anchor(telegram_id)` — repaints 💎/❓ red (see `system/tabs.md`)

## Phone input — `on_phone_input` (`AddContactSG.waiting_phone`, `F.text`)

1. `get_main_msg_id(tid)`; if absent → `state.clear()` + warn (`add_contact_no_main_msg`).
2. `classify_phone(raw)` (a thin wrapper over `parse_phone_for_form`) returns `ParsedPhone | PhoneFormError`. It accepts input with or without `+` and with spaces/dashes; it tries `parse_uz_phone` FIRST (so a bare local `901234567` is read as UZ, not `+90…` Turkey), else prepends `+` and parses generically. Two error branches:
   - `PhoneFormError.UNSUPPORTED_COUNTRY` (a valid number outside the 8) → `phone_unsupported_country()` + `logger.info("phone_rejected_unsupported_country", telegram_id, entered=raw)`
   - `PhoneFormError.INVALID` (unparseable / not a real number) → `phone_invalid()` + `logger.info("phone_rejected_invalid", telegram_id, entered=raw)`
3. On error: reply with the message, `schedule_delete(bot, tid, [msg_id, reply_id])` (default 3s autodelete of BOTH messages); the prompt stays. Return — FSM state preserved so she retries. (`entered` carries the full typed number — PII allowed in logs per `logging.md` §2.)
4. On success (`ParsedPhone`): delete her message (suppressing `TelegramBadRequest`/`TelegramNotFound`), `screen.decide(tid, parsed)`, `state.clear()`, then edit the main message with `decision.text` and either `[◀ Отмена]` or `[◀ Отмена] [➕ Создать анкету]`, `parse_mode="HTML"` (the history branch emits a `<blockquote expandable>`). The create button = `WebAppInfo(url=f"{webapp_url}/?phone={parsed.national}&country={parsed.iso}")`.

## The decision — six branches, first match wins

`AddContactScreenService.decide` looks the typed number up by its DIGIT key (`normalize_phone`) via `find_live_cards_by_digits`, newest card first, then evaluates in this order. Each emits `add_contact_screen_decided` at INFO with `kind` + `contact_id`.

| # | Branch (`AddScreenKind`) | Condition | Text | ➕ offered |
|---|---|---|---|---|
| 1 | `CALL_IN_PROGRESS` | the card has an owner AND `RedisCallState.get_state(owner, contact_id)` has `started_at` set, `result is None`, `before_call_error is None` | `phone_call_in_progress(pseudonym)` — RU «📞 Ей сейчас звонит {имя} — попробуй через пару минут» / UZ «📞 Unga hozir {имя} qo'ng'iroq qilyapti — bir necha daqiqadan keyin urinib ko'ring» | no |
| 2 | `OWN_POTENTIAL` | pipeline-active AND the owner IS the adder | `phone_own()` — RU «✅ Она уже в твоём списке» / UZ «✅ U allaqachon sizning ro'yxatingizda» | no |
| 3 | `OTHER_POTENTIAL` | pipeline-active AND another owner | `phone_taken(pseudonym)` — RU «⚠️ Закреплён за {имя}» / UZ «⚠️ {имя} ga biriktirilgan» | no |
| 4 | `IN_PROGRAM` | `status == "in_program"` | `phone_in_program()` — RU «✅ Она уже в программе» / UZ «✅ U allaqachon dasturda» | no |
| 5 | `HISTORY` | `get_phone_history` non-empty | `render_history_block(entries)` | yes |
| 6 | `FREE` | anything else, INCLUDING a card sitting in somebody's call list | `phone_free()` — RU «✅ Номер свободен» / UZ «✅ Raqam bo'sh» | yes |

- **Pipeline-active** means `status in ("hot","warm") AND pipeline_added_at IS NOT NULL AND assigned_to IS NOT NULL` — `hot`/`warm` alone survives a girl leaving the pipeline, so status alone cannot decide.
- Branch 6 deliberately says NOTHING about the manager whose call list she sits in; the take-and-replace happens silently on save.
- The lookup LEFT-JOINs `managers`, so an OWNERLESS card is visible (2850 of 7339 production cards on 2026-07-30). The retired `find_owner_by_phone` INNER-JOINed and made every one of them invisible — grep is empty, the symbol no longer exists.

## The history block

`get_phone_history(digits)` returns `HistoryEntry` rows (oldest first) from `contacts_trash` joined by digit-keyed `contact_phones_trash`, restricted in SQL to `HISTORY_TRASH_REASONS` = `rejected` · `wrong_gender` · `archived_by_manager`. Returns to the queue and every not-reached disposition never enter the query. Each row LEFT JOINs its newest `contact_archived` event by the preserved contact number for `full_ru` / `full_uz` / `criteria_matched`.

`render_history_block` emits the header outside a SINGLE `<blockquote expandable>` holding every entry, dates bold via `libs/core/date_format.py::format_day_month_year` on the Tashkent day, a blank line between entries. Stored reason texts cross `libs/telegram/markdown_html.py::md_to_telegram_html` (default single-argument form) — nothing is hand-escaped. Over `HISTORY_MAX_CHARS` (4000) the OLDEST entries are dropped and the block opens with `…`, so the newest always survives.

Kinds: `DISPOSITION` (reuses `DispositionTemplates.selected_text`) · `ARCHIVE_CRITERIA` (`age_out_of_range` / `cesarean_too_many` / `no_children`) · `ARCHIVE_TEXT` · `ARCHIVE_BARE` (an archive row whose event is missing).

## Create / adopt — `POST /api/webapp/contact`

- Auth: `Authorization: tma <initData>` via `get_telegram_user` (HMAC-SHA-256).
- Body: `ContactCreateRequest` (`schemas.py`) — `name` required, `phones` 1–10, optional `city/age/height/weight/children_count/cesarean_count/blood_type`.
- `ManualAddService.create_contact` runs ONE transaction: `lock_phone_digits(conn, digits)` (sorted, `libs/repositories/phone_guard.py`) → `find_live_cards_by_digits_on_conn` → adopt-or-insert. It returns `CreateOutcome(contact_id, adopted, previous_holder)`; the endpoint answers `{"contact_id": N}`.
- **≥2 distinct cards** → `ManualAddRefused(TWO_CARDS)`; the endpoint logs `manual_add_phone_conflict` at ERROR with both ids (error topic) and answers 409.
- **Exactly 1 card** → `get_for_update_on_conn` row-locks it and every refusal branch is RE-EVALUATED on committed state: call in progress → `CALL_IN_PROGRESS`; `in_program` → `IN_PROGRAM`; pipeline-active with another owner → `TAKEN`. The adder's OWN pipeline card takes a fields+phones update with NO second `added_to_pipeline` event (a double-submit is idempotent). Otherwise ADOPT: `merged_fields` (a None form field keeps the existing value) → `update_fields_on_conn`, `mark_adopted_on_conn` (`status='hot'`, `assigned_to`, `assigned_at`, `disposition='manually_added'`, `disposition_at`, `disposition_by`, `noanswer_streak=0`, `last_call_status=NULL`, `available_from=NULL`), `merge_phones` → `replace_phones_on_conn`, then the `added_to_pipeline` event + marker.
- **0 cards** → `find_trashed_by_digits_on_conn`; a hit logs `manual_add_trash_resurfaced` and falls through to the plain INSERT. A trashed row is NEVER restored — the girl gets a NEW card beside it.
- Refusal codes map 1:1 to a 409 `detail`: `two_cards` · `taken` · `call_in_progress` · `in_program`; the webapp owns the wording (`SAVE_REFUSALS` in `webapp/src/i18n.js`).
- Post-commit: `fire_and_forget_recompute(gate, telegram_id)`; then, when a previous holder exists, `TakeReplaceService` — `strip_now` synchronously for a self-adopt, else `fire_and_forget_take_replace`.
- `normalize_phones(phones) -> (corrected_phones, has_uz_phone)`: `len ≤ MAX_PHONES` (10, `too_many_phones`); exactly one `is_primary` (`exactly_one_primary`); each phone parsed by `parse_phone_for_form` → `unsupported_country` / `invalid_phone`. It then enforces the **⭐-on-Uzbek invariant**: if any phone is Uzbek and the current ⭐ is missing or on a foreign number, the ⭐ moves to the first Uzbek number; a foreign-only list keeps its ⭐ untouched.
- Errors → 422 (phone code) / 409 (refusal code) / 500 `db_error`.
- After create: `_close_add_contact_block` — clears the add-contact flag, `sync_obzvon_anchor` (tabs blue), re-renders the batch list (best-effort; a `RedisError` is logged, not raised — `/start` recovers).

## Take-and-replace — what the previous holder sees

`TakeReplaceService.run` (after the commit): `remove_contact_from_all_batches` strips her from EVERY session that holds her → his `current_contact_id` is cleared when it pointed at her → ONE replacement card is dealt through `assign_batch` with the wrap-to-0 retry (exhausted → the list is one shorter, never an error) → his list is repainted ONLY when he is resting on it (`active_tab == "obzvon"` AND not mid-add-flow AND no card open), in HIS language read from `call:session:{tid}.lang`. He is told NOTHING — no toast, no message. Failures after the commit log `take_replace_failed` at ERROR (error topic).

## Notes

- A manually-added or adopted girl never enters the call batch — she goes straight to Потенциальные (`status='hot'`). A foreign-only contact (`has_uz_phone=false`) stays there but never enters the обзвон queue (the `assign_batch` filter excludes it).
- `has_uz_phone` is DERIVED and recomputed on every phone write; on the adopt path it comes from the MERGED, trimmed set, so keeping an Uzbek number preserves eligibility. See `system/contact-phones.md`.
- Cross-link: `system/contact-phones.md` (phone storage, the cap, the three guarded writers), `system/tabs.md` (the red-tab block), `system/batch-list.md` (the ➕ button placement), `system/calling.md` (the dial-guard popup), `system/redis-keys.md` (`lang`, `adding_contact`).
