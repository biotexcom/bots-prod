# Phase S25 — Potential card button fixes: always-visible WebApp + primary color

## Problem 1: «✏️ Изменить» button disappears
The «✏️ Изменить» button (opens Mini App for contact editing) disappears from the card after many user actions. Root cause: `webapp_url` parameter is manually threaded through ~49 `fire_and_forget_card_render` / `render_main_card` call sites. **20 of them omit `webapp_url`**, so `_edit_button()` returns `None` and the button vanishes.

## Problem 2: primary buttons render gray instead of blue
`_styled_track_btn` in `main_card.py:126-127` has a shortcut: when `style == "primary"`, it calls `_btn()` which creates `InlineKeyboardButton` **without the `style` field**. Result: buttons that should be blue (primary) render as gray (unstyled). Same issue in `_btn()` (used by «В обзвон», «В архив», «К списку»).
Rule: **clickable = colored (primary/success/danger), non-clickable = gray (no style)**. Calendar already follows this — weekday headers and empty cells are gray, days and arrows are colored.

## Desired behaviour

### Keyboard layouts by CardMode

**NORMAL / OTHER_ACTIVE / REJECTED** — full action card:
```
[🔵Месячные ] [🔵Анализы  ]
[🔵Другое   ] [🔵ДИФ      ]
[🔵Вылет    ] [🔵✏️Изменить]   ← always present, right of Вылет
[🔵В обзвон ] [🔵В архив   ]
[🔵К списку ]
```
🔵 = primary (blue), 🟢 = success (green, active track), 🔴 = danger (red, blocked).
REJECTED is identical layout — action buttons are red (danger style), popup blocks clicks.

**IN_PROGRAM** — contact left pipeline, no action buttons:
```
[🔵✏️Изменить] [🔵К списку ]   ← keep as-is
```

**NOT_JOINED** — contact didn't join, no action buttons:
```
[🔵В обзвон ] [🔵В архив   ]
[🔵✏️Изменить] [🔵К списку ]   ← keep as-is
```

### Visibility rule
«✏️ Изменить» shown whenever `webapp_url` setting is non-empty (per-deployment, not per-card). No card-level conditions hide it.

## Fix scope

### Bug 1: missing `webapp_url` in 20 call sites
Pass `webapp_url=settings.call.webapp_url` in all 20 missing call sites:

| File | Lines |
|---|---|
| `handlers/list.py` | 225 |
| `handlers/track_d/sub_card_buttons.py` | 39 |
| `handlers/callback/return_flow.py` | 422, 591 |
| `handlers/track_c/other_text_flow.py` | 143, 196 |
| `handlers/archive/archive_flow.py` | 540, 708, 813 |
| `handlers/track_a/coke_finish_picker.py` | 176 |
| `handlers/track_a/coke_start_picker.py` | 115 |
| `handlers/track_a/period_cancel_flow.py` | 123 |
| `handlers/track_a/period_waiting_picker.py` | 166, 186 |
| `handlers/track_a/sub_card_buttons.py` | 41 |
| `handlers/track_b/analyses_cancel_flow.py` | 121 |
| `handlers/track_b/analyses_picker.py` | 187, 207 |
| `handlers/track_b/analyses_submit.py` | 114 |
| `handlers/track_b/program_choice.py` | 185 |

### Bug 2: `_styled_track_btn` and `_btn()` skip `style="primary"`
- `_styled_track_btn` (`main_card.py:126-127`): remove the `if style == "primary": return _btn(...)` shortcut — always call `styled_button(..., style=style)`.
- `_btn()` (`main_card.py:101-105`): used for «В обзвон», «В архив», «К списку» — must also use `styled_button(..., style="primary")`.

