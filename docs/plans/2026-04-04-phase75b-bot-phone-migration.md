# Phase 75b: Bot Code Migration to contact_phones + DROP contacts.phone

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Migrate all bot code from `Contact.phone` (single string) to `ContactPhone` (multi-phone from `contact_phones` table), then DROP the `phone` column from `contacts` and `contacts_trash`.

**Architecture:** The Contact model loses its `phone: str` field. Any code that needs a phone must get it from `contact_phones` via `ContactPhoneReader` or from `CardData.phones` (added in this phase). The call handler gets the primary phone from the phones list. Sheets/import get phone from `contact_phones`. The DB migration DROPs `phone` from both `contacts` and `contacts_trash` and updates `move_to_trash` RPC.

**Tech Stack:** Python 3.13, Supabase Postgres, Pydantic, structlog, pytest-asyncio

---

## File Map

| Action | File | Responsibility |
|--------|------|----------------|
| Modify | `call_bot/models/contact.py` | Remove `phone: str` field |
| Modify | `call_bot/models/contact_trash.py` | Remove `phone: str` field |
| Modify | `call_bot/models/card_data.py` | Add `phones: list[ContactPhone]` field |
| Modify | `call_bot/models/contact_phone.py` | Add `primary_phone()` module-level helper |
| Modify | `call_bot/services/trainee_card_service.py` | Fetch phones in parallel via ContactPhoneReader |
| Modify | `call_bot/providers/trainee_card.py` | Add ContactPhoneReader dependency |
| Modify | `call_bot/features/trainee/render_card.py` | Get phone from `data.phones` for card text |
| Modify | `call_bot/features/trainee/templates/contact_card.py` | Remove `phone` param, accept `phones: list[ContactPhone]` |
| Modify | `call_bot/features/trainee/handlers/card.py` | Get primary phone from `data.phones` |
| Modify | `call_bot/features/trainee/handlers/disposition.py` | Pass `primary_phone` to sheets reporter |
| Modify | `call_bot/services/sheets_report_service.py` | Accept `primary_phone: str` param instead of `contact.phone` |
| Modify | `call_bot/services/protocols.py` | Update `DispositionReporter` signature |
| Modify | `call_bot/services/import_service.py` | Insert phone into `contact_phones` instead of `contacts.phone` |
| Modify | `call_bot/repositories/contact_repo.py` | Remove `get_existing_phones`, change `bulk_insert` return to `list[int]` |
| Modify | `call_bot/repositories/contact_phone_repo.py` | Add `get_existing_phones()`, `bulk_insert_phones()` |
| Modify | `call_bot/repositories/protocols.py` | Move `ContactPhoneChecker`, add `ContactPhoneBulkWriter`, update `ContactBulkWriter` |
| Modify | `call_bot/providers/contact.py` | Remove `ContactPhoneChecker` from AnyOf |
| Modify | `call_bot/providers/contact_phone.py` | Add `ContactPhoneChecker`, `ContactPhoneBulkWriter` |
| Modify | `call_bot/providers/import_.py` | Add `phone_writer` dependency |
| Create | `supabase/migrations/YYYYMMDD_drop_contacts_phone.sql` | DROP `phone`, add phone index, update move_to_trash RPC |
| Create | `db/migrations/call_bot/drop_contacts_phone.sql` | Documentation copy |
| Modify | Tests (multiple files) | Update all `_make_contact()` helpers, mock phones where needed |

---

### Task 1: Contact model + CardData + card rendering — atomic migration

Remove `phone` from Contact model, add phones to CardData, update card rendering and card handler — all in one task so the codebase stays compilable.

**Files:**
- Modify: `call_bot/models/contact.py`
- Modify: `call_bot/models/contact_trash.py`
- Modify: `call_bot/models/card_data.py`
- Modify: `call_bot/models/contact_phone.py`
- Modify: `call_bot/services/trainee_card_service.py`
- Modify: `call_bot/providers/trainee_card.py`
- Modify: `call_bot/features/trainee/render_card.py`
- Modify: `call_bot/features/trainee/templates/contact_card.py`
- Modify: `call_bot/features/trainee/handlers/card.py`
- Test: `tests/call_bot/services/test_trainee_card_service.py`
- Test: `tests/call_bot/features/trainee/test_render.py`
- Test: `tests/call_bot/features/trainee/test_card_handlers.py`
- Test: `tests/call_bot/models/test_contact.py`

