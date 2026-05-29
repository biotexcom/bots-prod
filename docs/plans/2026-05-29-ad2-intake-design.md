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
│   ├── states.py          # AdIntakeSG: waiting_name → waiting_age → waiting_phone → waiting_confirm
│   ├── callbacks.py        # CallbackData: start / submit / edit(name|age|phone) / back / cancel
│   ├── handlers.py        # entry, button steps (confirm/edit/cancel), submit; text steps via AD1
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
- ALL inline buttons blue (`styled_button(style="primary")`). (NO `request_contact` share button — the phone is typed manually; see Phone step.)
- Text formatting (`parse_mode="HTML"`): use `<b>`/`<i>` generously for emphasis; phone numbers and key tokens in `<code>` (monospace — renders as a distinct blue-ish accent AND is tap-to-copy; this is the "blue" look, non-clickable). Telegram has NO arbitrary text colour — blue is only links/mentions/custom-emoji/buttons/`<code>`. HTML-escape user-provided fields (name) at the embedding boundary.

### Storyboard (RU draft; uz via _t)
```
/start →
🤖 [Msg#1 — STAYS]
   Здравствуйте! 🌸 Спасибо, что заинтересовались нашей программой.
   Анкета займёт 1 минуту — менеджер сам вам перезвонит. 📞
   Кого мы приглашаем:
   👶 Суррогатное материнство — женщины 18–38 лет:
      • есть хотя бы один свой здоровый ребёнок
      • сама здорова
      • не более одного кесарева сечения
   💚 Донор — женщины до 31 года включительно
   🔒 Все данные строго конфиденциальны. Никто, кроме менеджера, не увидит.
   Чтобы начать заново — нажмите 👉 /start    (auto blue+clickable command)
   Нажмите кнопку ниже 👇
      [🔵 📝 Оставить заявку]
   (NB: inline buttons always render at the very bottom — the /start hint must be in the
    TEXT body, ABOVE the button line.)

[🔵 📝 Оставить заявку] → Msg#1 button removed; Msg#2 appears:
🤖 [Msg#2] Как вас зовут? 😊 Напишите, пожалуйста, ваше имя.   [🔵 ✖️ Отмена]
👩 Гулнора → (deleted) → anchor re-renders:
🤖 [Msg#2] Сколько вам лет? Напишите цифрами, например 27.     [🔵 ✖️ Отмена]
👩 27 → anchor re-renders:
🤖 [Msg#2] 📞 Ваш номер телефона
   Менеджер позвонит вам по нему (обычный звонок, не Telegram).
   Например: 998 90 123 45 67          [🔵 ✖️ Отмена]
👩 998 90 123 45 67 → (deleted) → anchor re-renders to summary.
   (not UZ-mobile / garbage → SEPARATE 3s error «Нужен узбекский мобильный номер 🇺🇿 / Например: 998 90 123 45 67»
    — a plain reply WITHOUT buttons; both it and her message auto-delete in 3s; the anchor question stays.)
🤖 [Msg#2] Проверьте, всё ли верно 👇
   👤 Имя: Гулнора
   📞 Телефон: 998 90 123 45 67
   🎂 Возраст: 27
      [🔵 ✅ Отправить]
      [🔵 ✏️ Исправить]
✏️ Исправить → anchor re-renders to edit menu:
      [🔵 ✏️ Имя] [🔵 ✏️ Возраст] [🔵 ✏️ Номер] [🔵 ⬅️ Назад]
   tap a field → re-ask that field (AD1 step, next_state=confirm) → back to summary.
✅ Отправить → final:
🤖 [Msg#2] Спасибо, Гулнора! 🌸 Ваша заявка принята ✅
   С вами свяжется наш менеджер Дилноза в рабочее время:
   🕐 Пн–Пт, 13:00–20:00 (Ташкент). Хорошего дня! ☀️
```
Cancel (any step) → delete Msg#2 + restore [📝 Оставить заявку] button on Msg#1 (back to initial state, FSM cleared, nothing saved).

