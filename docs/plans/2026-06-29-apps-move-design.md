# apps/ move + deployment split — design (repo restructure phase 2)

**Status:** Design (brainstorming) — awaiting owner review before Plan.
**Date:** 2026-06-29
**Sequence:** **NEXT after libs/ reorg** (`2026-06-29-libs-reorg-design.md`). Independent import sets (`from libs…` vs `from <proj>…`), so order with libs is safe.
**Scope:** move the 5 feature projects into `apps/`; re-point tests; split `deployment/` into `prod/` + `dev/`. **Pure refactor-move — zero behaviour change.**
**Out of scope:** repo-root `ai/` brain bundles, `scripts/`+`docs/` reorg, any behaviour change.

---

## 1. Goal
One obvious home (`apps/`) for the deployable feature projects (domains), separating them from shared `libs/`, infra, and tooling — so the root stops mixing domains with everything else. Plus a clean `deployment/prod` vs `deployment/dev` split.

## 2. What changes / what does NOT
- **CHANGES:** the 5 Python projects move into `apps/`; `deployment/` splits into `prod/`+`dev/`.
- **UNCHANGED structure:** `tests/` stays top-level & central (only import paths inside re-point to `apps.<proj>`); `webapp/` stays top-level (static, StaticFiles mount); `libs/` (its own phase); `.github/` **stays at repo root** (GitHub requires `.github/workflows/` at root — moving it kills CI). `deploy.yml` only re-points paths to `deployment/prod/`.
- **Inside each project NOTHING changes** — same internal tree (`features/ providers/ services/ …`); only the top path prefix `call_bot/…` → `apps/call_bot/…`.

## 3. Target layout
```
apps/
  __init__.py            # apps becomes a package → import path apps.<proj>
  call_bot/  potential/  lab/  qa/  ad_telegram/      (doctor/ later)
webapp/                  # unchanged (top-level static)
tests/                   # unchanged structure; imports re-point to apps.<proj>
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
| `webapp/ · tests/ · libs/ · .github/` | unchanged location |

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

## 8. Tests
Structure unchanged (central `tests/`, `testpaths=["tests"]`, `xdist_group("call_bot_db")`, `mock_server/`, `e2e_harness`). Only re-point imports `from <proj>…` → `apps.<proj>…` across ~860 test references (dominated by potential/call_bot). `tests/mock_server/e2e_harness.py` + `client.py` import projects for the boot/drain wiring → update.

## 9. Rule-file edits (owner-authorized)
Any `.claude/rules/*` / `CLAUDE.md` line citing a project path (`call_bot/`, `potential/`, etc.) → `apps/<proj>/`. Exact list via grep at Plan. (Monorepo cross-import drift-lock test greps project names → re-point to `apps.<proj>`.)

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
