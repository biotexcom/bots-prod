# Development backlog

Pending work ONLY — completed phases live in `git log` (their design/plan files are deleted at Post-work; git log is the archive).
Row format: title · Status (`NEXT: <step> · hand-off: …`) · Design · Plan.

## Backlog

### call_bot
| Phase | Status | Design | Plan |
|---|---|---|---|
| 83 — SIP cause codes (FAIL/18, FAIL/31, FAIL/65) + retry card + auto-trash | scoped | `docs/development/plans/2026-05-05-phase-83-design.md` | — |

### potential
| Phase | Status | Design | Plan |
|---|---|---|---|

### ad_telegram (public lead capture — 3 phases, AD1→AD2→AD3)
| Phase | Status | Design | Plan |
|---|---|---|---|

### WhatsApp intake (Meta Cloud API — replaces old W2/W3; each phase its OWN design)
| Phase | Status | Design | Plan |
|---|---|---|---|
| WA1 — intake to обзвон: `apps/ad_whatsapp/` webhook + referral→program + Flows form (имя/возраст/узб.номер) + `IntakeService.submit` + `program_type` + `whatsapp_messages` log + 💬/🥚🤰 badge + edit-until-card-opened; reuse `ad_intake`/`phone`, extract validator/texts to `libs`; migration 018 | **DESIGN done → NEXT Plan** · hand-off `docs/development/handoff/whatsapp-intake.md` | `docs/development/plans/2026-07-01-whatsapp-intake-design.md` | — |
| WA2 — обзвон for WA leads: 🔁 one-shot next-day replay for ALL ad leads (mig 019 + `assign_priority_batch` v2) · list icons 📞/📞📣/📞💬🥚🤰/🔁 · daily 10:00 no-form scheduler (profile name as-is) · foreign «Написать» = collect-only query | **DESIGN done → NEXT Plan** (order: AFTER WA1 Plan→Execute — hybrid) · hand-off `docs/development/handoff/wa2-obzvon.md` | `docs/development/plans/2026-07-02-wa2-obzvon-design.md` | — |
| WA-chat — human WhatsApp via Telegram bridge (manager writes; foreign outreach; green-on-sent) | roadmap (own design later) | — | — |
| WA3 — LLM concierge (Sonnet 5); precond prod ≥16GB (AWS→Hetzner migration) | roadmap (own design later) | — | — |
| WA4 — Meta Ads Conversions API (`ctwa_clid`) — cheaper ads + audiences | roadmap (own design later) | — | — |
| identity-layer — `person`/`person_identifiers` unify contacts+trash by phone/wa_id (separate future project) | roadmap (own design later) | — | — |

### qa (assistant MCP tools platform — umbrella concept: `docs/development/plans/2026-06-11-assistant-mcp-platform-design.md`; per-phase design at each Design step; order after MCP1 = owner's choice)
| Phase | Status | Design | Plan |
|---|---|---|---|
| MCP2 — Обзвон report (`report_obzvon` + 📊 menu entry; needs its own report spec first) | concept | umbrella §Phase 2 | — |
| MCP3 — Training: PDF guidebook (flow map + per-screen pages, RU/UZ, rebuilt on deploy) + live demo cards (`show_demo_card`, `demo:` namespace, production renderers) | concept | umbrella §Phase 3 | — |
| MCP4 — Owner logs: `query_logs` owner-ONLY tool + code→human dictionary from logging-events + "All strings" (drift-locked) + forbidden-list in owner prompt + log retention | concept | umbrella §Phase 4 | — |
| MCP5 — Advisor rules (deterministic next-step rules over the fold, collected from owner) + dynamic ❓-tab badge (`❓ Помощник · 2🟠 1🟡`) | concept | umbrella §Phase 5 | — |
| MCP6 — Advisor quality (Claude critique of notes/sequences, BATCHED nightly — Agent SDK budget guard) | concept | umbrella §Phase 6 | — |

