# FEATURES — generated, do not edit
<!-- regenerate: uv run python -m tooling.dry.features.build_feature_index -->
<!-- generated: dfb90c1f7 -->
features: 85 · specs without a description: 15 ⚠️

## ad_telegram

| feature | description | last modified |
|---|---|---|
| [ad-intake (public Telegram lead form)](apps/ad_telegram/ad-intake.md) | Technical twin of `ai/surfaces/qa-assistant/ad_telegram/skills/ad_telegram-ad-intake/SKILL.md`. The dedup/round-robin engine lives in the SHARED `libs/ad_intake/` core (W1, 2026-05-31); `ad_telegram/` is a thin adapter. Cross-project rule: `ad_telegram` and `libs/ad_intake` import only `libs/`. | 2026-06-30 |

## call

| feature | description | last modified |
|---|---|---|
| [Contact Phones](apps/call/contact-phones.md) | ⚠️ no description | 2026-07-31 |
| [Enum Display Values](apps/call/i18n-mapping.md) | DB stores Russian canonical values. Uzbek display via `_city_display()` / `_blood_type_display()` in `libs/i18n.py`. | 2026-06-30 |
| [Error Reporting](apps/call/error-reporting.md) | ⚠️ no description | 2026-06-30 |
| [Log Module Tag](apps/call/log-module-tag.md) | Every structured log line carries a `module` field naming the business surface it came from. One bot process serves three surfaces, so the tag lets an operator filter the log stream — and the Telegram error topic — by surface without inferring it from raw logger names. | 2026-07-31 |
| [Redis keys (call_bot)](apps/call/redis-keys.md) | Engine-only — no manager twin. Source of truth: `call_bot/repositories/redis_session.py` + `redis_call_state.py`. | 2026-07-31 |
| [access + content filter + throttle (middleware on the call-list surface)](apps/call/access.md) | Technical twin of `ai/surfaces/qa-assistant/call/skills/call-access/SKILL.md`. Source of truth: `call_bot/` + `libs/middleware/`. | 2026-07-31 |
| [add-contact (➕ phone check + Mini App create/adopt)](apps/call/add-contact.md) | Technical twin of `ai/surfaces/qa-assistant/call/skills/call-add-contact/SKILL.md`. Source of truth: `apps/call_bot/` code. | 2026-07-31 |
| [batch-distribution (the engine)](apps/call/batch-distribution.md) | Engine-only — the manager never sees distribution on screen, so there is NO manager twin. Source of truth: `call_bot/` code + `db/migrations/call_bot/`. | 2026-07-31 |
| [batch-list (the call list + /start)](apps/call/batch-list.md) | Technical twin of `ai/surfaces/qa-assistant/call/skills/call-batch-list/SKILL.md`. Source of truth: `call_bot/` code. | 2026-07-31 |
| [call-result behaviour](apps/call/sip-cause-codes.md) | > Business logic, not code: what to show the trainee, the button colour, whether the contact counts as processed. Implementation: `render_card.py`, `contact_card.py`, `api/routes/unitalk.py`. | 2026-07-31 |
| [calling (contact card states, buttons, call flow)](apps/call/calling.md) | Technical twin of `ai/surfaces/qa-assistant/call/skills/call-calling/SKILL.md`. Source of truth: `call_bot/` code. | 2026-07-31 |
| [db-schema (call_bot Postgres)](apps/call/db-schema.md) | Engine-only — no manager twin. Source of truth: `db/migrations/call_bot/*.sql` + `.claude/rules/database.md`. | 2026-06-30 |
| [disposition (post-call buttons + contact fate)](apps/call/disposition.md) | Technical twin of `ai/surfaces/qa-assistant/call/skills/call-disposition/SKILL.md`. Source of truth: `call_bot/` code. | 2026-07-31 |
| [refresh (🔄 history-API fallback)](apps/call/refresh.md) | Technical twin of `ai/surfaces/qa-assistant/call/skills/call-refresh/SKILL.md`. Source of truth: `call_bot/` code. | 2026-07-31 |
| [tabs (anchor tab row + lock + popups)](apps/call/tabs.md) | Technical twin of `ai/surfaces/qa-assistant/call/skills/call-tabs/SKILL.md`. Source of truth: `call_bot/` code. | 2026-07-31 |
| [telephony (Unitalk operator line, directCall, SIP errors)](apps/call/telephony.md) | Technical twin of `ai/surfaces/qa-assistant/call/skills/call-telephony/SKILL.md`. Source of truth: `call_bot/` code. | 2026-07-12 |

