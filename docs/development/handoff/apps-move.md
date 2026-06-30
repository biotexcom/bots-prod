# Hand-off — apps/ move + deployment split (repo restructure phase 2)

**Backlog row:** `docs/development/backlog.md` → §infra → "REPO-ARCH: apps/ move + deployment prod/dev split".
**Design:** `docs/development/plans/2026-06-29-apps-move-design.md` (READ FIRST — full move table §4, churn §5, boot wiring §6, packaging/Docker/CI §7, tests §8, acceptance §11).
**Plan:** `docs/development/plans/2026-06-29-apps-move.md` (READ FIRST — task-by-task TDD; tool + per-project batches + parents[N] table + boundary drift-locks + infra + acceptance).

## 4-stage checklist
- [x] **Design** — `docs/development/plans/2026-06-29-apps-move-design.md` · commit `a421ab08` (+ B/scope revision in plan commit below; owner sign-off GRANTED 2026-06-30)
- [x] **Plan** — `docs/development/plans/2026-06-29-apps-move.md` · commit `93299e8d`
- [ ] **Execute**
- [ ] **Post-work**

## OWNER DECISIONS this Plan session (LOCKED — do not re-litigate)
- **Tests layout = B:** `tests/{call_bot,potential,lab,qa,ad_telegram}/` → `tests/apps/<proj>/` (mirror the source move, for scaling). Shared infra (`conftest.py`, `strategies.py`, `mock_server/`, `__init__.py`, `test_main_webhook.py`, `test_owner_chat_sweep.py`, `test_scheduled_jobs.py`) + `tests/libs/` STAY at `tests/` root. Design §2/§3/§8 updated.
- **Test command consolidated to ONE source (owner, done this session — commit separate from Plan):** project test command now lives ONLY in `.claude/rules/testing.md` (marked SINGLE SOURCE); removed from `CLAUDE.md`, `dev-setup.md`, `dev-plan` skill — no "see X" references (all rules auto-load). ⇒ in Execute the test-cmd path update is `testing.md` ONLY; the `dev-plan` skill needs no edit.
- **Owner-governed repoint scope (owner authorized):** besides `.claude/rules/*`+`CLAUDE.md`, this phase ALSO repoints `.claude/commands/{perf,patterns,idioms,mock-sync,e2e,db-audit}.md` (stale `call_bot/**` glob). Design §9 updated. `.claude/settings.json`+`.claude/hooks/*` verified clean — NO edit.

## WHAT this phase is
Move the 5 deployable feature projects into **`apps/`** (`call_bot` `potential` `lab` `qa` `ad_telegram`; `doctor/` later) and split `deployment/` into `prod/` + `dev/`. **Pure refactor-move — ZERO behaviour change.** One obvious home for domains, separated from `libs/` (shared) + infra + tooling.
Restructure order: `libs/` reorg → **`apps/` (this)** → `docs/`+process-rules → `ai/` → Gemini-review.

## LOCKED decisions
- Projects move to `apps/<proj>/`; add `apps/__init__.py` → import path becomes `apps.<proj>`. **No compat shims** — rewrite every import site.
- `deployment/` → `prod/` (compose.yaml · Dockerfile · Caddyfile · backup/) + `dev/` (compose.dev.yaml).
- **Tests MIRROR the move (B, owner 2026-06-30):** `tests/{call_bot,potential,lab,qa,ad_telegram}/` → `tests/apps/<proj>/`; shared infra + `tests/libs/` stay at `tests/` root (see OWNER DECISIONS above). _(Supersedes the original "tests unchanged location".)_
- **UNCHANGED location:** `webapp/` (static), `libs/` (its own phase), **`.github/` STAYS at repo root** (GitHub requires `.github/workflows/` at root — moving it kills CI; only edit `deploy.yml` contents).
- Inside each project NOTHING changes — only the top path prefix `call_bot/…` → `apps/call_bot/…`.
- Run AFTER `libs/` reorg (independent import sets — either order works, but sequence avoids one giant mixed diff).

