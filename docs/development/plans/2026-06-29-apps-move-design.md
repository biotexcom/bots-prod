# apps/ move + deployment split — design (repo restructure phase 2)

**Status:** Design — owner sign-off GRANTED 2026-06-30; Plan in progress.
**Date:** 2026-06-29 · **Revised 2026-06-30** (owner): tests MIRROR the move → `tests/apps/<proj>/` (was "tests unchanged"); §9 owner-authorized repoint scope EXTENDED to the `dev-plan` skill + the 6 audit commands that cite project paths.
**Sequence:** **NEXT after libs/ reorg** (`2026-06-29-libs-reorg-design.md`). Independent import sets (`from libs…` vs `from <proj>…`), so order with libs is safe.
**Scope:** move the 5 feature projects into `apps/`; mirror their tests into `tests/apps/<proj>/`; split `deployment/` into `prod/` + `dev/`. **Pure refactor-move — zero behaviour change.**
**Out of scope:** repo-root `ai/` brain bundles, `scripts/`+`docs/` reorg, any behaviour change.

---

## 1. Goal
One obvious home (`apps/`) for the deployable feature projects (domains), separating them from shared `libs/`, infra, and tooling — so the root stops mixing domains with everything else. Plus a clean `deployment/prod` vs `deployment/dev` split.

## 2. What changes / what does NOT
- **CHANGES:** the 5 Python projects move into `apps/`; their per-project test dirs mirror into `tests/apps/<proj>/`; `deployment/` splits into `prod/`+`dev/`.
- **Tests MIRROR the move (B, owner 2026-06-30):** `tests/{call_bot,potential,lab,qa,ad_telegram}/` → `tests/apps/<proj>/`, so `tests/` becomes a faithful mirror of the repo root (`tests/apps/<proj>` ↔ `apps/<proj>`, `tests/libs` ↔ `libs/`). **Shared test infra stays at `tests/` root** — `conftest.py`, `strategies.py`, `mock_server/`, `__init__.py`, and the 3 root-level test modules (`test_main_webhook.py`, `test_owner_chat_sweep.py`, `test_scheduled_jobs.py`). `tests/libs/` stays (libs is its own phase). `testpaths=["tests"]` unchanged.
- **UNCHANGED structure:** `webapp/` stays top-level (static, StaticFiles mount); `libs/` (its own phase); `.github/` **stays at repo root** (GitHub requires `.github/workflows/` at root — moving it kills CI). `deploy.yml` only re-points paths to `deployment/prod/`.
- **Inside each project NOTHING changes** — same internal tree (`features/ providers/ services/ …`); only the top path prefix `call_bot/…` → `apps/call_bot/…`.

## 3. Target layout
```
apps/
  __init__.py            # apps becomes a package → import path apps.<proj>
  call_bot/  potential/  lab/  qa/  ad_telegram/      (doctor/ later)
webapp/                  # unchanged (top-level static)
tests/
  apps/<proj>/           # tests mirror the move: tests/apps/call_bot ↔ apps/call_bot …
  libs/                  # stays (libs is its own phase)
  mock_server/ conftest.py strategies.py __init__.py test_*.py   # shared infra — stays at root
libs/                    # separate phase
deployment/
  prod/   compose.yaml · Dockerfile · Caddyfile · backup/
  dev/    compose.dev.yaml
.github/  workflows/deploy.yml      # STAYS at root; paths inside → deployment/prod/
main.py  scheduled_jobs.py  pyproject.toml  CLAUDE.md
```

## 4. Move table
| From | To |
|---|---|
| `call_bot/` | `apps/call_bot/` |
| `potential/` | `apps/potential/` |
| `lab/` | `apps/lab/` |
| `qa/` | `apps/qa/` |
| `ad_telegram/` | `apps/ad_telegram/` |
| `deployment/compose.yaml · Dockerfile · Caddyfile · backup/` | `deployment/prod/` |
| `deployment/compose.dev.yaml` | `deployment/dev/` |
| `tests/{call_bot,potential,lab,qa,ad_telegram}/` | `tests/apps/<proj>/` (mirror; shared infra + `tests/libs/` stay) |
| `webapp/ · libs/ · .github/` | unchanged location |

## 5. Import-rewrite strategy + measured churn
Rewrite every `from <proj>… / import <proj>` → `from apps.<proj>… / import apps.<proj>`. **No shims.** Add `apps/__init__.py`.

Measured external references (grep 2026-06-29; mostly `tests/` + `main.py`):
| Project | external refs | internal refs |
|---|---|---|
| potential | 520 | 177 |
| call_bot | 242 | 61 |
| lab | 55 | 18 |
| qa | 29 | 7 |
| ad_telegram | 15 | 3 |

Method: per-project rewrite → `mypy` + `ruff` + full suite + `python -Ic "import main"` confirm zero misses.

