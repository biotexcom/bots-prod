# Hand-off — restructure-finalize (deploy-readiness + test speedup)

**Backlog row:** `docs/development/backlog.md` → §infra → "REPO-ARCH: restructure-finalize".
**Design:** `docs/development/plans/2026-06-30-restructure-finalize-design.md` (full spec: §3 17-item overview, §4 detail, §5 pre-mortem, §4.16 deploy gate).
**Plan:** `docs/development/plans/2026-06-30-restructure-finalize.md` (executed; every Execute divergence recorded inline in the matching Task/Step + `## Self-verify`).
**Ledger:** `docs/development/ledger.md` (Execute step §1–§7 evidence).

## Checklist
- [x] Design · commit `3e239eb9`
- [x] Plan · commit `e6a905d5`
- [x] Execute · commits `0c73ef6b` (T1) · `98322838` (T2 atomic keystone) · `c9b5d1dd` (T4) · `e2d2d09f` (T6) · `93966e2a` (T8) · plan-note commits `7584b486`/inline; T3+T7 verification-only
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
LAST phase of the 5-step repo restructure. **W1** — every xdist worker gets its own Postgres
cloned from a per-session migrated template on a disposable tmpfs container (`:5433`), all 75
`xdist_group` markers deleted, `--dist worksteal`, `TRUNCATE … RESTART IDENTITY CASCADE` cleanup
→ suite 32.5 s → **~15 s**, race-free. **W2** — deploy-readiness for the refactor delta (`others/`
parking lot, Hypothesis-DB redirect, ignore files, `BASE_DIR`, packaging + Dockerfile verify,
cleanup runbook) + owner-authorized test-DB rule block. **No bot behaviour change. No deploy.**

## LOCKED decisions (never re-litigate)
- **Container = `deployment/dev/compose.test.yaml`** (postgres:17, tmpfs, durability-off,
  `max_connections=300`, `:5433`). Already UP on this LAB (`up -d`, `restart: unless-stopped`).
  NOT the native systemd PG (still serves `bots_dev`).
- **Isolation = template-clone + TRUNCATE** (not rollback-per-test — the bot uses its own Dishka
  pool). Per-worker DBs `bots_test_<gwN>`; `-n0` → `bots_test`; template `bots_test_template`
  persists (rebuilt once per session, advisory-lock-gated).
- **`asyncio_default_fixture_loop_scope` STAYS `"function"`** — design §4.5's flip to `"session"`
  was REVERTED at Execute (it breaks 40 function-loop mock fixtures → real Telegram API timeouts).
  The DB fixtures declare `loop_scope="session"` EXPLICITLY, so no global flip is needed. **Do NOT
  re-flip.** (Plan Task 2 Step 5 + design §4.5 carry the full rationale + evidence.)
- **`.env.test` is gitignored** — the `:5433` `DATABASE_TEST_URL`/`DATABASE_TEST_ADMIN_URL` wiring
  is LOCAL only (edited on disk, never committed). A fresh clone must re-add those two lines.
- **Only 2 owner-governed files edited (authorized):** `dev-setup.md` + `testing.md` pointer (T8).