### Bug 3: cancel button label — «◀ Отмена» for calendars, «❌ Отмена» stays for text inputs
**Calendars only**: must use `«◀ Отмена»` / `«◀ Bekor qilish»`. Create a new `FlowPrompts.calendar_cancel_label()` or rename existing.
Currently broken calendar pickers (use wrong label):
- `track_d/dif_ok_picker.py` — uses `SubDifTemplates.btn_back()` → «◀ Назад»
- `track_d/fly_ok_picker.py` — uses `SubFinalNewTemplates.btn_back()` → «◀ Назад»
All other calendar pickers use `FlowPrompts.flow_cancel_label()` → «❌ Отмена» — wrong emoji for calendars.
**Text input flows**: keep `«❌ Отмена»` as-is.

Full list of **calendar pickers** (20 files, need «◀ Отмена»):
- `track_d/dif_ok_picker.py`
- `track_d/dif_reschedule_flow.py` (stage 2)
- `track_d/flight_reschedule_flow.py` (stage 2)
- `track_d/fly_ok_picker.py`
- `track_c/other_end_date_picker.py` (stage 2)
- `track_c/other_reschedule_picker.py` (stage 2)
- `track_a/coke_extend_flow.py` (stage 2)
- `track_a/coke_finish_picker.py`
- `track_a/coke_start_picker.py`
- `track_a/coke_stop_flow.py` (stage 2)
- `track_a/period_reschedule_flow.py` (stage 2)
- `track_a/period_waiting_picker.py`
- `track_b/analyses_picker.py`
- `track_b/analyses_reschedule_flow.py` (stage 2)
- `track_b/analyses_result_reschedule_flow.py` (stage 2)
- `track_b/analyses_submit.py`
- `track_b/donor_verdict_ok.py`
- `track_b/treatment_prolong_flow.py` (stage 2)
- `track_b/treatment_reschedule_flow.py` (stage 2)
- `track_b/verdict_treatment_flow.py` (stage 2)

### Bug 4: flow screens — missing header + unwanted blockquote
Every flow screen (calendar AND text input) must show the header, but NO blockquote between header and prompt. Some have blockquote with context text, some have no header at all. Both wrong.
Correct layout for ALL flow screens:
```
Имя Фамилия
Возраст лет 📍 Область
🎯 Сурмама              ← or «Сурмама + Донор», or absent if not set

«Выбери дату» / «Введите текст...»   ← NO blockquote between
```
Fix: remove `context_ru` / `context_uz` from all `build_flow_screen_text` / `make_flow_screen_builder` calls. Add header where missing.

**Calendar pickers with blockquote to remove** (18 files):
- `track_d/dif_ok_picker.py` — «Дата ДИФ»
- `track_d/dif_reschedule_flow.py` — «Перенос ДИФ»
- `track_d/flight_reschedule_flow.py` — «Перенос вылета»
- `track_d/fly_ok_picker.py` — «Дата вылета»
- `track_c/other_reschedule_picker.py` — «Перенос»
- `track_a/coke_extend_flow.py` — «Продление коки»
- `track_a/coke_start_picker.py` — «Начало коки»
- `track_a/coke_stop_flow.py` — «Перестала пить»
- `track_a/period_reschedule_flow.py` — «Перенос месячных»
- `track_a/period_waiting_picker.py` — «Ожидание месячных»
- `track_b/analyses_picker.py` — «Запись на анализы»
- `track_b/analyses_reschedule_flow.py` — «Перенос анализов»
- `track_b/analyses_result_reschedule_flow.py` — «Перенос результата»
- `track_b/analyses_submit.py` — «Дата сдачи»
- `track_b/donor_verdict_ok.py` — «Дата 2-го врача»
- `track_b/treatment_prolong_flow.py` — «Продление лечения»
- `track_b/treatment_reschedule_flow.py` — «Перенос лечения»
- `track_b/verdict_treatment_flow.py` — «Лечение»

**Calendar pickers missing header entirely** (2 files):
- `track_c/other_end_date_picker.py` — no `build_flow_screen_text` call
- `track_a/coke_finish_picker.py` — no `build_flow_screen_text` call