### infra
| Phase | Status | Design | Plan |
|---|---|---|---|
| CH-migration + VPN — переезд прода AWS→Швейцария (Infomaniak/Exoscale, FADP; шифрование диска+бэкапов) + отдельный VPN-узел для менеджеров в Узбекистане (**AmneziaWG** — обход узбекского DPI; владелец выбрал CH). Защита менеджеров от деанонимизации + ПДн от слива. Related (НЕ в фазе): узбекский DID/masking, ревизия ПДн-логов. | **Design DONE 2026-07-03 · Plan NEXT (когда владелец запустит)** · hand-off `docs/development/handoff/infra-ch-migration-vpn.md` | `docs/development/plans/2026-07-03-infra-ch-migration-vpn-design.md` | — |
| SELFOPT-bootstrap — night code-health watchman (**decided 2026-07-04: built FIRST, before Axis A** — design §15): engine (`/root/optimizer` conductor → worktree worker → deterministic gates ruff+mypy+pytest → branch `selfopt/*` + morning Telegram summary; systemd timer + interlocks: owner switch · recent-push guard · budget stop; run journal + night hand-offs; transcripts archived; ledgers/harden-skill + adversarial refuter + sampled inspector) + slice catalog (typing ratchet FIRST → domain types → dead code/standardization → DRY→`libs/` via `/prove-pure-move` only when `master==main` → LLM-readability/arch = proposal-only → perf static now, measured after timings) + component-catalog skill. NO Langfuse/judge — deterministic gates only. **First unattended workload = Saturday auto-retro** (read-mostly `/process-retro` run: timer→headless→refuter-verified proposals report→Telegram; applying stays human — §15.8) | concept (Design when owner starts it) | `docs/development/plans/2026-06-26-selfopt-design.md` §15 | — |
| SELFOPT Axis A — normalizer-brain optimization (timings → Langfuse → DeepEval/Opus judge → reflective rewrite/GEPA; design §3/§11), human PROD gate; Axis C + Splink stay parked §6 | concept — SECOND, after bootstrap proven; build AFTER conduit is live | `docs/development/plans/2026-06-26-selfopt-design.md` | — |
| owner-bridge — FOUNDATION: owner decision-dialog over Telegram. Any autonomous surface opens a DECISION REQUEST to the owner (context + question + per-item options) → live dialog in the owner's Telegram chat (a real Claude session behind it) → approved actions executed by that session, outcome recorded. **First consumer = Saturday retro:** after the unattended run, a review session rises, sends the conclusion to Telegram, the owner approves/rejects per item IN CHAT, the session applies immediately (replaces file-review mornings; supersedes the plain RETRO_TG_CHAT_ID notify). Future consumers: potential-brain escalation («no understanding reached with the manager — advance the girl?» + context), night watchman morning summaries, doctor-conveyor gates, call-eval weekly arbitration digest (canon-of-program contradictions — see call-eval basis §3(б)). Design forks to close: reuse qa-assistant Claude-surface machinery vs new bridge; LAB dev-bot (retro, repo-write) vs prod bot (brain escalations, no repo) — shared `libs/`, two deployments; structured per-item decisions vs free chat (likely both); owner-id-only access; request lifecycle/timeout when owner is silent. Related prior art: SELFOPT design §3.5 (Telegram review cards, «two doors into one store») — this GENERALIZES it. | **NEW — NEXT: Design (owner wants next session)** | — | — |

### medtrack (medical conduit — RE-DESIGNED foundation-first 2026-07-02). SEPARATE projects `lab/` + `doctor/` (NEW) + `potential/` manager wiring; common machinery in `libs/`, no cross-project imports.
**Foundation = `docs/development/plans/2026-07-02-conduit-0-foundation-design.md` (Конвейер-0)** — the SOLE source of truth for cross-cutting (мозг-дирижёр, MCP-vs-code, Gemini vision, data model, capture, validation, build-map). The old `2026-06-18-lab-system-unified-design.md` + `2026-06-25-…-reuse-plan-archive.md` are now ARCHIVE/reference — consult ONLY for detailed screen/flow behaviour (D1–D8, §13) until each phase replaces its slice. Every phase runs its OWN Design→Plan→Execute→Post-work referencing the foundation.

