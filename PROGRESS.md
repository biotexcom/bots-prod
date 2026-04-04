
## Phase 75b: Bot Code Migration to contact_phones + DROP contacts.phone (7a583b0..a2ace38)
**Date:** 2026-04-04
**Goal:** Migrate all bot code from `Contact.phone` (single string) to `contact_phones` table (multi-phone), then DROP the `phone` column from `contacts` and `contacts_trash`.
### Created Files
| File | Purpose |
|------|---------|
| `supabase/migrations/20260404150032_drop_contacts_phone.sql` | `idx_contact_phones_phone`, DROP phone from contacts + contacts_trash, update move_to_trash RPC |
| `db/migrations/call_bot/drop_contacts_phone.sql` | Documentation copy |
| `docs/plans/2026-04-04-phase75b-bot-phone-migration.md` | Implementation plan (6 tasks) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/models/contact.py` | Removed `phone: str` field — Contact no longer has phone |
| `call_bot/models/contact_trash.py` | Removed `phone: str` field |
| `call_bot/models/contact_phone.py` | Added `primary_phone(phones) -> str` helper — extracts primary, falls back to first, logs error on empty |
| `call_bot/models/card_data.py` | Added `phones: list[ContactPhone] = field(default_factory=list)` |
| `call_bot/services/trainee_card_service.py` | Added `_phone_reader: ContactPhoneReader` dep, fetches phones in parallel (4th task in TaskGroup) |
| `call_bot/providers/trainee_card.py` | Added `phone_reader: ContactPhoneReader` parameter |
| `call_bot/features/trainee/templates/contact_card.py` | `contact_card()`: replaced `phone: str` param with `phones: list[ContactPhone]`, renders primary + secondary phones |
| `call_bot/features/trainee/render_card.py` | `format_card_text()`: added `phones` kwarg, passes to template; `render_card()`: passes `data.phones` |
| `call_bot/features/trainee/handlers/card.py` | `on_call`: uses `primary_phone(data.phones)` instead of `data.contact.phone` |
| `call_bot/features/trainee/handlers/disposition.py` | Passes `primary_phone=primary_phone(data.phones)` to `sheets_reporter.report()` |
| `call_bot/services/sheets_report_service.py` | `report()`: added `primary_phone: str` kwarg, replaced `contact.phone` references |
| `call_bot/services/protocols.py` | `DispositionReporter.report()`: added `primary_phone: str` kwarg |
| `call_bot/services/import_service.py` | 3 deps (`_phone_checker`, `_writer`, `_phone_writer`). `_dedup_and_insert()`: inserts contacts (without phone), gets IDs, then inserts phones into contact_phones. Added orphan-contact logging on phone insert failure + count mismatch check |
| `call_bot/repositories/contact_repo.py` | `bulk_insert()` returns `list[int]` (IDs) instead of `int` (count). Removed `get_existing_phones()` |
| `call_bot/repositories/contact_phone_repo.py` | Added `get_existing_phones()` + `bulk_insert_phones()` with chunking and `@_RETRY` |
| `call_bot/repositories/protocols.py` | Added `ContactPhoneBulkWriter`. Updated `ContactBulkWriter.bulk_insert` return type to `list[int]` |
| `call_bot/providers/contact.py` | Removed `ContactPhoneChecker` from AnyOf |
| `call_bot/providers/contact_phone.py` | Added `ContactPhoneChecker` + `ContactPhoneBulkWriter` to AnyOf |
| `call_bot/providers/import_.py` | 3 deps: `phone_checker`, `writer`, `phone_writer` |
### How It Works
**Card rendering:** `TraineeCardService.get_card_data()` fetches contact, call_state, msg_id, and phones in parallel via TaskGroup (4 tasks). `CardData.phones` carries the phone list. `render_card()` passes `phones=data.phones` to `format_card_text()`, which passes to template. Template shows primary phone first, then secondary phones indented.
**Call initiation:** `on_call` handler calls `primary_phone(data.phones)` to get the primary phone string, passes it to `contact_caller.call()`. The `CallService.call()` signature (`phone: str`) is unchanged.
**Sheets report:** `on_disposition` handler passes `primary_phone=primary_phone(data.phones)` to `sheets_reporter.report()`. The report method uses this instead of `contact.phone`.
**CSV import:** `ImportService._dedup_and_insert()` splits contact/phone data: contact fields go to `contacts` table (bulk_insert returns IDs), phones go to `contact_phones` (bulk_insert_phones links via contact_id). Dedup now checks `contact_phones.phone` instead of `contacts.phone`.
### Key Decisions
- `primary_phone()` returns `""` on empty list + logs error (not ValueError) — prevents crashing card rendering for all contacts if one has corrupted data
- Two-step insert in import (contacts then phones) — non-atomic but acceptable for admin CSV import. Orphan contacts logged with IDs on phone insert failure
- `idx_contact_phones_phone` added for dedup query performance
- Tasks 1-4 executed atomically per task so codebase compiles after each
### Migration
Applied to test (plpqbgemyfpusdkcttjp). Prod at merge master→main.
### Test Results
- 1590 passed, 0 failed
- New: 3 `primary_phone()` tests (primary, fallback, empty)
- Updated: ~30 test files (removed `phone` from `_make_contact()`, added `phones` to CardData)
- Ruff clean, mypy clean (pre-existing Supabase SDK typing issues only)
- Plan: `docs/plans/2026-04-04-phase75b-bot-phone-migration.md`
- Commits: 7a583b0..a2ace38
