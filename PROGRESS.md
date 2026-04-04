
## Phase 75a: DB Migration + API Endpoints (e0ca6ca..64c2255)
**Date:** 2026-04-04
**Goal:** Create `contact_phones` table, implement Telegram initData HMAC-SHA-256 auth, build GET/PUT API endpoints for Mini App contact form (8 fields + phones).
### Created Files
| File | Purpose |
|------|---------|
| `supabase/migrations/20260404124508_contact_phones.sql` | contact_phones + trash tables, FK indexes, trigger (max 5), data migration, replace_contact_phones RPC, updated move_to_trash RPC |
| `db/migrations/call_bot/contact_phones.sql` | Documentation copy |
| `call_bot/models/contact_phone.py` | ContactPhone(BaseModel, frozen) — contact_phones table |
| `call_bot/models/form_data.py` | FormData + PhoneData (frozen dataclasses) — service return type |
| `call_bot/repositories/contact_phone_repo.py` | ContactPhoneRepository — get_by_contact_id, replace_phones (RPC) |
| `call_bot/services/contact_form_service.py` | ContactFormService — get_form + update_form, PhoneUpdate dataclass |
| `call_bot/providers/contact_phone.py` | ContactPhoneProvider (REQUEST: repo → Reader + Writer) |
| `call_bot/providers/contact_form.py` | ContactFormProvider (REQUEST: service → FormReader + FormWriter) |
| `call_bot/api/routes/webapp/__init__.py` | Webapp router assembly — prefix /api/webapp |
| `call_bot/api/routes/webapp/auth.py` | validate_init_data() + get_telegram_user FastAPI dependency |
| `call_bot/api/routes/webapp/schemas.py` | TelegramUser, FormResponse, FormUpdateRequest, PhoneInput, PhoneResponse |
| `call_bot/api/routes/webapp/form.py` | GET + PUT /api/webapp/form/{contact_id} |
| `docs/call/system/contact-phones.md` | Phone table spec |
| `tests/call_bot/api/webapp/test_auth.py` | 6 initData HMAC validation tests |
| `tests/call_bot/api/webapp/test_schemas.py` | 24 schema validation tests |
| `tests/call_bot/api/webapp/test_form.py` | 10 endpoint integration tests (TestClient) |
| `tests/call_bot/services/test_contact_form_service.py` | 11 service unit tests |
| `tests/call_bot/repositories/test_contact_phone_repo.py` | 4 phone repo unit tests (mocked client) |
| `tests/call_bot/models/test_contact_phone.py` | 3 model tests |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/errors.py` | +AccessDeniedError, +PhoneValidationError |
| `call_bot/repositories/protocols.py` | +ContactFieldUpdater, +ContactPhoneReader, +ContactPhoneWriter protocols |
| `call_bot/repositories/contact_repo.py` | +update_fields() method |
| `call_bot/services/protocols.py` | +FormReader, +FormWriter protocols |
| `call_bot/providers/contact.py` | +ContactFieldUpdater to AnyOf |
| `api_main.py` | +webapp_router, +ContactPhoneProvider, +ContactFormProvider in container |
| `tests/conftest.py` | +contact_phones cleanup in delete_all |
| `tests/call_bot/providers/test_providers.py` | +2 providers in expected set |
| `.claude/rules/project-structure.md` | Added all new files to map |
| `.claude/rules/database.md` | +contact_phones table documentation |
| `.claude/rules/dependency-injection.md` | +ContactPhoneProvider, +ContactFormProvider |
### How It Works
**Auth:** Mini App sends `Authorization: tma <initData>` → `get_telegram_user` dependency validates HMAC-SHA-256 (secret = HMAC("WebAppData", bot_token)) → extracts TelegramUser.
**GET /api/webapp/form/{contact_id}:** Auth → service checks `contact.assigned_to == telegram_id` → loads contact + phones → returns FormData → response_model converts to FormResponse.
**PUT /api/webapp/form/{contact_id}:** Auth → access check → validates phones (phonenumbers lib, max 5, exactly 1 primary) → `name.title()` → update_fields + replace_phones atomically via RPC.
**Phone replacement:** `replace_contact_phones` RPC: DELETE all → INSERT new in single transaction. Trigger `trg_phone_limit` enforces max 5 at DB level.
**contacts.phone NOT dropped** — Phase 75b handles bot code migration.
### Key Decisions
- Supabase SDK serializes lists to JSONB natively — no json.dumps() needed for RPC params
- Phone repo tests converted to unit tests (mocked client) to avoid shared-DB race with cleanup_db in parallel xdist workers
- `from_attributes=True` on FormResponse allows direct FormData → JSON serialization by FastAPI
### Migration
Applied to test (plpqbgemyfpusdkcttjp). Prod at merge master→main.
### Test Results
- 1590 passed, 0 failed (1 pre-existing flaky i18n ContextVar test)
- New: 58 tests (3 model, 4 repo, 11 service, 6 auth, 24 schema, 10 endpoint)
- Ruff clean, mypy clean
- Plan: `docs/plans/2026-04-04-phase75a-api-endpoints.md`
- Commits: e0ca6ca..64c2255 (14 commits)