- [ ] **Step 1: Add `primary_phone()` helper to contact_phone module**

```python
# call_bot/models/contact_phone.py — add at module level after class definition

def primary_phone(phones: list[ContactPhone]) -> str:
    """Get primary phone number. Falls back to first phone."""
    for p in phones:
        if p.is_primary:
            return p.phone
    return phones[0].phone if phones else ""
```

- [ ] **Step 2: Add phones field to CardData**

```python
# call_bot/models/card_data.py
from dataclasses import dataclass, field
from call_bot.models.contact_phone import ContactPhone

@dataclass(frozen=True, slots=True)
class CardData:
    contact: Contact
    call_state: ContactState
    msg_id: int | None
    phones: list[ContactPhone] = field(default_factory=list)
```

- [ ] **Step 3: Remove phone from Contact model**

```python
# call_bot/models/contact.py — delete line: phone: str
# The field is simply removed. No replacement.
```

- [ ] **Step 4: Remove phone from ContactTrash model**

```python
# call_bot/models/contact_trash.py — delete line: phone: str
```

- [ ] **Step 5: Update TraineeCardService — fetch phones in parallel**

```python
# call_bot/services/trainee_card_service.py
from call_bot.repositories.protocols import ContactByIdReader, ContactPhoneReader

class TraineeCardService:
    __slots__ = ("_call_state", "_phone_reader", "_reader", "_session")

    def __init__(
        self,
        session: RedisTraineeSession,
        call_state: RedisCallState,
        reader: ContactByIdReader,
        phone_reader: ContactPhoneReader,
    ) -> None:
        self._session = session
        self._call_state = call_state
        self._reader = reader
        self._phone_reader = phone_reader

    async def get_card_data(self, telegram_id: int, contact_id: int) -> CardData:
        async with asyncio.TaskGroup() as tg:
            contact_task = tg.create_task(self._reader.get_by_id(contact_id))
            state_task = tg.create_task(
                self._call_state.get_state(telegram_id, contact_id),
            )
            msg_id_task = tg.create_task(self._session.get_msg_id(telegram_id))
            phones_task = tg.create_task(
                self._phone_reader.get_by_contact_id(contact_id),
            )
        return CardData(
            contact=contact_task.result(),
            call_state=state_task.result(),
            msg_id=msg_id_task.result(),
            phones=phones_task.result(),
        )
```

- [ ] **Step 6: Update TraineeCardProvider — inject ContactPhoneReader**

```python
# call_bot/providers/trainee_card.py — add phone_reader param
from call_bot.repositories.protocols import ContactByIdReader, ContactPhoneReader

class TraineeCardProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def trainee_card_service(
        self,
        session: RedisTraineeSession,
        call_state: RedisCallState,
        reader: ContactByIdReader,
        phone_reader: ContactPhoneReader,
    ) -> AnyOf[TraineeCardService, CardDataFetcher]:
        return TraineeCardService(
            session=session, call_state=call_state,
            reader=reader, phone_reader=phone_reader,
        )
```

- [ ] **Step 7: Update contact_card template — accept phones list instead of phone string**

```python
# call_bot/features/trainee/templates/contact_card.py
from call_bot.models.contact_phone import ContactPhone

@staticmethod
def contact_card(
    *,
    name: str | None,
    city: str | None,
    age: int | None,
    height: int | None,
    weight: int | None,
    children_count: int | None,
    cesarean_count: str | None,
    blood_type: str | None,
    phones: list[ContactPhone] | None = None,
) -> str:
    header = _t(ru=_CARD_HEADER_RU, uz=_CARD_HEADER_UZ)
    lines: list[str] = [header]
    if phones:
        primary = next((p for p in phones if p.is_primary), phones[0])
        lines.append(f"\U0001f4de <code>{primary.phone}</code>")
        for p in phones:
            if p is not primary:
                lines.append(f"   \U0001f4de <code>{p.phone}</code>")
    # ... rest of method unchanged (name, city, age, height, weight, etc.)
```

- [ ] **Step 8: Update format_card_text — pass phones instead of contact.phone**

