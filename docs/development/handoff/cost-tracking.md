# Hand-off — cost-tracking (100% внешних трат в нашей БД)

**Backlog row:** `docs/development/backlog.md` → «### cost-tracking».
**Design:** `docs/development/plans/2026-07-03-cost-tracking-design.md` (READ FIRST — полный спец).
**Plan:** — не написан.

> Заложено 2026-07-03 по ходу конвейер-1а сессии (owner-directed). ОТДЕЛЬНАЯ фаза, НЕ часть конвейера,
> НЕ блокирует и НЕ вытесняет конвейер-1а Plan. Запускается своим циклом, когда владелец скажет.

## Checklist
- [x] Design · commit (эта сессия)
- [ ] Plan · —
- [ ] Execute · —
- [ ] Post-work · —

## WHAT
Владелец не хочет заходить в консоли провайдеров. Нужно: 100% трат на ВСЕ платные сторонние сервисы
(Claude, Gemini/Vertex, GCS, Unitalk, будущие API) в нашей Postgres + сводка в Telegram.

## LOCKED decisions
- Два слоя, оба в Postgres: (a) **`llm_usage`** per-call (строится в конвейер-1а — НЕ дублировать);
  (b) **`cloud_cost_monthly`** — месячный pull инфра-трат.
- Инфра-траты тянем через **GCP Billing → BigQuery export** (не Billing-API — тот не даёт факт-затраты),
  месячным **APScheduler-job** → строка в БД → сводка владельцу в Telegram.
- **CLAUDE.md — только 1–2 строки** (инвариант + ссылка на скилл); вся детализация — в скилле
  `.claude/skills/cost-tracking/SKILL.md`. Оба owner-governed → точный текст утверждает владелец в Execute.
- dev/prod раздельно (разные БД); ad-hoc dev-скрипты в БД не идут (но в GCP Billing они есть — один проект).

## SCOPE (Plan)
Прочитать дизайн целиком. Проработать: schema `cloud_cost_monthly` + миграция (namespace `conduit`);
BigQuery-ридер (`google-cloud-bigquery`, sync→`to_thread`) + точный запрос по `invoice.month`; APScheduler
cron (2-е число месяца, Ташкент); формат Telegram-сводки; где живёт `libs/cost/` vs `libs/llm/usage.py`;
точный текст CLAUDE.md-строки + скилла (черновик в дизайне §2).

## READ-FIRST
1. `docs/development/plans/2026-07-03-cost-tracking-design.md` (весь).
2. `.claude/rules/logging.md` (Claude budget-раздел) + существующий `docs/development/gemini-costs.csv`
   (ledger Gemini-ревьюера — паттерн учёта) + `libs/scheduler/` (APScheduler).
3. context7 FULL sweep: `google-cloud-bigquery` (query + billing-export schema) — не по памяти.

## GOTCHAS
- BigQuery-export данные за месяц дозаполняются ~сутки → job на 2-е число, НЕ 1-е.
- Job-ошибка → error-топик (не молча); UPSERT идемпотентен (ре-ран добирает).
- `google-cloud-bigquery` СИНХРОННЫЙ → `asyncio.to_thread` (как `google-cloud-storage`).
- CLAUDE.md/скилл — owner-governed: НЕ писать без явного ок владельца на текст (CLAUDE.md «owner-governed»).

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-03-cost-tracking-plan.md`. Запускать, когда
владелец скажет (не приоритетнее конвейер-1а Plan).

## OUT of scope
Реалтайм-траты (Budget Pub/Sub); dev/prod-лейбл-сплит Billing; дашборд; авто-оптимизация. `llm_usage` —
строится в конвейер-1а.

## NOT DONE / residual (mandatory)
- Design only — Plan / Execute / Post-work NOT started; phase PARKED until the owner triggers it
  (does not block conveyor-1). Nothing built: no migration, no code, no scheduler.
- Depends on `llm_usage` (built in conveyor-1a, NOT here) — the per-call layer must exist before
  Execute; verify it shipped before Plan.
- CLAUDE.md budget line + `.claude/skills/cost-tracking/SKILL.md` text are owner-governed → deferred
  to Execute with the owner's exact wording (not drafted here).
- This hand-off is Russian while dev artifacts are English-only (accumulator 📌 «Russian hand-offs»,
  seen:1) — translate on the next touch.
