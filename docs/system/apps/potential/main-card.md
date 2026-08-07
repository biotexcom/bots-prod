# System — the candidate main card

Technical twin of `potential-main-card`, `potential-main-card-buttons`, and
`potential-main-card-subcards`. Source of truth: `potential/` code. Cross-links:
`system/card-modes.md` (`compute_card_mode`), `system/track-a.md` (period/coke
split), `system/track-d.md` (DIF/flight reschedule internals),
`system/events-catalog.md`, `system/list.md` (list lines).

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| Card text (header + body + banner) | `render/main_card.py::build_main_card_text` / `_build_card_body` |
| Card keyboard (per mode + colours) | `render/main_card.py::build_main_card_keyboard` |
| Render + fire-and-forget | `render/main_card.py::render_main_card` / `fire_and_forget_card_render` / `drain_pending_card_renders` |
| Header (main + sub-card) | `render/header.py::build_main_card_header` (delegates to `libs/templates/anketa_block.py::format_anketa_block`) / `build_subcard_header` |
| Anketa block + BMI line (shared with Call card) | `libs/templates/anketa_block.py::format_anketa_block` / `format_bmi_line` |
| Program line / effective program | `services/track_state/effective_program.py::compute_effective_program` (core), `render/program_line.py` (thin `Contact`-based shim), `header.py::_program_line` / `_program_label` |
| Track lines | `render/track_line.py::build_all_track_lines`, `track_a_line.py`, `track_b_analyses_line.py`, `track_b_doctor_1st_line.py`, `track_b_doctor_2nd_line.py`, `track_b_treatment_line.py`, `track_c_line.py`, `track_d_line.py` |
| Expandable block | `render/full_text_block.py::format_full_text_block` |
| Phone block (shared) | `libs/templates/phone_block.py::format_phone_block` |
| Card action dispatch | `handlers/card.py::handle_pot_card_action` (`PotCard` callbacks, `CardSG.viewing`) |
| Card mode | `services/track_state/card_mode.py::compute_card_mode` |
| Card assembly | `services/card_service.py` (folds shared states + per-stage states + finality) |
| Form-save re-render | `services/webapp_card_rerender.py::try_rerender_potential_card` |

## Card modes — `compute_card_mode(events, tracks, final)`

First match wins: `final.status == JOINED` → `IN_PROGRAM`; any `CONTACT_REJECTED` event → `REJECTED`; `track_c.kind == OTHER_ACTIVE` → `OTHER_ACTIVE`; else `NORMAL`. The keyboard branches on `card.mode`: `IN_PROGRAM` → 3 buttons (`edit?`, `[back, transfer]`); everything else → the full 10-button keyboard. (After "did not fly" the card stays `NORMAL`.) Cross-link `system/card-modes.md`.

## Keyboard colour rules (`render/main_card.py`)