## doctor

| feature | description | last modified |
|---|---|---|
| [doctor conduit (conveyor-2-core, ф4)](apps/doctor/core.md) | Technical twin of the doctor conveyor: when a girl's lab work reads «собрано», a deterministic path delivers her card + personal topic + full file set into the right doctor's Telegram group and turns the manager card blue. Source of truth: `apps/doctor/` + `apps/potential/services/doctor_dispatch.py`. | 2026-08-06 |
| [doctor verdict (conveyor-2-verdict, ф5 + group engine ф5а + observer f7)](apps/doctor/verdict.md) | Technical twin of the verdict flow: the doctor pronounces IN WORDS in the girl's topic — the silent-observer brain classifies the batch (no kind buttons since f7), raises a confirm proposal, the ✅ press is matrix-gated per decision kind + code-verified cited author, `record_response` enforces the kind-dependent invariants (policy B), the `doctor_verdict` event carries motivation + evidence, the normalized verdict posts as an ordinary topic message (never pinned since fix-4), and the manager card closes its blue line. Source of truth: `apps/doctor/` + `apps/potential/services/track_state/compute_doctor_{1st,2nd}.py`. | 2026-07-28 |
| [logging events (ф4 conveyor-2-core)](apps/doctor/logging-events.md) | The `module` tag for every doctor logger is `doctor` | 2026-07-29 |
| [observer proposals (conveyor-2-messaging, f7)](apps/doctor/observer.md) | Technical twin of the silent-observer layer over BOTH group surfaces (doctor + lab): the brain stops leading dialogs and raises PROPOSALS — every raise persists a fate row in `call_bot.observer_proposals`, ✅ commits what is on screen, relays execute as pure code from the row payload, and the manager gets a per-girl inbox of doctor messages. Source of truth: `libs/flows/observer_proposals.py` + `apps/doctor/` + `apps/lab/features/dialog/` + `apps/potential/`. | 2026-07-29 |
| [pre-entry doctor questions (conveyor-2-questions, f9)](apps/doctor/questions.md) | Technical twin of the manager's doctor-bound question BEFORE any lab workup: the first question births the girl's doctor case + topic (❓), the doctor answers in words, the observer raises a `pre_entry` decision proposal, the duty doctor presses ✅, and the ruling lands as a candidate event that feeds her card gates. Source of truth: `apps/potential/mcp_producer_tools.py` + `apps/doctor/adapters/doctor_link.py` + `apps/doctor/services/board_service.py` + `apps/potential/services/track_state/question_state.py`. | 2026-07-29 |

## lab

| feature | description | last modified |
|---|---|---|
| [General board (system reference)](apps/lab/general-board.md) | Living technical twin of `ai/surfaces/qa-assistant/lab/skills/lab-general-board/SKILL.md`. The lab side of the medical | 2026-08-07 |
| [Logging Event Registry](apps/lab/logging-events.md) | > `module=lab`. Analytics keys — renaming any `event` breaks dashboards; add, never rename. | 2026-08-07 |
| [intake (photo/PDF) — SYSTEM spec](apps/lab/intake.md) | Technical twin of `ai/surfaces/qa-assistant/lab/skills/lab-intake/SKILL.md`. The living reference for the post-arrival | 2026-08-07 |
| [the DB registry + operator whitelist (1c §4.9)](apps/lab/lab-partners.md) | Lab identity left `.env` and the `laboratory` manager role: a lab is a ROW in | 2026-07-08 |