**Text input flows with blockquote to remove** (23 files):
- `track_d/dif_reschedule_flow.py` — «Перенос ДИФ»
- `track_d/dif_skip_flow.py` — «Отмена ДИФ»
- `track_d/flight_reschedule_flow.py` — «Перенос вылета»
- `track_d/not_flown_flow.py` — «Не улетела»
- `finale/not_joined_flow.py` — «Не попала»
- `callback/return_flow.py` — «В обзвон»
- `track_c/other_cancel_flow.py` — «Отменить»
- `track_c/other_reschedule_picker.py` — «Перенос»
- `track_c/other_text_flow.py` — no context (OK)
- `archive/archive_flow.py` — «В архив»
- `track_a/coke_extend_flow.py` — «Продление коки»
- `track_a/coke_stop_flow.py` — «Перестала пить»
- `track_a/period_cancel_flow.py` — «Не начались»
- `track_a/period_reschedule_flow.py` — «Перенос месячных»
- `track_b/analyses_cancel_flow.py` — «Не пришла»
- `track_b/analyses_reschedule_flow.py` — «Перенос анализов»
- `track_b/analyses_result_reschedule_flow.py` — «Перенос результата»
- `track_b/donor_verdict_rejected_flow.py` — «Не подходит»
- `track_b/treatment_cancel_flow.py` — «Не лечилась»
- `track_b/treatment_prolong_flow.py` — «Продление лечения»
- `track_b/treatment_reschedule_flow.py` — «Перенос лечения»
- `track_b/verdict_rejected_flow.py` — «Не подходит»
- `track_b/verdict_treatment_flow.py` — «Лечение»

### Bug 5: coke finish records 21/21 instead of actual day count
When trainee presses «Готово» on the coke sub-card and picks today's date, the system records `21/21` regardless of how many days actually passed. If coke started 14 days ago and trainee picks today, the result must be `14/21` — actual days from `coke_start` to selected finish date, not hardcoded 21.

### Bug 6: cancel from picker must return to the screen the user came from
Rule: cancel from any picker returns to where the user entered from. If entered from main card — main card. If entered from sub-card — sub-card.
Currently broken: `dif_ok_picker` and `fly_ok_picker` — both can be entered from main card (dispatch: phase not "rescheduled") or from sub-card (button «Уколола» / «Вылетела»). Cancel always renders the sub-card regardless of entry point.
Fix: save entry source in FSM (`from_main=True/False`) on picker entry, read it on cancel to decide render target.

### Bug 7: missing date picker on positive completion actions
Every positive/completion action must open a calendar to pick the date. Three actions save directly without calendar:
- **«✅ Подходит» на 1-м враче** (`track_b/verdict_ok.py`) — saves verdict_ok without date picker. Must open calendar to pick the verdict date.
- **«✅ Готово» на Другое** (`track_c/other_complete.py`) — saves other_done without date picker. Must open calendar to pick the completion date.
- **«✅ Попала в программу»** (`finale/joined_handler.py`) — saves joined without date picker. Must open calendar to pick the joined date.

### Bug 8: dif_ok_picker and fly_ok_picker hang on duplicate/error — no render after exception
When `DifEventAlreadyExists` or `DifWriteError` is caught in `handle_dif_ok_save` / `handle_fly_ok_save`, the handler returns without rendering anything. Since `callback_answer` is `None` when called from the calendar handler (not from sub-card button), no popup is shown either. Screen stays on the flow screen with «Дата ДИФ» + «Выбери дату» but **no calendar and no buttons** — dead end.
Fix: on exception, always render the main card (or source screen) so the user is not stuck.
- `track_d/dif_ok_picker.py:72-89`
- `track_d/fly_ok_picker.py:74-91`

### Bug 9: wrong render target after save
Three actions must navigate to **list** after save: «Вылетела», «В обзвон», «В архив». Everything else → **main card**.

| Action | Must render | Currently renders |
|---|---|---|
| Вылетела | list | ✅ list |
| В обзвон | list | ❌ card |
| В архив | list | ❌ card |
| Попала в программу | card | ❌ list |
| Не попала | card | ❌ list |
| All other actions | card | ✅ card |

