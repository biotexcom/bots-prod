# Pattern Combinations — Real-World Examples

## Contents

- [1. Repository + Service + DI in FastAPI (full stack)](#1-repository-service-di-in-fastapi-full-stack)
- [2. State + Strategy in aiogram bot](#2-state-strategy-in-aiogram-bot)
- [3. Middleware + Observer in request pipeline](#3-middleware-observer-in-request-pipeline)
- [4. Facade + Events for CRM operations](#4-facade-events-for-crm-operations)

## 1. Repository + Service + DI in FastAPI (full stack)

```python
# protocols.py — domain layer (no framework imports!)
class UserRepository(Protocol):
    async def get_by_id(self, user_id: int) -> User | None: ...
    async def get_by_email(self, email: str) -> User | None: ...
    async def save(self, user: User) -> User: ...

# repository_sqlalchemy.py — infrastructure layer
class SQLAlchemyUserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: int) -> User | None:
        return await self._session.get(UserModel, user_id)

    async def save(self, user: User) -> User:
        self._session.add(UserModel(**user.__dict__))
        await self._session.flush()
        return user

# user_service.py — application layer
class UserService:
    def __init__(self, repo: UserRepository) -> None:
        self._repo = repo

    async def register(self, email: str, name: str) -> User:
        existing = await self._repo.get_by_email(email)
        if existing:
            raise DuplicateEmail(email)
        return await self._repo.save(User(email=email, name=name))

# dependencies.py — composition root
def get_user_service(
    repo: SQLAlchemyUserRepository = Depends(get_user_repo),
) -> UserService:
    return UserService(repo)

# routes.py — presentation layer
@router.post("/users", status_code=201)
async def create_user(
    body: CreateUserRequest,
    service: UserService = Depends(get_user_service),
) -> UserResponse:
    user = await service.register(email=body.email, name=body.name)
    return UserResponse.model_validate(user)
```

**Testing** — inject InMemoryRepository, no database needed:

```python
@pytest.fixture
def user_service():
    return UserService(InMemoryUserRepository())

async def test_duplicate_email(user_service):
    await user_service.register("test@example.com", "Test")
    with pytest.raises(DuplicateEmail):
        await user_service.register("test@example.com", "Another")
```

## 2. State + Strategy in aiogram bot

Each FSM state routes to a different handler (strategy). Different verification strategies per course type.

```python
class CourseFlow(StatesGroup):
    awaiting_video = State()
    awaiting_confirmation = State()

# Strategy — different verification approaches
class VerificationStrategy(Protocol):
    async def verify(self, video_file_id: str) -> VerificationResult: ...

class GeminiVerification:
    async def verify(self, video_file_id: str) -> VerificationResult:
        confidence = await gemini_analyze(video_file_id)
        return VerificationResult(accepted=confidence >= 70, confidence=confidence)

# Strategy selection based on config
STRATEGIES: dict[str, type[VerificationStrategy]] = {
    "ai": GeminiVerification, "manual": ManualVerification,
}

# State handler uses injected strategy
@router.message(CourseFlow.awaiting_video, F.video_note)
async def handle_video(
    message: Message, state: FSMContext, verification: VerificationStrategy,
) -> None:
    result = await verification.verify(message.video_note.file_id)
    if result.accepted:
        data = await state.get_data()
        day = data.get("current_day", 1)
        await state.update_data(current_day=day + 1)
        if day >= 21:
            await state.set_state(CourseFlow.completed)
```

## 3. Middleware + Observer in request pipeline

```python
class AuditMiddleware(BaseMiddleware):
    """Chain of Responsibility link that also publishes Observer events."""
    def __init__(self, event_bus: AsyncEventBus) -> None:
        self._events = event_bus

    async def __call__(self, handler, event, data) -> Any:
        start = time.perf_counter()
        try:
            result = await handler(event, data)
            await self._events.publish(RequestCompleted(
                user_id=event.from_user.id, elapsed=time.perf_counter() - start,
            ))
            return result
        except Exception as e:
            await self._events.publish(RequestFailed(user_id=event.from_user.id, error=str(e)))
            raise

# Observers — independent side effects
bus.subscribe(RequestCompleted, log_to_analytics)
bus.subscribe(RequestCompleted, update_usage_stats)
bus.subscribe(RequestFailed, alert_on_error_spike)
```

## 4. Facade + Events for CRM operations

```python
class CRMFacade:
    def __init__(self, uow: UnitOfWork, crm_api: ExternalCRMClient, events: AsyncEventBus) -> None:
        self._uow = uow
        self._crm = crm_api
        self._events = events

    async def close_deal(self, deal_id: str, amount: Decimal) -> Deal:
        async with self._uow as uow:
            deal = await uow.deals.get_by_id(deal_id)
            deal.status = DealStatus.CLOSED_WON
            deal.amount = amount
            contact = await uow.contacts.get_by_id(deal.contact_id)
            contact.total_revenue += amount
            await uow.commit()

        # Events AFTER commit (side effects are non-transactional)
        await self._events.publish(DealClosed(deal_id=deal_id, amount=amount))
        await self._crm.sync_deal(deal)
        return deal
```