```python
# call_bot/features/trainee/render_card.py
from call_bot.models.contact_phone import ContactPhone

def format_card_text(
    contact: Contact,
    call_state: ContactState,
    disposition: Disposition | None = None,
    *,
    phones: list[ContactPhone] | None = None,
) -> tuple[str, CardFlags]:
    card_text = ContactCardTemplates.contact_card(
        name=contact.name,
        city=contact.city,
        age=contact.age,
        height=contact.height,
        weight=contact.weight,
        children_count=contact.children_count,
        cesarean_count=(
            str(contact.cesarean_count) if contact.cesarean_count is not None else None
        ),
        blood_type=contact.blood_type,
        phones=phones,
    )
    # ... rest of function unchanged
```

- [ ] **Step 9: Update render_card — pass phones from CardData**

```python
# call_bot/features/trainee/render_card.py — render_card function
    text, flags = format_card_text(
        data.contact, data.call_state, data.contact.disposition,
        phones=data.phones,
    )
```

- [ ] **Step 10: Update on_call handler — get primary phone from data.phones**

```python
# call_bot/features/trainee/handlers/card.py
from call_bot.models.contact_phone import primary_phone

# In on_call, change: data.contact.phone → primary_phone(data.phones)
new_state = await contact_caller.call(
    telegram_id,
    contact_id,
    primary_phone(data.phones),
)
```

- [ ] **Step 11: Update tests**

**test_contact.py**: Remove `phone` from `_make_contact()` — delete `phone` param and field from all helper definitions and call sites. Remove `test_phone_field` test.

**test_trainee_card_service.py**: Add `phone_reader` mock to `TraineeCardService` construction. Add test:
```python
async def test_get_card_data_includes_phones(self):
    phone_reader = AsyncMock()
    phone = ContactPhone(
        id=1, contact_id=42, phone="+79001234567",
        country_code="UZ", is_primary=True, has_telegram=False,
        telegram_username=None, has_whatsapp=False,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    phone_reader.get_by_contact_id.return_value = [phone]
    # ... construct service with phone_reader, assert data.phones == [phone]
```

**test_render.py**: Update `_make_contact()` — remove phone. Update `format_card_text()` calls to pass `phones=[ContactPhone(...)]` where phone display is tested, or `phones=[]` where not relevant.

**test_card_handlers.py**: Update `_make_contact()` — remove phone. Add `phones` to CardData construction. Verify `contact_caller.call` receives phone from `primary_phone(data.phones)`.

- [ ] **Step 12: Run tests for this task's files**

Run: `pytest tests/call_bot/models/test_contact.py tests/call_bot/services/test_trainee_card_service.py tests/call_bot/features/trainee/test_render.py tests/call_bot/features/trainee/test_card_handlers.py -v`
Expected: PASS

- [ ] **Step 13: Commit**

```bash
git add call_bot/models/ call_bot/services/trainee_card_service.py call_bot/providers/trainee_card.py call_bot/features/trainee/ tests/
git commit -m "refactor: migrate card rendering from Contact.phone to contact_phones"
```

---

### Task 2: Update SheetsReportService + disposition handler

**Files:**
- Modify: `call_bot/services/sheets_report_service.py`
- Modify: `call_bot/services/protocols.py`
- Modify: `call_bot/features/trainee/handlers/disposition.py`
- Test: `tests/call_bot/features/trainee/test_disposition_handler.py`
- Test: `tests/call_bot/features/trainee/test_render_disposition.py`

- [ ] **Step 1: Update report() — accept primary_phone param**

```python
# call_bot/services/sheets_report_service.py
async def report(
    self,
    telegram_id: int,
    contact: Contact,
    call_state: ContactState,
    disposition: str,
    *,
    primary_phone: str,
    notify: Callable[[str], Awaitable[None]] | None = None,
) -> None:
```

Replace all `contact.phone` inside `report()` with `primary_phone`:
- `build_row(phone=primary_phone, ...)`
- `build_potential_row(phone=primary_phone, ...)`

- [ ] **Step 2: Update DispositionReporter protocol**

```python
# call_bot/services/protocols.py
class DispositionReporter(Protocol):
    async def report(
        self,
        telegram_id: int,
        contact: Contact,
        call_state: ContactState,
        disposition: str,
        *,
        primary_phone: str,
        notify: Callable[[str], Awaitable[None]] | None = None,
    ) -> None: ...
```

- [ ] **Step 3: Update disposition handler — pass primary_phone**

