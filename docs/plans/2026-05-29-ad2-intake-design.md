# Phase AD2 — ad_telegram public intake → contact

## Goal
New PUBLIC project `ad_telegram/` (SAME bot, SAME process): unknown women from Telegram-channel ads fill a short form; each becomes a normal `call_bot.contacts` row marked `source='telegram_ad'`, assigned round-robin to an ad-receiving manager, and reaches the обзвон via the EXISTING assignment path (lazily). Instant priority injection + 📱 badge are AD3 — after AD2 the feature already works end-to-end.

## Architecture (locked stack: modular monolith, layered, in-process)
- New top-level project `ad_telegram/` (sibling of `call_bot`/`potential`/`qa`). **NO cross-project imports.** Shared types/contracts come from `libs/`.
- ad_telegram reaches DB at the **DB level** (its own repo runs SQL on `call_bot.contacts` / `contact_phones` / reads `managers`) — same established pattern as `potential` reading `call_bot.contacts`. This is NOT a Python import, so the monorepo boundary holds. Domain models `Contact`/`ContactPhone` are already in `libs/models` (shared).
- `ManagerAuthChecker` (libs) used by the NotManager filter.
- Built on AD1 (`text_step`, `reply_and_autodelete`, `parse_uz_phone`).

## File map
```
ad_telegram/
├── features/intake/
│   ├── __init__.py        # setup(content_mw) -> Router: NotManager filter + register steps + content rules
│   ├── states.py          # AdIntakeSG: waiting_name → waiting_age → waiting_phone
│   │                      #            → waiting_callable → waiting_alt_phone → waiting_confirm
│   ├── callbacks.py        # CallbackData: start / callable(yes|other) / submit / edit(name|age|phone) / back / cancel
│   ├── handlers.py        # entry, button steps (callable/confirm/edit/cancel), submit; text steps via AD1
│   ├── filters.py          # NotManagerFilter (libs ManagerAuthChecker + TTLCache)
│   └── templates.py        # all texts _t(ru,uz) + UZ-branch test
├── services/
│   ├── protocols.py
│   ├── intake_service.py   # dedup → create/reuse contact → round-robin assign (one txn)
│   └── round_robin.py      # pick least-recently-assigned active receives_ad_leads manager
├── repositories/
│   ├── protocols.py
│   └── ad_intake_repo.py   # SQL: phone existence + state lookup; INSERT contact + phones; set source; round-robin
└── providers/ad_intake.py  # Dishka REQUEST-scope wiring
```
Migrations (in `call_bot` namespace — no new ad_telegram DB namespace, no `migrate.py` change):
- `db/migrations/call_bot/007_ad_source.sql` — `ALTER TABLE contacts ADD COLUMN source text`; `ALTER TABLE contacts_trash ADD COLUMN source text`; `CREATE OR REPLACE FUNCTION move_to_trash` to copy `source`.
- `db/migrations/call_bot/008_managers_receives_ad_leads.sql` — `ALTER TABLE managers ADD COLUMN receives_ad_leads boolean NOT NULL DEFAULT false`.
Wiring:
- `main.py` — `discover_ad_features(...)` included FIRST (before call_bot) so the public NotManager router pre-empts manager `/start`.
- `libs/templates/content_filter.py` — `send_text_formal()` (added in AD1; used by text steps here).

## Routing in the same bot
Public parent router carries `NotManagerFilter` (message + callback) at HIGHEST priority:
- unknown user (not in `managers`) → intake;
- known manager/trainee → filter False → router skipped → existing gated routers handle as today (no «нет доступа»).
Deactivated/known person (in `managers`) → False → handled by call_bot (not the public flow).

## UX model — two messages
- **Msg #1 (greeting)** — STAYS forever; its button is removed on tap, restored on Cancel.
- **Msg #2 (anchor)** — living message re-rendered each step (AD1 `text_step` edits it). User input messages are deleted. Errors are 3s self-deleting replies (`reply_and_autodelete`), anchor unchanged.
- Phone step needs a reply-keyboard for «Поделиться контактом» (request_contact is reply-keyboard only) → a temporary message, removed after capture; then anchor continues.
- ALL inline buttons blue (`styled_button(style="primary")`); native «Поделиться контактом» reply button uncolored.