## 6. Boot / discovery wiring (`main.py`)
`main.py` imports each project's discovery + providers:
```
from call_bot.features import auto_discover ...      → from apps.call_bot.features import ...
from call_bot.providers import get_all_providers ... → from apps.call_bot.providers import ...
```
(same for ad_telegram/lab/potential/qa). `auto_discover`/`discover_providers`/`discover_routers` resolve subpackages via `__package__`/`__file__`, so they keep working once the import path is `apps.<proj>` — but any **package-path string** passed in must reflect the new dotted name. Verify discovery still finds every `setup()` and provider after the move (acceptance includes a boot smoke).

## 7. Packaging / Docker / CI
- **`pyproject.toml`** — update package discovery / `tool.*` paths to include `apps/*` (and `apps` namespace). Editable-install still resolves.
- **`deployment/prod/Dockerfile`** — `COPY` paths (`COPY call_bot …` → `COPY apps/call_bot …` or copy `apps/`), and smoke test `python -Ic "import call_bot"` → `import apps.call_bot`. Build context may shift to repo root (Dockerfile now under `deployment/prod/`) — set `context`/`-f` accordingly.
- **`.github/workflows/deploy.yml`** — re-point to `deployment/prod/compose.yaml` + `deployment/prod/Dockerfile`; `.github/` itself stays at root.
- **`deployment/backup/*.sh`** — re-point any `compose.yaml` path to `deployment/prod/`.
- **`deployment/dev/compose.dev.yaml`** — fix any relative path/`build:` context after the move.

## 8. Tests (B — mirror the move, owner 2026-06-30)
`git mv tests/{call_bot,potential,lab,qa,ad_telegram}` → `tests/apps/<proj>/` (add `tests/apps/__init__.py`). Shared infra stays at `tests/` root: `conftest.py`, `strategies.py`, `mock_server/`, `__init__.py`, `test_main_webhook.py`, `test_owner_chat_sweep.py`, `test_scheduled_jobs.py`; `tests/libs/` stays (its own phase). `testpaths=["tests"]`, `xdist_group("call_bot_db")` markers (in-file), `import_mode=importlib`, conftest layering — all unchanged by the deeper nesting. Then re-point imports `from <proj>…` → `apps.<proj>…` across ~860 test references (dominated by potential/call_bot). `tests/mock_server/e2e_harness.py` + `client.py` import projects for the boot/drain wiring → update (these 2 stay at root, only imports change). Drift-lock test source-paths cited in rules (`tests/potential/.../test_cancel_handlers_have_state_filter.py`, `test_card_no_fsm_read.py`) move to `tests/apps/potential/…` → re-point the rule citation too (§9).

## 9. Owner-governed file edits (authorized — rules + CLAUDE.md + the dev-plan skill + 6 audit commands)
Any owner-governed line citing a project path (`call_bot/`, `potential/`, `tests/call_bot/`, etc.) → `apps/<proj>/` / `tests/apps/<proj>/`. **Authorized 2026-06-30** for:
- `.claude/rules/*` (main · error-handling · dependency-injection · testing · timezone · middleware · handlers · dev-setup) + `CLAUDE.md` — project-path citations. The test command is now a SINGLE SOURCE in `testing.md` (consolidated 2026-06-30 — removed from `CLAUDE.md`/`dev-setup.md`/`dev-plan` skill), so its `tests/apps/…` path update happens in `testing.md` only.
- `.claude/commands/{perf,patterns,idioms,mock-sync,e2e,db-audit}.md` — the `call_bot/**/*.py` production-scan glob → `apps/**/*.py` (or `apps/<proj>/**`). Without this the audit commands silently scan an empty path post-move.
Exact line list via grep at Plan. (Monorepo cross-import drift-lock test greps project names → re-point to `apps.<proj>`.) `.claude/settings.json` + `.claude/hooks/*` verified clean (no project-path refs) — no edit.

## 10. Risks / gotchas
- **Volume** — ~860 external + ~270 internal refs rewritten; do per-project, verify with mypy+suite each batch.
- **Discovery is path/name-based** — confirm `auto_discover` + `discover_providers` still enumerate every `setup()`/provider under `apps.<proj>` (boot smoke is the guard).
- **Dockerfile build context shift** — moving Dockerfile under `deployment/prod/` changes the build context; CI `docker build` `-f`/context must be set so `COPY apps/ …` still works.
- **`.github/` must stay at root** — never move it; only edit `deploy.yml` contents.
- **Ordering vs libs** — independent import sets; either order works, but run after libs lands to avoid one giant mixed diff.

## 11. Acceptance
- `pytest tests/call_bot tests/libs tests/potential` + full `pytest tests/` green · `mypy` clean · `ruff` clean.
- `python -Ic "import main"` ok; app boots and `auto_discover` registers all feature routers + providers (boot smoke).
- `docker build` (prod Dockerfile, new context) succeeds incl. the `import apps.<proj>` smoke.
- No bare `from call_bot|potential|lab|qa|ad_telegram` imports remain outside `apps/` (grep == 0).

## 12. Out of scope
Behaviour changes · repo-root `ai/` brain bundles + `ai/skills/` · `scripts/`+`docs/` reorg · `libs/` internals (separate phase) · moving `.github/` (forbidden — platform constraint).
