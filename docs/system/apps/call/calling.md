# System — calling (contact card states, buttons, call flow)

Technical twin of `ai/surfaces/qa-assistant/call/skills/call-calling/SKILL.md`. Source of truth: `call_bot/` code.

## Card-state precedence — `render_card.py::format_card_text`

The `disposition` arg `format_card_text` branches on is `selected_disposition(data.call_state)` — read from the Redis call-state blob ONLY, NEVER `data.contact.disposition` (the DB). See "Render source of truth (outcome)" below.

Checked in this order (first match wins):
1. **DONE** — `call_state.result is not None`:
   - disposition set → sections `section_call_result()` + `section_your_choice()`; `show_back=True`, `show_call = show_call_after_disposition(disposition)`, `show_edit = call_state.answered and disposition not in TRASH_DISPOSITIONS`.
   - result not in `SYSTEM_ERRORS` and no disposition → `show_disposition=True`, `disposition_type = "answer" if ANSWER else "not_reached"`, `show_back=False`.
   - system error (`NOMONEY`/`BUSYOUT`) → `show_call=show_call_after_result(...)`, blue button, not processed.
2. **ERROR** — `before_call_error is not None`: `show_call = before_call_error != WRONG_PHONE`, `show_back=True`.
3. **CALLING** — `started_at is not None`: `is_calling=True`, `show_back=False`, `show_edit = call_state.answered`.
4. **INITIAL** — `CardFlags(show_call=True)`.

## Card body assembly — `ContactCardTemplates.contact_card`

**Bug 9 — shared anketa block.** `ContactCardTemplates.contact_card` now delegates to `libs/templates/anketa_block.py::format_anketa_block` (the SAME function the potential main card uses — lives in `libs/` so two projects share it without a cross-project import). Lines appended in fixed order, each only if its value is not `None` (`0` IS shown): header `📋 Карточка контакта`; `format_phone_block(phones)` (see `system/contact-phones.md`); `👤 {name}`; `🏙 {_city_display(city)}`; `🎂 Возраст: {age}` / `Yosh`; `📏 Рост: {height} см` / `Bo'y …sm`; `⚖️ Вес: {weight} кг` / `Vazn …kg`; **`📊 ИМТ: {NN}`** (NEW standalone BMI line via `format_bmi_line` — the call-list card had none before; out-of-range appends `⬆️ +{N} кг` / `⬇️ −{N} кг`, no `!`); `👶 Детей: {children_count}` / `Bolalar`; `🏥 Кесарево: {cesarean_count}` / `Kesarevo`; `🩸 Группа крови: {_blood_type_display(blood_type)}` / `Qon guruhi`. City/blood UZ display via `libs/i18n.py` helpers. `cesarean_count` is now an `int` end-to-end (was `str | None` at the template boundary).

**Language resolution.** The card text (header + every `_t(ru, uz)` line) follows the single `_lang_var` ContextVar, set per transport boundary via `detect_lang(language_code)`: Telegram updates → `LangMiddleware`, webapp routes → `get_telegram_user` (initData), Unitalk webhook → `webhook_card_renderer` (the only legitimate `call_state.lang` source). Render code MUST NOT override `_lang_var` from `call_state.lang` — doing so painted Russian for not-yet-called contacts (default `"ru"`) and flipped uz→ru after the first call; a drift-lock (`tests/call_bot/test_render_lang_override_drift.py`) forbids it outside the webhook.

## Button matrix constants

Both constants + their predicates live in `features/trainee/call_state_view.py` (moved out of `render_card.py` so card and list share one decision module):
- `_NO_CALL_COMBOS = {("ANSWER",16), ("FAIL",1), ("FAIL",41)}` — these results hide 📞; tested via `show_call_after_result(state, cause)`.
- `_CALL_AFTER_DISPOSITIONS = {NOT_TALKED, NO_AUDIO, NO_ANSWER, BUSY}` — only these bring 📞 back after a disposition; tested via `show_call_after_disposition(disposition)`.
- `show_edit = call_state.answered and disposition not in TRASH_DISPOSITIONS` (trash → the form would 404).
- Mini App edit button: `WebAppInfo(url=f"{webapp_url}/?contact_id={id}")` (`build_card_keyboard`, only when `show_edit and webapp_url`).
- **All card buttons are `style="primary"` (blue).** Every button in `build_card_keyboard` (📞 call, 🔄 refresh, ✏️ edit-web_app, ◀ back) and `build_disposition_keyboard` (all answer + not-reached buttons) carries `style="primary"` — cosmetic only, no logic change. `style` is orthogonal to `web_app` (Bot API 9.4+; the mock validator passes it, see `tests/mock_server/tests/test_styled_webapp_button.py`).

## Result map — `templates/contact_card.py::_RESULT_BY_COMBO`