### Returns & restart (mid-flow abandonment)
- **Resume by continuing**: didn't delete chat, returns within FSM TTL (project default 7 days), and just TYPES the answer to the pending question → flow continues from that step (FSM in Redis holds the bookmark + entered fields).
- **Restart by button / command**: tapping [📝 Оставить заявку] OR sending `/start` → CLEAR the FSM (state.clear) and start fresh from name. So any explicit (re)entry = clean start; only continuing-to-type resumes.
- Deleted chat → old messages gone → she presses Start → fresh start (same as restart).
- Age-reject / abandonment do NOT set the «submitted» flag — so a typo/abandon never blocks a real re-application.
- FSM TTL: keep the project default (clearing on entry makes the exact number irrelevant to behaviour).

## Validation (handler/AD1 level) + content type (middleware)
| Step | Allowed type (middleware) | Wrong type | Value validation (handler) |
|---|---|---|---|
| Имя | text | `send_text_formal` 3s | letters (Cyrillic OR Latin) + space/`-`/`'`, 2–60 |
| Возраст | text | `send_text_formal` 3s | digits only; 18–38 INCLUSIVE; out-of-range → soft end (below); non-numeric → re-prompt |
| Телефон | text only (manual entry) | `send_text_formal` 3s | `parse_uz_phone` — **UZ MOBILE only** (country 998 + mobile; landline/foreign/garbage rejected) → SEPARATE 3s error «Нужен узбекский мобильный номер 🇺🇿 / Например: 998 90 123 45 67» (plain reply, NO buttons), anchor unchanged |
| Подтверждение | (buttons only) | `use_menu_buttons` 3s | — |

Age out-of-range (soft end, NO contact created, log `ad_lead_rejected_age`):
> «Спасибо, что обратились! 🌸 К сожалению, по условиям программы мы не можем вас принять. Желаем вам всего доброго 💛»

## Contact creation (on Submit)
Phones stored in existing `contact_phones`: **ONE phone**, `is_primary=true`, **`has_telegram` NOT set** (no share-contact button anymore — number is typed). The one typed UZ number is the call number.
Contact: `name`, `age`, `status='assigned'`, `assigned_to=<round-robin manager>`, `source='telegram_ad'`, **`disposition` NULL** (not `manually_added` — she wasn't hand-added and hasn't been called; `source` marks origin). Card 📞 dials `is_primary` (existing behaviour). City/blood/etc NULL.

## Round-robin (AD2) — ALWAYS assign + ALWAYS name
A manager is ALWAYS assigned, so the final message ALWAYS shows a name:
- Pool A = `managers WHERE is_active AND receives_ad_leads=true` → round-robin among them.
- If pool A is empty (nobody flagged) → Pool B = `managers WHERE is_active` (ALL active) → round-robin among them.
- All pool members are active. Only if ZERO active managers exist at all (non-realistic) → `assigned_to=NULL`, generic final without a name.
Round-robin = least-recently-assigned (LEFT JOIN max assigned_at of `source='telegram_ad'` contacts, `ORDER BY last NULLS FIRST LIMIT 1`), in the same txn as the INSERT. After first call → recycle → general pool (NOT restricted to ad-receivers). The earlier «empty pool → no-name» plan is REPLACED by this always-name fallback.

## Dedup (3 cases) + anti-abuse
Anti-abuse — TWO layers (keep both):
- **Layer 1 (fast, early): Redis flag** `ad:submitted:{tg_id}` set on successful submit, TTL ~7 days. Tapping «Оставить заявку» when set → blocked immediately «Вы уже оставили заявку, менеджер свяжется» (FSM not started) — she doesn't re-fill.
- **Layer 2 (permanent): phone-in-DB check** at submit (below). Even after the Redis flag expires, an existing contact with that phone prevents a duplicate. The PERMANENT no-dup guarantee lives in the DB; Redis only auto-expires (no overflow).
Phone dedup at submit (lookup by phone, ignoring `assigned_to` — NOT `find_owner_by_phone`, which INNER-JOINs managers and misses `assigned_to=NULL`):
1. **No live contact** → create new (above).
2. **Live contact, обзвон-stage** (`new`/`called`/`blocked`/archived-live) → TREAT AS FRESH: NO duplicate — UPDATE the existing row (set `source='telegram_ad'`), **reset `noanswer_streak → 0`** (renewed interest → full priority again), re-assign round-robin (always a name). Girl sees the NORMAL success final WITH manager name (NOT «вы уже у нас»). Re-surface at TOP (AD3 / streak now 0).
3. **Live contact, in pipeline (`hot`/`warm`) or `in_program`** → DO NOT disrupt; set `source`; tell girl «Вы уже у нас 🙌 С вами работает менеджер {pseudonym}. Она скоро свяжется с вами.»; emit log `ad_lead_reapplied_assigned` (contact, manager, date) — owner spots poor handling via logs (no card mark, no notification).
Trashed contact → phone is in `contact_phones_trash` (gone from `contact_phones`) → live lookup returns none → create NEW (normal final WITH name). PLUS the обзвон card shows the «🗂 Ранее была в архиве» history block (reasons matched by phone in trash tables) so the manager sees why she was archived and decides — see AD3. Manager decides (option A); bot never auto-skips even for hard reasons (мужчина/заблокирован).