- **Track A / DIF / Flight** — `_action_btn_style(card, is_active)`: `_is_doctor_rejected` → danger; `track_c == OTHER_ACTIVE` → danger; `is_active` → success; else primary. (`_is_doctor_rejected` = `doctor_1st.kind == CLOSED_NEGATIVE`.)
- **💉 DIF by program (fix-3 §4.5D)** — after `_action_btn_style`, if `card.age_block.dif_blocked_by_program` (effective program ∈ {donor, surrogate_donor}) AND the DIF is not already active (`dif_phase != "rescheduled"`), the button is forced **danger**. A click pops `dif_program_popup(card)` (`handlers/card.py`): donor → `popup_dif_blocked_donor` (donors are never injected with DIF), surrogate+donor → `popup_dif_blocked_surrogate_donor` (injected later in Kyiv, not here). An in-flight DIF keeps its success and stays dispatchable (cancel/complete of a DIF scheduled before a switch).
- **Track B** — `compute_track_b_btn_style`: rejected → danger; other-active → danger; any of the 4 B-stages ACTIVE → success; `anketa_incomplete` → danger; else primary.
- **Track C (Другое)** — `_compute_other_style`: rejected → danger; `count_active_actions > 0` → danger; `OTHER_ACTIVE` → success; else primary.
- **Return / Archive** — `_archive_callback_buttons`: rejected → return=danger, archive=primary; `is_any_track_active` → both danger; else both primary. **AGE_STOP is the exception (fix-3 §4.5C):** its branch builds its own pair BEFORE this call — return=danger ALWAYS, archive=primary ALWAYS. **fix-4 §4.6:** the AGE_STOP branch paints every button via `_stop_style(action)` = `"danger" if action in callbacks.py::AGE_STOP_BLOCKED_ACTIONS else "primary"` — the SAME frozenset the click guards derive from, so paint and guard can never drift (see `card-modes.md` AGE_STOP).
- **⚠️ anketa-age warning line — DELETED (queue §4, T2).** An anketa-only girl over 40 renders like any other girl: `build_main_card_text` lost the `soft_age_warning` branch and `MainCardTemplates.line_anketa_age_unconfirmed` is gone. The FLAG lives on — `program_age_block.py` computes it, and its three non-UI readers (the advisor block line, the producer tool's refusal, the program gate) are pinned by `tests/apps/potential/features/potential_pipeline/render/test_main_card_age.py`. The PASSPORT tier is untouched: a passport DOB over 40 still sets `full_stop` and still paints the AGE_STOP grid.
- **⏳ pending-identity banner — DELETED (queue §2, T1).** The «жду ответа: та же ли девушка» line and its accordion stopped rendering on BOTH surfaces (the card body and the track-B submenu), and the whole read-model went with them: `build_pending_identity_part`, the two `ReceiveTemplates` methods, the `PotentialCardData` + `FoldedStates` fields, `compute_pending_identity` and `models/pending_identity.py`. What SURVIVES is the channel: the `IDENTITY_CHECK_PENDING` event and `identity_search`'s `pending` flag — the in-dialog reminder and T12's blocking STATE line both read it (`system/lab-receive.md` § Pending identity).

`count_active_actions` counts the 5 non-exclusive actions (period WAITING, coke ACTIVE, any B-stage ACTIVE, DIF rescheduled, flight rescheduled); Track C is exclusive and handled by the colour/popup rules, not counted.

## Anketa gate

`get_missing_anketa_fields(contact, has_phones)` → 8 required: `phone` (from `has_phones`) + `age, height, weight, children_count, cesarean_count, name, city`. Blood type NOT required. Drives the `[🧪🥼🤒]` red colour + the fill-in popup (used in `dispatcher.py` and `submenu_handler.py`, see `system/track-b.md`).

## Header assembly (`header.py`)

**Bug 9 — unified anketa block.** `build_main_card_header` now delegates to `libs/templates/anketa_block.py::format_anketa_block` (the SAME block the Call card uses — DRY across two projects, so it lives in `libs/`, never a cross-project import). Title `📋 Анкета` (Call card passes `📋 Карточка контакта`), then phone block on top, then label-per-line `👤 name` / `🏙 city` (`_city_display`) / `🎂 Возраст` / `📏 Рост` / `⚖️ Вес` / standalone `📊 ИМТ` / `👶 Детей` / `🏥 Кесарево` / `🩸 Группа крови` — each rendered only when `value is not None` (so `0` IS shown). Blood now uses `_blood_type_display` → stored short form `III+` (was the local `_format_blood_type` map that produced `III(+)`). Then blank line + `🎯 <b>program</b>` (appended by `build_main_card_header`). `build_subcard_header` is UNCHANGED — it still uses the slim `_name_line` + `_age_city_line` + `_program_line` (no anketa block). **fix-2 (ledger 12):** `_age_city_line` and `render/formatting.py::format_card_header` both take the RU age suffix from `libs/core/i18n.py::_plural_ru(age, "год", "года", "лет")` — 1 → `1 год`, 2 → `2 года`, 5 → `5 лет`, 21 → `21 год`, 33 → `33 года`; UZ «yosh» is invariant. `format_card_header`'s suffix was ALSO hardcoded outside `_t` (a `templates.md` §11 violation) and is now bilingual, so the two confirm renders that use it (`callback_confirm.py`, `archive_confirm.py`) are fixed with it. BMI (`format_bmi_line`): normal 18–33 → `📊 ИМТ: NN.N`; `<18` → `… ⬆️ +{gain} кг`; `>33` → `… ⬇️ −{lose} кг`; no `!`. The обзвон card GAINED this BMI line (it had none before).

## Effective program

The core now lives in `services/track_state/effective_program.py::compute_effective_program(program_type, events)` (services-layer, no render-import cycle); `render/program_line.py` is a thin `Contact`-based shim over it (signature `compute_effective_program(contact, events)` kept for the ≈15 render call sites). Logic: if `program_type` is not a donor program (`surrogate_donor` or `donor`) → return as-is; else if the latest `ANALYSIS_DONOR_RESULT` verdict is `rejected` → `"surrogate"`, else the program unchanged (a pure `donor` stays `donor`, B5). This is a **render-time** downgrade only; the stored `program_type` is not mutated. `header._program_label` maps `donor` → `Донор`/`Donor` (cross-link `system/track-b.md`).

## Form-save re-render (`webapp_card_rerender.py`)

`try_rerender_potential_card`: 10s timeout; re-renders ONLY when `msg_id is not None` AND `ui["opened_contact_id"] == contact_id` (the same card is on screen). `ContactNotFoundError` / `TimeoutError` / `RedisError` / any `Exception` → logged, swallowed (best-effort; the trainee sees fresh data on next open). Invoked after the Mini App `PUT /form/{id}` save.

## Technical-only detail

- **Bug 6 — active circle.** Active-stage sub-cards use `render/track_line.py::active_circle(due, now)` → `🟡 if due >= today else 🟠` (the `prev_close is None` branch of `status_circle`, named so a closing reason can never reach an active circle). Migrated renders: `sub_period`, `sub_other`, `sub_dif`, `sub_final_new`, `sub_analyses_waiting`, `sub_treatment`. `status_circle` (with `prev_close` → 🟢/❌ carryover) stays only on closed LIST lines. Drift-lock: `render/test_subcards_no_track_b_drift.py` asserts these renders use `active_circle(` and never `status_circle(`.
- **HTML render**: every card/sub-card render uses `parse_mode="HTML"` (it emits `<b>` and `<blockquote expandable>`); user text is HTML-escaped at the embedding boundary (`full_text_block.py`, header name).
- **`callback_data` budget**: all `PotCard` / submenu `CallbackData` classes stay ≤64 UTF-8 bytes.
- **Background render**: card edits are fire-and-forget (`fire_and_forget_card_render`) — strong-ref task set `_pending_card_renders` + `add_done_callback` logs `background_card_render_failed`; `drain_pending_card_renders` for test cleanup. The list has the symmetric `fire_and_forget_list_render` (see `system/list.md`).
- **Calendar navigation**: pickers append a cancel row that calendar navigation re-appends on every month change; the nav edit is fire-and-forget. (Compound flows: `system/track-a.md` / `-b` / `-d`.)
- **Styling**: every button goes through `libs/telegram/colored_button.py::styled_button` (no unstyled `InlineKeyboardButton` for actions); the ✏️ button is a `WebAppInfo(url=f"{webapp_url}/?contact_id={id}")` and is dropped when `webapp_url` is empty (`_edit_button` / `_row` filter `None`).
- **Card-always-at-bottom**: after a typing/calendar action the card is reposted fresh at the chat bottom (`render/repost.py`), old card + clutter deleted; the tab anchor is not re-pinned. Plain submenu/sub-card switches edit in place.

## Notes / dead code

- The list/main-card both fold the same shared states via `services/track_state/fold.py` (rule-of-three DRY); the card service additionally folds the 4 per-stage Track B states + finale preconditions.
- `count_active_actions` and `is_any_track_active` are distinct: the former counts the 5 parallel actions for the Другое-colour rule; the latter (includes Track C) gates the Archive/Return red colour.


## The admission question + the full-stop keyboard

The f9 question line is DELETED (fix-2 ledger 11) — ordinary correspondence
lives in the thread. What renders on the card is the ADMISSION class only
(change 16): a «may she enter the program at all» question paints the
PERFORMER's own line via `render/track_line.py::build_admission_question_line`.
Open → the same blue «ждём заключение N дн.» wait the dispatch paints
(`ReceiveTemplates.waiting_conclusion_days`), the round's questions in the
expandable; a follow-up appends into the accordion and never resets the clock.
The ruling closes it — 🟢 «**Подходит в программу**» / 🔴 «**Не подходит в
программу**» with the doctor's own words, the question never echoed. A question
asked while his action is open rides that action's accordion instead
(`with_riding_question`).

**Full stop (fix-5 F2-65 T2).** The old "keep exactly three live buttons" layout
is RETIRED: a full-stop card now keeps its WHOLE grid, with every action of
`STOP_BLOCKED_ACTIONS` painted red and its press popping the cause-routed toast.
Three things stay live — ✏️ анкета (a WebApp button, not a `CardAction` at all) ·
🗑 Архив · ◀ к списку. `AGE_STOP` renders through the same shared grid builder
with its own blocked set. The full door machine: `system/card-modes.md`.