Fix:
- `archive/archive_flow.py` — change `fire_and_forget_card_render` → `fire_and_forget_list_render` (3 call sites: 540, 708, 813)
- `callback/return_flow.py` — change `fire_and_forget_card_render` → `fire_and_forget_list_render` (2 call sites: 422, 591)
- `finale/joined_handler.py:183` — change `fire_and_forget_list_render` → `fire_and_forget_card_render`
- `finale/not_joined_flow.py:171` — change `fire_and_forget_list_render` → `fire_and_forget_card_render`

### Bug 10: archive save hangs — fetch_card after trash deletion fails
After archive txn commits, the contact is moved to `contacts_trash` (deleted from `contacts`). The handler then calls `fetch_card(contact_id)` which raises `ContactNotFoundError` → return without rendering → **screen stuck** on «Архивировать?» with «Да» / «Нет».
Fix: after archive save, skip `fetch_card` and render **list** directly (Bug 9 already requires archive→list).
- `archive/archive_flow.py:821-835`

### Bug 11: no loading toast when LLM processes text input
When trainee sends text to an LLM flow (e.g. «Лечение», «В обзвон», «В архив»), there is no feedback while LLM processes. Trainee doesn't know if anything is happening.
Fix: show toast immediately after text is received: `«⏳ Подождите, обрабатываю...»` / `«⏳ Kuting, qayta ishlanmoqda...»`. Applies to all text-input LLM flows.

### Bug 12: auto-chain actions — one action must not trigger another
Every action saves only itself and returns to the main card. The trainee decides what to do next. Two places violate this:
- **«Начать коки»** (`track_a/coke_start_picker.py`) — `start_coke_from_waiting` completes period waiting + starts coke in one transaction. Must be split: pick date → save «period started» → return to main card. Starting coke is a separate action.
- **«✅ Пришла» на анализы** (`track_b/analyses_submit.py`) — `WAITING_ARRIVED` immediately opens a date picker for result date. Must be split: press «Пришла» → save arrival fact → return to main card. Result date is a separate action.

### Feature 9: status circles on track state lines (main card only) + sub-card buttons
Replace ✅ with colored circles on **main card** track lines only. List view and sub-card text stay unchanged.
Sub-card **buttons** with ✅ icon also change to 🟢 (e.g. «✅ Готово» → «🟢 Готово», «✅ Подходит» → «🟢 Подходит», «✅ Пришла» → «🟢 Пришла», etc.).
- 🟢 — completed (replaces ✅)
- 🟡 — waiting, expected date is today or in the future
- 🟠 — waiting, expected date is overdue (yesterday or earlier)

Example:
```
🟢 🌙 4 апр.
🟢 💊 12 мая 21/21
🟠 🌙 6 мая ⚠️ 6 дн. назад
🟡 🌙 19 мая через 7 дн.
```
Applies to all track lines that have an expected date: period waiting, coke active, analyses waiting, treatment active, DIF/flight scheduled, etc.

### Feature 10: fixed pipeline order for track lines (main card only)
Currently track lines are sorted by `sort_date`. Change to fixed pipeline order:
1. 🌙 Месячные
2. 💊 Кока
3. 🧪 Анализы
4. 🥼 1-й врач
5. 🤒 Лечение
6. 🥼🥼 2-й врач
7. 💉 ДИФ
8. ✈️ Вылет
9. 🔖 Другое

Maximum 9 lines. Each position shows only the latest/current state of that step. If an action is repeated (e.g. second round of analyses), the old line is replaced — no duplicates.
Fix: replace `all_lines.sort(key=lambda tl: tl.sort_date)` in `main_card.py:90` with fixed-order concatenation: Track A lines, then Track B, then Track C, then Track D. Within each track, lines are already in pipeline order from their `build_track_*_lines` functions.

## Out of scope
- New webapp features or form fields.
- Changing button position for IN_PROGRAM / NOT_JOINED modes.

## Files affected

