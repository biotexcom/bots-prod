# Hand-off — selfheal (ф1 Core)

**Backlog row:** `docs/development/backlog.md` → «### selfheal» (bottom section) → "selfheal-ф1 — Core".
**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (the full spec: §§1–8, D1–D30, build inventory §3).
**Plan:** `docs/development/plans/2026-07-21-selfheal-f1-plan.md` (READ FIRST at Execute — self-contained: 15 tasks, full DDL/code/contracts).

## Checklist
- [x] Design · commit `b21e4bcd`
- [x] Plan · commit `f74429ee`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
selfheal-ф1 "Core" — the first construction phase of the instruction-estate self-repair machine: the `selfheal` Postgres DB (6 tables + estate seed + K-remainder/П repair-queue seed + metrics backfill from old session records) · rules `selfheal.md` + `agent-models.md` · the 3-line CLAUDE.md order block · ONE owner-click hook batch (session-start numbers line, hand-off self-review gate, compaction pair + gitignore guard, ConfigChange watchman, worktree-exemption removal) · sanitization + secret/PII redaction at the DB-write choke point.

## LOCKED decisions
- **Owner 2026-07-21: retro proposals П2–П15 are UNPARKED.** The plan seeds them as `repairs` rows: П2–П12 ACTIVE (`status=open`), П13/П14/П15 `status=waiting` with `meta.covered_by` (covered by construction — ф2 harden reform / D24 goal function). Total seed = 28 rows (14 K-remainder + 14 П), split open=22 / proposal=3 / waiting=3.
- ONE design serves all nine phases; no further designs (D30). ф1–ф5 by hand; ф6–ф9 autonomous. Machine runs ONLY after ALL construction + 2-Saturday trial to `selfheal/trial` (D27.2).
- Everything data-shaped lives in the DB; files only for instructions (D19). No Telegram delivery (D29 rejected list). Doors map D18 + circuit breaker D27.1 + frozen limits D22. Verifier independence D29-C3. Advisor policy D26 (Sonnet+Opus-advisor → Fable-main).
- Naming `selfheal` everywhere. Out of scope forever: night CODE runs, live-run auto-acceptance, prod-brain repairs, Telegram (D30).
- **Plan-stage locks (2026-07-21):** selfheal migrations NEVER join `db/migrate.py::MIGRATION_NAMESPACES` (own runner in `tooling/selfheal/db/`); D25 column-name deviations `repair_class`/`triggered_by`/`recorded_at`/`happened_at` (PG keyword safety); artifact LEASE index deferred to ф3 (multiple open findings per artifact are legitimate — П2/П4/П5/П12/П15 all target dev-plan); `state.doors` seeds `closed` reason "construction" (D27.2); sha manifest covers TRACKED files only (settings.json + settings.local.json + hooks/*.sh — all tracked, probed); worktree exemption removed ENTIRELY (machine-only carve-out is mechanically impossible); packages/CLI/memory registry rows deferred to ф4, specs rows to ф8 (design §3-H).

## SCOPE of next step (Execute)
Run the plan's Tasks 1–15 in order: T1 schema+runner (+timezone.md UTC row, applied-sync) → T2 sanitize → T3 store → T4 estate seed → T5 repairs seed → T6 miner → **T7 live provisioning EARLY (createdb selfheal + seeds + backfill — 30-day record window, oldest record 2026-06-27)** → T8/T9/T10 guards → T11–T13 hook-batch + rule-text staging in `docs/development/plans/selfheal-f1-batch/` → T14 OWNER CLICK (install) → T15 close. All file paths, DDL, code, batteries, and expected outputs are in the plan.

## READ-FIRST
1. The PLAN in full — it is the executor's contract; the design only for the D-blocks the plan cites (D25, D29, D28, D3, D26).
2. `others/audit/2026-07-18-estate.md` + `others/audit/rule-guards-report.md` (MAIN checkout `/root/clinic-bot/others/audit/` — not in this worktree) — the crib for T4 overrides + T5 red_evidence transcription.
3. `docs/development/retro-reports/2026-07-18.md` §§2–15 — verbatim source for the П rows' red_evidence (file dies at ф4; rows must be self-contained).
4. `/root/clinic-bot/others/hooks-proposal/*.sh` (main checkout) — the compaction drafts T11 rewrites (stale paths + keep-10 → per-session keep-3, `docs/compact-snapshots/`).

## GOTCHAS
- **OWNER DECISION 2026-07-21: the whole ф1 runs ON THIS WORKTREE BRANCH (`worktree-selfopt-bootstrap-design`); merge into master ONCE at ф1 Post-work** — expect one small conflict on `docs/development/ledger.md` (take THIS branch's side); Execute sessions start here: `cd /root/clinic-bot/.claude/worktrees/selfopt-bootstrap-design && claude`.
- `require-selfverify.sh` bypass guard: stage (`git add`) and commit in SEPARATE Bash calls whenever a plan doc is dirty.
- The worktree write-gate exemption (`require-harden-marker.sh:19`) is STILL LIVE during Execute — the T1 timezone.md applied-sync edit passes without a marker; T14's own diff removes that exemption at install.
- T7 live DB: `createdb selfheal`; on permission denied → `sudo -u postgres createdb -O root selfheal`. Rollback = `dropdb selfheal` (derived, reseedable).
- Owner-governed writes happen ONLY at T14 after the explicit «ставь»: create `others/harden/marker.md` WITH a `docs-fetch:` line (hook `require-harden-marker.sh:24` requires it), run `install.sh`, regenerate `.claude/approved-config.sha256`, remove the marker. If the owner defers the click, the phase still closes with the batch staged (plan T14 Step 1).
- T12 battery scenario 2 (live numbers line) runs POST-install only; expected line: `selfheal: doors=closed open=22 unreviewed-fixed=0`.
- **Self-inflicted gate after T14:** every hand-off commit from the install moment on — including THIS phase's own T15 close — needs a non-empty `## Self-review` section (dev-ledger-gate extension), or the commit blocks. Add the section when updating this file at Execute close.
- Reputation re-read 2026-07-21 (post-Plan, amendment `<this commit>`): added battery scenario 3b (bash-vs-Python sha cross-pin on the real repo, catches concat divergence pre-click) + the T14 self-review-gate note + the worktree `.env` redaction-scope limit in T2.
- New drift-locks MUST walk via `tests/boundary_helpers.iter_repo_files` (the П1 meta-drift-lock REDs raw `rglob` in tests).
- Test-DB isolation: selfheal tests use throwaway `selfheal_test_*` DBs on :5433 (`DATABASE_TEST_ADMIN_URL`); container up via `docker compose -f deployment/dev/compose.test.yaml up -d` (normally already running).
- The interim retro timer (`optimizer/`, `process-retro.timer`) KEEPS RUNNING — absorbed at ф4, do not touch.
- The design gate on plan docs demands the `## Self-verify` block + 8 keywords — already satisfied; do not strip it when amending the plan.
- ConfigChange hook verified real (matchers `project_settings`/`local_settings`, exit 2 blocks); `cleanupPeriodDays` default 30 — hence T7 ordered before the staging half.

## NOT DONE / residual (mandatory)
- Nothing executed yet — Plan produced only the plan doc + ledger (`f74429ee`); no code, no DB, no staging exists.
- The owner click (T14) is a live checkpoint inside Execute — not pre-arranged; the Execute session must present the batch README and WAIT.
- Deliberate deferrals recorded in the plan: package/CLI/memory registry rows → ф4; docs/system specs rows → ф8; named-PII redaction (only phones + secrets at ф1, module docstring states the limit); watchman scope = project+local settings matchers only.
- ф3 advisor probes (design D26) untouched, as designed.
- Memory index refresh for this phase's final design state: still pending (design-session residual) — do it at a session end-of-memory pass.
- process-observations.md lines appended this session: 0 (stated honestly — the one contradiction found, python-testing-strategies vs repo config, is already journaled in the estate audit §1 and seeded as ф6-era work).

## NEXT
Execute — invoke `dev-execute` → run `docs/development/plans/2026-07-21-selfheal-f1-plan.md` Tasks 1–15.

## OUT of scope
ф2+ material: harden reform, rules-gate, per-repair write gate, `tooling/selfheal/` conductor/limits/leases/decoys, Saturday works, file-accumulator deaths, CLAUDE.md full rewrite, anything autonomous. Prod brains, night code runs, Telegram — out of the whole design (D30).