## SCOPE of next step — Post-work
Run `dev-post-work` — the strict sequential quality gate on the phase diff `a593e3ac..HEAD`
(6 Execute commits above + the ledger/hand-off finish commit): `/lint` → conditional gates
(`/db-audit` N/A: no SQL/repo change; `/mock-sync` N/A: no bot.* / update-type; `/e2e` N/A:
no bot flow; `/perf` N/A) → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` →
final verify → `/commit` → **close the phase** (this IS the restructure chain's LAST phase →
delete plan + hand-off + backlog row **and the design** per lifecycle; run the orphan sweep).

## READ-FIRST (Post-work session)
1. `docs/development/ledger.md` — what Execute did + every divergence (loop_scope, BASE_DIR-early,
   mypy-baseline, Hypothesis home-dir, `.env.test`-gitignored).
2. The plan's Task 2 Step 5 + Task 7 Step 2 notes — the two design divergences, with evidence.
3. `.claude/rules/process.md` §orphan-sweep + `dev-post-work` — the close-out lifecycle.

## GOTCHAS (incl. what Execute discovered)
- **Container MUST be up** for ANY DB test — `docker compose -f deployment/dev/compose.test.yaml
  up -d` (already up here). If down, DB tests `pytest.skip` with a clear message (never a real red).
- **3 `owner_report` fails are PRE-EXISTING** (`tests/apps/qa/scenarios/test_owner_report_e2e.py`,
  fail at `-n0` in ~2 s — proven identical pre-phase). Do NOT fix, do NOT let them mask a new red.
  Suite baseline this phase = **5393 passed, 3 failed, 1 xfailed, ~15 s** at `-n auto`.
- **Whole-repo `mypy .` is NOT clean at baseline** — 45 errors in 4 UNTOUCHED test files
  (`test_lab_intake_service.py`, `test_slotting.py`, `test_claude_pools_di.py`, `test_config.py`);
  IDENTICAL 45 at pre-phase `a593e3ac` (verified via scratch worktree). `/lint` runs mypy on
  CHANGED files (all clean) — don't be alarmed by `mypy .`, and don't try to "fix" the 45 (out of
  scope; owner proposal below).
- **loop_scope stays `"function"`** (see LOCKED) — a re-flip re-breaks 40 tests.
- **`worksteal` ignores groups** — that's the point; there are zero groups now
  (`grep -rn xdist_group tests/` → 0; `grep -rn 'pytestmark = \[\s*\]' tests/` → 0).
- **pip-audit (in `/audit`) will flag CVEs in pre-existing CORE deps** (aiohttp/idna/pydantic-
  settings/pygments/pytest/python-dotenv/starlette) — NONE introduced by this phase. The owner
  already seeded a **SEC-DEPS** backlog phase for the bump (commit `64cf8118`) → not this phase.
- **`a593e3ac` did Task 5 early** (dropped `BASE_DIR`, all uses on `REPO_ROOT`) — it's the correct
  phase-start baseline for diffs (`git diff a593e3ac..HEAD`).

## ⚠️ Owner — proposals (PROPOSE only; never self-applied)
1. **`.claude/rules/testing.md` §1 is now STALE** (owner-governed → I only added the authorized
   pointer, did NOT touch the stale text): it still says `addopts = "-n auto --dist loadgroup"`
   (now `worksteal`) and **"DB tests: `pytestmark = pytest.mark.xdist_group("call_bot_db")` at
   module level (groups into one worker)"** — that whole model is deleted. Needs an owner edit to
   describe per-worker DBs + `worksteal`. · re-run: none · harden: n/a.
2. **Whole-repo `mypy .` never clean** — 45 pre-existing `no-untyped-def`-class errors in 4 test
   files (listed above). Optional cleanup phase; out of restructure-finalize scope.
3. **Global skill `postgres-patterns/references/testing.md`** still teaches
   `pytestmark = pytest.mark.xdist_group("db")` as THE parallel-DB pattern — now stale for THIS
   project (per-worker DBs + `worksteal`). Shared skill → FYI, not a repo edit.

## NEXT
**Post-work** — invoke `dev-post-work` → run the quality gate on `a593e3ac..HEAD`, fix findings,
then CLOSE the phase (delete plan + hand-off + backlog row + design; orphan sweep) and tick
Post-work here with the fix commit hash. **Precondition:** `:5433` container up (it is).

## OUT of scope
Bot behaviour change · the actual prod deploy + any server action (runbook written, not run) ·
fixing the `owner_report` trio · fixing the 45 pre-existing whole-repo `mypy` errors · the
SEC-DEPS core-dep bump (its own seeded phase) · general prod hardening/secrets/scaling.
