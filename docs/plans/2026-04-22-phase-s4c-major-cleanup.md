# Phase S4c — Major Cleanup: Owner UI + Recorder + visa_bot + Dead libs + Deployment Flatten

> **For agentic workers:** REQUIRED SUB-SKILL — this plan MUST be executed in the main context per `.claude/rules/development-plan.md §3.1 step 4` ("No subagents for plan writing or execution — they lose context and skip details"). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Collapse the codebase to single-bot scope (call_bot runtime + `potential/` pipeline + shared `libs/`) by deleting owner UI, unitalk_recorder infra, visa_bot, now-dead libs/ utilities; flattening `deployment/call-bot/` → `deployment/`; and pruning orphan config fields, deps, rules, and specs.

**Architecture:** Seven strictly-ordered sub-phases (A → B → C → D → E → F → G). Each sub-phase leaves the repo building and tests green. The ordering is load-bearing — sub-phase E (libs/ dead-code deletion) can only happen after A + C + D remove the last consumers. Each sub-phase commits separately so bisect stays useful if an unnoticed consumer surfaces post-deploy.

**Tech Stack:** Python 3.13, asyncpg, Redis, aiogram 3.x, FastAPI, Dishka, structlog, pytest + pytest-xdist, Docker Compose, GitHub Actions.

---

## 0. Context + References

### 0.1 Phase spec (authoritative scope)
`.claude/rules/development-plan.md` → `#### Phase S4c`. This plan expands the spec into TDD-sized tasks.

### 0.2 Grep verification run at plan-write time (2026-04-22)
The spec's "Verified scope" list was re-greped on current HEAD. Drift against the spec:
- `call_bot/api/routes/call_new.py` (NOT `call_start.py` as PROGRESS.md Phase 82b suggests — rename never landed). Plan uses `call_new.py` throughout.
- `db/migrations/call_bot/` now has 4 files: `001_init.sql`, `002_new_contacts_first.sql`, `003_applied_migrations_namespace.sql`, `004_rename_selection_namespace.sql`. Not touched by this phase.
- `db/migrations/libs/` (5 files incl. `managers_spreadsheet_id.sql`) and `db/migrations/visa_bot/` (2 files) exist but are NOT in `MIGRATION_NAMESPACES` (`db/migrate.py:21-24` only scans `call_bot` + `potential`). Safe to delete in D.
- Thirteen test files construct `Settings(supabase_url=..., supabase_key=..., ...)` — every one needs the two kwargs stripped in sub-phase F (`tests/libs/test_config.py`, `tests/call_bot/test_integration_smoke.py`, `tests/potential/providers/test_providers.py`, `tests/potential/providers/test_llm_normalizer_provider.py`, `tests/call_bot/scenarios/test_manager_flow.py`, `tests/call_bot/api/webapp/test_{contact,form,error}.py`, `tests/call_bot/api/{test_unitalk,test_call_events,test_app}.py`, `tests/call_bot/providers/test_unitalk_provider.py`).
- `phonenumbers` is imported by BOTH `ImportService` (deleted in A) AND `ContactFormService` (kept). Dep STAYS in `pyproject.toml`.
- `call_bot.services.protocols.PassportRecognizer` + `CsvImporter` — only consumers are owner flows + their tests; delete in A.
- `libs.repositories.protocols.ManagerBulkWriter/BulkDeleter/ActiveWriter` — only consumers in `call_bot/features/topic/handlers/{add_trainee/get_sip.py,trainee_list.py}`; delete in A.
- `libs/ocr/errors.OcrApiError` + `OcrExtractionError` — consumers: `libs/ocr/{gemini_service,textract_service,ocr_pipeline}.py`, `visa_bot/services/passport_ocr.py`, `visa_bot/features/topic/handlers/add_girl/photo.py`, `call_bot/services/passport_ocr.py`, `call_bot/features/topic/handlers/add_trainee/get_passport.py`, `tests/libs/test_errors.py`, 2 call_bot owner tests, 4 visa tests, 1 call_bot scenario test. After A+D, all consumers gone.

### 0.3 Boundary invariants — MUST NOT break
- call_bot trainee runtime (`/start`, contact call, disposition, webapp form, CALL_END/CALL_ANSWER webhook).
- potential pipeline runtime (S1b–S4b shipped).
- `setup_bot_info`, `setup_telegram_error_handler`.
- `asyncpg.Pool`, `RedisStorage`, `libs/flows/*`, `libs/i18n.py`, `libs/telegram/*`.
- `libs/dev/redis_hooks.py` (dev-only FSM debugging, still used by `main.py:132-134`) — KEEP.
- `GeminiLLMNormalizer` + `google-genai` dep (consumed by `potential/providers/llm_normalizer.py`).
- `docs/visa/*` kept as specs for future rewrite.

### 0.3a Zero new abstractions rule
This is a **deletion-only** phase. Per python-design-patterns skill ("Don't use a pattern if you don't have the problem it solves" + "Start with functions"), the phase introduces **no new classes, no new Protocols, no new Providers, no new services, no new FSM states, no new middleware, no new flow constructors, no new decorators, no new adapters**. Every edit either (a) deletes, (b) removes a constructor kwarg, (c) drops an import, or (d) edits a config/docs line. If during execution an agent feels the urge to "refactor on the way out" or "add a small helper to simplify this deletion" — STOP. That's scope creep; open a follow-up phase.