| Phase | Status | Design | Plan |
|---|---|---|---|
| Конвейер-0 · Фундамент (cross-cutting: brains/дирижёр, MCP-vs-code split, Gemini vision, data model, total capture, validation, folder/scaling, build-map) | DESIGN done — no own Plan/Execute (foundation is BUILT inside the phases per its §17 build-map) | `docs/development/plans/2026-07-02-conduit-0-foundation-design.md` | — |
| harvest-скрипт (MTProto: выгрузка оценённых анализов + живой переписки из TG-группы → golden-set + слабые места) | **DONE 2026-07-02** — 2000 msgs/1328 files/29 ГБ на LAB `others/harvest/data/` (НЕ git); скрипт `others/harvest/harvest.py`; roles размечены | foundation §16 | — |
| Конвейер-1-fix · остаток находок живой приёмки: **#2** арифметика дат паспорта — забрать у мозга в КОД (код считает по `business_today()` и отдаёт мозгу готовые факты `{expired, issue_in_future, age, date_order_ok}` в vision-пути; сравнение печать↔MRZ остаётся суждением мозга) · **#3** чистка мёртвой колонки `lab_partners.panel` — миграция DROP COLUMN + `LabConfig` + `lab_partners_repo` (owner 2026-07-06) · **#4** двухслойное «думание» — код дописывает think-hard строку на тяжёлых ходах (продюсер: ход с документом; задел для всех конвейеров, дизайн §4; owner 2026-07-06) · **#5** кнопка [📂 Mavzu]: 🟢 живой топик = цветная URL-кнопка прямо в топик (цвет url-кнопок подтверждён живой пробой), 🔵 нет топика = callback создаёт/пересоздаёт → перерисовка в 🟢 + тост «Mavzu ochildi»; временный «топик готов»-пост УДАЛИТЬ; 24ч-sweep дополнительно перерисовывает карточку (🟢→🔵); flood → тост «попробуйте через N сек» (RU/UZ шаблоны в `libs/templates`, переиспользуемые); throttle уже есть — не трогать (дизайн §5; owner 2026-07-06) · **#6** `TopicGroupGuard` мусорит в свежем топике: пропускать сообщения ботов + сервисные content_type (дизайн §6) · **#7** ретрай-ветка `TelegramErrorMiddleware`: BadRequest/Forbidden из повтора после RetryAfter не ловятся → ложный ERROR; накрыть теми же catch'ами (дизайн §7) · **#8** бутстрап лаб-группы кодом (топики 🧪+❓ с иконками, скрыть General, шапка доски — закрывает F-A2; закрепить топики = единственный ручной клик), название топика девушки `[⏳/✅/❌] Фамилия И.О. (Менеджер)`, иконка = программа 🤰/👶, 👶 заменяет 🥚 ВЕЗДЕ (потенциальные+отчёты+будущий врач) (дизайн §8; owner 2026-07-06) · **#9** userbot-доступы вариант А: Hydrogram на служебном номере рядом с прод-ботом, MCP-инструменты владельца (add_manager/add_lab_operator/sync_group_members/bootstrap_lab…), матрица прав (оператор=рядовой своей группы, trainee=зрители, чужих нет), новые API_ID/API_HASH под номер → .env.test по команде → прод, сессия=секрет в volume (дизайн §9; owner 2026-07-06; открытые: кик чужих сразу/доклад, счётчик n/m в названии) | **NEXT Plan** | `docs/development/plans/2026-07-05-producer-contact-id-fix-design.md` | — |
| Конвейер-2 · Врач (`apps/doctor/` NEW; 1st+2nd = one role-aware brain; verdicts, DIF/flight gates, donor routing) **+ `doctor_partners`/`nurses`/`doctor_nurse` (первый читатель партнёрских врач-таблиц — уехали сюда из 1б, Option B)** **+ REQUIRED design input (owner 2026-07-05, 1г plan C26): полный маршрут партнёрских сообщений БЕЗ девушки (общие вопросы: хранилище вне `candidate_events` (там `contact_id NOT NULL`) + маршрутизация ответа менеджеру/менеджерам + прочитанность) — строится ОДИН раз для врача И лаборатории; в 1г общий топик лаборатории deliver-only; escape hatch: если приёмка LAB покажет частые общие вопросы — вытащить отдельной малой фазой ДО врача** | scoped | foundation + unified §13 (§13.1/§13.8a) | — |
| Конвейер-3 · Лечение (treatment + purchase-control: money SELF/REIMBURSE/PREPAY, anti-fraud, closing gate, after-treatment) | scoped | foundation + unified §13.7 + `ai/common/rules/purchase-control.md` | — |
| Конвейер-4 · Другое (re-take / outside consult; §13.10.3 gaps finished at its Design) | concept | foundation + unified §13.10 | — |
| ИИ-вердикт (врач-копия) — ROADMAP: модель предлагает вердикт, врач подтверждает; backfill (эта+4 группы) → RAG/pgvector → shadow → assistive+петля коррекции; доверенные знания+мульти-серч (Gemini/GPT); НЕ дообучаем судью (топ-LLM > спец, Nature Med 2026) + аккуратный RAG + опция дообучить embedding/reranker на наших парах (§4а); precond = §9А-корпус набрался. Свой Design→Plan→Execute позже | roadmap | `docs/development/plans/2026-07-02-ai-verdict-design.md` | — |
| УЗ-перевод качество — ROADMAP (оптимизация ПОСЛЕ фаз конвейера): глоссарий RU↔UZ+few-shot+явный скрипт → back-translation QA → внешний Uzbek-MT как tool (Tilmoch/Yandex, PII-каветь) → мерить UzLiB; НЕ дообучаем фронтир (надстройка). Свой Design→Plan→Execute позже | roadmap | `docs/development/plans/2026-07-03-uz-translation-quality-design.md` | — |