## Edge cases & weak spots (AD2 audit)
- **A. No `from_user`** (anonymous / channel-as-sender) → `NotManagerFilter` returns `False` (don't enter intake, don't crash on `None`).
- **B. Phone storage format = same as existing contacts.** `parse_uz_phone` returns E.164 `+998…`, but `contact_phones` stores digits WITHOUT `+` (as `add_contact` does). Store in the SAME format (strip `+`) so dedup / by-phone queries match existing rows. Phone dedup lookup normalizes both forms anyway.
- **C. Submit is ONE transaction.** INSERT contact + `replace_contact_phones` + round-robin `assigned_to` are atomic (all-or-nothing) — no «contact without phone» / «without manager» on partial failure.
- **Anti-abuse flag ordering**: create contact (DB) FIRST, then set Redis `ad:submitted` flag. Create fails → no flag (she can retry); flag-write fails but contact exists → phone-dedup still catches a repeat.
- **NotManager cache** (TTLCache ~60s like ManagerAccessMiddleware): a just-added manager may briefly (≤60s) get the public intake. Acceptable; same mechanism as today.
- **ContentRule per `waiting_*`** registered (drift-locked test): name/age/phone → text (`send_text_formal`); confirm/edit-menu → buttons (`use_menu_buttons`).
- **Name**: stored `.title()` (as `add_contact`); validator = letters рус/лат + space/`-`/`'`, 2–60.
- **Round-robin race**: two simultaneous leads may pick the same manager (minor imbalance) — acceptable; lock optional.

## Logging (per logging.md, INFO, module=ad_telegram via logger name)
`ad_lead_started`, `ad_lead_name_captured`, `ad_lead_age_captured`, `ad_lead_phone_captured`, `ad_lead_rejected_age`, `ad_lead_created`, `round_robin_assigned`, `ad_lead_reapplied_assigned`, `ad_lead_duplicate_resurfaced`, plus AD1 `flow_step_input`. `flow_run_id` bound at entry; `telegram_id` always; `manager_id` on assignment. No secrets; PII (name/phone) logged in full per logging.md exception.

## Tests
- Unit: round-robin (incl. empty pool), name/age/phone validators, dedup branch selection, one-submission-per-user.
- Integration: `ad_intake_repo` vs real Postgres (`xdist_group("call_bot_db")`); FSM steps via `MockTelegramBot` (manual phone entry incl. non-UZ rejection, edit-field, cancel, out-of-range age, repeat-submission, content-type blocks).
- E2E (`e2e_bot`): full happy path → contact exists with `source='telegram_ad'`, ONE phone `is_primary=true`, assigned to a round-robin ad-receiver; out-of-range age → no contact + log; non-UZ phone → error, no contact; repeat submission blocked.

## Spec-sync (final task)
`docs/ad_telegram/ad-intake.md` — STRICT-RULE business spec (non-technical, manager/owner-readable, RU/UZ, screen mock-ups), structured like `docs/call/add-contact.md`: greeting+criteria, each step (name/age/phone) + error tables, summary+edit, submit+final, cancel, dedup-replies (3 cases), two-message behaviour.

## Dependencies
Needs AD1. Enables AD3 (instant injection + badge).