### Storyboard (RU draft; uz via _t)
```
/start →
🤖 [Msg#1 — STAYS]
   Здравствуйте! 🌸 Спасибо, что заинтересовались нашей программой.
   Анкета займёт 1 минуту — менеджер сам вам перезвонит. 📞
   Кого мы приглашаем:
   👶 Суррогатное материнство — женщины 18–38 лет, у которых есть хотя бы один
      свой здоровый ребёнок, сама здорова и не более одного кесарева сечения.
   💚 Донор — женщины до 31 года.
   🔒 Все данные строго конфиденциальны. Никто, кроме менеджера, не увидит.
   Нажмите кнопку ниже 👇
      [🔵 📝 Оставить заявку]

[🔵 📝 Оставить заявку] → Msg#1 button removed; Msg#2 appears:
🤖 [Msg#2] Как вас зовут? 😊 Напишите, пожалуйста, ваше имя.   [🔵 ✖️ Отмена]
👩 Гулнора → (deleted) → anchor re-renders:
🤖 [Msg#2] Сколько вам лет? Напишите цифрами, например 27.     [🔵 ✖️ Отмена]
👩 27 → anchor re-renders:
🤖 [Msg#2] Оставьте номер телефона 📱
   Нажмите кнопку «Поделиться контактом» внизу — это быстро 👇
   [📱 Поделиться контактом]   (reply keyboard, temporary)
👩 (taps share) → temp msg + contact removed → anchor re-renders:
🤖 [Msg#2] Удобно ли принимать обычные звонки на этот номер? 📞
   (менеджер позвонит по телефону, не через Telegram)
      [🔵 ✅ Да, удобно]
      [🔵 📲 Указать другой номер]
✅ Да → confirm.  📲 другой → ask alt number (text, parse_uz_phone) → confirm.
🤖 [Msg#2] Проверьте, всё ли верно 👇
   👤 Имя: Гулнора
   📱 Телефон: +998 90 123 45 67
   (📞 Для звонка: +998 99 765 43 21  ← only if alt given)
   🎂 Возраст: 27
      [🔵 ✅ Отправить]
      [🔵 ✏️ Исправить]
✏️ Исправить → anchor re-renders to edit menu:
      [🔵 ✏️ Имя] [🔵 ✏️ Возраст] ([🔵 ✏️ Номер для звонка] if self-typed) [🔵 ⬅️ Назад]
   tap a field → re-ask that field (AD1 step, next_state=confirm) → back to summary.
✅ Отправить → final:
🤖 [Msg#2] Спасибо, Гулнора! 🌸 Ваша заявка принята ✅
   С вами свяжется наш менеджер Дилноза в рабочее время:
   🕐 Пн–Пт, 13:00–20:00 (Ташкент). Хорошего дня! ☀️
```
Cancel (any step) → delete Msg#2 + restore [📝 Оставить заявку] button on Msg#1 (back to initial state, FSM cleared, nothing saved).

## Validation (handler/AD1 level) + content type (middleware)
| Step | Allowed type (middleware) | Wrong type | Value validation (handler) |
|---|---|---|---|
| Имя | text | `send_text_formal` 3s | letters (Cyrillic OR Latin) + space/`-`/`'`, 2–60 |
| Возраст | text | `send_text_formal` 3s | digits only; 18–38 INCLUSIVE; out-of-range → soft end (below); non-numeric → re-prompt |
| Телефон | text + contact | `send_text_formal` 3s | `parse_uz_phone` (no `+`, region UZ); share-button gives it directly |
| Звонить можно? | (buttons only) | `use_menu_buttons` 3s | — |
| Запасной номер | text + contact | `send_text_formal` 3s | `parse_uz_phone` |
| Подтверждение | (buttons only) | `use_menu_buttons` 3s | — |

