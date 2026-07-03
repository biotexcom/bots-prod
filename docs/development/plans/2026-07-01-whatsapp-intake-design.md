# WhatsApp intake — WA1 design (Meta Cloud API)

> **Phase WA1 of the WhatsApp-intake initiative.** Replaces the old **W2/W3**
> (`2026-05-31-ad-whatsapp-w2/w3-*.md`, deleted) — the chakrahq passive-intake + poller approach
> is dropped. **Each later phase (WA2, WA-chat, WA3, WA4, identity) gets its OWN design doc**,
> written when its turn comes, referencing the prior ones. This doc details WA1 only; §7 is the
> roadmap so the whole picture isn't lost.

## 1. Problem

Ads for two programs (egg **donor** / **surrogate**) point at TWO managers' personal WhatsApp
numbers; managers chat manually. Move to ONE code-controlled WhatsApp Business number: a woman
clicks a Click-to-WhatsApp (CTWA) ad → fills a native form → the lead lands in the EXISTING обзвон
→ a manager **calls** her by telephony. Uzbek-only UX. No manual WhatsApp chat in WA1.

**Drivers.** One number / one brand · cheaper cost-per-lead (ad-auction, not messaging — messaging
is ~free in the CTWA 72h window) · reuse the shipped `libs/ad_intake` + обзвон · a callable **Uzbek**
number (WhatsApp number is often foreign) · full conversation history from day one (WA3-LLM
substrate) · monorepo DRY (WhatsApp = its own app, shared code in `libs/`, strings in templates).

**Success (WA1).** A donor/surrogate CTWA lead gets an Uzbek greeting + Flows form, submits
имя/возраст/узбекский-номер, and a validated lead is created with the right `program_type`,
assigned to the WhatsApp pool (or parked) like a Telegram ad lead — shown in обзвон with a
`💬` + program badge. Everything (chat + form attempts) persisted.

**Out of scope (WA1) → later phases:** обзвон escalation/next-day/scheduler/3-card-types (WA2);
manager↔woman WhatsApp chat + foreign-lead outreach (WA-chat); LLM concierge (WA3); Meta
conversion reporting (WA4); person/identity unification (separate future project); AWS→Hetzner
migration (separate backlog item, precondition of WA3).

## 2. Decision

- **Provider — Meta Cloud API direct** (not chakrahq/BSP): full code control, no markup, one
  vendor; the eventual human-chat surface is a Telegram bridge, so no BSP inbox needed.
- **Form — static WhatsApp Flows** launched as an interactive CTA in the free CTWA window; deep
  validation server-side on submit (Flows does only basic in-field checks).
- **Program from the AD, reusing `contacts.program_type`** (`donor`/`surrogate`/`surrogate_donor`,
  already used by the potential pipeline — no new column). Key on `referral.source_id` via a
  `source_id → program` table the owner fills per ad.
- **Reuse over rebuild.** WhatsApp = new app `apps/ad_whatsapp/` (mirrors `apps/ad_telegram/`)
  calling the shipped `libs/ad_intake.IntakeService.submit(...)` (dedup, round-robin pool
  assignment, parking, re-application/archive/potential handling — all already implemented). Phone
  validation reuses `libs/core/phone.parse_uz_phone` (Uzbek mobile AND landline). Name/age
  validation + shared error texts + `already_in_work` extracted from `ad_telegram` into `libs/`.

## 3. Changes — overview (WA1)