## libs

| feature | description | last modified |
|---|---|---|
| [Logging events registry (analytics keys)](libs/middleware/dispatcher/logging-events.md) | Event names are analytics keys — renaming breaks dashboards. This file is the | 2026-07-31 |
| [RETIRED (1c §4.9)](libs/models/laboratory-role.md) | `ManagerRole.LABORATORY` and `Manager.lab_id` are GONE. A lab operator is no | 2026-07-04 |
| [brain-dialog capture (conveyor-2 ф2)](libs/llm/capture.md) | Technical twin of the append-only store that records every brain conversation of every | 2026-08-03 |
| [forum-topic lifecycle engine (MED0 D6)](libs/topics/topic-service.md) | System reference for the ONE generic forum-topic engine (lab now, doctor later, | 2026-07-04 |
| [generic group-surface guard (MED0 D6)](libs/middleware/feature/group-guard.md) | System reference for the outer middleware that gates a forum-group surface (lab | 2026-06-30 |
| [libs/flows/topic_turns (per-topic queue + conductor)](libs/flows/topic-turns.md) | Shared many-writers engine for group brain dialogs (ф5а D2): a Redis LIST buffers every human line restart-safely; a process-local conductor debounces a burst into ONE batched runner call per topic, FIFO, with rebuild-before-send and startup recovery. Consumed by the doctor and lab dialog adapters. Source of truth: `libs/flows/topic_turns.py`. | 2026-08-07 |
| [libs/rooms](libs/rooms.md) | Technical twin of the two-rooms machinery: the registry, the append-only feed, the roster, the member tags, the translator port and the mirror. Source of truth: `libs/rooms/` code. | 2026-08-07 |
| [per-pool Claude concurrency (MED0 D1)](libs/llm/engine/pool.md) | System reference for the injected concurrency primitive that caps the Claude CLI | 2026-07-04 |
| [role + surface (MED0 D4)](libs/llm/mcp/surface-gate.md) | System reference for the second visibility axis added to the assistant MCP | 2026-07-04 |
| [surface = data (MED0 D2)](libs/llm/engine/surfaces.md) | System reference for the `Surface` enum + `SurfaceConfig` registry that lets a new | 2026-07-31 |
| [the ONLY potential→lab seam (foundation §17)](libs/lab-link.md) | `apps/potential` may never import `apps.lab`; the producer dispatches a girl | 2026-08-01 |
| [the one shared vision adapter (MED0 D3)](libs/llm/mcp/tools/read-file-service.md) | System reference for the single document-reading port every surface uses (manager | 2026-07-31 |
| [vision + capture + storage (conduit-1a foundation)](libs/vision/vision-capture.md) | Technical twin of the conduit vision foundation. Source of truth: | 2026-08-05 |

## potential

| feature | description | last modified |
|---|---|---|
| [Advisor history scoping (MED0 D5)](apps/potential/normalizer/history-scoping.md) | System reference for the role-scoped slice of the curator/advisor HISTORY + CURRENT | 2026-06-30 |
| [Logging Event Registry](apps/potential/logging-events.md) | > Analytics keys. Renaming any `event` breaks dashboards — add, never rename. | 2026-08-07 |
| [Model per Flow, Process Lifecycle & Error Matrix](apps/potential/normalizer/potential-normalizer-lifecycle.md) | Technical reference for the CLI-normalization process lifecycle, model routing, | 2026-08-01 |
| [Redis keys (Потенциальные)](apps/potential/redis-keys.md) | Technical reference for the Redis state the Потенциальные tab uses. Source of | 2026-07-29 |
| [Track A (period + coke)](apps/potential/track-a.md) | Technical twin of `potential-track-a`. Source of truth: `potential/` code. | 2026-06-30 |
| [Track B (analyses, doctor 1st, treatment, doctor 2nd)](apps/potential/track-b.md) | Technical twin of the `potential-track-b` skill. Source of truth: `potential/` | 2026-08-07 |
| [Track C (Другое)](apps/potential/track-c.md) | Technical twin of `potential-track-c`. Source of truth: `potential/` code. | 2026-06-30 |
| [Track D (DIF + flight)](apps/potential/track-d.md) | Technical twin of `potential-track-d`. Source of truth: `potential/` code. | 2026-06-30 |
| [candidate_events catalog](apps/potential/events-catalog.md) | The single source for every `candidate_events.event_type` and its payload keys. | 2026-08-01 |
| [card modes](apps/potential/card-modes.md) | Technical reference for the four main-card modes. Source of truth: | 2026-07-27 |
| [choosing a program & running the lab work](apps/potential/normalizer/analyses.md) | ONE text entry (the ✍️ write button) drives the whole analyses life of a girl: choosing her | 2026-07-28 |
| [database schema (Потенциальные)](apps/potential/db-schema.md) | Technical reference for the tables, columns and event structures the Потенциальные | 2026-07-31 |
| [lab receive loop (Conveyor-1d)](apps/potential/lab-receive.md) | What happens on the MANAGER's side after a girl was dispatched to a lab | 2026-08-07 |
| [obzvon-lock gate (potential → call_bot via libs Protocol)](apps/potential/obzvon-gate.md) | Engine-only — no manager twin (the manager-facing behaviour lives in `ai/surfaces/qa-assistant/call/skills/call-batch-list/SKILL.md` §8 + `ai/surfaces/qa-assistant/call/skills/call-tabs/SKILL.md`). Source of truth: `potential/` + `call_bot/` code. Feature 2 of the `trainee-batch-and-list-fixes` phase. | 2026-07-27 |
| [pipeline overview (entry, re-entry, event fold)](apps/potential/pipeline-overview.md) | Cross-cutting technical reference for how a contact enters, moves through, and | 2026-07-31 |
| [potential candidate list](apps/potential/list.md) | Technical twin of the `potential-list`, `potential-list-sorting`, and | 2026-07-29 |
| [required analyses per program](apps/potential/normalizer/program-panels.md) | Knowledge for `program.md`. The normalizer reads this to know what each program requires | 2026-06-30 |
| [terminal flows (archive, return-to-queue, flight finale)](apps/potential/terminal.md) | Technical twin of the `potential-terminal` skill. Source of truth: `potential/` | 2026-07-31 |
| [text normalization (reason notes)](apps/potential/llm-normalization.md) | Technical twin of `potential-llm-normalization`. Source of truth: `potential/` + | 2026-07-29 |
| [the buttonless brain-conducted 🧪 surface (1c)](apps/potential/producer-dialog.md) | The manager sends a girl to a lab through a FREE-TEXT dialog with the | 2026-08-07 |
| [the candidate main card](apps/potential/main-card.md) | Technical twin of `potential-main-card`, `potential-main-card-buttons`, and | 2026-08-07 |
| [transfer (Передать)](apps/potential/transfer.md) | Technical twin of `potential-transfer`. Source of truth: `potential/` code. | 2026-06-30 |

## qa

| feature | description | last modified |
|---|---|---|
| [errors and compaction (stream-json)](apps/qa/claude-code-errors-and-compaction.md) | Specification for the Q&A assistant (Phase S49). | 2026-07-04 |
| [Потенциальные report + MCP foundation (MCP1)](apps/qa/report.md) | The technical twin of `ai/surfaces/qa-assistant/qa/skills/qa-report/SKILL.md`. Covers the MCP tool foundation, the | 2026-07-25 |

## visa

| feature | description | last modified |
|---|---|---|
| [toggle в карточке](apps/visa/stay-history.md) | ⚠️ no description | 2026-06-30 |
| [Архив](apps/visa/actions/archive.md) | - Кнопка **"Программа завершена"** (только из Узбекистана) | 2026-06-30 |
| [Архитектура: монорепо surrogacy](apps/visa/architecture.md) | **Status (2026-04-22):** rewrite from scratch planned. Current codebase contains no `visa_bot/` implementation — it was removed in Phase S4c. These specs are preserved for the future rewrite. | 2026-06-30 |
| [База данных (Supabase)](apps/visa/database.md) | ``` | 2026-06-30 |
| [Беременность (🤰)](apps/visa/actions/pregnancy.md) | ⚠️ no description | 2026-06-30 |
| [Добавление девушки](apps/visa/girls/add-girl.md) | ⚠️ no description | 2026-06-30 |
| [Ежедневные алерты](apps/visa/alerts.md) | ⚠️ no description | 2026-06-30 |
| [Загрузка фото (📥 Загрузить)](apps/visa/actions/photo-stamps.md) | ⚠️ no description | 2026-06-30 |
| [Карточка девушки](apps/visa/girls/girl-card.md) | ⚠️ no description | 2026-06-30 |
| [Кнопки в карточке](apps/visa/girls/buttons-keyboard.md) | ⚠️ no description | 2026-06-30 |
| [Меню visa_bot](apps/visa/menu/menu.md) | ⚠️ no description | 2026-06-30 |
| [Правила написания спеков visa_bot](apps/visa/rules.md) | Каждый файл `docs/system/apps/visa/*.md` — полный спек одной фичи/экрана. | 2026-06-30 |
| [Расчёт на дату (🇲🇩 / 🇺🇦)](apps/visa/actions/calc-date.md) | ⚠️ no description | 2026-06-30 |
| [Ручной ввод дат (✏️ Ввести даты)](apps/visa/actions/manual-dates.md) | ⚠️ no description | 2026-06-30 |
| [Список девушек](apps/visa/girls/girl-list.md) | ⚠️ no description | 2026-06-30 |
| [все флоу](apps/visa/girls/cards-moldova.md) | Молдова — только безвиз 90/180. Без продлений, без выдворений, без ВНЖ. | 2026-06-30 |
| [все флоу](apps/visa/girls/cards-ukraine.md) | ⚠️ no description | 2026-06-30 |
| [все флоу](apps/visa/girls/cards-uzbekistan.md) | Узбекистан — дома, без ограничений. Считаем дни для планирования. Видны обе страны. | 2026-06-30 |
| [сбор данных](apps/visa/post-birth.md) | ⚠️ no description | 2026-06-30 |

## webapp

| feature | description | last modified |
|---|---|---|
| [Webapp Design Decisions](apps/webapp/design-decisions.md) | Deliberate deviations from the iOS-style skills and spec. These were decided by the product owner and are **NOT to be "fixed" during audits**. Dev-facing registry — never shipped as a manager skill (lives under `system/` for that reason). | 2026-06-30 |
| [webapp add-contact (Mini App create form)](apps/webapp/add-contact.md) | Technical twin of `ai/surfaces/qa-assistant/webapp/skills/webapp-add-contact/SKILL.md`. Source of truth: `webapp/` (frontend) + `call_bot/` (backend). Shares almost everything with the edit form — see `docs/system/apps/webapp/edit-form.md`; this file covers only the create-mode specifics. | 2026-06-30 |
| [webapp edit-form (Mini App contact form)](apps/webapp/edit-form.md) | Technical twin of `ai/surfaces/qa-assistant/webapp/skills/webapp-edit-form/SKILL.md`. Source of truth: `webapp/` (frontend) + `call_bot/` (backend). The webapp has its OWN i18n system (`webapp/src/i18n.js`, `t(ru, uz)` + exported dictionaries) — fully independent from the bot's `libs.i18n._t`. UZ strings in the manager spec come VERBATIM from the JS. | 2026-07-31 |