Age out-of-range (soft end, NO contact created, log `ad_lead_rejected_age`):
> «Спасибо, что обратились! 🌸 К сожалению, по условиям программы мы не можем вас принять. Желаем вам всего доброго 💛»

## Contact creation (on Submit)
Phones stored in existing `contact_phones`:
- callable=Да → one phone: `is_primary=true`, `has_telegram=true`.
- callable=Нет → alt (call) number `is_primary=true`, `has_telegram=false`; Telegram number `is_primary=false`, `has_telegram=true`.
Contact: `name`, `age`, `status='assigned'`, `assigned_to=<round-robin manager>`, `source='telegram_ad'`, **`disposition` NULL** (not `manually_added` — she wasn't hand-added and hasn't been called; `source` marks origin). Card 📞 dials `is_primary` (existing behaviour). City/blood/etc NULL.

## Round-robin (AD2)
Pool = `managers WHERE is_active AND receives_ad_leads`. Pick least-recently-assigned (LEFT JOIN max assigned_at of `source='telegram_ad'` contacts, `ORDER BY last NULLS FIRST LIMIT 1`) — stateless rotation. Runs in the same txn as the INSERT. After first call → recycle → general pool (NOT restricted to ad-receivers). Empty pool → `status='new'`, `assigned_to=NULL` → general pool.

## Dedup (3 cases) + anti-abuse
Anti-abuse: **one submission per Telegram user** — Redis flag `ad:submitted:{tg_id}` set on submit; tapping «Оставить заявку» when set → blocked immediately «Вы уже оставили заявку, менеджер свяжется» (FSM not started).
Phone dedup at submit (lookup by phone, ignoring `assigned_to` — NOT `find_owner_by_phone`, which INNER-JOINs managers and misses `assigned_to=NULL`):
1. **No live contact** → create new (above).
2. **Live contact, обзвон-stage** (`new`/`called`/`blocked`/archived-live) → no duplicate; set `source='telegram_ad'`; re-surface at TOP of the ad-receiver batch (AD3 — in AD2 it just becomes assigned and reaches обзвон normally).
3. **Live contact, in pipeline (`hot`/`warm`) or `in_program`** → DO NOT disrupt; set `source`; tell girl «Вы уже у нас 🙌 С вами работает менеджер {pseudonym}. Она скоро свяжется с вами.»; emit log `ad_lead_reapplied_assigned` (contact, manager, date) — owner spots poor handling via logs (no card mark, no notification).
Trashed contact → phone is in `contact_phones_trash` (gone from `contact_phones`) → lookup returns none → create NEW (case 1).

## Logging (per logging.md, INFO, module=ad_telegram via logger name)
`ad_lead_started`, `ad_lead_name_captured`, `ad_lead_age_captured`, `ad_lead_phone_captured`, `ad_lead_rejected_age`, `ad_lead_created`, `round_robin_assigned`, `ad_lead_reapplied_assigned`, `ad_lead_duplicate_resurfaced`, plus AD1 `flow_step_input`. `flow_run_id` bound at entry; `telegram_id` always; `manager_id` on assignment. No secrets; PII (name/phone) logged in full per logging.md exception.

## Tests
- Unit: round-robin (incl. empty pool), name/age/phone validators, dedup branch selection, one-submission-per-user.
- Integration: `ad_intake_repo` vs real Postgres (`xdist_group("call_bot_db")`); FSM steps via `MockTelegramBot` (share-contact + manual, edit-field, cancel, out-of-range age, repeat-submission, content-type blocks).
- E2E (`e2e_bot`): full happy path → contact exists with `source`, phone flags, assigned to a round-robin ad-receiver; out-of-range → no contact + log; repeat submission blocked.

## Spec-sync (final task)
`docs/ad_telegram/ad-intake.md` — STRICT-RULE business spec (non-technical, manager/owner-readable, RU/UZ, screen mock-ups), structured like `docs/call/add-contact.md`: greeting+criteria, each step + error tables, callable branch, summary+edit, submit+final, cancel, dedup-replies, two-message behaviour.

## Dependencies
Needs AD1. Enables AD3 (instant injection + badge).