| № | What changes | Files |
|---|---|---|
| 1 | `libs/core/ad_sources.py` += `WHATSAPP="whatsapp"`; `libs/ad_intake/pool_flags.py` += `receives_whatsapp_ad_leads→{WHATSAPP}` | libs |
| 2 | New app `apps/ad_whatsapp/` + `Channel(source="whatsapp", pool_flag_column="receives_whatsapp_ad_leads", icon="💬")`; DI provider in own file; `setup()` auto-discovered | apps/ad_whatsapp/ |
| 3 | Webhook `POST /webhook/whatsapp` (DishkaRoute): HMAC verify → **wamid idempotency** (Meta at-least-once, dedup by message id in Redis) → on FIRST message resolve program from `referral.source_id` + persist `{wa_id→program, ctwa_clid, first_seen}` in Redis → send greeting+form **once** (greet-flag in Redis, TTL 7d) | api/routes/whatsapp.py |
| 4 | Flow send (prefill Uzbek phone via `flow_action_payload.data`; `flow_token` = server ref to the **wa_id intake session** — the lead does NOT exist until submit) + submit handler (`nfm_reply.response_json`) → validate → `IntakeService.submit(channel, name, age, phone_e164, has_ad=True)` + set `program_type` | services |
| 5 | `source_id → program` table (owner-populated) | migration 018, repo |
| 6 | **Extract to `libs/`** (shared by Telegram + WhatsApp, no dup): name/age validator; error texts `err_name`/`err_age_not_number`/`age_rejected`/`err_phone`; `already_in_work`; constants `MIN_AGE=18`/`MAX_AGE=40` + name 2–60; `program_type` Literal; shared confirmation snippets (“принята”, hours line) | libs, ad_telegram repoint |
| 7 | Unify **age 18→40** AND **working hours → 10:00–19:00 Asia/Tashkent** in Telegram too (was 18–38 / 13:00–20:00), via shared constants — incl. the hardcoded «18–38 лет» in ad_telegram greeting templates; keep/drop Telegram's «Пн–Пт» prefix decided at Plan | ad_telegram |
| 8 | `managers += receives_whatsapp_ad_leads bool NOT NULL DEFAULT false` (pool set manually in DB) | migration 018 |
| 9 | `whatsapp_messages` (append-only, jsonb) — every inbound/outbound message + form attempts (stored statuses: `submitted`/`rejected`; **`abandoned` is DERIVED** = Flow-send logged, no submit row); **durable key = `wa_id`** (+ soft `contact_id`) so history survives archive/trash/resurrection | migration 018, repo |
| 10 | Phone write sets **`is_primary`** (form Uzbek number = dialable) **+ `has_whatsapp`** (on the wa_id number — the WhatsApp icon) via existing `replace_contact_phones` RPC (already accepts both flags); if wa_id ≠ form number, store both phones | repo |
| 11 | Обзвон display — badge `💬` + program emoji **🥚 donor / 🤰 surrogate** beside it (no extra “filled/not” smiley) | обзвон render |
| 12 | Bilingual templates (RU reference + UZ production, “managers verify”); no strings in handlers | templates |
| 13 | `[Изменить данные]` = a **reply button** (not a direct Flow CTA); on tap the server gates: not-locked → send prefilled Flow (updates lead, latest-wins); locked → send the “в работе” message | apps/ad_whatsapp/ |
| 14 | **Abandon reminder** — ONE universal message ~3h after Flow send if no submit (night → defer to 10:00 Tashkent); skipped after submit or age-reject; carries the form button again; restart-safe state in Redis (exact scheduling mechanism at Plan) | services |
| 15 | Tests (webhook, wamid dedup, referral→program, submit reuse, validation, edit-gate, reminder, E2E happy+fail) · structured logging · system spec | tests, docs |

## 4. Detail

### 4.1 Flow / UX (final copy — RU reference; UZ in templates, managers verify)

**Message 1 — greeting (per program).**
- Donor: *«Ассалому алейкум! 🌸 Мы — BioTexCom, международная клиника репродукции: к нам приезжают семьи из Европы, Азии и Америки. Спасибо, что откликнулись на программу донорства яйцеклеток — для многих семей это единственная возможность стать родителями, а такие женщины, как вы, дарят им эту надежду и получают достойное вознаграждение за своё время и участие.»*
- Surrogate: *«Ассалому алейкум! 🤍 Мы — BioTexCom, международная клиника репродукции: помогаем парам из Европы, Азии и Америки стать родителями. Спасибо, что откликнулись на программу суррогатного материнства. Есть семьи, которые годами мечтают о ребёнке, — и вы можете подарить им это счастье. Это важное, уважаемое и достойно оплачиваемое дело.»*
- Generic (program unknown — absent/unmapped referral, organic entry; DRAFT, owner verify): *«Ассалому алейкум! 🌸 Мы — BioTexCom, международная клиника репродукции: помогаем семьям из Европы, Азии и Америки стать родителями. Спасибо, что написали нам! Мы подберём подходящую для вас программу — участие достойно вознаграждается, а менеджер всё подробно расскажет.»*

