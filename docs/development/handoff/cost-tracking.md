# Hand-off — cost-tracking (100% of external spend in our DB)

**Backlog row:** `docs/development/backlog.md` → «### cost-tracking».
**Design:** `docs/development/plans/2026-07-03-cost-tracking-design.md` (READ FIRST — the full spec).
**Plan:** — not written yet.

> Seeded 2026-07-03 during the conveyor-1a session (owner-directed). A SEPARATE phase, NOT part of
> the conveyor, does NOT block and does NOT displace the conveyor-1a Plan. Runs as its own cycle
> when the owner says so.

## Checklist
- [x] Design · commit (that session)
- [ ] Plan · —
- [ ] Execute · —
- [ ] Post-work · —

## WHAT
The owner does not want to log into provider consoles. Needed: 100% of spend on ALL paid
third-party services (Claude, Gemini/Vertex, GCS, Unitalk, future APIs) in our Postgres +
a Telegram summary.

## LOCKED decisions
- Two layers, both in Postgres: (a) **`llm_usage`** per-call (built in conveyor-1a — do NOT
  duplicate); (b) **`cloud_cost_monthly`** — a monthly pull of infra spend.
- Infra spend comes via **GCP Billing → BigQuery export** (NOT the Billing API — it does not give
  actual costs), a monthly **APScheduler job** → row in the DB → Telegram summary to the owner.
- **CLAUDE.md — 1–2 lines only** (the invariant + a pointer to the skill); all detail lives in the
  `.claude/skills/cost-tracking/SKILL.md` skill. Both are owner-governed → the owner approves the
  exact text at Execute.
- dev/prod separate (different DBs); ad-hoc dev scripts do not go into the DB (but they DO appear
  in GCP Billing — one project).

## SCOPE (Plan)
Read the design in full. Work out: the `cloud_cost_monthly` schema + migration (namespace
`conduit`); the BigQuery reader (`google-cloud-bigquery`, sync→`to_thread`) + the exact query by
`invoice.month`; the APScheduler cron (2nd of the month, Tashkent); the Telegram summary format;
where `libs/cost/` lives vs `libs/llm/usage.py`; the exact CLAUDE.md line + skill text (draft in
design §2).

## READ-FIRST
1. `docs/development/plans/2026-07-03-cost-tracking-design.md` (all of it).
2. `.claude/rules/logging.md` (the Claude-budget section) + `libs/scheduler/` (APScheduler).
3. context7 FULL sweep: `google-cloud-bigquery` (query + billing-export schema) — not from memory.

## GOTCHAS
- BigQuery-export data for a month keeps back-filling for ~a day → job on the 2nd, NOT the 1st.
- Job failure → error topic (never silent); UPSERT is idempotent (a re-run catches up).
- `google-cloud-bigquery` is SYNCHRONOUS → `asyncio.to_thread` (same as `google-cloud-storage`).
- CLAUDE.md/skill are owner-governed: do NOT write them without the owner's explicit OK on the
  text (CLAUDE.md «owner-governed»).

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-03-cost-tracking-plan.md`. Start when
the owner says so (not higher-priority than the conveyor-1a Plan).

## OUT of scope
Realtime spend (Budget Pub/Sub); dev/prod label split in Billing; a dashboard; auto-optimization.
`llm_usage` — built in conveyor-1a.

## NOT DONE / residual (mandatory)
- Design only — Plan / Execute / Post-work NOT started; phase PARKED until the owner triggers it
  (does not block conveyor-1). Nothing built: no migration, no code, no scheduler.
- Depends on `llm_usage` (built in conveyor-1a, NOT here) — the per-call layer must exist before
  Execute; verify it shipped before Plan.
- CLAUDE.md budget line + `.claude/skills/cost-tracking/SKILL.md` text are owner-governed → deferred
  to Execute with the owner's exact wording (not drafted here).
