# Unit of Work — Atomic Multi-Repo Operations

Async context manager sharing one session across repos. Explicit `commit()` — no auto-commit.

## Implementation

```python
class AbstractUnitOfWork(Protocol):
    users: UserRepository
    contacts: ContactRepository

    async def __aenter__(self) -> Self: ...
    async def __aexit__(self, *args) -> None: ...
    async def commit(self) -> None: ...
    async def rollback(self) -> None: ...


class SqlAlchemyUnitOfWork:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def __aenter__(self) -> Self:
        self._session = self._session_factory()
        self.users = UserRepository(self._session)
        self.contacts = ContactRepository(self._session)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        if exc_type is not None:
            await self.rollback()
        await self._session.close()

    async def commit(self) -> None:
        await self._session.commit()

    async def rollback(self) -> None:
        await self._session.rollback()
```

## Usage — atomic import

```python
async def import_contacts_atomic(
    owner_id: UUID, contacts: list[ImportDTO], uow_factory: Callable[[], SqlAlchemyUnitOfWork],
) -> int:
    async with uow_factory() as uow:
        owner = await uow.users.get_by_id(owner_id)
        for dto in contacts:
            await uow.contacts.add(Contact(owner_id=owner_id, **dto.model_dump()))
        await uow.commit()  # all-or-nothing
        return len(contacts)
```

## When to use / skip

**Use**: Multi-aggregate writes that must be atomic, testable transaction boundaries.
**Skip**: Single-repo CRUD, read-only endpoints, early prototypes, Supabase (no shared session).
**Don't**: Auto-commit in `__aexit__` — explicit commit prevents accidental persistence on reads.