```python
# call_bot/features/trainee/handlers/disposition.py
from call_bot.models.contact_phone import primary_phone

# In on_disposition, line 88-94, add primary_phone kwarg:
await sheets_reporter.report(
    telegram_id=telegram_id,
    contact=data.contact,
    call_state=data.call_state,
    disposition=disposition,
    primary_phone=primary_phone(data.phones),
    notify=_notify,
)
```

- [ ] **Step 4: Update tests**

**test_disposition_handler.py**: Update `_make_contact()` — remove phone. Add `phones` to CardData construction in fixtures. Assert `sheets_reporter.report` called with `primary_phone="+79001234567"`.

**test_render_disposition.py**: Update `_make_contact()` — remove phone. Pass `phones=[]` in `format_card_text()` calls.

- [ ] **Step 5: Run tests**

Run: `pytest tests/call_bot/features/trainee/test_disposition_handler.py tests/call_bot/features/trainee/test_render_disposition.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add call_bot/services/sheets_report_service.py call_bot/services/protocols.py call_bot/features/trainee/handlers/disposition.py tests/
git commit -m "refactor: SheetsReportService takes primary_phone param"
```

---

### Task 3: Update ImportService — insert phones into contact_phones

**Files:**
- Modify: `call_bot/services/import_service.py`
- Modify: `call_bot/repositories/contact_repo.py`
- Modify: `call_bot/repositories/contact_phone_repo.py`
- Modify: `call_bot/repositories/protocols.py`
- Modify: `call_bot/providers/contact.py`
- Modify: `call_bot/providers/contact_phone.py`
- Modify: `call_bot/providers/import_.py`
- Test: `tests/call_bot/services/test_import_service.py`

- [ ] **Step 1: Add `get_existing_phones()` to ContactPhoneRepository**

```python
# call_bot/repositories/contact_phone_repo.py
from itertools import batched

async def get_existing_phones(self, phones: list[str]) -> set[str]:
    """Check which phones already exist in contact_phones table."""
    if not phones:
        return set()
    result: set[str] = set()
    for chunk in batched(phones, 500):
        result |= await self._get_existing_phones_chunk(list(chunk))
    logger.debug("phones_checked", requested=len(phones), existing=len(result))
    return result

@_RETRY
async def _get_existing_phones_chunk(self, phones: list[str]) -> set[str]:
    response = await self._table().select("phone").in_("phone", phones).execute()
    return {row["phone"] for row in response.data}
```

- [ ] **Step 2: Add `bulk_insert_phones()` to ContactPhoneRepository**

```python
# call_bot/repositories/contact_phone_repo.py
async def bulk_insert_phones(self, rows: list[dict[str, object]]) -> int:
    """Insert multiple phone records. Returns count inserted."""
    if not rows:
        return 0
    total = 0
    for chunk in batched(rows, 500):
        total += await self._insert_phones_chunk(list(chunk))
    logger.debug("phones_bulk_inserted", count=total)
    return total

@_RETRY
async def _insert_phones_chunk(self, rows: list[dict[str, object]]) -> int:
    response = await self._table().insert(rows).execute()
    return len(response.data)
```

- [ ] **Step 3: Update protocols**

```python
# call_bot/repositories/protocols.py

# ContactPhoneChecker — same interface, now implemented by ContactPhoneRepository
# (keep existing definition, just move the provider wiring)

# Add:
@runtime_checkable
class ContactPhoneBulkWriter(Protocol):
    """ImportService — bulk insert phones for new contacts."""
    async def bulk_insert_phones(self, rows: list[dict[str, object]]) -> int: ...

# Update ContactBulkWriter — return list[int] (IDs) instead of int (count):
@runtime_checkable
class ContactBulkWriter(Protocol):
    """ImportService — bulk insert new contacts."""
    async def bulk_insert(self, rows: list[dict[str, Any]]) -> list[int]: ...
```

- [ ] **Step 4: Update ContactRepository.bulk_insert — return IDs**

```python
# call_bot/repositories/contact_repo.py
async def bulk_insert(self, rows: list[dict[str, Any]]) -> list[int]:
    """Insert multiple contacts in batches. Returns list of inserted IDs."""
    if not rows:
        return []
    ids: list[int] = []
    for chunk in batched(rows, 500):
        ids.extend(await self._insert_chunk(list(chunk)))
    logger.debug("contacts_inserted", count=len(ids))
    return ids

@_RETRY
async def _insert_chunk(self, rows: list[dict[str, Any]]) -> list[int]:
    response = await self._table().insert(rows).execute()
    return [row["id"] for row in response.data]
```

