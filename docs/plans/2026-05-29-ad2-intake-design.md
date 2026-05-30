# Phase AD2 — ad_telegram public intake → contact

## Goal
New PUBLIC project `ad_telegram/` (SAME bot, SAME process): unknown women from Telegram-channel ads fill a short form; each becomes a normal `call_bot.contacts` row marked `source='telegram_ad'`, assigned round-robin to an ad-receiving manager, and reaches the обзвон via the EXISTING assignment path (lazily — surfaces at the assigned manager's NEXT batch build / `/start`). AD3 adds top-of-batch priority on build + 📱 badge + archive-history block — **NO background injection / locks / live re-render** (that whole risky piece was dropped after design review). After AD2 the feature already works end-to-end.

## Architecture (locked stack: modular monolith, layered, in-process)
- New top-level project `ad_telegram/` (sibling of `call_bot`/`potential`/`qa`). **NO cross-project imports.** Shared types/contracts come from `libs/`.
- ad_telegram reaches DB at the **DB level** (its own repo runs SQL on `call_bot.contacts` / `contact_phones` / reads `managers`) — same established pattern as `potential` reading `call_bot.contacts`. This is NOT a Python import, so the monorepo boundary holds. Domain models `Contact`/`ContactPhone` are already in `libs/models` (shared).
- `ManagerAuthChecker` (libs) used by the NotManager filter.
- Built on AD1 (`text_step`, `reply_and_autodelete`, `parse_uz_phone`).
- **Ad-source registry (extensible, lives in `libs/`)** — a single `AD_SOURCES: frozenset[str]` (initially `{"telegram_ad"}`) is the ONE place that lists every ad origin. "Is this an ad lead?" is ALWAYS `source in AD_SOURCES`, never a hard-coded `== 'telegram_ad'` scattered across the codebase. A future ad channel = add one string to `AD_SOURCES`, zero other edits. The badge/priority logic (AD3) keys off `AD_SOURCES`, so it generalises to every future ad source for free. `source` itself stays a free-text column (the raw origin label); `AD_SOURCES` is the curated set of values that count as "ad".

## File map
```
ad_telegram/
├── features/intake/
│   ├── __init__.py        # setup(content_mw) -> Router: NotManagerFilter (from libs) + register steps + content rules
│   ├── states.py          # AdIntakeSG: waiting_name → waiting_age → waiting_phone → waiting_confirm → done (terminal: post-final messages silently ignored, no ContentRule)
│   ├── callbacks.py        # CallbackData: start / submit / edit(name|age|phone) / back / cancel
│   ├── handlers.py        # entry, button steps (confirm/edit/cancel), submit; text steps via AD1
│   └── templates.py        # all texts _t(ru,uz) + UZ-branch test
│   # NOTE: NO per-feature filters.py — NotManagerFilter lives in libs/telegram/filters.py (see "Shared NotManagerFilter" below)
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
- `db/migrations/call_bot/007_ad_source.sql` — `ALTER TABLE contacts ADD COLUMN source text`; `ALTER TABLE contacts_trash ADD COLUMN source text`; `ALTER TABLE contacts ADD COLUMN ad_first_called_at timestamptz`; `ALTER TABLE contacts_trash ADD COLUMN ad_first_called_at timestamptz`; `CREATE OR REPLACE FUNCTION move_to_trash` to copy BOTH `source` AND `ad_first_called_at`. (All nullable, default NULL → backward-read safe per `database.md §19`: adding a nullable column never breaks the still-deployed reader.)
- `db/migrations/call_bot/008_managers_receives_ad_leads.sql` — `ALTER TABLE managers ADD COLUMN receives_ad_leads boolean NOT NULL DEFAULT false`. **KEPT** — round-robin assigns fresh ad leads ONLY among managers with this flag (Pool A). Not every trainee handles ad surrogate-mother leads; the owner flags the designated seats. Empty pool → fallback to all active (see Round-robin).
- `ad_first_called_at` is set ONCE, on the FIRST real call, inside `mark_called` / `mark_called_batch` (see AD3 §"ad_first_called_at lifecycle"). This migration only ADDS the column; the write is wired in AD3.
Wiring:
- `main.py` — `discover_ad_features(...)` included FIRST (before call_bot) so the public NotManager router pre-empts manager `/start`.
- `libs/templates/content_filter.py` — `send_text_formal()` (added in AD1; used by text steps here).
- `libs/telegram/filters.py` — `NotManagerFilter` added HERE (NOT in ad_telegram). Shared, generic — see below.

## Shared `NotManagerFilter` (DRY — libs, not per-feature)
**Placement:** `libs/telegram/filters.py`, right next to `PrivateChatFilter` (that file is literally "Generic aiogram filters shared across features"). It is NOT an ad_telegram-specific filter — `middleware.md` mandates an inverse `NotManager` gate at HIGHEST priority for EVERY public surface, so the first such surface (ad_telegram) must put it where the next one (future public projects) reuses it for free. It bases off the existing libs protocol `libs/repositories/protocols.py::ManagerAuthChecker` (`get_by_telegram_id`), so no new auth contract.
**Cache reuse (do NOT re-implement):** the «is this telegram_id a manager? (cached)» check with a positive/negative `TTLCache` ALREADY exists inside `ManagerAccessMiddleware` (`libs/middleware/feature/manager_access.py:57-61` — `_allowed` 60s / `_denied` 24h, `_check_access`). `NotManagerFilter` MUST NOT copy-paste a second `TTLCache` + auth lookup. Extract the cached lookup into a tiny shared helper (e.g. `CachedManagerLookup` in `libs/`) that BOTH `ManagerAccessMiddleware` and `NotManagerFilter` use, OR have `NotManagerFilter` call the same lookup object. One cached membership check, two consumers (gate-in for managers, gate-out for the public). Cache-staleness window (~60s, a just-added manager may briefly reach intake) is the SAME accepted tradeoff already documented in §"Edge cases · NotManager cache".
**Behaviour:** `from_user is None` (anonymous/channel sender) → `False` (don't enter intake, don't crash — AD2 edge A). UZ-branch / unit test for the filter lives under `tests/libs/telegram/`.

## Routing in the same bot
Public parent router carries `NotManagerFilter` (message + callback, from `libs/telegram/filters.py`) at HIGHEST priority:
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
   <b>Чтобы начать заново — нажмите</b> 👉 /start    (text in <b>bold</b>; 👉 plain; /start OUTSIDE <b> → auto blue+clickable command)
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

### Returns, restart & recovery (strictly 24h, button-driven)
- **Liveness source = `ad:flow:{tg_id}` Redis key, TTL 24h** — holds current step + entered fields + anchor msg_id. The shared aiogram FSM may technically persist longer (7-day global storage, can't change — trainees need it), but it is NEVER the source of truth: the anchor is resolved from THIS key, so **key gone → `anchor()` returns None → AD1 `on_anchor_lost` → clear FSM + show greeting**. The flow is therefore STRICTLY 24h regardless of FSM TTL. The key is DELETED on successful submit.
- **`/start`** → FIRST checks the `ad:submitted` flag: **if set** → reply «Вы уже оставили заявку 🙌 менеджер скоро свяжется с вами» and park in `done` (NO form, NO apply-greeting — she is not shown the flow again). **If NOT set** → best-effort delete previous bot messages (greeting + anchor) and show a FRESH greeting Msg#1 (with [📝 Оставить заявку] + bold /start). `/start` never auto-starts the form (the button does).
- **Anti-abuse `ad:submitted:{tg_id}`, TTL 24h — checked on BOTH `/start` AND tapping [📝 Оставить заявку]:** if set → «Вы уже оставили заявку 🙌 менеджер скоро свяжется с вами», form NOT started, parked in `done`. The PERMANENT no-duplicate guarantee is the phone-dedup in DB (Layer 2); this flag is only the fast 24h block.
- **Anti-flood: NO message throttle.** A per-user message throttle was considered and REJECTED — a blanket one would drop a fast applicant's legitimate inputs (name → age → phone typed within 1–2s), breaking the form. The flood risk is already covered: after the terminal message the bot is SILENT (no amplification), and Telegram itself rate-limits abusive senders. The only uncovered case (spamming text on the greeting before tapping the button) is rare and self-limited. If real spam ever appears, add a step-aware throttle later (one that skips active `waiting_*` steps).
- **Stray free text — two cases:**
  - **Before submit, idle on the greeting (no active flow)** → GLOBAL `ContentFilterMiddleware` default → «используйте кнопки 👇» (`use_menu_buttons`), funnelling her to the button.
  - **After the terminal "manager will contact you" message** (successful submit, OR the «вы уже у нас» pipeline reply) → she is parked in a terminal FSM state `AdIntakeSG.done` for which NO ContentRule is registered → ContentFilter PASSES THROUGH → an ad-router catch-all handler for `done` **silently returns (no reply at all)**, plus one `logger.info("ad_post_submit_message_ignored", telegram_id=…)` for observability. This is NOT a silent FAILURE (she already got her clear final), and it doubles as anti-flood — the bot never amplifies. She re-enters only via `/start` (which clears `done` + shows a fresh greeting). Tapping [📝 Оставить заявку] while submitted → «уже оставили» (24h flag).
- **Resume within 24h by typing** (during an active text step, key alive) → continues from the stored step (anchor edited in place).
- **Key expired (>24h) + she types** → anchor resolves to None → `on_anchor_lost` → clear FSM + show greeting (bold /start). Never silent.
- **Deleted bot/chat** → everything client-side gone → she opens the bot → `/start` → fresh greeting (same as restart).
- **Message accumulation** — `/start` can delete old bot messages only ≤48h (Telegram limit); after 48h the delete fails → old greeting/anchor remain in her chat. ACCEPTED ("её проблема") — no special handling.
- Age-reject / abandonment do NOT set the submitted flag → a typo/abandon never blocks a real application.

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
Contact: `name`, `age`, `status='assigned'`, `assigned_to=<round-robin manager>`, `source='telegram_ad'`, **`disposition` NULL** (not `manually_added` — she wasn't hand-added and hasn't been called; `source` marks origin), **`ad_first_called_at` NULL** (never called yet → this is the marker that drives the 📱 badge + top-of-batch priority in AD3). Card 📞 dials `is_primary` (existing behaviour). City/blood/etc NULL.

## Round-robin (AD2) — ALWAYS assign + ALWAYS name
A manager is ALWAYS assigned, so the final message ALWAYS shows a name:
- Pool A = `managers WHERE is_active AND receives_ad_leads=true` → round-robin among them.
- If pool A is empty (nobody flagged) → Pool B = `managers WHERE is_active` (ALL active) → round-robin among them.
- All pool members are active. Only if ZERO active managers exist at all (non-realistic) → `assigned_to=NULL`, generic final without a name.
Round-robin = least-recently-assigned (LEFT JOIN max `assigned_at` of `source IN AD_SOURCES` contacts per manager, `ORDER BY last NULLS FIRST LIMIT 1`), in the same txn as the INSERT. `assigned_at` already exists on `contacts`. The earlier «empty pool → no-name» plan is REPLACED by this always-name fallback.
After the first call she is a NORMAL contact again (no ad-specific assignment): if not reached she recycles via the EXISTING 3-day rule into the GENERAL pool (any trainee, NOT restricted to ad-receivers), and `ad_first_called_at` (now set) keeps her OUT of the 📱/priority lane forever. The "named manager X" promise in the final message therefore applies to the FIRST call only — fully acceptable.

## Dedup (3 cases) + anti-abuse
Anti-abuse — TWO layers (keep both):
- **Layer 1 (fast, early): Redis flag** `ad:submitted:{tg_id}` set on successful submit, **TTL 24h** (everything ad-side is 24h). Checked when she taps [📝 Оставить заявку]: if set → «Вы уже оставили заявку 🙌 менеджер скоро свяжется с вами» (form NOT started). Stray free text is NOT checked here — it is funnelled to «используйте кнопки» by the global ContentFilterMiddleware (see Returns & recovery). After the flag expires (>24h) a real re-application is allowed and handled by the dedup table (refresh / «вы уже у нас»).
- **Layer 2 (permanent): phone-in-DB check** at submit (below). Even after the Redis flag expires, an existing contact with that phone prevents a duplicate. The PERMANENT no-dup guarantee lives in the DB; Redis only auto-expires (no overflow).
Phone dedup at submit (lookup by phone, ignoring `assigned_to` — NOT `find_owner_by_phone`, which INNER-JOINs managers and misses `assigned_to=NULL`). The current contact status decides the branch:

| Current state of the matched contact | Action on repeat application |
|---|---|
| **No live contact** | create NEW (as above) |
| **Обзвон-stage: `new` / `called` / `blocked`** | **REFRESH the SAME row** (no duplicate): `source='telegram_ad'`, **`ad_first_called_at → NULL`** (regains 📱 + top-of-batch), `status → 'assigned'`, **re-run round-robin → new `assigned_to`** (may be a different ad-manager than before), clear `disposition` / `disposition_at` / `last_call_status` / `noanswer_streak=0`. She sees the NORMAL success final WITH the (new) manager name — NOT «вы уже у нас». History row is preserved (same `id`); she is simply reset to a fresh ad lead. |
| **In work: `hot` / `warm` / `in_program`** | **DO NOT disrupt**; set `source` only; reply «Вы уже у нас 🙌 С вами работает менеджер {pseudonym}. Она скоро свяжется с вами.»; log `ad_lead_reapplied_assigned`. No card mark, no `ad_first_called_at` change, no reassignment. |
| **Archived (in trash)** | phone is in `contact_phones_trash` (gone from `contact_phones`) → live lookup finds nothing → create NEW (normal final WITH name). PLUS the обзвон card shows the «🗂 Ранее была в архиве» history block — see AD3. Manager decides (option A); bot never auto-skips even for hard reasons (мужчина / заблокирован). |

**`ad_first_called_at → NULL` on repeat application is the ONE and ONLY place this field is reset.** A normal 3-day recycle NEVER touches it. So "renewed interest" (a real re-submission) re-grants the 📱/priority exactly once again; an automatic recycle does not.

## Edge cases & weak spots (AD2 audit)
- **A. No `from_user`** (anonymous / channel-as-sender) → `NotManagerFilter` returns `False` (don't enter intake, don't crash on `None`).
- **B. Phone storage format = same as existing contacts, via the SHARED `normalize_phone`.** `parse_uz_phone` returns E.164 `+998…`, but `contact_phones` stores digits WITHOUT `+` (as `add_contact` does). Convert with the SHARED `normalize_phone` helper from `libs/common/phone.py` (AD1 §2a) — **do NOT re-inline `lstrip("+").replace(...)`** (that string is already copy-pasted in 3 call-sites; AD2 must not add a 4th). So storage = `normalize_phone(parse_uz_phone(raw))` and the dedup lookup runs the same `normalize_phone` on both sides, matching existing rows.
- **C. Submit is ONE transaction.** INSERT contact + `replace_contact_phones` + round-robin `assigned_to` are atomic (all-or-nothing) — no «contact without phone» / «without manager» on partial failure.
- **Anti-abuse flag ordering**: create contact (DB) FIRST, then set Redis `ad:submitted` flag. Create fails → no flag (she can retry); flag-write fails but contact exists → phone-dedup still catches a repeat.
- **NotManager cache** (the SHARED cached lookup reused from `ManagerAccessMiddleware`, ~60s positive TTL — NOT a second copy): a just-added manager may briefly (≤60s) get the public intake. Acceptable; same mechanism and same window as today.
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

## Confirmed product decisions (2026-05-30)
- **Program NOT asked.** The form does NOT ask surrogacy vs donor — the manager clarifies on the call. The greeting still lists both criteria for self-selection.
- **`has_telegram` NOT set** on ad contacts (even though she arrived via Telegram) — owner's decision. (Matches Contact-creation §.)
- **Final-message working hours «Пн–Пт, 13:00–20:00 (Ташкент)» are REAL** — keep verbatim in the final message.
- **`receives_ad_leads`: ONE manager at launch, GROWING to 2+ later.** At launch Pool A is a single seat → every fresh ad lead goes to him (round-robin degenerates to "always him"). The owner WILL flag 2+ seats later — at that point round-robin (least-recently-assigned) starts balancing for real. The flag + round-robin are built for this from day one (no rework when seats are added). Pool B (all active) only kicks in if Pool A is entirely inactive. The single-seat first-call latency at launch is ACCEPTED ("менеджер придёт и перезвонит").

## Dependencies
Needs AD1. Enables AD3 (build-time top-of-batch priority + 📱 badge + archive-history block — no injection).