**Message 2 — value + requirements + CTA (common).**
*«🌸 У вас будет личный менеджер, который сопровождает на каждом этапе. Для вас — достойная оплата и всё медицинское обследование бесплатно. Для участия клиника выдвигает требования к кандидаткам: вы должны быть полностью здоровы, понимать ответственность, пройти обследование и собрать документы. Менеджер всё объяснит и поможет на каждом этапе. Просто оставьте заявку — менеджер сам перезвонит вам `*по мобильной связи*`, спокойно всё расскажет и ответит на любые вопросы. Программа строго конфиденциальна 🤍»* → **[Заполнить анкету]**

**Form (Flows):** Имя · Возраст · «Узбекский номер для звонка» (prefilled if `wa_id` passes
`parse_uz_phone`; helper: *«На этот номер позвонит менеджер. Можете изменить.»*) → **[Отправить]**.

**Confirmation — FINAL message (assigned).** Shared snippets + WhatsApp extras; bold via `*…*`:
```
Рахмат! 🌸 Ваша заявка принята.

👤 Имя: {name}
🎂 Возраст: {age}
📞 Номер: {phone}

Ваш личный менеджер — {manager}. Перезвонит вам *по мобильной связи*
в рабочее время (10:00–19:00 по Ташкенту). Если сегодня большая
загруженность — обязательно наберём завтра. Будьте на связи 🤍

*Проверьте номер телефона — если ввели неверно, исправьте
до того, как вам позвонит менеджер.*

        [ Изменить данные ]
```
**Parked (no manager):** same WITHOUT the «Ваш личный менеджер — {manager}» line.
(Placeholders: `{name}`/`{age}`/`{phone}` = HER data; `{manager}` = the manager's pseudonym.)

**Already-in-work (re-applied while in potential; reuse shared `already_in_work` — updated text,
changes Telegram too):**
```
Ваша заявка уже у нас 🙌
С вами работает менеджер {manager} — она свяжется с вами в скором времени, в порядке очереди.
```
(no data block, no edit button here).

**Abandon reminder (§3 item 14) — ONE universal text, no program name.** RU reference / UZ
production (managers verify the UZ):
```
RU: Не успели заполнить анкету? 🌸 Это займёт меньше минуты.
    Оставьте заявку — менеджер перезвонит вам и ответит
    на все вопросы 🤍
                [ Заполнить анкету ]

UZ: Anketani to'ldirishga ulgurmadingizmi? 🌸 Bu bir daqiqadan
    ham kam vaqt oladi. Ariza qoldiring — menejer sizga qo'ng'iroq
    qilib, barcha savollaringizga javob beradi 🤍
                [ Anketani to'ldirish ]
```
No re-greeting (she was greeted hours earlier). Sent ~3h after the Flow if no submit; a night slot
defers to 10:00 Tashkent; suppressed after submit or age-reject; sent even if she chatted without
submitting.

**Age-reject is TERMINAL** (outside 18–40): field min/max is the first guard; if it slips through,
server sends `age_rejected` («Спасибо, что обратились! 🌸 …мы не можем вас принять…»), creates NO
lead, does NOT re-send the form. Attempt logged `rejected`.

**Error texts (shared):** `err_name` «Имя — только буквами, от 2 до 60 символов 🙏»; `err_age_not_number`
«Возраст напишите цифрами, например 27.»; `err_phone` «Нужен узбекский номер 🇺🇿 Например: 998 90 123 45 67»
(drop «мобильный» — landline ok). Invalid → error + re-send Flow.

### 4.2 Referral → program (first-message-only)
`referral` rides ONLY the first inbound message → on first message resolve `source_id → program`,
persist `{wa_id → program, ctwa_clid, first_seen}` in Redis, then send greeting+form. On submit
correlate via `flow_token`; resolve program server-side. `ctwa_clid` stored best-effort (for WA4).
Unknown/absent `source_id` → program NULL, generic greeting (§4.1), still a lead (обзвон badge = 💬 only, no program emoji).

### 4.3 Validation (shared, server-side deep check)
Name: letters (Latin/Cyrillic) + spaces, 2–60 chars (exact Telegram rule — full reuse, spaces for
«Фамилия Имя»). Age: int, 18–40 (unified constant; Telegram moves too). Phone: `parse_uz_phone`
(Uzbek mobile OR landline; foreign rejected). Latest submission wins (edit overwrites name/age/phone).

### 4.4 Obzvon (reuse as-is)
`IntakeService.submit` → round-robin to the `receives_whatsapp_ad_leads` pool (or parked). Verified
(`assign_batch`, migration 016): a FRESH ad lead is structurally excluded from the shared batch,
reaches only pool managers; after the first call + disposition ageing it becomes an ordinary contact
for the general queue. Re-application/archive/potential handling is the shared `submit` logic
(archived → new заявка raised for the ad pool; in-work potential → source only, `already_in_work`
reply). WA1 changes NONE of this — only the badge (`💬` + 🥚/🤰).

### 4.5 Phone storage (schema already supports it)
`contact_phones` already has per-phone `is_primary` + `has_whatsapp` + `has_telegram`. Form Uzbek
number → `is_primary=true` (telephony dials it). wa_id → `has_whatsapp=true` (the WhatsApp icon).
Same number → one row with both flags. Different (foreign wa_id + Uzbek form number, or two Uzbek
numbers) → two rows: form number primary/call, wa_id has_whatsapp. Written via existing
`replace_contact_phones` RPC (accepts both flags since migration 014).

### 4.6 Full DB capture + edit-after-submit
- **Capture everything in JSONB.** `whatsapp_messages` logs all messages; attempt rows carry
  submitted values + program + `ctwa_clid` + `status` (`submitted`/`rejected`/`abandoned`). Rejected
  and abandoned persisted. **Durable key = `wa_id`** (immutable) so history survives archive / trash
  / resurrection (new `contact_id`); `contact_id` is the soft link to the current lead. Static-Flow
  limit: per-field "where she stopped" inside the form is NOT visible (would need a dynamic Flow —
  deferred); abandon = "Flow sent, no submit".
- **Edit-after-submit.** `[Изменить данные]` is a reply button; server gates on **first card open by
  a manager** (single trigger — same signal that marks the lead handled): before → send the prefilled
  Flow, resubmit UPDATEs the lead (latest wins); after → send *«Ваша заявка уже в работе 🙌 Менеджер
  скоро свяжется с вами. Если нужно что-то изменить — скажите ему при звонке 🤍»* and apply nothing.
  (Reply-button gate chosen over Flow-token invalidation: gives a clear message, no wasted fill.)
  ⚠️ **Gate signal gap:** обзвон today tracks card-opens only in the manager's Redis session — there
  is NO persisted per-contact "card first opened" marker. Plan must add one (e.g. a
  `card_first_opened_at` column or an event written on first open) for this gate to work.

### 4.7 Architecture / placement / reuse
New app **`apps/ad_whatsapp/`** (webhook + services + providers + templates + repos), consuming
`libs/ad_intake` + `libs/core/phone` + the extracted shared validator/texts/constants. No
cross-project imports; strings only in templates; enums/Literals/frozensets/constants in shared
modules; `__slots__`/frozen dataclasses; DI provider in its own file. Migration `018` (single file):
`managers.receives_whatsapp_ad_leads`, `source_id→program` table, `whatsapp_messages`. Program tag =
existing `contacts.program_type`.

## 5. Grill (pre-mortem / red-team)
Referral/`ctwa_clid` sometimes absent → program NULL, generic greeting, still a lead. · Foreign-only
number → form rejects; captured as incomplete (WA-chat outreach later). · Number registration /
display-name / Business Verification = owner prereqs, block go-live. · Meta ad-policy rejections for
this niche → rely on CTWA/organic (marketing risk). · All WA1 messages inside the 72h free window →
free. · Blue helper text unsupported by Flows → plain helper. · wamid at-least-once → Redis dedup.
· Mistyped age (17 for 27): in-form min/max blocks out-of-range client-side; the server reject is a
backstop only, and its terminal outcome is an accepted owner decision. · Reminder must never fire
after age-reject (she was politely declined — a nudge would be jarring): suppress-check covers it.

## 6. Self-review
Passed. Reuse verified against real code: `libs/ad_intake/service.py` (dedup/assign/already_in_work),
`libs/core/phone.py` (mobile+landline), `assign_batch` mig 016, `contacts.program_type`,
`contact_phones` (`is_primary`/`has_whatsapp` since 001, RPC flags since 014), `ad_telegram`
templates (`already_in_work`, error texts, 18–38→18–40, hours 13–20→10–19). Single migration. Copy
finalized block-by-block with owner. No new program column; identity unification deferred.

## 7. Roadmap — later phases (each gets its OWN design doc)
- **WA2 — обзвон for WhatsApp leads:** daily APScheduler job (10:00 Tashkent) picks yesterday's
  Uzbek-wa_id-no-form leads → into обзвон as a CALL task by wa_id; 3 card types (📞 ordinary / 📞💬🥚
  ad-call / ✍️ write); foreign leads → a separate «Написать» list (collection only). Needs studying
  обзвон timers + potential escalation.
- **WA-chat — human WhatsApp via Telegram bridge:** one clinic number routed per assignment; the
  assigned manager reads/replies to her thread inside their own Telegram; foreign-lead outreach
  (ask for an Uzbek number); write-task green = when a message is actually sent.
- **WA3 — LLM concierge (Sonnet 5):** warm pre-form dialog; CLI-subprocess ($200/mo pool); strict
  rails. **Precondition: prod ≥16GB (AWS→Hetzner migration — separate backlog item).**
- **WA4 — Meta Ads Conversions API (`ctwa_clid`):** report form-submit conversions → cheaper ads +
  Custom/Lookalike audiences + retarget/exclude.
- **Identity layer (separate future project):** `person` + `person_identifiers` (phone/wa_id/telegram
  → person_id) to unify multiple contact rows + trash as one person; deterministic (phone/wa_id is a
  strong key — no fuzzy ER tool like Splink/Zingg needed); careful backfill, break nothing. WA1 runs
  fine on phone+wa_id threading until then.

## 8. Owner prerequisites (manual, not code)
Meta Business Verification · fresh dedicated number (leaves the consumer app unless Coexistence) ·
display-name approval · populate `source_id → program` per ad · UZ copy verified by managers.

### 8.1 Meta setup — STATUS (owner-driven, updated 2026-07-03)
Owner (Ruslan) прошёл ручную настройку Meta вместе с ассистентом:
- ✅ **Business Verification** — уже была пройдена (рекламный бизнес-аккаунт BioTexCom).
- ✅ **Meta App** создан (тип Business, use case «Общение с клиентами в WhatsApp»), **App ID = `1023064070097850`**.
- ✅ **WABA** «BioTexCom» подключён.
- ✅ **System User** `whats-main` (Admin) с назначенными активами (приложение + WABA, Полный доступ);
  **постоянный токен** сгенерирован (срок «Никогда», права `whatsapp_business_messaging` +
  `whatsapp_business_management` [+ `manage_app_solution`, `whatsapp_business_manage_events`]).
- ✅ **Тестовый номер Meta** (авто-выданный) — используем для дев/`.env.test`.
- ⏳ **Боевой номер +380** (украинский — осознанный выбор владельца, НЕ узбекский +998): регистрируется
  **под запуск** (вместе с webhook + публикацией приложения), не заранее — чтобы не сжигать «рейтинг
  качества». Detach из consumer-WhatsApp сделан.
- ⏳ **Webhook** (URL нашего сервера + verify token) + **публикация приложения** + **Flows-форма** — на Execute.

### 8.2 Env keys — ЗАРЕЗЕРВИРОВАНЫ (2026-07-03)
Группа **`WHATSAPP__`** (→ будущий `WhatsAppConfig`, префикс в стиле `CALL__`) уже **добавлена в `.env`
и `.env.test`** (пустые значения; `Settings.extra="ignore"` → не ломает запуск до подключения на Execute).
Владелец вставит значения из своих заметок. Ключи:
| Key | Прод (`.env`) | Дев (`.env.test`) |
|---|---|---|
| `WHATSAPP__ACCESS_TOKEN` | постоянный токен System User | **тот же** токен |
| `WHATSAPP__WABA_ID` | WABA ID | тот же |
| `WHATSAPP__PHONE_NUMBER_ID` | боевой +380 | **тестовый номер Meta** |
| `WHATSAPP__APP_ID` | `1023064070097850` | тот же |
| `WHATSAPP__APP_SECRET` | App Secret | тот же |
| `WHATSAPP__VERIFY_TOKEN` | произвольная строка | та же |

**Execute TODO:** объявить `WhatsAppConfig` (nested `WHATSAPP__`) в `libs/core/config.py` + провайдер; до этого
ключи лежат «про запас». Токен — секрет (`.gitignore`, не в репозиторий, не в чат).