- [ ] **Step 5: Remove `get_existing_phones` from ContactRepository**

Delete `get_existing_phones()` and `_get_existing_phones_chunk()` methods from `call_bot/repositories/contact_repo.py`.

- [ ] **Step 6: Update providers**

```python
# call_bot/providers/contact.py — remove ContactPhoneChecker from AnyOf
@provide(scope=Scope.REQUEST)
def contact_repo(self, client: AsyncClient) -> AnyOf[
    ContactRepository,
    ContactBatchReader,
    ContactCallMarker,
    ContactAssignmentFetcher,
    ContactAssignmentReleaser,
    ContactBulkWriter,
    ContactBulkDeleter,
    ContactDispositionWriter,
    ContactFieldUpdater,
]:
    return ContactRepository(client)

# call_bot/providers/contact_phone.py — add ContactPhoneChecker + ContactPhoneBulkWriter
@provide(scope=Scope.REQUEST)
def contact_phone_repo(self, client: AsyncClient) -> AnyOf[
    ContactPhoneRepository,
    ContactPhoneReader,
    ContactPhoneWriter,
    ContactPhoneChecker,
    ContactPhoneBulkWriter,
]:
    return ContactPhoneRepository(client)
```

- [ ] **Step 7: Update ImportService — 3 deps, split contact/phone insert**

```python
# call_bot/services/import_service.py
class ImportService:
    __slots__ = ("_phone_checker", "_phone_writer", "_writer")

    def __init__(
        self,
        phone_checker: ContactPhoneChecker,
        writer: ContactBulkWriter,
        phone_writer: ContactPhoneBulkWriter,
    ) -> None:
        self._phone_checker = phone_checker
        self._writer = writer
        self._phone_writer = phone_writer

    async def _dedup_and_insert(
        self,
        rows: list[dict[str, object]],
    ) -> ImportResult:
        phones = [str(row["phone"]) for row in rows]
        existing = await self._phone_checker.get_existing_phones(phones)

        new_rows = [r for r in rows if r["phone"] not in existing]
        skipped = len(rows) - len(new_rows)

        imported = 0
        if new_rows:
            phones_by_index = [str(r["phone"]) for r in new_rows]
            contact_rows = [
                {k: v for k, v in r.items() if k != "phone"} for r in new_rows
            ]
            inserted_ids = await self._writer.bulk_insert(contact_rows)
            imported = len(inserted_ids)

            phone_rows = [
                {
                    "contact_id": cid,
                    "phone": phone,
                    "is_primary": True,
                    "country_code": "UZ",
                }
                for cid, phone in zip(inserted_ids, phones_by_index, strict=True)
            ]
            await self._phone_writer.bulk_insert_phones(phone_rows)

        logger.info(
            "csv_imported",
            total=len(rows),
            imported=imported,
            skipped=skipped,
        )
        return ImportResult(total=len(rows), imported=imported, skipped=skipped)
```

- [ ] **Step 8: Update ImportProvider**

```python
# call_bot/providers/import_.py
class ImportProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def import_service(
        self,
        phone_checker: ContactPhoneChecker,
        writer: ContactBulkWriter,
        phone_writer: ContactPhoneBulkWriter,
    ) -> AnyOf[ImportService, CsvImporter]:
        return ImportService(phone_checker, writer, phone_writer)
```

- [ ] **Step 9: Update import service tests**

- Replace `_reader` mock with `phone_checker` mock
- Add `phone_writer` mock
- Update `_writer.bulk_insert` mock to return `list[int]` (e.g. `[1, 2, 3]`) instead of `int`
- Assert `phone_writer.bulk_insert_phones` is called with correct `contact_id` linkage
- Assert phone rows have `is_primary=True` and `country_code="UZ"`

- [ ] **Step 10: Run tests**

Run: `pytest tests/call_bot/services/test_import_service.py tests/call_bot/services/test_import_service_hypothesis.py -v`
Expected: PASS

- [ ] **Step 11: Commit**

```bash
git add call_bot/services/import_service.py call_bot/repositories/ call_bot/providers/ tests/
git commit -m "refactor: import service inserts phones into contact_phones table"
```

---

### Task 4: DB migration — DROP phone column + add phone index

**Files:**
- Create: `supabase/migrations/YYYYMMDD_drop_contacts_phone.sql`
- Create: `db/migrations/call_bot/drop_contacts_phone.sql`

