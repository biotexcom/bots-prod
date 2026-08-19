# Common Architecture Violations

## Contents

- [1. Business Logic in Handler](#1-business-logic-in-handler)
- [2. Repository Called from Handler](#2-repository-called-from-handler)
- [3. Telegram Types in Service](#3-telegram-types-in-service)
- [4. Service Calling Another Service](#4-service-calling-another-service)
- [5. Database Logic in Service](#5-database-logic-in-service)
- [6. Validation in Wrong Layer](#6-validation-in-wrong-layer)
- [7. Fat Handler with Mixed Concerns](#7-fat-handler-with-mixed-concerns)

## 1. Business Logic in Handler

**Symptom:** `if`/`else` on domain state in handler code.

```python
# ❌ BEFORE: Business rule leaked into handler
async def on_delete_contact(callback: CallbackQuery, service: FromDishka[ContactService]):
    contact = await service.get_contact(int(callback.data.split(":")[1]))
    if contact.status == ContactStatus.ARCHIVED:
        await callback.answer("Cannot delete archived contacts")
        return
    if contact.manager_id != callback.from_user.id:
        await callback.answer("Not your contact")
        return
    await service.delete_contact(contact.contact_id)
```

```python
# ✅ AFTER: Service owns the business rules, handler is thin
async def on_delete_contact(callback: CallbackQuery, service: FromDishka[ContactService]):
    try:
        await service.delete_contact(
            contact_id=int(callback.data.split(":")[1]),
            requester_id=callback.from_user.id,
        )
        await callback.answer("Deleted")
    except PermissionError:
        await callback.answer("Not your contact")
    except BusinessRuleError as e:
        await callback.answer(str(e))
```

## 2. Repository Called from Handler

**Symptom:** Handler imports repository directly, bypassing service.

```python
# ❌ BEFORE: Handler talks to repo directly
async def on_show_contacts(message: Message, repo: FromDishka[ContactRepository]):
    contacts = await repo.list_by_manager(message.from_user.id)
    text = "\n".join(c.name for c in contacts)
    await message.answer(text)
```

```python
# ✅ AFTER: Handler calls service, service calls repo
async def on_show_contacts(message: Message, service: FromDishka[ContactService]):
    contacts = await service.list_my_contacts(message.from_user.id)
    text = "\n".join(c.name for c in contacts)
    await message.answer(text)
```

Even for "simple reads" — go through service. Business rules accumulate over time.

## 3. Telegram Types in Service

**Symptom:** Service method accepts `Message`, `CallbackQuery`, `Update`, or `User`.

```python
# ❌ BEFORE: Service depends on aiogram
from aiogram.types import User

class ContactService:
    async def create_contact(self, name: str, user: User) -> Contact:
        return await self._repo.create(name=name, manager_id=user.id)
```

```python
# ✅ AFTER: Service accepts primitives
class ContactService:
    async def create_contact(self, name: str, manager_id: int) -> ContactResult:
        return await self._repo.create(name=name, manager_id=manager_id)
```

## 4. Service Calling Another Service

**Symptom:** Service A has Service B as dependency.

```python
# ❌ BEFORE: Circular dependency risk
class DealService:
    def __init__(self, deal_repo: DealRepository, contact_service: ContactService):
        self._deals = deal_repo
        self._contacts = contact_service  # service-to-service!
```

```python
# ✅ AFTER: Coordinator service depends on repos
class DealTransferService:
    def __init__(self, deal_repo: DealRepository, contact_repo: ContactRepository):
        self._deals = deal_repo
        self._contacts = contact_repo
```

## 5. Database Logic in Service

**Symptom:** Raw SQL, table names, or Supabase client in service code.

```python
# ❌ BEFORE: Service knows about database
class ContactService:
    def __init__(self, supabase: AsyncClient):
        self._db = supabase

    async def search(self, query: str) -> list[ContactResult]:
        result = await self._db.table("contacts").select("*").ilike("name", f"%{query}%").execute()
        ...
```

```python
# ✅ AFTER: Repository encapsulates data access
class ContactService:
    def __init__(self, repo: ContactRepository):
        self._repo = repo

    async def search(self, query: str) -> list[ContactResult]:
        contacts = await self._repo.search_by_name(query)
        return [self._to_result(c) for c in contacts]
```

## 6. Validation in Wrong Layer

```python
# ❌ BEFORE: Business rule in Pydantic model
class ContactCreate(BaseModel):
    name: str
    phone: str

    @field_validator("phone")
    @classmethod
    def must_not_be_duplicate(cls, v):
        # This needs DB access — doesn't belong in model!
        ...
```

```python
# ✅ AFTER: Structure in Pydantic, business rules in Service
class ContactCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    phone: str = Field(pattern=r"^\+\d{10,15}$")

class ContactService:
    async def create(self, data: ContactCreate, manager_id: int) -> ContactResult:
        existing = await self._repo.find_by_phone(data.phone)
        if existing:
            raise DuplicateContactError(data.phone)
        ...
```

## 7. Fat Handler with Mixed Concerns

**Symptom:** Handler does formatting, logging, validation, and business logic.

```python
# ❌ BEFORE: Handler does everything
async def on_export(message: Message, repo: FromDishka[ContactRepository]):
    logger.info(f"Export requested by {message.from_user.id}")
    if not await is_admin(message.from_user.id):
        await message.answer("Forbidden")
        return
    contacts = await repo.list_all()
    csv_data = "name,phone\n"
    for c in contacts:
        csv_data += f"{c.name},{c.phone}\n"
    file = BufferedInputFile(csv_data.encode(), filename="export.csv")
    await message.answer_document(file)
```

```python
# ✅ AFTER: Each layer does its job
# Middleware handles auth
# Service handles business logic + CSV generation
# Handler just wires them together
async def on_export(message: Message, service: FromDishka[ExportService]):
    csv_bytes = await service.export_contacts(requester_id=message.from_user.id)
    file = BufferedInputFile(csv_bytes, filename="export.csv")
    await message.answer_document(file)
```
