# Dependency Injection — Detailed Implementations

## Contents

- [Pure Python DI — constructor injection](#pure-python-di-constructor-injection)
- [FastAPI Depends() with Annotated](#fastapi-depends-with-annotated)
- [aiogram 3.x DI — context data dict](#aiogram-3x-di-context-data-dict)
- [Dishka — multi-framework DI container](#dishka-multi-framework-di-container)
- [When manual DI vs container](#when-manual-di-vs-container)

## Pure Python DI — constructor injection

```python
class UserService:
    def __init__(self, repo: UserRepository, notifications: NotificationService) -> None:
        self._repo = repo
        self._notifications = notifications

# Composition root — wire everything together
async def create_app_services(pool) -> dict:
    return {
        "user_service": UserService(
            repo=PostgresUserRepository(pool=pool),
            notifications=TelegramNotificationService(bot=bot),
        ),
    }
```

## FastAPI Depends() with Annotated

```python
from typing import Annotated

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise

DbSession = Annotated[AsyncSession, Depends(get_db)]

async def get_user_repo(db: DbSession) -> UserRepository:
    return UserRepository(db)

UserRepo = Annotated[UserRepository, Depends(get_user_repo)]

@router.get("/users/{user_id}")
async def get_user(
    user_id: int, service: Annotated[UserService, Depends(get_user_service)],
) -> UserResponse:
    return await service.get_user(user_id)

# Testing — override dependencies
app.dependency_overrides[get_db] = lambda: mock_session
```

FastAPI caches dependencies **per-request** — same `get_db` returns same session within one request.

## aiogram 3.x DI — context data dict

```python
# Set at Dispatcher level (available to ALL handlers)
dp["db_pool"] = asyncpg_pool
dp["config"] = app_config

# Set via middleware (per-request)
class DbSessionMiddleware(BaseMiddleware):
    def __init__(self, session_factory: async_sessionmaker) -> None:
        self.session_factory = session_factory

    async def __call__(self, handler, event, data: dict[str, Any]) -> Any:
        async with self.session_factory() as session:
            data["session"] = session
            data["user_repo"] = UserRepository(session)
            try:
                result = await handler(event, data)
                await session.commit()
                return result
            except Exception:
                await session.rollback()
                raise

# Handler receives by keyword name matching
@router.message(Command("profile"))
async def show_profile(message: Message, user_repo: UserRepository) -> None:
    user = await user_repo.get_by_tg_id(message.from_user.id)
    await message.answer(f"Your profile: {user.name}")
```

## Dishka — multi-framework DI container

Recommended when project uses both FastAPI AND aiogram, or has deep dependency trees.

```python
from dishka import Provider, Scope, provide, make_async_container
from dishka.integrations.aiogram import FromDishka, setup_dishka

class AppProvider(Provider):
    @provide(scope=Scope.APP)
    async def get_engine(self) -> AsyncIterable[AsyncEngine]:
        engine = create_async_engine("postgresql+asyncpg://...")
        yield engine
        await engine.dispose()

    @provide(scope=Scope.REQUEST)
    async def get_session(self, engine: AsyncEngine) -> AsyncIterable[AsyncSession]:
        async with AsyncSession(engine) as session:
            yield session

    user_repo = provide(PgUserRepository, provides=UserRepository, scope=Scope.REQUEST)
    user_service = provide(UserService, scope=Scope.REQUEST)

container = make_async_container(AppProvider())
setup_dishka(container, dp)
```

## When manual DI vs container

**Manual**: ≤10 services, no complex lifecycle, single framework.
**Container**: Deep dependency trees, request scoping needed, multi-framework (FastAPI + aiogram).