### 0.4 Test scope during execution
Per `.claude/rules/testing.md #1` + CLAUDE.md: `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15 s). Do NOT run `tests/visa_bot/` — those are being deleted in D.

### 0.5 Sub-phase independence + git discipline
Every sub-phase ends with: green `pytest tests/call_bot/ tests/libs/ tests/potential/`, green `mypy` (scope shrinks as we delete), green `ruff check && ruff format`, one `/commit`. Per CLAUDE.md Git workflow, all commits land on `master`. No feature branches.

### 0.6 Pre-mortem hardening (PM-S4c-1..10)
These are regression hazards enumerated BEFORE implementation and folded into the tasks below. Execution tasks reference them.

- **PM-S4c-1 — Stale import left behind.** Deleting a file without scrubbing all `from X import Y` leaves `ImportError` at `main.py` boot. Mitigation: after each sub-phase run `ruff check` (unused-imports rule F401) + boot smoke (`python -c "import main"` or `uvicorn --factory` dry-run without network).
- **PM-S4c-2 — `Settings()` kwargs mismatch in tests.** Deleting `supabase_url` / `supabase_key` / `aws_textract_*` from `Settings` class breaks every test that constructs `Settings(**kwargs)` because pydantic `BaseSettings` with `extra="forbid"` raises `ValidationError`. Mitigation: sweep all 13 files in F's SAME commit as the `libs/config.py` change — not a later one — otherwise `pytest` goes red between commits.
- **PM-S4c-3 — Non-applied migration dirs mistaken for applied.** Users cloning the repo post-S4c MUST NOT try to apply `db/migrations/libs/` or `db/migrations/visa_bot/` files manually thinking they're part of schema history. Mitigation: delete these directories fully in D; runner already ignores them via `MIGRATION_NAMESPACES`.
- **PM-S4c-4 — Dishka container registration drift.** If `OcrInfraProvider()` is removed from `get_libs_providers()` but a consumer still asks `container.get(TextractService)`, resolution fails at REQUEST scope entry (Dishka raises `NoFactoryError`). Mitigation: verify `grep -rn "TextractService\|GeminiService\b\|OcrPipeline\|AsyncClient\|VisaPassportRecognizer\|AddGirlService" --include="*.py"` is empty (scoped to runtime code) AFTER E.
- **PM-S4c-5 — Orphan `supabase>=2.28.0` dep breaks fresh `uv sync`.** Removing the dep AND keeping `from supabase import AsyncClient` anywhere = `ImportError`. Mitigation: in F, `grep -rn "from supabase\|import supabase" --include="*.py"` MUST return empty before `pyproject.toml` edit.
- **PM-S4c-6 — Deployment path edits break CI.** Moving `deployment/call-bot/*` → `deployment/*` AND leaving a single `deployment/call-bot/` path in `.github/workflows/deploy.yml` is enough for the next `master` push to fail. Mitigation: in B, `grep -rn "deployment/call-bot" .github/ deployment/ --include="*.yml" --include="*.yaml" --include="*.sh" --include="Dockerfile*" --include="Caddyfile"` MUST return empty pre-commit.
- **PM-S4c-7 — `tests/libs/test_errors.py` OCR-clause deletion missed.** If the file keeps `from libs.ocr.errors import ...` after E, pytest collection fails. Mitigation: edit happens inside E's test-cleanup step, not a trailing cleanup commit.
- **PM-S4c-8 — Recorder-less `call_new.py` imported transitively.** `main.py` doesn't import `call_new.py` directly, but `call_bot/api/routes/__init__.py:13` does. After C both imports must go in the same commit as the file deletion.
- **PM-S4c-9 — `conftest.py::supabase` fixture removal side-effects.** Removing the fixture while another fixture transitively depends on it causes pytest collection failure. Mitigation: `grep -rn "supabase" tests/conftest.py tests/*/conftest.py --include="*.py"` post-D.
- **PM-S4c-10 — `main.py` lifespan ordering post-E.** After `OcrInfraProvider()` + visa imports + recorder router removal, verify `main.py` still boots under `ENV=test uvicorn main:create_app --factory --port 8080 --reload` against a local Postgres + Redis. Mitigation: post-E manual smoke step.

### 0.7 Secrets hygiene
This phase removes AWS + Supabase env vars from `.env.example` / `.env.test` / `.env` templates. Live `.env` on the production server MUST be rotated OUT of band by the deploy operator — this plan does NOT touch server secrets.

---

## 1. File Map — What Changes

### 1.1 Deleted directories
```
call_bot/features/topic/                         # A  (owner UI)
tests/call_bot/features/topic/                   # A
tests/call_bot/scenarios/                        # A  (test_manager_flow.py + test_topic_flow.py live here)
db/seeds/                                        # A  (zero consumers confirmed)
docs/call/topic/                                 # A  (empty after owner-UI removal)
deployment/call-bot/                             # B  (after move contents up one level)
unitalk_recorder/                                # C  (7 files)
visa_bot/                                        # D
tests/visa_bot/                                  # D
supabase/                                        # D  (config.toml + 25 CLI migrations)
db/migrations/libs/                              # D  (orphan, not in MIGRATION_NAMESPACES)
db/migrations/visa_bot/                          # D  (orphan, not in MIGRATION_NAMESPACES)
libs/ocr/                                        # E
tests/libs/ocr/                                  # E
```

### 1.2 Deleted files
```
call_bot/api/routes/call_events.py               # C
call_bot/api/routes/call_new.py                  # C
call_bot/services/passport_ocr.py                # A
call_bot/providers/ocr.py                        # A
call_bot/models/ocr.py                           # A
call_bot/services/import_service.py              # A
call_bot/providers/import_.py                    # A
tests/call_bot/services/test_passport_ocr.py     # A
tests/call_bot/services/test_import_service.py   # A
tests/call_bot/services/test_import_service_hypothesis.py   # A (if present)
tests/call_bot/api/test_call_events.py           # C
tests/call_bot/api/test_call_event_publish.py    # C
tests/call_bot/api/test_call_new.py              # C (if present)
libs/providers/ocr.py                            # E
libs/common/provide_menu.py                      # E
tests/libs/common/test_provide_menu.py           # E
tests/libs/common/test_provide_menu_resilience.py  # E
libs/common/clear_handler.py                     # E
tests/libs/common/test_clear_handler.py          # E
libs/middleware/feature/topic_access.py          # E
tests/libs/providers/test_libs_providers.py      # E  (test now trivial — deleted providers are all that's being asserted)
test_contacts.csv                                # A
visa_flows_ukraine.md                            # A
crm-card-navigation.md                           # A
docs/call/system/auto-transcription.md           # A  (depends on deleted recorder)
```

### 1.3 Modified files (source)
```
call_bot/api/routes/__init__.py                  # C (remove CALL_NEW dispatch + handle_call_new import)
call_bot/api/routes/call_end.py                  # C (strip publish_call_event)
call_bot/api/routes/call_answer.py               # C (strip publish_call_event)
call_bot/repositories/protocols.py               # A (drop 3 Manager protocols + 4 Contact protocols if only import/owner-specific)
call_bot/repositories/manager_repo.py            # A (drop corresponding methods)
call_bot/providers/manager.py                    # A (drop protocols from AnyOf alias)
call_bot/providers/__init__.py                   # A (remove OcrProvider + ImportProvider)
call_bot/services/protocols.py                   # A (drop PassportRecognizer + CsvImporter)
libs/repositories/protocols.py                   # A (drop ManagerBulkWriter/BulkDeleter/ActiveWriter)
libs/config.py                                   # A+C+F (drop topic_group_id/topic_id + sse_secret + supabase_url/key + aws_textract_*)
libs/providers/__init__.py                       # E (remove OcrInfraProvider)
libs/providers/infra.py                          # E (drop get_supabase + supabase imports)
libs/middleware/__init__.py                      # E (drop TopicAccessMiddleware re-export)
main.py                                          # C+D (remove recorder router + visa discover/providers)
tests/conftest.py                                # D (drop supabase fixture)
tests/call_bot/api/test_call_end.py              # C (drop publish_call_event assertions)
tests/call_bot/api/test_call_answer.py           # C (drop publish_call_event assertions)
tests/libs/test_errors.py                        # E (drop OCR hierarchy asserts + import)
tests/libs/test_config.py                        # A+C+F (drop tests for removed fields)
tests/libs/providers/test_infra_provider.py      # E (drop Supabase AsyncClient test)
tests/call_bot/providers/test_providers.py       # A+E (drop OcrProvider + ImportProvider resolution tests; drop supabase kwargs)
tests/potential/providers/test_providers.py      # F (drop supabase_url/key kwargs)
tests/potential/providers/test_llm_normalizer_provider.py  # F
tests/call_bot/api/test_unitalk.py               # F
tests/call_bot/api/test_app.py                   # F
tests/call_bot/api/webapp/test_contact.py        # F
tests/call_bot/api/webapp/test_form.py           # F
tests/call_bot/api/webapp/test_error.py          # F
tests/call_bot/providers/test_unitalk_provider.py  # F
tests/call_bot/test_integration_smoke.py         # A audit (delete if owner-flow-only, else strip aiogram_dialog); F kwargs
pyproject.toml                                   # F (remove 6 deps + 1 warning filter)
.env.example                                     # F
.env                                             # F  (manual edit — do NOT commit secrets)
.env.test                                        # F
.github/workflows/deploy.yml                     # B (3 path changes)
deployment/compose.yaml                          # B (audit for call-bot/ paths)
deployment/Dockerfile                            # B (COPY paths)
deployment/Caddyfile                             # B (audit)
deployment/watchdog/Dockerfile                   # B (audit)
```

### 1.4 Modified files (docs + rules)
```
.claude/rules/project-structure.md               # G (delete visa_bot, unitalk_recorder, libs/ocr, libs/common/{provide_menu,clear_handler}, libs/middleware/feature/topic_access trees; add banner noting flattened deployment/)
.claude/rules/topic-handlers.md                  # G (delete file — no supergroup topic feature remains)
.claude/rules/middleware.md                      # G (remove "Supergroup forum topic" row; drop TopicAccessMiddleware mentions)
.claude/rules/dependency-injection.md            # G (drop OcrInfraProvider/VisaOcrProvider/AddGirlProvider/GirlProvider/Supabase AsyncClient rules)
.claude/rules/database.md                        # G (drop Supabase CLI migration section #14)
.claude/rules/handlers.md                        # G (scrub visa_bot refs)
.claude/rules/security.md                        # G (audit for Supabase-specific guidance)
.claude/rules/testing.md                         # G (drop visa_bot test scope row)
.claude/rules/main.md                            # G (drop CALL_NEW + call_events.py + call_new.py from webhook table)
.claude/rules/dev-setup.md                       # G (drop "Audio recorder" section)
.claude/rules/unitalk-api.md                     # G (drop CALL_NEW/CALL_START rows from webhook-events table; log-only note)
.claude/rules/development-plan.md                # G (mark S4c DONE; delete visa_bot V4b–V14 section; drop the long S4c spec since plan is implemented)
.claude/rules/architecture.md                    # G (audit)
CLAUDE.md                                        # G (update Test execution to single-domain line; drop Supabase mention)
docs/visa/architecture.md                        # G (add status banner — specs-only)
docs/call/                                       # G (audit for visa_bot cross-refs)
PROGRESS.md                                      # G (add Phase S4c entry)
```

---

## 2. Sub-phase A — call_bot Owner UI Removal

**Must run FIRST.** Owner topic handlers are the last call_bot consumers of `libs/common/provide_menu`, `libs/common/clear_handler`, `libs/middleware/feature/topic_access`, `OcrInfraProvider`, `CallPassportRecognizer`, `ImportService`, `email_validator`, `ManagerBulkWriter/BulkDeleter/ActiveWriter`. Without A done first, E cannot safely delete those libs modules.

### Task A1: Preflight grep to lock scope

**Files:** none (read-only)

- [ ] **Step 1: Re-grep all owner-UI-linked identifiers**

```bash
grep -rn "call_bot.features.topic\|from call_bot.services.passport_ocr\|from call_bot.services.import_service\|from call_bot.providers.ocr\|from call_bot.providers.import_\|CallPassportRecognizer\|ImportService\b\|CsvImporter\|PassportRecognizer\b\|ManagerBulkWriter\|ManagerBulkDeleter\|ManagerActiveWriter" --include="*.py" .
```

Expected: matches only inside `call_bot/features/topic/`, `call_bot/services/passport_ocr.py`, `call_bot/services/import_service.py`, `call_bot/providers/{ocr,import_}.py`, `call_bot/services/protocols.py`, `call_bot/repositories/protocols.py`, `libs/repositories/protocols.py`, `call_bot/providers/manager.py`, `call_bot/providers/__init__.py`, `tests/call_bot/{features/topic,scenarios,services,providers}/`, `tests/call_bot/test_integration_smoke.py`. Any other location = scope escape — STOP, update plan before proceeding.

- [ ] **Step 1b: Inverse-check — Manager read protocols MUST remain referenced post-cleanup** (per §10.1)

```bash
grep -rn "ManagerAuthChecker\|ManagerRoleReader\|ManagerListReader" --include="*.py" . | grep -v libs/repositories/protocols.py
```

Expected: at least one match each outside `protocols.py`. `ManagerAuthChecker` MUST stay (consumed by `ManagerAccessMiddleware`); `ManagerRoleReader` + `ManagerListReader` MUST stay (consumed by call_bot/trainee + potential feature access checks). Zero matches for any of them = we've accidentally deleted a live consumer somewhere — revert and re-audit.

- [ ] **Step 2: Capture the `Settings.call.topic_group_id` + `Settings.call.topic_id` consumer list**

```bash
grep -rn "\.call\.topic_group_id\|\.call\.topic_id\b" --include="*.py" . | grep -v error_topic
```

Expected: matches only in `call_bot/features/topic/`, `tests/call_bot/scenarios/test_topic_flow.py`, `tests/call_bot/test_integration_smoke.py`, `tests/call_bot/features/topic/test_handlers.py`, `tests/call_bot/api/test_unitalk.py`, `tests/libs/test_config.py`. If any remaining owner-free consumer surfaces, DO NOT delete the two fields in this sub-phase — defer to F.

- [ ] **Step 3: Commit preflight note** — no changes, just record findings in this plan's scratchpad if drift found.

### Task A2: Delete `call_bot/features/topic/` + scenario tests + seeds + related tests

**Files:**
- Delete: `call_bot/features/topic/` (entire tree)
- Delete: `tests/call_bot/features/topic/` (entire tree)
- Delete: `tests/call_bot/scenarios/test_manager_flow.py`
- Delete: `tests/call_bot/scenarios/test_topic_flow.py`
- Delete: `tests/call_bot/services/test_passport_ocr.py`
- Delete: `tests/call_bot/services/test_import_service.py`
- Delete: `tests/call_bot/services/test_import_service_hypothesis.py` (grep-gated — only if present)
- Delete: `db/seeds/`

- [ ] **Step 1: Verify the scenarios directory only contains owner tests**

```bash
ls tests/call_bot/scenarios/
```

Expected: `__init__.py`, `test_manager_flow.py`, `test_topic_flow.py`. If any non-owner scenario file exists, stop and re-scope.

- [ ] **Step 2: Delete directories**

```bash
git rm -r call_bot/features/topic/ tests/call_bot/features/topic/ db/seeds/
git rm tests/call_bot/scenarios/test_manager_flow.py tests/call_bot/scenarios/test_topic_flow.py
git rm tests/call_bot/services/test_passport_ocr.py tests/call_bot/services/test_import_service.py
[ -f tests/call_bot/services/test_import_service_hypothesis.py ] && git rm tests/call_bot/services/test_import_service_hypothesis.py || true
```

- [ ] **Step 3: Run tests**

```bash
pytest tests/call_bot/ tests/libs/ tests/potential/ -x -q
```

Expected: FAILS with `ImportError` from still-existing consumers in `call_bot/providers/__init__.py` + `call_bot/services/protocols.py` + other places. That's correct — cleanup happens in A3.

### Task A2a: Audit empty `tests/call_bot/scenarios/` directory (per §10.8)

**Files:**
- Delete: `tests/call_bot/scenarios/` (conditional — only if empty after A2)

- [ ] **Step 1: List contents**

```bash
ls tests/call_bot/scenarios/
```

Expected: only `__init__.py` (all scenario files deleted in A2). If any real test file remains, stop and re-scope A2.

- [ ] **Step 2: Delete empty directory**

```bash
git rm -r tests/call_bot/scenarios/
```

- [ ] **Step 3: Trainee E2E coverage sanity**

```bash
ls tests/call_bot/features/trainee/ | grep -i "flow\|scenario\|e2e" || echo "no trainee scenario files"
```

If "no trainee scenario files" prints AND nothing in `tests/call_bot/test_integration_smoke.py` is trainee-flow-only, then full trainee E2E coverage is NOT in the repo post-S4c. **Do not add tests in this phase** (zero-new-abstractions rule, §0.3a). Instead, note the gap in PROGRESS.md G4 entry under a new line: "E2E trainee scenario test needed in follow-up phase."

### Task A3: Clean provider wiring, protocols, and orphan source files

**Files:**
- Delete: `call_bot/services/passport_ocr.py`
- Delete: `call_bot/providers/ocr.py`
- Delete: `call_bot/models/ocr.py`
- Delete: `call_bot/services/import_service.py`
- Delete: `call_bot/providers/import_.py`
- Modify: `call_bot/services/protocols.py` — remove `PassportRecognizer` + `CsvImporter` Protocol classes
- Modify: `call_bot/providers/__init__.py::get_all_providers()` — remove `OcrProvider()` + `ImportProvider()` entries
- Modify: `call_bot/providers/manager.py::ManagerProvider` — drop `ManagerBulkWriter`, `ManagerBulkDeleter`, `ManagerActiveWriter` from `AnyOf[...]`
- Modify: `libs/repositories/protocols.py` — delete `ManagerBulkWriter`, `ManagerBulkDeleter`, `ManagerActiveWriter` Protocol classes
- Modify: `call_bot/repositories/manager_repo.py` — delete `upsert_bulk`, `delete_bulk`, `set_active` methods (whose only callers were in `call_bot/features/topic/`; grep-gated per step 3 below)
- Modify: `call_bot/repositories/protocols.py` — delete `ContactBulkWriter` (verified consumer: `ImportService` only), `ContactBulkDeleter` (verified consumer: docstring-only "DevLoadService" — no runtime consumer; `db/seeds/` already deleted in A5), `ContactPhoneBulkWriter` (verified consumer: `ImportService` only)
- Modify: `call_bot/repositories/contact_repo.py` — drop `bulk_insert` (line 167) + `delete_all` (line 302); their only callers were ImportService + seed runner (both gone)
- Modify: `call_bot/repositories/contact_phone_repo.py` — drop `bulk_insert_phones` (line 60); only caller is ImportService (deleted)
- Modify: `call_bot/providers/contact.py::ContactProvider` — drop `ContactBulkWriter, ContactBulkDeleter` from `AnyOf[...]` (lines 34-35)
- Modify: `call_bot/providers/contact_phone.py::ContactPhoneProvider` — drop `ContactPhoneBulkWriter` from `AnyOf[...]` (line 27)
- Modify: `tests/call_bot/repositories/test_contact_repo.py` — drop `isinstance(repo, ContactBulkWriter)` assertion (line 37) + any test for `bulk_insert` / `delete_all`
- Modify: `tests/call_bot/repositories/test_contact_phone_repo.py` — drop `isinstance(phone_repo, ContactPhoneBulkWriter)` assertion (line 41) + any test for `bulk_insert_phones`
- Modify: `tests/call_bot/providers/test_providers.py` — drop `await request.get(ContactBulkWriter)` lookup (line 131)
- Modify: `tests/call_bot/repositories/test_manager_repo.py` — drop `isinstance(manager_repo, ManagerActiveWriter)` assertion (line 40) + any `bulk_upsert` / `bulk_delete` / `set_active` tests
- Modify: `tests/call_bot/providers/test_manager_provider.py` — drop `isinstance(result, ManagerActiveWriter)` assertion (line 50)

- [ ] **Step 1: Delete orphan source files**

```bash
git rm call_bot/services/passport_ocr.py call_bot/providers/ocr.py call_bot/models/ocr.py
git rm call_bot/services/import_service.py call_bot/providers/import_.py
```

- [ ] **Step 2: Edit `call_bot/services/protocols.py`**

Remove the `PassportRecognizer(Protocol)` class block and the `CsvImporter(Protocol)` class block. Remove any now-unused imports.

- [ ] **Step 3: Grep-gated ManagerRepository method pruning**

```bash
grep -rn "\.upsert_bulk\|\.delete_bulk\|\.set_active" --include="*.py" . | grep -v call_bot/features/topic/ | grep -v tests/call_bot/features/topic/ | grep -v tests/call_bot/scenarios/
```

Expected: empty (owner files already deleted in A2). If empty → delete `upsert_bulk` / `delete_bulk` / `set_active` methods from `call_bot/repositories/manager_repo.py` AND remove `ManagerBulkWriter` / `ManagerBulkDeleter` / `ManagerActiveWriter` classes from `libs/repositories/protocols.py` AND drop the three protocols from `call_bot/providers/manager.py::ManagerProvider.AnyOf[...]`. If not empty, re-audit — consumer missed in A2.

- [ ] **Step 4: Grep-gated Contact bulk protocol pruning**

```bash
grep -rn "ContactBulkWriter\|ContactBulkDeleter\|ContactPhoneBulkWriter" --include="*.py" . | grep -v call_bot/repositories/protocols.py | grep -v call_bot/providers/contact
```

Expected: after A2's deletion of `import_service.py` + `import_.py`, remaining hits are only inside `tests/call_bot/` (isinstance asserts) + `call_bot/providers/contact_phone.py:8,27` (ContactPhoneProvider.AnyOf). All are target for deletion in step 5.

- [ ] **Step 5: Delete Contact bulk protocols + methods + Provider AnyOf entries + test asserts**

Edit `call_bot/repositories/protocols.py` — remove `ContactBulkWriter` (lines 79-82), `ContactBulkDeleter` (lines 109-113), `ContactPhoneBulkWriter` (line ~161) class blocks + their entries in `__all__`.

Edit `call_bot/repositories/contact_repo.py` — drop `bulk_insert` (line 167) + `delete_all` (line 302).

Edit `call_bot/repositories/contact_phone_repo.py` — drop `bulk_insert_phones` (line 60).

Edit `call_bot/providers/contact.py` — drop `ContactBulkWriter, ContactBulkDeleter` from AnyOf (lines 34-35) + their imports (lines 11-12).

Edit `call_bot/providers/contact_phone.py` — drop `ContactPhoneBulkWriter` from AnyOf (line 27) + import (line 8).

Edit the 4 test files per the "Files → Modify" list above — drop the isinstance / `request.get(...)` assertions.

- [ ] **Step 6: Remove `OcrProvider` + `ImportProvider` from `call_bot/providers/__init__.py::get_all_providers()`**

```python
# call_bot/providers/__init__.py — remove these two lines:
from call_bot.providers.ocr import OcrProvider
from call_bot.providers.import_ import ImportProvider