- [ ] **Step 1: Write migration SQL**

```sql
-- Phase 75b: Drop phone column from contacts + contacts_trash
-- Bot code now reads phones from contact_phones table

-- 1. Index on contact_phones.phone for dedup queries (import CSV)
CREATE INDEX idx_contact_phones_phone ON call_bot.contact_phones(phone);

-- 2. Drop phone from contacts
ALTER TABLE call_bot.contacts DROP COLUMN phone;

-- 3. Drop phone from contacts_trash
ALTER TABLE call_bot.contacts_trash DROP COLUMN phone;

-- 4. Update move_to_trash — no longer copies phone column
CREATE OR REPLACE FUNCTION call_bot.move_to_trash(
    p_contact_id bigint,
    p_reason text,
    p_by bigint
) RETURNS void
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
DECLARE
    v_contact call_bot.contacts%ROWTYPE;
    v_trash_id bigint;
BEGIN
    SELECT * INTO v_contact FROM call_bot.contacts WHERE id = p_contact_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Contact % not found', p_contact_id;
    END IF;

    INSERT INTO call_bot.contacts_trash (
        name, city, age, height, weight,
        children_count, cesarean_count, blood_type,
        trash_reason, trashed_by, last_call_status, last_call_cause
    ) VALUES (
        v_contact.name, v_contact.city,
        v_contact.age, v_contact.height, v_contact.weight,
        v_contact.children_count, v_contact.cesarean_count,
        v_contact.blood_type,
        p_reason, p_by, v_contact.last_call_status, v_contact.last_call_cause
    )
    RETURNING id INTO v_trash_id;

    -- Copy phones to trash
    INSERT INTO call_bot.contact_phones_trash (
        contact_trash_id, phone, country_code, is_primary,
        has_telegram, telegram_username, has_whatsapp, created_at
    )
    SELECT
        v_trash_id, phone, country_code, is_primary,
        has_telegram, telegram_username, has_whatsapp, created_at
    FROM call_bot.contact_phones
    WHERE contact_id = p_contact_id;

    DELETE FROM call_bot.contacts WHERE id = p_contact_id;
END;
$$;
```

- [ ] **Step 2: Create migration file**

Run: `supabase migration new drop_contacts_phone`
Then paste the SQL into the generated file.

- [ ] **Step 3: Copy to documentation directory**

Copy to `db/migrations/call_bot/drop_contacts_phone.sql`.

- [ ] **Step 4: Apply to test DB**

```bash
supabase link --project-ref plpqbgemyfpusdkcttjp
supabase db push --linked
```

If repair needed: `supabase migration repair --status reverted <ids> --linked` then retry.

- [ ] **Step 5: Re-link to prod (do NOT push to prod)**

```bash
supabase link --project-ref fwpjgiqcytjurpjjhdzx
```

- [ ] **Step 6: Commit**

```bash
git add supabase/migrations/ db/migrations/call_bot/drop_contacts_phone.sql
git commit -m "migration: DROP phone from contacts, add idx_contact_phones_phone"
```

---

### Task 5: Fix remaining test failures

**Files:**
- Modify: Multiple test files with `_make_contact()` helpers
- Modify: Tests constructing `CardData`

- [ ] **Step 1: Run full test suite to find all remaining failures**

Run: `pytest tests/ -x --tb=short 2>&1 | head -100`

- [ ] **Step 2: Fix all `_make_contact()` helpers — remove phone**

Files that need `phone` removed from `_make_contact()`:
- `tests/call_bot/models/test_contact_hypothesis.py`
- `tests/call_bot/services/test_contact_form_service.py`
- `tests/call_bot/features/test_start.py`
- `tests/call_bot/features/trainee/test_batch_handlers.py`
- `tests/call_bot/features/trainee/test_card_refresh.py`
- `tests/call_bot/scenarios/test_manager_flow.py`
- `tests/call_bot/test_integration_smoke.py`
- `tests/call_bot/repositories/test_contact_repo.py`
- `tests/call_bot/repositories/test_contact_repo_unit.py`
- `tests/call_bot/test_db_smoke.py`

Pattern for each:
```python
# Before:
def _make_contact(contact_id=1, phone="+79001234567", ...) -> Contact:
    return Contact(id=contact_id, phone=phone, ...)

# After:
def _make_contact(contact_id=1, ...) -> Contact:
    return Contact(id=contact_id, ...)
```

