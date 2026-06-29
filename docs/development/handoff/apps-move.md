# Hand-off — apps/ move + deployment split (repo restructure phase 2)

**Backlog row:** `docs/development/backlog.md` → §infra → "REPO-ARCH: apps/ move + deployment prod/dev split".
**Design:** `docs/development/plans/2026-06-29-apps-move-design.md` (READ FIRST — full move table §4, churn §5, boot wiring §6, packaging/Docker/CI §7, tests §8, acceptance §11).
**Plan:** — not written yet.

## 4-stage checklist
- [x] **Design** — `docs/development/plans/2026-06-29-apps-move-design.md` · commit `a421ab08` (doc says "awaiting owner review" — confirm sign-off before Plan)
- [ ] **Plan** — `superpowers:writing-plans` → `docs/development/plans/2026-06-29-apps-move.md`
- [ ] **Execute**
- [ ] **Post-work**

## WHAT this phase is
Move the 5 deployable feature projects into **`apps/`** (`call_bot` `potential` `lab` `qa` `ad_telegram`; `doctor/` later) and split `deployment/` into `prod/` + `dev/`. **Pure refactor-move — ZERO behaviour change.** One obvious home for domains, separated from `libs/` (shared) + infra + tooling.
Restructure order: `libs/` reorg → **`apps/` (this)** → `docs/`+process-rules → `ai/` → Gemini-review.

## LOCKED decisions
- Projects move to `apps/<proj>/`; add `apps/__init__.py` → import path becomes `apps.<proj>`. **No compat shims** — rewrite every import site.
- `deployment/` → `prod/` (compose.yaml · Dockerfile · Caddyfile · backup/) + `dev/` (compose.dev.yaml).
- **UNCHANGED location:** `tests/` (top-level central; only imports re-point), `webapp/` (static), `libs/` (its own phase), **`.github/` STAYS at repo root** (GitHub requires `.github/workflows/` at root — moving it kills CI; only edit `deploy.yml` contents).
- Inside each project NOTHING changes — only the top path prefix `call_bot/…` → `apps/call_bot/…`.
- Run AFTER `libs/` reorg (independent import sets — either order works, but sequence avoids one giant mixed diff).

## SCOPE of next step (Plan)
Write TDD step-plan `docs/development/plans/2026-06-29-apps-move.md`:
- Per-project import rewrite `from <proj>… / import <proj>` → `apps.<proj>…` (measured churn §5: potential 520+177, call_bot 242+61, lab 55+18, qa 29+7, ad_telegram 15+3). Method: per-project batch → `mypy` + `ruff` + full suite + `python -Ic "import main"` each.
- `main.py` boot wiring (§6): `auto_discover` / `get_all_providers` imports → `apps.<proj>…`; verify discovery still finds every `setup()` + provider (boot smoke).
- Packaging/Docker/CI (§7): `pyproject.toml` package discovery incl. `apps/*`; `deployment/prod/Dockerfile` COPY paths + build-context shift; `.github/workflows/deploy.yml` → `deployment/prod/…`; backup scripts; `compose.dev.yaml`.
- Tests (§8): re-point ~860 refs `from <proj>…` → `apps.<proj>…`; `tests/mock_server/e2e_harness.py` + `client.py` project imports.
- Rule-file edits (§9, owner-authorized): any `.claude/rules/*` / `CLAUDE.md` line citing a project path → `apps/<proj>/`; the monorepo cross-import drift-lock test greps project names → re-point to `apps.<proj>`.
- Skill audit trail (read/skip with proof per skill).

## READ-FIRST (Plan session)
1. `docs/development/plans/2026-06-29-apps-move-design.md` — move table, churn, boot wiring, packaging, tests, risks, acceptance.
2. `.claude/rules/process.md` (the dev-cycle route) + the `dev-plan` skill — current cycle + skill checklist (read in full).
3. `CLAUDE.md` — monorepo boundaries, DI, main.py boot order, project paths.
4. `main.py` + each project's `features/auto_discover` + `providers/get_all_providers`; `tests/mock_server/e2e_harness.py`.

## GOTCHAS
- **`.github/` must stay at root** — never move it; only edit `deploy.yml` contents.
- **Dockerfile build-context shift** — moving the Dockerfile under `deployment/prod/` changes the build context; set CI `docker build` `-f`/context so `COPY apps/ …` works; update the `import apps.<proj>` smoke.
- **Discovery is path/name-based** — confirm `auto_discover` + `discover_providers` still enumerate every `setup()`/provider under `apps.<proj>` (boot smoke is the guard).
- **Volume** — ~860 external + ~270 internal refs; do per-project, verify mypy+suite each batch; no shims.
- **Ordering vs libs** — run after `libs/` lands. The docs/process-rules phase has SHIPPED, so this phase's hand-off + backlog row already live under `docs/development/`, and the cycle is governed by `.claude/rules/process.md` + the `dev-*` skills (the old `development-plan.md` is gone).
- **New process IS live** — `.claude/rules/process.md` (route) + the `dev-*` skills now govern the cycle. Follow process.md's route: open this hand-off, read `NEXT:`, invoke the matching `dev-*` skill.

## NEXT
**Plan** (after owner sign-off on the design) — read the design + `.claude/rules/process.md` in main context (no subagents), then invoke the `dev-plan` skill (`superpowers:writing-plans`) → `docs/development/plans/2026-06-29-apps-move.md` with per-project rewrite batches + boot/Docker/CI tasks + acceptance + skill audit trail. Then tick Plan here (+ commit hash).

## OUT of scope
Behaviour changes · repo-root `ai/` brain bundles (ai phase) · `scripts/`+`docs/` reorg · `libs/` internals (its phase) · moving `.github/` (platform constraint) · renaming internal project trees.