# And drop them from the returned list.
```

- [ ] **Step 7: Run lint**

```bash
ruff check call_bot/ libs/ tests/
ruff format --check call_bot/ libs/ tests/
```

Expected: no unused-import errors. Fix any that appear (they're the real measure of what else needs pruning).

- [ ] **Step 8: Run tests**

```bash
pytest tests/call_bot/ tests/libs/ tests/potential/ -x -q
```

Expected: PASS. If tests referencing removed protocols fail, fix the test file by removing the obsolete assertion (the protocol no longer exists; no replacement).

### Task A4: Settings + env-template pruning for owner-only fields

**Files:**
- Modify: `libs/config.py::CallBotConfig` — delete `topic_group_id: int | None = None` (line 20) and `topic_id: int | None = None` (line 45) **iff** A1 step 2 grep shows zero non-owner consumers
- Modify: `tests/libs/test_config.py` — delete tests that assert those fields
- Modify: `.env.example`, `.env.test`, `.env` — remove `CALL__TOPIC_GROUP_ID=...`, `CALL__TOPIC_ID=...` lines

- [ ] **Step 1: Re-run A1 step 2 grep post-A2/A3 deletions**

```bash
grep -rn "\.call\.topic_group_id\|\.call\.topic_id\b" --include="*.py" . | grep -v error_topic
```

Expected: only `libs/config.py` itself + `tests/libs/test_config.py` (and possibly `tests/call_bot/api/test_unitalk.py` if it sets them in a `Settings(call=CallBotConfig(...))` construction).

- [ ] **Step 2: Remove the two fields**

Edit `libs/config.py`. Preserve `error_topic_group_id` + `error_topic_id` (used by `setup_telegram_error_handler`).

- [ ] **Step 3: Update `tests/libs/test_config.py` + any test construction**

Delete the two lines from test `Settings(...)` constructions. Delete any assertion that those fields existed.

- [ ] **Step 4: Update env templates**

```bash
# Edit .env.example and .env.test — remove:
# CALL__TOPIC_GROUP_ID=...
# CALL__TOPIC_ID=...
```

The production `.env` on the deploy server is the operator's responsibility — not committed.

- [ ] **Step 5: Run tests**

```bash
pytest tests/call_bot/ tests/libs/ tests/potential/ -x -q
```

Expected: PASS.

### Task A5: Top-level cruft + empty docs directory + unbuildable-feature spec

**Files:**
- Delete: `test_contacts.csv`, `visa_flows_ukraine.md`, `crm-card-navigation.md`
- Delete: `docs/call/topic/` (empty after owner-UI removal)
- Delete: `docs/call/system/auto-transcription.md` (depends on recorder being deleted in C — but the spec itself is already unbuildable)

- [ ] **Step 1: Verify zero code references**

```bash
grep -rn "test_contacts.csv\|visa_flows_ukraine\|crm-card-navigation\|auto-transcription" --include="*.py" --include="*.md" --include="*.yaml" --include="*.yml" . | grep -v PROGRESS.md | grep -v docs/plans/
```

Expected: empty (or only references inside `docs/plans/` old phase docs which are historical).

- [ ] **Step 2: Delete**

```bash
git rm test_contacts.csv visa_flows_ukraine.md crm-card-navigation.md
git rm -r docs/call/topic/
git rm docs/call/system/auto-transcription.md
```

- [ ] **Step 3: Confirm `docs/call/topic/` was empty before delete**

```bash
ls docs/call/topic/ 2>&1
```

Expected: error message (directory already gone from step 2). If `ls` succeeded before step 2, confirm only a `.gitkeep` or similar was inside. Otherwise stop and re-scope.

### Task A6: End of sub-phase A — lint + test + commit

- [ ] **Step 1: Run full check**

```bash
ruff check . && ruff format --check . && pytest tests/call_bot/ tests/libs/ tests/potential/ -q
```

Expected: all green. Count dropped tests — estimate 841 (test_manager_flow) + 500+ (test_topic_flow) + ~80 (test_passport_ocr + test_import_service) + topic test tree ~150 = significant drop; the remaining count should roughly equal `pre-A-count - deleted`.

- [ ] **Step 2: Commit**

```bash
git add -A
git commit -m "refactor(S4c-A): remove call_bot owner UI and its dependencies