`(ANSWER,16)`→reached, `(NOANSWER,16)`→no_answer, `(BUSY,17)`→busy, `(FAIL,41)`→dropped, `(FAIL,1)`→dead_number, `(NOMONEY,16)`→nomoney, `(BUSYOUT,16)`→busyout, else→unknown. Section headers: `section_call_result` = `<b>Результат звонка:</b>`, `section_your_choice` = `<b>Выбранный статус:</b>` (the deleted `trainee/call.md` mockup said `📋 Ваш выбор:` — outdated; code wins).

## Call flow

- `on_call` delegates to module-level `handle_on_call` (extracted for direct test invocation, mirrors `handle_on_contact`).
- **No dial guard (5-bugfixes phase)** — the former pre-dial guard + `dial_not_uz()` popup were REMOVED. `handle_on_call` now reads `primary = primary_phone(data.phones)` and calls `contact_caller.call(...)` directly. call-list membership already requires `has_uz_phone = true` (`assign_batch`/`assign_priority_batch`) and ⭐ is forced onto a UZ number, so the dialed primary is always UZ; the only firing case was a stale card after a phone edit, which telephony already resolves (`WRONG_PHONE` → auto-trash, see below). The unused `parse_uz_phone` import and the `dial_not_uz` template were deleted. See `system/contact-phones.md`.
- On a dialable primary, `handle_on_call` sets `callback_answer.text = call_initiated()` (`📞 Звонок начат...` / `📞 Qo'ng'iroq boshlandi...`) only after `contact_caller.call` returns a started state.
- `on_call` → `manager_reader.get_by_telegram_id` (SIP line) → `card_fetcher.get_card_data` → `on_call_impl` → Unitalk:
  - OK → `call_state.set_calling` → render CALLING.
  - `WRONG_PHONE` (done-by-disposition) → `logger.error("call_error_wrong_phone")` → `move_to_trash` with reason **`wrong_number`** (was `dead_number`), `trashed_by=0` → **`set_disposition(telegram_id, contact_id, "wrong_number")`** mirror (synchronous, before the fire-and-forget render — bot-set outcome so the batch list marks her done + red from Redis only) → `set_error` (carries the `wrong_number` outcome forward) → render ERROR. The toast is `ContactCardTemplates.wrong_phone_trashed()` (`Неверный номер — контакт перемещён в корзину` / `Notoʻgʻri raqam — kontakt savatga koʻchirildi`), set in `handle_on_call` when the returned state carries `before_call_error == WRONG_PHONE`. No `mark_called` on this path.
  - SIP errors → `set_error` only (NO `mark_called`) → render ERROR; contact stays `assigned`, blue button.
- Webhook `CALL_END` (`api/routes/unitalk.py`, `call_end.py`): `set_result(cause=)`; `state not in {NOMONEY,BUSYOUT}` → `mark_called`; `(state,cause)` not known → `logger.error("unknown_call_combo")`; `NOMONEY` → `logger.error("unitalk_nomoney")` (no mark_called); `BUSYOUT` → `logger.warning("unitalk_busyout")` (no mark_called); `(FAIL,1)/(FAIL,41)` → `logger.error("dead_number_detected")`; render DONE (re-render retried once on `TelegramNetworkError`, else 🔄 recovers).
- Webhook `CALL_ANSWER` (`call_answer.py`): `set_answered` → render CALLING+ANSWERED (✏️).

## Files

`features/trainee/handlers/card.py`, `services/call_service.py`, `features/trainee/render_card.py`, `features/trainee/templates/contact_card.py`, `features/trainee/templates/archive.py`, `repositories/redis_call_state.py`, `repositories/contact_repo.py` (`mark_called`), `api/routes/unitalk.py`, `services/unitalk_service.py`, `models/enums.py`, `models/call_state.py`, `errors.py`.

## Render source of truth (outcome)

The card and the batch list derive done/outcome from the Redis `ContactState` ONLY, via `features/trainee/call_state_view.py`:
- `selected_disposition(state)` — the single accessor the card reads (converts the stored value-string back to `Disposition`; empty/unknown → `None`, logs `unknown_disposition`, never raises). `contact.disposition` (DB) is the durable record, NEVER a render input.
- `is_processed(state)` / `button_style(state)` — list done + colour (see `system/batch-list.md`).
- `show_call_after_result` / `show_call_after_disposition` — when 📞 reappears.

A re-call (`RedisCallState.set_calling`) clears the Redis outcome (`disposition=None`), so the card shows the disposition buttons again while the DB keeps the prior outcome for analytics — the two re-converge when the trainee re-picks. The disposition handler patches `call_state` (not `contact`) for the immediate post-outcome render (`handlers/disposition.py`). A drift-lock (`tests/call_bot/features/trainee/test_done_definition_drift.py::test_render_files_do_not_read_contact_disposition`) forbids any render file from reading `contact.disposition`. This closed a prod deadlock: a re-call desynced the DB outcome (still set) from the Redis outcome (cleared), freezing the trainee's list (Sabina 8542208463 + 2 more).

## Cross-links

`system/sip-cause-codes.md` (result codes + final-status rule), `system/refresh.md` (🔄 recovery), `system/disposition.md` (the status buttons), `system/telephony.md` (before-call errors), `system/contact-phones.md` (phone block).