- [ ] **Step 3: Fix CardData construction — add phones**

Tests constructing `CardData` must now include `phones=[]` or `phones=[ContactPhone(...)]`:
- `tests/call_bot/features/trainee/test_card_refresh.py`
- `tests/call_bot/features/trainee/test_batch_handlers.py`
- `tests/call_bot/test_integration_smoke.py`
- Any other file constructing `CardData` directly

- [ ] **Step 4: Fix DB integration tests**

For `test_contact_repo.py` and `test_db_smoke.py`:
- Contact insert no longer includes `phone` column
- Verify contact can be inserted without phone
- Phone data lives in `contact_phones` (separate table)

- [ ] **Step 5: Run full test suite**

Run: `pytest tests/ --tb=short`
Expected: ALL PASS

- [ ] **Step 6: Commit**

```bash
git add tests/
git commit -m "test: update all tests for Contact without phone field"
```

---

### Task 6: Update rules, specs, and project structure docs

**Files:**
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/database.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/dependency-injection.md`
- Modify: `docs/call/system/contact-phones.md`

- [ ] **Step 1: Update project-structure.md**

- `call_bot/models/contact.py` — remove mention of `phone` field
- `call_bot/models/contact_trash.py` — remove mention of `phone` field
- `call_bot/models/card_data.py` — add `phones: list[ContactPhone]`
- `call_bot/models/contact_phone.py` — add `primary_phone()` helper
- Update import_service description to mention contact_phones insertion

- [ ] **Step 2: Update database.md**

- Remove any `contacts.phone` column mention
- Note that phone data lives exclusively in `contact_phones` table
- Update `move_to_trash` RPC description (no longer copies phone from contacts)
- Add `idx_contact_phones_phone` to index list

- [ ] **Step 3: Update handlers.md**

- Update card handler description: "📞 gets primary phone from `data.phones` via `primary_phone()` helper"
- Update disposition handler: "report() receives `primary_phone` parameter"

- [ ] **Step 4: Update dependency-injection.md**

- `TraineeCardProvider` — now has 4 deps (added `ContactPhoneReader`)
- `ContactPhoneProvider` — now provides `ContactPhoneChecker` and `ContactPhoneBulkWriter`
- `ContactProvider` — no longer provides `ContactPhoneChecker`
- `ImportProvider` — now has 3 deps (phone_checker, writer, phone_writer)

- [ ] **Step 5: Update contact-phones.md spec**

Add: "Phase 75b completed — `contacts.phone` column dropped. All phone data in `contact_phones` exclusively."

- [ ] **Step 6: Commit**

```bash
git add .claude/rules/ docs/
git commit -m "docs: update rules and specs for Phase 75b phone migration"
```

---

## Self-Review Checklist

1. **Spec coverage:** All 8 points from development-plan.md Phase 75b are covered:
   - Point 1 (Contact model) → Task 1
   - Point 2 (contact_repo) → Task 3 (import), Task 1 (card service fetches phones)
   - Point 3 (call_service) → Task 1 (handler passes primary phone — `call_service.call()` already accepts `phone: str`, no change needed)
   - Point 4 (render_card) → Task 1
   - Point 5 (sheets_report) → Task 2
   - Point 6 (import_service) → Task 3
   - Point 7 (DB migration) → Task 4
   - Point 8 (Tests) → Tasks 1-5 (each task includes test updates)

2. **Task ordering — each task leaves code working:**
   - Task 1: Atomic model+card migration — all phone reads switched at once
   - Task 2: Sheets uses `primary_phone` param — independent from Task 1 output
   - Task 3: Import uses contact_phones — independent from Tasks 1-2
   - Task 4: DB migration — safe because all code already migrated
   - Task 5: Remaining test fixes — catches any stragglers
   - Task 6: Documentation — final cleanup

3. **Performance:** `idx_contact_phones_phone` added in Task 4 for dedup queries. Phone fetch parallelized with TaskGroup (4 queries instead of 3, indexed on contact_id).

4. **Type consistency:** `primary_phone()` in `contact_phone.py` returns `str`. `CardData.phones` is `list[ContactPhone]` with `field(default_factory=list)`. `format_card_text` accepts `phones: list[ContactPhone] | None`. `DispositionReporter.report` accepts `primary_phone: str`.