- Delete call_bot/features/topic/ (owner supergroup topic handlers)
- Delete call_bot/services/{passport_ocr,import_service}.py + providers
- Delete ManagerBulkWriter/BulkDeleter/ActiveWriter Protocols + repo methods
- Delete PassportRecognizer + CsvImporter Protocols
- Delete OcrProvider + ImportProvider from call_bot provider set
- Drop Settings.call.topic_group_id / topic_id (owner-only)
- Delete test_contacts.csv, visa_flows_ukraine.md, crm-card-navigation.md
- Delete docs/call/topic/ (empty) + docs/call/system/auto-transcription.md

Prerequisite for Phase S4c sub-phases C, E: owner topic was the last
call_bot consumer of libs/common/provide_menu, libs/common/clear_handler,
libs/middleware/feature/topic_access, and libs/providers/ocr.
"
```

---

## 3. Sub-phase B — deployment/ flatten

Runs before C so later deployment-related rule edits operate on the new path.

### Task B1: Move `deployment/call-bot/*` up one level

**Files:**
- Move: `deployment/call-bot/Dockerfile` → `deployment/Dockerfile`
- Move: `deployment/call-bot/compose.yaml` → `deployment/compose.yaml`
- Move: `deployment/call-bot/Caddyfile` → `deployment/Caddyfile`
- Move: `deployment/call-bot/watchdog/` → `deployment/watchdog/`
- Move: `deployment/call-bot/backup/` → `deployment/backup/`
- Delete: `deployment/call-bot/` (empty)

- [ ] **Step 1: Confirm source layout**

```bash
ls deployment/call-bot/
```

Expected: `Caddyfile`, `Dockerfile`, `backup/`, `compose.yaml`, `watchdog/`. If different, re-audit.

- [ ] **Step 2: `git mv` each item**

```bash
git mv deployment/call-bot/Dockerfile deployment/Dockerfile
git mv deployment/call-bot/compose.yaml deployment/compose.yaml
git mv deployment/call-bot/Caddyfile deployment/Caddyfile
git mv deployment/call-bot/watchdog deployment/watchdog
git mv deployment/call-bot/backup deployment/backup
rmdir deployment/call-bot
```

- [ ] **Step 3: Verify**

```bash
ls deployment/ && [ ! -d deployment/call-bot ] && echo "OK: flattened"
```

Expected: `Caddyfile  Dockerfile  backup  compose.yaml  watchdog` then `OK: flattened`.

### Task B2: Update `.github/workflows/deploy.yml` paths

**Files:**
- Modify: `.github/workflows/deploy.yml`

- [ ] **Step 1: Grep current references**

```bash
grep -n "deployment/call-bot" .github/workflows/deploy.yml
```

Expected: 3 hits approximately at lines 77, 99, 107.

- [ ] **Step 2: Edit `.github/workflows/deploy.yml`**

Replace every `deployment/call-bot/` → `deployment/` and every standalone `deployment/call-bot` → `deployment`. Pay attention to line 107 (multi-path comma list).

- [ ] **Step 3: Re-grep to confirm clean**

```bash
grep -rn "deployment/call-bot" . --include="*.yml" --include="*.yaml" --include="*.sh" --include="Dockerfile*" --include="Caddyfile"
```

Expected: empty (PM-S4c-6 gate).

- [ ] **Step 4: YAML sanity-check (per §10.4)**

```bash
python -c "import yaml; yaml.safe_load(open('.github/workflows/deploy.yml'))" && echo "OK"
```

Expected: `OK`. If the script prints a YAML parse error, the edit broke quoting / indentation — revert and re-apply carefully.

### Task B3: Audit moved files for internal `call-bot/` references

**Files:**
- Audit: `deployment/Dockerfile`, `deployment/compose.yaml`, `deployment/Caddyfile`, `deployment/watchdog/Dockerfile`, `deployment/backup/*.sh`

- [ ] **Step 1: Grep all moved files**

```bash
grep -n "call-bot" deployment/Dockerfile deployment/compose.yaml deployment/Caddyfile deployment/watchdog/Dockerfile deployment/backup/*.sh 2>&1 | head -50
```

Expected: empty. If any path or env references `call-bot/` internally (unlikely — `Dockerfile` COPY paths are root-relative), edit to drop `call-bot/` segment.

- [ ] **Step 2: Validate compose config**

```bash
docker compose -f deployment/compose.yaml config > /dev/null && docker compose -f deployment/compose.yaml config --services
```

Expected: exit 0; second command lists services (`postgres`, `redis`, `api`, `caddy`, `watchdog`). Missing service = volume or build-context path references broken call-bot/ — investigate.

### Task B4: End of sub-phase B — commit

- [ ] **Step 1: Run tests** (smoke; deployment flatten is non-functional to runtime tests)

```bash
pytest tests/call_bot/ tests/libs/ tests/potential/ -q
```

Expected: PASS.

- [ ] **Step 2: Commit**

```bash
git add -A
git commit -m "refactor(S4c-B): flatten deployment/call-bot/ to deployment/

Move Dockerfile, compose.yaml, Caddyfile, watchdog/, backup/ up one
level. Update .github/workflows/deploy.yml paths. Single-bot codebase
no longer needs deployment/call-bot/ nesting.
"
```

---

## 4. Sub-phase C — unitalk_recorder + SSE infrastructure removal

### Task C1: Delete recorder client + SSE endpoints + CALL_NEW dispatch

**Files:**
- Delete: `unitalk_recorder/` (entire tree)
- Delete: `call_bot/api/routes/call_events.py`
- Delete: `call_bot/api/routes/call_new.py`
- Delete: `tests/call_bot/api/test_call_events.py`
- Delete: `tests/call_bot/api/test_call_event_publish.py`
- Delete: `tests/call_bot/api/test_call_new.py` (grep-gated — only if present)
- Modify: `call_bot/api/routes/__init__.py` — remove `from call_bot.api.routes.call_new import handle_call_new` (line 13) and the CALL_NEW dispatch branch (lines 67-68)
- Modify: `call_bot/api/routes/call_end.py` — remove `from call_bot.api.routes.call_events import publish_call_event` (line 13) and the `await publish_call_event(...)` call at ~line 173
- Modify: `call_bot/api/routes/call_answer.py` — same treatment (line 13 import, ~line 63 call)
- Modify: `main.py` — remove `from call_bot.api.routes.call_events import router as call_events_router` (line 25) and the `app.include_router(call_events_router)` call
- Modify: `tests/call_bot/api/test_call_end.py` — remove assertions that `publish_call_event` was awaited; keep core behaviour tests
- Modify: `tests/call_bot/api/test_call_answer.py` — same treatment

- [ ] **Step 1: Delete files/dirs**

```bash
git rm -r unitalk_recorder/
git rm call_bot/api/routes/call_events.py call_bot/api/routes/call_new.py
git rm tests/call_bot/api/test_call_events.py tests/call_bot/api/test_call_event_publish.py
[ -f tests/call_bot/api/test_call_new.py ] && git rm tests/call_bot/api/test_call_new.py || true
```

- [ ] **Step 2: Edit `call_bot/api/routes/__init__.py`**

Remove the `handle_call_new` import. Remove the CALL_NEW dispatch branch. CALL_NEW / CALL_START payloads fall through to the existing logging branch (same treatment as `CALL_TRANSFER`). Also remove `parse_meta` / `publish_call_event` imports if now unused (ruff F401 will catch this in step 7).

**IMPORTANT (per §10.3):** after the edit, the handler MUST still return HTTP 200 for CALL_NEW / CALL_START / CALL_TRANSFER payloads (log-only events). Unitalk re-sends on non-2xx responses, so returning 4xx/5xx creates a retry storm. Verify by reading the final state of `__init__.py`: the unknown-event fallthrough branch returns `{"ok": True}` or equivalent 200-response. If the fallthrough currently raises `HTTPException(400)`, convert to `logger.info("unknown_event", event=payload.event); return {"ok": True}` in this step.

- [ ] **Step 3: Edit `call_bot/api/routes/call_end.py`**

Remove the `publish_call_event` import and the `await publish_call_event(...)` call. Disposition, `mark_called`, card render STAY.

After removing the await, grep the file for orphan INFO logs tied to the publish (e.g. `logger.info("call_event_published", ...)`) — delete those too. Per §10.7, they're no longer meaningful without the publish.

- [ ] **Step 4: Edit `call_bot/api/routes/call_answer.py`**

Same treatment. `answered=True` flag + card re-render logic stays. Same orphan-log grep.

- [ ] **Step 5: Edit `main.py`**

Remove `from call_bot.api.routes.call_events import router as call_events_router` and the `include_router(call_events_router)` call.

- [ ] **Step 6: Lint**

```bash
ruff check call_bot/ main.py tests/call_bot/
```

Expected: 0 errors. If unused imports surface (`parse_meta`, `handle_call_new`, `Redis` no longer needed on a handler), remove them.

- [ ] **Step 7: Edit test assertions**

`tests/call_bot/api/test_call_end.py` + `tests/call_bot/api/test_call_answer.py` — remove the `publish_call_event_mock.assert_awaited_once_with(...)` (or similar) assertions. Keep everything else.

- [ ] **Step 8: Run tests**

```bash
pytest tests/call_bot/api/ tests/call_bot/ tests/libs/ tests/potential/ -q
```

Expected: PASS. Failures here are likely test assertions that still expect Redis pub/sub side-effects — remove those assertions.

### Task C2: Settings + env-template pruning for `sse_secret`

**Files:**
- Modify: `libs/config.py::CallBotConfig` — delete `sse_secret: str = ""` (line 37)
- Modify: `tests/libs/test_config.py` — delete any test that asserts `sse_secret`
- Modify: `.env.example`, `.env.test` — remove `CALL__SSE_SECRET=...` if present

- [ ] **Step 1: Grep other consumers**

```bash
grep -rn "sse_secret\|SSE_SECRET\|recording_dir\|RECORDER_" --include="*.py" --include="*.md" --include="*.yaml" --include="*.yml" --include="*.example" --include="*.test" --include=".env*" .
```

Expected: only `libs/config.py`, test configs, env files, `docs/plans/`, `PROGRESS.md`. After edits, only `docs/plans/` + `PROGRESS.md` (historical).

- [ ] **Step 2: Edit `libs/config.py`**

Remove the `sse_secret` line.

- [ ] **Step 3: Edit env templates**

Remove `CALL__SSE_SECRET=...` from `.env.example` and `.env.test`.

- [ ] **Step 4: Edit `tests/libs/test_config.py`**

Remove any assertion of `sse_secret`.

- [ ] **Step 5: Run tests**

```bash
pytest tests/libs/ tests/call_bot/ tests/potential/ -q
```

Expected: PASS.

### Task C3: End of sub-phase C — commit

- [ ] **Step 1: Smoke**

```bash
ruff check . && ruff format --check . && pytest tests/call_bot/ tests/libs/ tests/potential/ -q
```

Expected: green.

- [ ] **Step 2: Commit**

```bash
git add -A
git commit -m "refactor(S4c-C): remove unitalk_recorder + SSE infrastructure

- Delete unitalk_recorder/ (recorder client no longer used)
- Delete call_bot/api/routes/{call_events,call_new}.py
- Strip publish_call_event from call_end + call_answer webhook handlers
- Remove CALL_NEW dispatch branch from webhook router
- Drop Settings.call.sse_secret + CALL__SSE_SECRET env
- Drop recorder-related tests

CALL_NEW/CALL_START/CALL_TRANSFER webhook events now fall through the
logging-only branch — no bot UI impact.
"
```

---

## 5. Sub-phase D — visa_bot removal

Deletes the entire second bot + all remote-Postgres infrastructure. Unlocks sub-phase E.

### Task D1: Delete `visa_bot/` source + tests + Supabase config + legacy migration dirs

**Files:**
- Delete: `visa_bot/` (entire tree)
- Delete: `tests/visa_bot/` (entire tree)
- Delete: `supabase/` (config.toml + 25 migration files)
- Delete: `db/migrations/visa_bot/` (orphan — not in MIGRATION_NAMESPACES)
- Delete: `db/migrations/libs/` (orphan — not in MIGRATION_NAMESPACES)

- [ ] **Step 1: Confirm `MIGRATION_NAMESPACES` doesn't include `visa_bot` or `libs`**

```bash
grep -n "MIGRATION_NAMESPACES" db/migrate.py
```

Expected: shows dict with only `"call_bot"` + `"potential"`. PM-S4c-3 gate.

- [ ] **Step 2: Delete directories**

```bash
git rm -r visa_bot/ tests/visa_bot/ supabase/ db/migrations/visa_bot/ db/migrations/libs/
```

- [ ] **Step 3: Lint** — many consumers just disappeared

```bash
ruff check main.py tests/ libs/ call_bot/ potential/ 2>&1 | head -50
```

Expected: several import errors pointing to `main.py` (`discover_visa_features`, `get_visa_providers`), `tests/conftest.py` (`supabase` fixture). Fix in D2.

### Task D2: Scrub visa_bot references from `main.py` + `tests/conftest.py`

**Files:**
- Modify: `main.py` — remove `from visa_bot.features import auto_discover as discover_visa_features`, `from visa_bot.providers import get_all_providers as get_visa_providers` (lines 42-43), `discover_visa_features(container)` call in lifespan, and `get_visa_providers()` splat in `make_async_container(...)`
- Modify: `tests/conftest.py` — delete the `supabase` fixture (and any imports it uses)

- [ ] **Step 1: Edit `main.py`**

Grep first:

```bash
grep -n "visa_bot\|discover_visa\|get_visa_providers" main.py
```

Remove all hits. Lifespan discover-loop becomes call_bot + potential only.

- [ ] **Step 2: Edit `tests/conftest.py`**

Grep:

```bash
grep -n "supabase\|acreate_client" tests/conftest.py
```

Delete the `supabase` fixture body + imports. PM-S4c-9 gate — verify no other fixture depends on it.

- [ ] **Step 3: Run tests**

```bash
pytest tests/call_bot/ tests/libs/ tests/potential/ -q
```

Expected: PASS. Failures likely mean a consumer outside visa_bot was still using `AsyncClient` or a visa import — investigate.

### Task D3: End of sub-phase D — commit

- [ ] **Step 1: Smoke**

```bash
ruff check . && ruff format --check . && pytest tests/call_bot/ tests/libs/ tests/potential/ -q
```

Expected: green.

- [ ] **Step 2: Commit**

```bash
git add -A
git commit -m "refactor(S4c-D): remove visa_bot + Supabase CLI config

- Delete visa_bot/ (3835 LoC second bot)
- Delete tests/visa_bot/
- Delete supabase/ (CLI config + 25 migrations — visa_bot only)
- Delete db/migrations/{visa_bot,libs}/ (orphan dirs, not in MIGRATION_NAMESPACES)
- Scrub visa discover/providers from main.py
- Delete supabase fixture from tests/conftest.py

docs/visa/ kept as specs for future rewrite (handled in sub-phase G).
"
```

---

## 6. Sub-phase E — libs/ dead-code removal

A + C + D have removed the last consumers. Now safely delete the shared modules.

### Task E1: Delete `libs/ocr/` + `libs/providers/ocr.py` + tests + test_errors.py OCR clauses

**Files:**
- Delete: `libs/ocr/` (6 files)
- Delete: `tests/libs/ocr/` (all 3+ files)
- Delete: `libs/providers/ocr.py` (`OcrInfraProvider`)
- Modify: `libs/providers/__init__.py::get_libs_providers()` — remove `OcrInfraProvider()` entry; result is `[InfraProvider()]`
- Modify: `tests/libs/providers/test_libs_providers.py` — either delete (if sole content is asserting OcrInfraProvider membership) or slim to InfraProvider-only
- Modify: `tests/libs/test_errors.py` — remove `from libs.ocr.errors import OcrApiError, OcrExtractionError` (line 16) + lines 56, 73 assertions on OcrExtractionError/OcrApiError. Keep BaseAppError/UserError/InfraError hierarchy tests (PM-S4c-7 gate).

- [ ] **Step 1: Pre-check consumer-zero**

```bash
grep -rn "from libs.ocr\|import libs.ocr\|TextractService\|GeminiService\b\|OcrPipeline\|OcrApiError\|OcrExtractionError" --include="*.py" .
```

Expected: only `libs/ocr/*`, `libs/providers/ocr.py`, `tests/libs/ocr/*`, `tests/libs/test_errors.py`. If any other file shows → stop, there's a missed consumer.

- [ ] **Step 2: Delete**

```bash
git rm -r libs/ocr/ tests/libs/ocr/
git rm libs/providers/ocr.py
```

- [ ] **Step 3: Edit `libs/providers/__init__.py`**

```python
from libs.providers.infra import InfraProvider
# (drop OcrInfraProvider import)

def get_libs_providers() -> list[Provider]:
    return [InfraProvider()]
```

- [ ] **Step 4: Edit `tests/libs/providers/test_libs_providers.py`**

If the file asserted a list containing `OcrInfraProvider`, reduce to asserting `[InfraProvider()]`. If it was solely about OcrInfraProvider, delete the file.

- [ ] **Step 5: Edit `tests/libs/test_errors.py` (per §10.2)**

Remove the OCR import line (line 16: `from libs.ocr.errors import OcrApiError, OcrExtractionError`) and the two OCR-specific assertions (lines 56 + 73).

**Preserve** all tests for the base hierarchy: `BaseAppError`, `UserError`, `InfraError`, and the `CallBotError = BaseAppError` alias if present. These remain the active error hierarchy after the phase.

Pre-edit grep to lock in what stays:

```bash
grep -n "BaseAppError\|UserError\|InfraError\|CallBotError" tests/libs/test_errors.py
```

Every match on these four classes stays. Only OCR imports + OCR-specific isinstance / issubclass assertions are deleted.

- [ ] **Step 6: Run tests**

```bash
pytest tests/libs/ tests/call_bot/ tests/potential/ -q
```

Expected: PASS.

### Task E2: Delete `libs/common/{provide_menu,clear_handler}.py` + tests

**Files:**
- Delete: `libs/common/provide_menu.py`
- Delete: `tests/libs/common/test_provide_menu.py`
- Delete: `tests/libs/common/test_provide_menu_resilience.py`
- Delete: `libs/common/clear_handler.py`
- Delete: `tests/libs/common/test_clear_handler.py`

- [ ] **Step 1: Pre-check consumer-zero**

```bash
grep -rn "from libs.common.provide_menu\|import libs.common.provide_menu\|from libs.common.clear_handler\|import libs.common.clear_handler\|provide_menu\b\|create_clear_router" --include="*.py" .
```

Expected: only the two libs files themselves + their tests. Anything else = missed consumer (likely `visa_bot/features/topic/__init__.py` if D was incomplete).

- [ ] **Step 2: Delete**

```bash
git rm libs/common/provide_menu.py libs/common/clear_handler.py
git rm tests/libs/common/test_provide_menu.py tests/libs/common/test_provide_menu_resilience.py
git rm tests/libs/common/test_clear_handler.py
```

- [ ] **Step 3: Run tests**

```bash
pytest tests/libs/ -q
```

Expected: PASS.

### Task E3: Delete `libs/middleware/feature/topic_access.py` + re-exports

**Files:**
- Delete: `libs/middleware/feature/topic_access.py`
- Modify: `libs/middleware/__init__.py` — remove `TopicAccessMiddleware` re-export (if present)
- Delete: `tests/libs/middleware/test_topic_access*` (grep-gated)

- [ ] **Step 1: Pre-check consumer-zero**

```bash
grep -rn "TopicAccessMiddleware\|from libs.middleware.feature.topic_access" --include="*.py" .
```

Expected: only the source file + its tests. If any runtime file still imports it, A or D is incomplete.

- [ ] **Step 2: Delete**

```bash
git rm libs/middleware/feature/topic_access.py
# Any remaining tests:
ls tests/libs/middleware/test_topic_access* 2>&1 | head -3
# Delete matching files.
```

- [ ] **Step 3: Edit `libs/middleware/__init__.py`**

Remove the re-export line. Grep:

```bash
grep -n "TopicAccessMiddleware" libs/middleware/__init__.py
```

Expected: empty after edit.

- [ ] **Step 4: Run tests**

```bash
pytest tests/libs/ tests/call_bot/ tests/potential/ -q
```

Expected: PASS.

### Task E4: Drop Supabase AsyncClient from `InfraProvider`

**Files:**
- Modify: `libs/providers/infra.py` — remove `get_supabase(settings)` `@provide` method + `from supabase import AsyncClient, acreate_client` import
- Modify: `tests/libs/providers/test_infra_provider.py` — remove the Supabase AsyncClient resolution test; keep tests for Settings, Pool, Bot, Redis

- [ ] **Step 1: Pre-check consumer-zero**

```bash
grep -rn "AsyncClient\b\|acreate_client\b" --include="*.py" . | grep -v .venv
```

Expected: empty. PM-S4c-5 gate. If any Python file imports `AsyncClient` or `acreate_client` after D, that's a dangling reference.

- [ ] **Step 2: Edit `libs/providers/infra.py`**

Remove the import line and the `get_supabase` `@provide` method.

- [ ] **Step 3: Edit `tests/libs/providers/test_infra_provider.py`**

Remove the `AsyncClient` resolution test. Keep all other tests.

- [ ] **Step 4: Run tests**

```bash
pytest tests/libs/ tests/call_bot/ tests/potential/ -q
```

Expected: PASS.

### Task E5: End of sub-phase E — commit

- [ ] **Step 1: Final lint + smoke**

```bash
ruff check . && ruff format --check . && pytest tests/call_bot/ tests/libs/ tests/potential/ -q
```

Expected: green.

- [ ] **Step 2: Manual boot smoke (PM-S4c-10)**

```bash
ENV=test timeout 10 uvicorn main:create_app --factory --port 18080 --log-level warning 2>&1 | head -30 || true
```

Expected: startup log lines through lifespan. If uvicorn crashes at import time, an orphan `from libs.ocr...` or similar is left. Fix before committing.

- [ ] **Step 3: Commit**

```bash
git add -A
git commit -m "refactor(S4c-E): remove dead shared code in libs/

- Delete libs/ocr/ (TextractService, GeminiService, OcrPipeline, errors,
  templates) + OcrInfraProvider + tests
- Delete libs/common/{provide_menu,clear_handler}.py + tests
- Delete libs/middleware/feature/topic_access.py + tests
- Drop Supabase AsyncClient from InfraProvider + import
- Slim tests/libs/test_errors.py to core hierarchy (drop OCR clauses)

Shared code is now strictly what potential/ + call_bot/ runtime use.
"
```

---

## 7. Sub-phase F — Settings, deps, env templates

Final config + dependency clean-up. All 13 `Settings(...)` test constructions get trimmed in ONE commit (PM-S4c-2).

### Task F1: Drop `Settings.supabase_url` + `Settings.supabase_key`

**Files:**
- Modify: `libs/config.py::Settings` — delete `supabase_url: str`, `supabase_key: str` (lines 67-68)
- Modify: 13 test files — remove `supabase_url=...`, `supabase_key=...` from every `Settings(...)` constructor

- [ ] **Step 1: Final grep before edit**

```bash
grep -rn "supabase_url\|supabase_key" --include="*.py" .
```

Expected: `libs/config.py` (the definition) + ~13 test files with kwargs. PM-S4c-5 gate.

- [ ] **Step 2: Edit `libs/config.py`**

Remove the two field declarations. Pydantic `BaseSettings` picks up remaining fields correctly.

- [ ] **Step 3: Sweep test files IN ONE EDIT BURST (PM-S4c-2)**

For each of these 13 files, remove `supabase_url=...` and `supabase_key=...` from every `Settings(...)` call:

```
tests/libs/test_config.py
tests/call_bot/test_integration_smoke.py  (if not already deleted per A6)
tests/potential/providers/test_providers.py
tests/potential/providers/test_llm_normalizer_provider.py
tests/call_bot/api/webapp/test_contact.py
tests/call_bot/api/test_unitalk.py
tests/call_bot/api/webapp/test_form.py
tests/call_bot/api/test_app.py
tests/call_bot/providers/test_unitalk_provider.py
tests/call_bot/api/webapp/test_error.py
```

(After A6's integration smoke audit, list may be 10–12 files.)

- [ ] **Step 4: Run tests**

```bash
pytest tests/call_bot/ tests/libs/ tests/potential/ -q
```

Expected: PASS. Failures = a `Settings(supabase_url=...)` was missed. Find via `pytest -q 2>&1 | grep ValidationError`.

### Task F2: Drop `Settings.aws_textract_*`

**Files:**
- Modify: `libs/config.py::Settings` — delete `aws_textract_access_key_id`, `aws_textract_secret_access_key`, `aws_textract_region_name` (lines 82-84)
- Modify: `tests/libs/test_config.py` — delete `test_aws_textract_field_names` test + any other assertions on these fields
- Modify: `.env.example` — remove `AWS_TEXTRACT_ACCESS_KEY_ID=...`, `AWS_TEXTRACT_SECRET_ACCESS_KEY=...`, `AWS_TEXTRACT_REGION_NAME=...` (lines 30-33)
- Modify: `.env.test` — same
- (Prod `.env` on the server — operator job; NOT committed)

- [ ] **Step 1: Grep**

```bash
grep -rn "aws_textract\|AWS_TEXTRACT" --include="*.py" --include="*.example" --include="*.test" --include=".env*" .
```

Expected: `libs/config.py`, `tests/libs/test_config.py`, env templates.

- [ ] **Step 2: Edit**

Remove the three `libs/config.py` fields. Remove the test method. Edit `.env.example` + `.env.test`.

- [ ] **Step 3: Test**

```bash
pytest tests/libs/ tests/call_bot/ tests/potential/ -q
```

Expected: PASS.

### Task F3: `pyproject.toml` dependency pruning + filter warnings

**Files:**
- Modify: `pyproject.toml`

- [ ] **Step 1: Final grep of import-site usage (PM-S4c-5)**

```bash
grep -rn "import boto3\|from PIL\|from botocore\|import supabase\|from supabase\|from aiogram_dialog\|import email_validator\|from email_validator" --include="*.py" .
```

Expected: empty. If any hit, the deletion sub-phase that should have removed the consumer is incomplete — do NOT edit `pyproject.toml` until resolved.

- [ ] **Step 2: Remove from `[project.dependencies]`**

Remove lines matching (keep aiogram, aiogram-calendar, dishka, httpx, pydantic, pydantic-settings, redis, stamina, structlog, cachetools, google-genai, fastapi, uvicorn, uvloop, asyncpg, phonenumbers, stamina, python-dotenv, etc.):

```
"supabase>=2.28.0"
"boto3>=1.35.0"
"Pillow>=11.0.0"
"boto3-stubs~=1.42.63"
"email-validator>=2.0.0"
```

- [ ] **Step 3: Remove from `[dependency-groups].dev`**

```
"types-boto3>=1.35.0"
"aiogram-dialog>=2.5.0"
```

- [ ] **Step 4: Remove `filterwarnings` entries**

```
"ignore::DeprecationWarning:supabase"
```

- [ ] **Step 5: Sync**

```bash
uv sync --extra dev
```

Expected: successful resolver run. If it fails, either a still-needed package transitively depended on a removed one (re-audit) or a removed package had a hash pin that needs updating.

- [ ] **Step 6: Run tests**

```bash
pytest tests/call_bot/ tests/libs/ tests/potential/ -q
```

Expected: PASS.

### Task F4: End of sub-phase F — commit

- [ ] **Step 1: Smoke**

```bash
ruff check . && ruff format --check . && pytest tests/call_bot/ tests/libs/ tests/potential/ -q
```

Expected: green.

- [ ] **Step 2: Commit**

```bash
git add -A
git commit -m "chore(S4c-F): prune Settings fields, env templates, deps

- Drop Settings.supabase_url / supabase_key (visa_bot only consumers)
- Drop Settings.aws_textract_{access_key,secret,region} (OCR only)
- Remove supabase, boto3, Pillow, boto3-stubs, email-validator from deps
- Remove types-boto3, aiogram-dialog from dev deps
- Drop supabase DeprecationWarning filter
- Scrub .env.example + .env.test of removed env vars
- Update all 10+ Settings(...) test constructions in one sweep

GEMINI_API_KEY kept (potential/services/llm_normalizer.py).
"
```

---

## 8. Sub-phase G — Specs + rules cleanup + PROGRESS entry

Lots of doc edits, zero code change. Single commit at the end.

### Task G1: `.claude/rules/*` edits

**Files:**
- Delete: `.claude/rules/topic-handlers.md` (no remaining supergroup-topic feature)
- Modify: `.claude/rules/project-structure.md` — delete visa_bot tree, unitalk_recorder tree, libs/ocr tree, libs/common/{provide_menu,clear_handler}, libs/middleware/feature/topic_access, call_bot/api/routes/{call_events,call_new}.py, tests/visa_bot, tests/libs/ocr, tests/libs/common/test_provide_menu*/test_clear_handler, deployment/call-bot → deployment/*
- Modify: `.claude/rules/middleware.md §19` — remove the "Supergroup forum topic" row; drop TopicAccessMiddleware mentions everywhere
- Modify: `.claude/rules/dependency-injection.md` — remove OcrInfraProvider, VisaOcrProvider, AddGirlProvider, GirlProvider, all visa providers, Supabase AsyncClient mentions
- Modify: `.claude/rules/database.md` — delete section #14 (Supabase CLI migrations); drop "visa_bot — Supabase" references
- Modify: `.claude/rules/handlers.md` — scrub visa_bot handler mentions
- Modify: `.claude/rules/security.md` — audit for Supabase-specific guidance (keep generic SQL param + secrets rules)
- Modify: `.claude/rules/testing.md` — drop visa_bot test scope row; update the "call_bot work" line
- Modify: `.claude/rules/main.md` — drop CALL_NEW + call_events.py + call_new.py from webhook-routes section
- Modify: `.claude/rules/dev-setup.md` — delete the "Audio recorder (unitalk_recorder/)" section
- Modify: `.claude/rules/unitalk-api.md` — drop CALL_NEW + CALL_START rows from webhook-events table; revise `Cause code reliability` section if it mentioned FAIL/41 as dead number (Phase 83 already handles that, but verify)
- Modify: `.claude/rules/development-plan.md` — mark S4c DONE; delete visa_bot V4b–V14 phases section; shrink S4c section to 1–3 lines pointing at the plan doc + commits
- Modify: `.claude/rules/architecture.md` — audit for visa_bot mentions (architecture is generic — likely no change)

- [ ] **Step 1: Delete topic-handlers.md**

```bash
git rm .claude/rules/topic-handlers.md
```

- [ ] **Step 2: Edit each rule file in turn**

For each file listed above, read it, remove the flagged lines/sections, save. Markdown formatting rule: per CLAUDE.md, no blank lines between items in `.claude/rules/*.md` except before tables and section headers.

- [ ] **Step 3: Verify zero stale references**

```bash
grep -rn "visa_bot\|unitalk_recorder\|libs/ocr\|libs.ocr\|OcrInfraProvider\|TopicAccessMiddleware\|call_events\|call_new\|publish_call_event\|supabase_url\|supabase_key\|boto3\|Pillow\|aiogram_dialog\|email_validator\|topic-handlers" .claude/rules/ CLAUDE.md
```

Expected: only legit refs — e.g. `visa_bot` may still appear in `development-plan.md` inside an S4c-retrospective line noting "visa_bot deleted in S4c". All operational references must be gone.

### Task G2: Update `CLAUDE.md`

**Files:**
- Modify: `CLAUDE.md`

- [ ] **Step 1: Edit "Test execution" section**

```markdown
**During call_bot development:** `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15 sec).
**Full suite (before merge to main):** `pytest tests/` (~45 sec).
```

(Drop `Do NOT run visa_bot tests.` line — no visa_bot to not-run.)

- [ ] **Step 2: Drop `## Two backends` mentions, Supabase references, `visa_bot work:` line**

- [ ] **Step 3: Grep**

```bash
grep -n "visa_bot\|tests/visa_bot\|supabase\|Supabase\|aiogram_dialog" CLAUDE.md
```

Expected: empty (or only grandfathered mentions in a quoted historical line if any).

### Task G3: `docs/` edits

**Files:**
- Modify: `docs/visa/architecture.md` — add a banner at the top:
  ```markdown
  **Status:** rewrite from scratch planned. Current codebase contains no visa_bot implementation. These specs are preserved for the future rewrite.
  ```
- Audit: `docs/call/` — grep for `visa_bot` cross-refs

- [ ] **Step 1: Add banner to `docs/visa/architecture.md`**

- [ ] **Step 2: Grep `docs/call/`**

```bash
grep -rn "visa_bot\|visa-bot\|visa/" docs/call/
```

Fix any operational cross-ref; historical-plan references are fine.

### Task G4: `PROGRESS.md` entry for Phase S4c

**Files:**
- Modify: `PROGRESS.md`

- [ ] **Step 1: Prepend a new section** (PROGRESS.md is chronological newest-first):

```markdown
## Phase S4c: Major Cleanup — owner UI + recorder + visa_bot + dead libs + deployment flatten (2026-04-22)
**Date:** 2026-04-22
**Goal:** Collapse to single-bot codebase (call_bot + potential + libs).
**Plan:** `docs/plans/2026-04-22-phase-s4c-major-cleanup.md` (7 sub-phases, 20+ TDD tasks, 10 pre-mortem items).

### Sub-phases
- **A — call_bot owner UI removal**: delete call_bot/features/topic/, passport OCR + ImportService + providers, owner-only Manager protocols, Settings.call.topic_group_id/topic_id, 3 top-level cruft files, docs/call/topic/, docs/call/system/auto-transcription.md.
- **B — deployment/ flatten**: move deployment/call-bot/* up one level; update .github/workflows/deploy.yml.
- **C — unitalk_recorder + SSE**: delete unitalk_recorder/, call_events.py, call_new.py, CALL_NEW dispatch; strip publish_call_event calls; drop Settings.call.sse_secret.
- **D — visa_bot**: delete visa_bot/ (3835 LoC), tests/visa_bot/, supabase/ (CLI + 25 migrations), db/migrations/{visa_bot,libs}/ orphan dirs; scrub main.py visa imports; delete supabase test fixture.
- **E — libs/ dead code**: delete libs/ocr/, libs/providers/ocr.py (OcrInfraProvider), libs/common/{provide_menu,clear_handler}.py, libs/middleware/feature/topic_access.py; drop Supabase AsyncClient from InfraProvider; slim tests/libs/test_errors.py.
- **F — Settings + deps**: drop supabase_url/key + aws_textract_*; remove supabase/boto3/Pillow/boto3-stubs/email-validator deps, types-boto3 + aiogram-dialog dev-deps; scrub .env templates; sweep 10+ Settings(...) test constructions.
- **G — Specs + rules**: delete .claude/rules/topic-handlers.md; scrub all visa_bot + OCR + Supabase + recorder references across .claude/rules/*.md, CLAUDE.md; add docs/visa/architecture.md status banner; update PROGRESS.md + development-plan.md.

### Test results
<filled in post-run — expect substantial test count drop (~1700 → ~1200 approximate).>

### Boundary invariants preserved
call_bot trainee /start / contact call / disposition / webapp form; potential pipeline S1b–S4b; CALL_END + CALL_ANSWER webhook; setup_bot_info + setup_telegram_error_handler; Dishka container wiring; libs/flows, libs/i18n, libs/telegram, google-genai + GeminiLLMNormalizer.
```

- [ ] **Step 2: Fill in test count + commit SHAs post-execution**

### Task G5: End of sub-phase G — commit

- [ ] **Step 1: Full validation**

```bash
ruff check . && ruff format --check . && pytest tests/call_bot/ tests/libs/ tests/potential/ -q && mypy --ignore-missing-imports main.py libs/ call_bot/ potential/
```

Expected: green across all four.

- [ ] **Step 2: Manual boot smoke (final gate)**

```bash
ENV=test timeout 12 uvicorn main:create_app --factory --port 18080 --log-level warning 2>&1 | head -40 || true
```

Expected: successful startup through lifespan (migrations applied, setup_bot_info, etc.).

- [ ] **Step 3: Docker compose config**

```bash
docker compose -f deployment/compose.yaml config > /dev/null
```

Expected: exit 0.

- [ ] **Step 4: Final test count for PROGRESS entry (per §10.9)**

```bash
pytest tests/ -q --collect-only 2>&1 | tail -10
```

Record the "X tests collected" line. Write the number into PROGRESS.md G4's `Test results` block. If the count dropped more than ~55% from the pre-S4c baseline of ~1714 (i.e. below ~770), flag in the commit message body with a one-liner: "Test count: BEFORE → AFTER (note unusual drop if applicable)".

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "docs(S4c-G): specs + rules cleanup + PROGRESS entry

- Delete .claude/rules/topic-handlers.md (no remaining feature)
- Scrub visa_bot / recorder / OCR / Supabase refs from .claude/rules/*
- Drop 'Supergroup forum topic' row from middleware.md §19
- Update CLAUDE.md test-scope to single-domain
- docs/visa/architecture.md status banner (specs-only)
- PROGRESS.md entry for Phase S4c
"
```

---

## 9. Post-work sequence (MANDATORY per CLAUDE.md)

After sub-phase G commit lands, run the mandatory 6-step post-work sequence strictly in order, main context only except for step 4:

1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all — THEN proceed
2. `/test-quality` — hypothesis + manual mutation analysis — THEN proceed
3. `/audit` — complexity, dead code, security, typing, error handling — THEN proceed
4. `/pr-review-toolkit:review-pr` — **subagents REQUIRED** for fresh-perspective review; fix every finding — THEN proceed
5. `/commit` — may be empty if G5 covered everything; otherwise commit fixes — THEN proceed
6. `/progress` — update `PROGRESS.md` with final numbers if G4 scratch-pad entries need replacement

---

## 10. Skill review ledger (MANDATORY per `.claude/rules/development-plan.md §2.1 + §2.2`)

Each global skill from the two sections was read in the main context before this section was written. This phase is **deletion-only** (zero new code), so skills split into "high-relevance full review" and "N/A, no new code to check". Both are legitimate outcomes per the workflow rule.

| # | Skill | Mode | Finding / action |
|---|---|---|---|
| 1 | python-design-patterns | full | Added §0.3a "Zero new abstractions"; concretized A3 step 4–5 with line-numbered targets for `ContactBulkWriter` / `ContactBulkDeleter` / `ContactPhoneBulkWriter` + corresponding methods + AnyOf edits + test isinstance-assert removal. |
| 2 | python-performance | N/A | No new code, no new data structures, no new loops or async tasks. `pytest -n auto --dist loadgroup` (pyproject.toml) already parallelizes; fewer files = faster collection post-delete. |
| 3 | postgres-patterns | N/A | No new queries / schemas / indexes. Orphan migration dirs (`db/migrations/libs/`, `db/migrations/visa_bot/`) verified absent from `MIGRATION_NAMESPACES` (db/migrate.py:21-24). Delete-only. |
| 4 | python-layered-architecture | full | See §10.1 below. |
| 5 | python-idioms | N/A | No new code. Deletions don't touch Python style of remaining code. |
| 6 | async-python-patterns | N/A | No new async primitives. `publish_call_event` Redis pub/sub is removed (not added); `_pending` fire-and-forget sets in rendering stay untouched. |
| 7 | error-handling-patterns | full | See §10.2 below. |
| 8 | fastapi-patterns | full | See §10.3 below. |
| 9 | docker-patterns | full | See §10.4 below. |
| 10 | docker-networking-images | full | See §10.5 below. |
| 11 | redis-patterns | quick | One check: after `publish_call_event` removal, no `redis.subscribe("call_events:*")` consumer remains anywhere (unitalk_recorder was the only subscriber; being deleted in C). No orphan subscribe. Redis use in call_bot/potential (FSM storage, session hashes, call state) unchanged. |
| 12 | telegram-features | full | See §10.6 below. |
| 13 | structured-logging | full | See §10.7 below. |
| 14 | tighten-types | N/A | No new types. Only deletes Pydantic fields (`Settings.supabase_url/key`, `aws_textract_*`, `sse_secret`, `topic_group_id/topic_id`). Remaining `Settings` class still strict-mode-compliant. |
| 15 | try-except | quick | Subsumed by error-handling-patterns review (§10.2). `publish_call_event` call sites had no surrounding try/except — they're fire-and-forget in `call_end.py:173` / `call_answer.py:63` / `call_new.py:32`. No silent-failure risk from stripping. |
| 16 | pre-mortem | full | PM-S4c-1..10 enumerated in §0.6; fed into task design. |
| 17 | python-testing-strategies | full | See §10.8 below. |
| 18 | test-quality | full | See §10.9 below. |

### 10.1 python-layered-architecture findings

Handler → Service → Repository direction unchanged. Sub-phase A removes the owner handler tree + the services / providers / protocols they depend on — layer contract is preserved because we're deleting **all** layers top-to-bottom for the owner UI slice. No layer is left dangling (no orphan repo without service consumer, no orphan service without handler).

Risk spot checked: after removing `CsvImporter` + `PassportRecognizer` Protocols from `call_bot/services/protocols.py`, the remaining service protocols (`ContactCaller`, `CallHistoryRefresher`, `DispositionReporter`, `FormReader`, `FormWriter`, etc.) remain coherent — no Protocol had cross-dependencies on the deleted ones.

`libs/repositories/protocols.py` after Manager-bulk removal still exports `ManagerAuthChecker` + `ManagerRoleReader` + `ManagerListReader` — middleware (`ManagerAccessMiddleware`) + potential pipeline continue to read. `ManagerListReader` grep-check added to A1 preflight:

- [ ] **Plan edit: extend A1 step 1 grep** — add `ManagerListReader` / `ManagerRoleReader` / `ManagerAuthChecker` to the "must NOT be empty after A2/A3" inverse grep to catch accidental over-pruning.

### 10.2 error-handling-patterns findings

`publish_call_event` was a fire-and-forget Redis pub/sub call wrapped in implicit best-effort inside each webhook handler. Grep confirms no `try/except (ConnectionError, TimeoutError, RedisError)` wrapped it — the call was unprotected. Stripping it does NOT remove any error-handling logic; it simply removes a side effect.

`call_end.py` + `call_answer.py` webhook handlers still return `200` on success / re-raise to middleware on failure (`TelegramErrorMiddleware` → TelegramErrorHandler). The handler behaviour post-strip is identical to a scenario where Redis is down and the publish silently no-ops — already the safe case. No `except` block becomes semantically dead.

`libs/ocr/errors.py::OcrApiError` + `OcrExtractionError` — the `libs.errors` hierarchy (`BaseAppError` → `UserError` / `InfraError`) stays intact after E. `tests/libs/test_errors.py` is trimmed to assertions on the base classes only. All remaining domain errors in `call_bot/errors.py` (`CallError`, `UnitalkError`, `ContactNotFoundError`, `WrongPhoneError`, `BatchExhaustedError`, `NoEmailError`) stay — they're consumed by the call_bot trainee runtime.

- [ ] **Plan edit: Task E1 step 5** — when trimming `tests/libs/test_errors.py`, explicitly preserve the `BaseAppError` / `UserError` / `InfraError` hierarchy tests and any `CallBotError = BaseAppError` alias test. Grep `libs/errors.py` test refs pre-edit.

### 10.3 fastapi-patterns findings

Per `~/.claude/skills/fastapi-patterns/SKILL.md` rules relevant here:
- Deleting an endpoint = removing `@router.METHOD(...)` + `app.include_router(...)`. Our plan removes `app.include_router(call_events_router)` in `main.py` (C1 step 5).
- Auth via `Request.state.dishka_container` in `Depends()` — not touched.
- `DishkaRoute` base class on routers — not touched on kept routers.
- Response model `from_attributes=True` — not touched.

`call_bot/api/routes/__init__.py` after C loses its CALL_NEW dispatch branch. The router's `@router.post("/webhook/unitalk")` signature + `_verify_secret` dependency + `FromDishka[...]` deps are unchanged. Log-only branches (CALL_NEW, CALL_START, CALL_TRANSFER) still fall through to the existing `logger.info("unknown_event", ...)` or equivalent branch — verify by reading the final state of `__init__.py` in C1 step 2.

- [ ] **Plan edit: Task C1 step 2** — add a sub-step: "After removing CALL_NEW dispatch, the handler MUST still return `200` for CALL_NEW / CALL_START / CALL_TRANSFER payloads (log-only). If falling back to the generic unknown-event branch returns `4xx`, add an explicit log-only branch to preserve previous behaviour (Unitalk may re-send on non-200)."

### 10.4 docker-patterns findings

Per `~/.claude/skills/docker-patterns/SKILL.md`:
- Multi-stage builds with uv — existing `deployment/call-bot/Dockerfile` should already use them; move preserves the file verbatim.
- Non-root containers, signal handling (PID 1 / tini / exec form), healthchecks, restart policies — all preserved by the file move.
- `depends_on: service_healthy` for Postgres + Redis — preserved in `compose.yaml`.
- Log rotation / resource limits / read_only / cap_drop — preserved.

The flatten is purely a path rename. No Dockerfile content changes. B3 already audits for internal `call-bot/` path references.

- [ ] **Plan edit: Task B2 step 2** — explicit lint: after editing `.github/workflows/deploy.yml`, run `yamllint .github/workflows/deploy.yml` (or `actionlint` if available) to catch YAML parse breakage from path edits. If neither tool is installed, fallback: `python -c "import yaml; yaml.safe_load(open('.github/workflows/deploy.yml'))"`.

### 10.5 docker-networking-images findings

Per `~/.claude/skills/docker-networking-images/SKILL.md`:
- Default bridge → custom bridge DNS — existing `compose.yaml` likely uses custom bridge; not touched.
- Healthchecks on Postgres (`pg_isready`) + Redis (`redis-cli ping`) — not touched.
- Port mappings, volumes (`pgdata`, `redis-data` per `.claude/rules/database.md` HIGH #21-22) — not touched.

No new services, no network topology change. B's flatten is transparent to the network layer.

- [ ] **Plan edit: Task B3 step 2** — extend `docker compose -f deployment/compose.yaml config` check: also validate `docker compose -f deployment/compose.yaml ps` can resolve (network + healthcheck shapes) WITHOUT actually pulling / running. Command: `docker compose -f deployment/compose.yaml config --services` (lists services without instantiating).

### 10.6 telegram-features findings

Per `~/.claude/skills/telegram-features/SKILL.md`:
- Webhook `secret_token` — not touched. `_verify_secret` dependency in `libs/api/routes/telegram.py` stays.
- Allowed-updates opt-in — not touched.
- FSM keys `(bot_id, chat_id, user_id, thread_id)` — not touched.
- `CallbackAnswerMiddleware(pre=True)` + `ThrottleMiddleware` order — not touched.
- `TelegramBadRequest` / `TelegramNotFound` / `TelegramForbiddenError` / `TelegramRetryAfter` matrix — not touched.
- aiogram-dialog being removed via dep drop (F3) — verify the two test files that import it (`test_manager_flow.py` via A, `test_integration_smoke.py` via audit in A) are fully gone.

CALL_NEW Unitalk webhook is an HTTP POST, not Telegram, so Telegram-specific rules don't apply to its removal. The risk isolated to FastAPI endpoint removal — covered in §10.3.

### 10.7 structured-logging findings

Per `~/.claude/skills/structured-logging/SKILL.md`:
- `structlog.get_logger(__name__)` — not touched on kept code.
- PII rule — not touched.
- `log.exception()` for caught errors — not touched.
- JSON in prod — not touched.

Removed log events (with stripped code):
- `call_bot/api/routes/call_events.py` — logs tied to SSE endpoint + `publish_call_event`. Gone with the file.
- `call_bot/api/routes/call_new.py` — `call_new_received` log. Gone with the file. Upstream webhook-router keeps a catch-all log for unknown/log-only events.
- `call_end.py` / `call_answer.py` — `call_event_published` INFO log (if present). Gone with the publish call.

Kept / unaffected: `call_end_received`, `disposition_applied`, `card_rendered`, `contact_called_dispatched`, `call_answered`, webhook auth failures, `TelegramErrorHandler` chain, etc.

- [ ] **Plan edit: Task C1 step 3** (call_end strip) — after removing `await publish_call_event(...)`, grep the file for orphan `logger.info("call_event_published", ...)` or similar INFO logs tied to the publish — delete them too. Same for `call_answer.py` in step 4.

### 10.8 python-testing-strategies findings

Per `~/.claude/skills/python-testing-strategies/SKILL.md` + `.claude/rules/testing.md`:
- `asyncio_mode = "auto"` — not touched.
- `-n auto --dist loadgroup` + DB-test `xdist_group("call_bot_db")` marker — not touched.
- `stamina.set_testing(active=True)` autouse — in `tests/conftest.py`; not touched by D's supabase-fixture removal.
- `MockTelegramBot` + `UpdateBuilder` + `ChatState` — `tests/mock_server/`, not touched.
- `MockHolder` / `TestProvider` for handler DI — `tests/call_bot/features/trainee/` MockHolders stay; owner topic MockHolder gets deleted with `tests/call_bot/features/topic/`.
- Real DB for repo tests — `_with_clean_db` fixture stays.

Risk: after A2 deletes `tests/call_bot/scenarios/test_manager_flow.py` + `test_topic_flow.py`, the entire `tests/call_bot/scenarios/` directory is empty. Per testing pyramid, scenario tests validate multi-step flows — we should NOT leave the directory empty without confirming trainee-flow scenario coverage lives elsewhere.

- [ ] **Plan edit: add Task A2a before A3** — "Audit remaining scenario test coverage":
  ```bash
  ls tests/call_bot/scenarios/
  ```
  If only `__init__.py` remains, delete the empty dir:
  ```bash
  git rm -r tests/call_bot/scenarios/
  ```
  Verify trainee-flow E2E coverage is NOT solely in scenarios by greping `tests/call_bot/` for scenario-flavored tests (`test_*flow*.py`). If trainee E2E gap appears, DO NOT create new tests in this phase (zero-new-abstractions rule) — instead flag as a follow-up phase item in PROGRESS.md G4 entry.

### 10.9 test-quality findings

Per `~/.claude/skills/test-quality/SKILL.md`:
- Property-based tests (hypothesis) — existing potential/ coverage (15 scenario + 4 Hypothesis in S4) stays.
- Manual mutation analysis — post-delete, `/test-quality` in the post-work sequence will identify remaining gaps. Out of scope for the plan file.
- Missing edge cases after large deletion — HIGH risk: 900+ tests vanish. Remaining suite might have gaps that were previously "covered" only because owner/visa tests incidentally exercised shared libs code paths.

- [ ] **Plan edit: Task G5 step 4** — add a sub-step before commit: `pytest tests/ -q --collect-only | tail -20` to confirm the final collected test count. Write the count into PROGRESS.md G4 entry for the record. If the count dropped by more than ~55% (baseline ~1714 → threshold ~770), flag in the commit message for operator attention.

## 12. Self-review checklist (executed inline by plan author)

**Spec coverage:** every bullet in `.claude/rules/development-plan.md` Phase S4c is addressed:
- §A (owner UI) → Task A2–A6 ✅
- §1 Deployment flatten → Task B1–B4 ✅
- §2 unitalk_recorder → Task C1–C3 ✅
- §3 visa_bot → Task D1–D3 ✅
- §4 libs/ dead code → Task E1–E5 ✅
- §5 Specs + rules → Task G1–G5 ✅
- §6 Post-deletion validation → Task G5 steps 1–3 + post-work sequence §9 ✅

**Placeholder scan:** no "TODO", no "add appropriate error handling", no "similar to task N". Every code snippet is self-contained.

**Type consistency:** `Settings` field names match `libs/config.py` definitions at plan-write time. `publish_call_event` / `handle_call_new` / `handle_call_end` names match current `call_bot/api/routes/`. `MIGRATION_NAMESPACES` matches `db/migrate.py:21-24`.

**Ordering correctness:** A removes libs/ consumers; D removes visa_bot libs/ consumers; E removes libs/ modules. Violating A→E or D→E causes mid-phase breakage — captured in the header intro + pre-mortem PM-S4c-1/4/5/7.