## SCOPE of next step (Execute)
Execute `docs/development/plans/2026-06-29-apps-move.md` task-by-task with TDD (invoke `dev-execute`; main context, no subagents). Task map:
- **T1** scaffolding: `apps/__init__.py`, `tests/apps/__init__.py`, + a TDD'd throwaway rewrite tool `scripts/_apps_move_rewrite.py` (deleted in T11).
- **T2–T6** per-project move (order: qa → ad_telegram → lab → call_bot → potential): `git mv <proj> apps/<proj>` + `git mv tests/<proj> tests/apps/<proj>` → run tool repo-wide for `<proj>` → fix that project's `parents[N]` rows → mypy+ruff+full suite+`import main`+bare-ref grep → commit.
- **T7** packaging/Docker/CI: `pyproject` packages `["call_bot","libs","potential","qa"]`→`["apps","libs"]`; `deployment/`→`prod/`+`dev/`; Dockerfile smoke `import apps.call_bot`; `deploy.yml` `file:`+scp+`strip_components 1→2`.
- **T8** re-arm 4 boundary drift-locks (vacuous-pass otherwise).
- **T9** rules + CLAUDE.md path repoint (test-cmd path updated in `testing.md` only — single source). **T10** 6 audit commands (`call_bot/**`→`apps/**`). **T11** delete tool + final acceptance (grep==0, mypy/ruff/suite/boot/docker).

## READ-FIRST (Execute session)
1. `docs/development/plans/2026-06-29-apps-move.md` — the plan (tasks, exact code/commands, parents[N] table, self-verify gate). READ IN FULL.
2. `docs/development/plans/2026-06-29-apps-move-design.md` — move table §4, B-revised §8, scope §9, acceptance §11.
3. `.claude/rules/process.md` + the `dev-execute` skill (TDD, commit-per-green-task).

## GOTCHAS (carry into Execute — discovered this Plan session)
- **All internal imports are ABSOLUTE** (`from call_bot.x`), zero relative — so internal + external repoint uniformly via the one import-anchored tool.
- **NEVER touch the Postgres schema `call_bot`** (`FROM call_bot.contacts`, `schema=call_bot`) or the xdist group `"call_bot_db"`. The tool is submodule-keyed so it skips them — unit-tested in T1; do not loosen it.
- **`mock.patch("<proj>....")` string targets** are pervasive in tests and must repoint too — the tool handles them (quoted-string rule); a miss surfaces RED at test runtime (patch target not found), so the per-batch full suite catches stragglers.
- **B side-effect — `parents[N]` deepening:** moved tests gain one ancestor level → every `Path(__file__).resolve().parents[N]` reaching `tests/` or above needs **N+1**. All 18 sites pre-listed in the plan's table; only `test_done_definition_drift.py` also needs `/ "call_bot"` → `/ "apps" / "call_bot"`. Wrong index → `FileNotFoundError` (RED) — suite is the backstop.
- **Boundary drift-locks pass VACUOUSLY** after the move (`re.compile(r"…(call_bot|…)")` no longer matches `from apps.call_bot`). The suite stays GREEN but the lock is dead → MUST hand-edit to `apps\.(…)` (T8) + positive-control grep.
- **CI `strip_components: 1→2`** — deployment files now under `deployment/prod/`; the scp must still land them flat in `/opt/bots-prod`. Backup scripts need NO edit (they reference the runtime `/opt/bots-prod/compose.yaml`, not a repo path).
- **CI build context stays `.`** — moving the Dockerfile under `deployment/prod/` does NOT shift context (CI sets `context: .` + `file:` separately). Only the `file:` path + the in-image `import apps.call_bot` smoke change. Root `.dockerignore` (excludes `tests`/`deployment`/`docs`) is unaffected.
- **Per-batch `import main` stays green** because non-moved projects still resolve at their old top-level path; `main.py` imports a mix mid-transition — both resolve. `scheduled_jobs.py` is in the boot path (`main.py:51`) and is rewritten by the tool.
- **`.github/` must stay at root** — only edit `deploy.yml` contents.
- **Known baseline (NOT a regression):** 3 pre-existing `test_owner_report_e2e.py` failures (now under `tests/apps/qa/scenarios/`). Do not fix here.
- **`contacts/` does NOT move** (data dir, `other.csv`); `.claude/settings.json`+`hooks/*` clean (no edit).

## NEXT
**Execute** — invoke `dev-execute`, work T1→T11 task-by-task (TDD, commit each green task), then tick Execute here (+ checkpoint commit hash) and re-aim at Post-work.

## OUT of scope
Behaviour changes · repo-root `ai/` brain bundles (ai phase) · `scripts/`+`docs/` reorg · `libs/` internals (its phase) · moving `.github/` (platform constraint) · renaming internal project trees.