### Render layer
- `potential/features/potential_pipeline/render/main_card.py` — Bug 2 (fix `_styled_track_btn` + `_btn()` to always set `style`), Feature 9 (🟢/🟡/🟠 circles), Feature 10 (fixed pipeline order, remove `sort_date` sort)
- `potential/features/potential_pipeline/render/track_a_line.py`, `track_b_line.py`, `track_c_line.py`, `track_d_line.py` — Feature 9 (add status circle prefix to `TrackLine.text`)

### Templates
- `libs/templates/flows.py` — Bug 3 (add `calendar_cancel_label()` → «◀ Отмена» / «◀ Bekor qilish»), Bug 11 (add `llm_processing_toast()` → «⏳ Подождите, обрабатываю...»)
- All sub-card template files with `✅` in button labels — Feature 9 (change `✅` → `🟢`)

### Bug 1 — webapp_url (14 handler files, 20 call sites)
`handlers/list.py`, `track_d/sub_card_buttons.py`, `callback/return_flow.py`, `track_c/other_text_flow.py`, `archive/archive_flow.py`, `track_a/coke_finish_picker.py`, `track_a/coke_start_picker.py`, `track_a/period_cancel_flow.py`, `track_a/period_waiting_picker.py`, `track_a/sub_card_buttons.py`, `track_b/analyses_cancel_flow.py`, `track_b/analyses_picker.py`, `track_b/analyses_submit.py`, `track_b/program_choice.py`

### Bug 3 — calendar cancel label (20 calendar picker files)
All files listed in Bug 3 section — switch cancel button from `flow_cancel_label()` / `btn_back()` to `calendar_cancel_label()`

### Bug 4 — remove blockquote + add missing headers (18 + 22 + 2 files)
All files listed in Bug 4 section — remove `context_ru`/`context_uz`, add `build_flow_screen_text` where missing

### Bug 5 — coke finish day count
- `potential/services/period_service.py` or coke finish handler — compute actual `(finish_date - coke_start).days + 1` instead of hardcoded 21

### Bug 6 — cancel return target
- `track_d/dif_ok_picker.py`, `track_d/fly_ok_picker.py` — add `from_main` FSM flag on entry, branch cancel render

### Bug 7 — add date picker to 3 handlers
- `track_b/verdict_ok.py` — convert from direct save to date picker flow
- `track_c/other_complete.py` — convert from direct save to date picker flow
- `finale/joined_handler.py` — convert from direct save to date picker flow

### Bug 8 — render on exception
- `track_d/dif_ok_picker.py:72-89`, `track_d/fly_ok_picker.py:74-91` — on exception, render main card instead of silent return

### Bug 9 — render target after save
- `archive/archive_flow.py` — change to `fire_and_forget_list_render` (skip `fetch_card`, contact is trashed)
- `callback/return_flow.py` — change to `fire_and_forget_list_render`
- `finale/joined_handler.py` — change to `fire_and_forget_card_render`
- `finale/not_joined_flow.py` — change to `fire_and_forget_card_render`

### Bug 10 — archive fetch_card crash
- `archive/archive_flow.py:821-835` — skip `fetch_card` after archive, render list directly (covered by Bug 9 fix)

### Bug 11 — LLM toast
- `libs/flows/text_input_llm.py` (or each text-input handler) — show toast before LLM call

### Bug 12 — break auto-chains
- `track_a/coke_start_picker.py` — split `start_coke_from_waiting` into separate period-complete + return to main card
- `track_b/analyses_submit.py` — split `WAITING_ARRIVED` into arrival-save + return to main card
- `potential/services/period_service.py` — may need new `complete_period_waiting` method (without coke start)

### Tests
- Drift-lock: every `fire_and_forget_card_render` / `render_main_card` call passes `webapp_url`
- Drift-lock: every calendar picker uses `calendar_cancel_label()`
- Drift-lock: every flow screen calls `build_flow_screen_text` (header present)
- Drift-lock: no `context_ru` / `context_uz` in any flow screen call
- Unit: cancel from dif_ok/fly_ok returns to correct screen based on `from_main`
- Unit: coke finish computes actual day count
- Unit: verdict_ok / other_complete / joined open date picker