**⚠️ Pre-big-bang-deploy — owner decision (from Конвейер-1 Post-works; §17 hold):**
- **[DECIDE BEFORE DEPLOY] WAITING_* stranded button** (1г Post-work `review-pr`, CONFIRMED real, transient). At the big-bang deploy a manager who already has an analyses *waiting* sub-card on screen and taps ✅Пришла/📅/❌/◀ gets DEAD SILENCE — the D5b-deleted `trkb:waiting_*` callback can't unpack (enum member gone) so neither a `TrackBSub` handler nor the `fls:`-only stale-flow catch-all matches; no «session expired» notice (violates logging.md §5). Self-heals on re-tap 🧪. Recommended fix: a GLOBAL last-resort unhandled-callback handler → «session expired» notice (also covers the other analyses-flow callbacks D5b deleted, same orphan class). Root cause + fix options in commit `7c8ff026`.
- All other 1г Post-work follow-ups are DONE (T1 vision-error enums · T3 `MatchKey` in models · S1–S3 DRY refactors · producer tool messages → English `ProducerMsg` · stale `-m vision` bank tests deleted — real vision testing is the live-acceptance session `others/conveyor1-live-acceptance.md` + the later GEMINI-EVAL golden-set on the harvest corpus). See git.

### call-eval (оценка звонков менеджеров — design basis owner-approved 2026-07-05: `docs/development/plans/2026-07-05-call-eval-design.md`; каждый этап = свой цикл, ссылается на basis)
| Phase | Status | Design | Plan |
|---|---|---|---|
| call-eval-0 · сбор записей — CALL_END → скачать `link` (ANSWER only) → GCS + строка БД (contact_id/manager/когорта: реклама vs recall); без LLM. Открытые вопросы basis §6: стерео-каналы (спросить Unitalk), retention/ПДн, срок жизни `link` | **NEXT: Design (когда владелец запустит; строить первым — корпус копится)** | basis §3 этап 0 + §5/§6 | — |
| call-eval-1 · «уши» — bake-off Scribe vs Gemini 3.1 Pro (vs Qwen3-ASR) на 10 реальных RU/UZ записях, судит носитель вслепую; победитель транскрибирует корпус; объективные метрики из таймингов | roadmap (после ~50 записей) | basis §3 этап 1 | — |
| call-eval-2 · недельный Claude-анализ — win/loss по когортам + канон программы через сводку-арбитраж владельцу (целевой транспорт = owner-bridge) | roadmap | basis §3 этап 2 + §4 | — |
| call-eval-3 · рубрика + калибровка — Claude предлагает карточку из данных; слепая сверка с владельцем на 20–30 звонках до согласия | roadmap | basis §3 этап 3 | — |
| call-eval-4 · живой скоринг — оценка после звонка + разбор менеджеру RU/UZ + недельная сводка; квартальный пересмотр рубрики на всём корпусе (версии рубрики) | roadmap | basis §3 этап 4 | — |
| call-eval-суфлёр · live-подсказки менеджеру через Unitalk «суфлирование» (функция подтверждена 2026-07-05) | roadmap (после устоявшейся рубрики) | basis §7 + voice-agent basis §6.1 | — |
| voice-agent · узбекско-русский голосовой ИИ-менеджер — каскад LiveKit + Azure Speech (uz-UZ/ru-RU real-time + голоса Madina/Sardor, регион CH) / Aisha AI (Ташкент) + Gemini Flash; лестница суфлёр → узкие звонки → полный звонок; **российские платформы исключены (владелец 2026-07-05)**; пререквизит = call-eval 0–3 (корпус/уши/канон/рубрика) | roadmap-basis owner-approved 2026-07-05 (Design запуска — когда пререквизиты созреют и владелец скажет; первые 3 теста basis §7 дешёвые, можно раньше) | `docs/development/plans/2026-07-05-voice-agent-design.md` | — |

### cost-tracking (отдельная фаза — 100% внешних трат в нашей БД; НЕ часть конвейера)
| Phase | Status | Design | Plan |
|---|---|---|---|
| cost-tracking (правило CLAUDE.md 1–2 строки + скилл `cost-tracking`; `cloud_cost_monthly` таблица; GCP Billing→BigQuery export → месячный APScheduler-job → сводка владельцу в Telegram; `llm_usage` per-call строится в конвейер-1а). Свой цикл, когда владелец скажет; hand-off `docs/development/handoff/cost-tracking.md` | **Design DONE 2026-07-03 · Plan NEXT (когда владелец запустит)** | `docs/development/plans/2026-07-03-cost-tracking-design.md` | — |
