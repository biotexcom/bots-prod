# Cost-tracking — 100% внешних трат в нашей БД — design

> Дата: 2026-07-03 · Статус: DESIGN (заложен по ходу конвейер-1а сессии, owner-directed) ·
> Отдельная фаза, НЕ часть конвейера, свой цикл Design→Plan→Execute→Post-work.
> owner-governed правки (`CLAUDE.md` + новый скилл) пишутся в Execute ЭТОЙ фазы по этому дизайну,
> с финальным ок владельца на точный текст (никогда не самовольно).

## 1. Проблема
**Контекст.** Владелец НЕ хочет заходить в консоли провайдеров смотреть траты. Нужно: **100% расходов на
ВСЕ платные сторонние сервисы** (Claude, Gemini/Vertex, Google Cloud Storage, Unitalk, любой будущий API)
осели в НАШЕЙ базе и приходили сводкой в Telegram. Провайдерская консоль = резерв, НЕ источник правды.

**Decision drivers.** 100%-охват · всё в Postgres · владелец видит из БД/Telegram без консоли ·
dev/prod-раздельно (разные БД) · мои ad-hoc скрипты НЕ пачкают прод · DRY (переиспользуем `llm_usage`,
APScheduler, error-топик).

**Success.** (1) Любой платный вызов, что делает БОТ, → строка в БД в момент вызова. (2) Инфра-траты, что
биллит провайдер (хранилище GCS, суммарный Vertex), — раз в месяц тянутся в БД + сводка владельцу. (3)
Новый платный сервис нельзя добавить без проводки учёта в том же изменении (правило + скилл enforce).

**Out of scope.** Реалтайм-дашборд; разбиение Billing по dev/prod-лейблам (опция); авто-оптимизация трат.

## 2. Решение — два слоя, оба в Postgres
1. **Per-call (МЫ делаем вызов):** уже строится в конвейер-1а — таблица **`llm_usage`** (provider, surface,
   contact_id, tokens, cost, purpose), пишется живьём на каждый вызов Claude/Gemini. Эта фаза её НЕ
   переделывает — только опирается.
2. **Provider-billed (нет видимости по-вызову):** хранилище GCS (ГБ×мес), egress, суммарный Vertex →
   **включаем GCP Billing export в BigQuery** (Google льёт детальные строки затрат) → **месячный
   APScheduler-job** суммирует прошлый месяц по сервисам → строка в новой таблице **`cloud_cost_monthly`**
   → **сводка в Telegram-топик владельца** («Июль: Storage $2.1, Vertex $6.4, итого $8.5»).

**Почему BigQuery-export, не Billing-API:** актуальную ФАКТИЧЕСКУЮ стоимость GCP отдаёт программно именно
через BigQuery-export (Billing REST даёт прайс/бюджеты, не факт-затраты). Экспорт бесплатен, запрос
копеечный (< 1 ТБ/мес free). [ПОДТВЕРДИТЬ в Plan через context7/доки — не по памяти.]

**Правило + скилл (owner-governed, тонко в CLAUDE.md):**
- **`CLAUDE.md`** — новый раздел, 1–2 строки: инвариант «100% трат всех платных сервисов → в нашу БД,
  не консоль; как — `/cost-tracking` скилл».
- **`.claude/skills/cost-tracking/SKILL.md`** — детально: инвариант, два слоя, per-provider механизм,
  чек-лист нового платного сервиса, где что лежит. Грузится по надобности (когда трогаешь платный сервис).

## 3. Изменения — обзор
| № | Что | Файлы |
|---|---|---|
| 1 | `CLAUDE.md` — раздел «Cost tracking» (1–2 строки, ссылка на скилл) | `CLAUDE.md` (owner-governed) |
| 2 | Скилл `cost-tracking` (детали + чек-лист) | `.claude/skills/cost-tracking/SKILL.md` (owner-governed) |
| 3 | Таблица `cloud_cost_monthly` + модель + репо | `db/migrations/conduit/*.sql`; `libs/llm/usage.py` или `libs/cost/` |
| 4 | BigQuery-ридер трат (`google-cloud-bigquery`, sync→`to_thread`) | `libs/cost/bigquery.py` (new) |
| 5 | Месячный APScheduler-job (сумма прошлого месяца → `cloud_cost_monthly` → Telegram владельцу) | `libs/scheduler/scheduled_jobs.py` (+ job) |
| 6 | Конфиг: BQ dataset/table id экспорта, топик владельца; deps `google-cloud-bigquery` | `libs/core/config.py`; `pyproject.toml`; `.env` |
| 7 | Знание-синк: спец нового сервиса (если нужен) | — |

## 4. Детали (кратко — доработать в Plan)
- **`cloud_cost_monthly(id, month date, service text, project text, cost_usd numeric, created_at)`** —
  UPSERT по `(month, service, project)` (идемпотентный ре-ран job'а). Namespace `conduit`.
- **Job:** APScheduler cron «2-е число месяца 06:00 Ташкент» → BQ-запрос
  `SELECT service.description, SUM(cost) FROM <export_table> WHERE invoice.month = <прошлый> GROUP BY 1` →
  UPSERT строк → собрать сводку → `deliver_to_topic`/бот шлёт владельцу. Ошибка → error-топик (не молча).
- **dev/prod:** job на проде пишет в прод-БД; dev — в dev-БД (как всё). Мои ad-hoc скрипты в БД не идут
  (вне бота) — но в GCP Billing-export они ЕСТЬ (один проект) → месячная сумма их включит; это ОК
  (реальные деньги проекта), при желании отфильтровать по лейблам — опция Plan.
- **owner-setup (Execute-предусловие):** включить GCP **Billing → BigQuery export** (один тумблер в
  консоли; разово) + указать dataset/table в `.env`.

## 5. Grill (кратко)
- **BQ-экспорт запаздывает (данные за месяц дозаполняются ~сутки).** → job на 2-е число, не 1-е.
- **Job упал молча → владелец думает «трат нет».** → ошибка в error-топик + следующий месяц покрывает
  (UPSERT идемпотентен, ре-ран добирает).
- **Мои тесты раздувают Billing-сумму.** → это реальные деньги проекта, честно показать; фильтр по
  лейблам — опция, не обязательна.

## 6. Self-review
Заложено компактно по ходу конвейер-сессии (owner-directed). Открытые пункты на Plan: точный BQ-export
API + schema таблицы экспорта (context7); имя namespace/файла миграции; где живёт `libs/cost/` vs
`libs/llm/usage.py`; формат Telegram-сводки. Правило/скилл — точный текст утверждает владелец в Execute.

## 7. Out of scope
Реалтайм-траты (Budget Pub/Sub) · dev/prod-лейбл-сплит Billing · дашборд · авто-оптимизация. `llm_usage`
(per-call LLM) — строится в конвейер-1а, тут не дублируется.
