# Hexagonal Architecture (Ports & Adapters) — Detailed Reference

## Contents

- [Core Concept](#core-concept)
- [Inbound Ports](#inbound-ports)
- [Outbound Ports](#outbound-ports)
- [Adapters](#adapters)
- [Composition Root](#composition-root)
- [Testing with Hexagonal Architecture](#testing-with-hexagonal-architecture)
- [When to Choose Hexagonal](#when-to-choose-hexagonal)
- [Hexagonal vs Clean Architecture](#hexagonal-vs-clean-architecture)
- [Common Pitfalls](#common-pitfalls)

## Core Concept

The application is isolated from the outside world by **ports** (Protocol interfaces) and **adapters** (concrete implementations). The core business logic knows nothing about HTTP, databases, or message queues — it only knows about ports.

Two types of ports:
- **Inbound (driving) ports** — how the outside world triggers the application (use cases, command handlers)
- **Outbound (driven) ports** — how the application reaches external systems (repositories, API clients, event publishers)

## Inbound Ports

Define what the application can do. These are Protocol interfaces implemented by application services:

```python
# core/ports/inbound.py
class TaskManager(Protocol):
    async def create_task(self, name: str, description: str) -> Task: ...
    async def complete_task(self, task_id: UUID) -> Task: ...
    async def list_tasks(self, status: TaskStatus | None = None) -> list[Task]: ...
```

Application service implements this port:

```python
# core/services/task_service.py
class TaskService:
    """Implements TaskManager port (structurally, no inheritance)."""

    def __init__(self, repo: TaskRepository, events: EventPublisher) -> None:
        self._repo = repo
        self._events = events

    async def create_task(self, name: str, description: str) -> Task:
        task = Task(id=uuid4(), name=name, description=description, status=TaskStatus.PENDING)
        await self._repo.save(task)
        await self._events.publish(TaskCreated(task_id=task.id))
        return task
```

## Outbound Ports

Define what the application needs from external systems:

```python
# core/ports/outbound.py
class TaskRepository(Protocol):
    async def save(self, task: Task) -> None: ...
    async def get_by_id(self, task_id: UUID) -> Task | None: ...
    async def list_all(self, status: TaskStatus | None = None) -> list[Task]: ...

class EventPublisher(Protocol):
    async def publish(self, event: DomainEvent) -> None: ...

class NotificationSender(Protocol):
    async def send(self, user_id: int, message: str) -> None: ...
```

## Adapters

Adapters connect ports to real infrastructure. Each outbound port can have multiple adapters:

```python
# adapters/outbound/postgres_task_repo.py
class PostgresTaskRepo:
    """Adapter: TaskRepository port → PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, task: Task) -> None:
        model = TaskModel(id=task.id, name=task.name, status=task.status)
        self._session.add(model)
        await self._session.flush()

    async def get_by_id(self, task_id: UUID) -> Task | None:
        model = await self._session.get(TaskModel, task_id)
        return self._to_domain(model) if model else None


# adapters/outbound/in_memory_task_repo.py
class InMemoryTaskRepo:
    """Adapter: TaskRepository port → in-memory dict (for tests)."""

    def __init__(self) -> None:
        self._tasks: dict[UUID, Task] = {}

    async def save(self, task: Task) -> None:
        self._tasks[task.id] = task

    async def get_by_id(self, task_id: UUID) -> Task | None:
        return self._tasks.get(task_id)
```

Inbound adapters translate external protocols to port calls:

```python
# adapters/inbound/fastapi_app.py
@router.post("/tasks")
async def create_task(
    body: CreateTaskRequest,
    service: FromDishka[TaskService],
) -> TaskResponse:
    task = await service.create_task(name=body.name, description=body.description)
    return TaskResponse(id=task.id, name=task.name, status=task.status)


# adapters/inbound/bot_handlers.py
@router.message(Command("create_task"))
async def on_create_task(message: Message, service: FromDishka[TaskService]) -> None:
    name = message.text.removeprefix("/create_task ").strip()
    task = await service.create_task(name=name, description="")
    await message.answer(f"Task created: {task.id}")
```

## Composition Root

The composition root wires adapters to ports at startup. This is the only place that knows about concrete implementations:

```python
# config/container.py
class AppProvider(Provider):
    @provide(scope=Scope.APP)
    async def engine(self) -> AsyncIterable[AsyncEngine]:
        engine = create_async_engine(settings.database_url)
        yield engine
        await engine.dispose()

    @provide(scope=Scope.REQUEST)
    async def session(self, engine: AsyncEngine) -> AsyncIterable[AsyncSession]:
        async with AsyncSession(engine) as session:
            yield session

    # Wire adapter to port
    task_repo = provide(PostgresTaskRepo, provides=TaskRepository, scope=Scope.REQUEST)
    event_pub = provide(RedisEventPublisher, provides=EventPublisher, scope=Scope.APP)
    task_service = provide(TaskService, scope=Scope.REQUEST)
```

## Testing with Hexagonal Architecture

The main advantage: swap real adapters for test doubles without mocking:

```python
async def test_create_task():
    repo = InMemoryTaskRepo()        # Test adapter
    events = CollectingEventPublisher()  # Test adapter that collects events
    service = TaskService(repo=repo, events=events)

    task = await service.create_task(name="Write tests", description="Unit tests")

    assert task.status == TaskStatus.PENDING
    assert await repo.get_by_id(task.id) is not None
    assert len(events.collected) == 1
    assert isinstance(events.collected[0], TaskCreated)
```

## When to Choose Hexagonal

**Good fit:**
- Integration-heavy projects (3+ external systems)
- Projects where external systems may change (migrate from Postgres to MongoDB)
- Multi-interface apps (same backend serves REST API + Telegram bot + CLI)
- Need to test business logic without real infrastructure

**Overkill:**
- Single-database CRUD apps
- Projects with 1-2 external integrations
- Prototypes / scripts

## Hexagonal vs Clean Architecture

Both enforce dependency inversion. The difference is emphasis:
- **Clean Architecture** emphasizes the **layers** (domain → application → infrastructure)
- **Hexagonal** emphasizes the **ports and adapters** pattern — the shape of the boundary

In practice, they often look identical in Python. Use whichever mental model resonates with the team.

## Common Pitfalls

1. **Port explosion** — creating a Protocol for every single function. Ports should represent meaningful boundaries, not individual methods.
2. **Adapter doing business logic** — the adapter should only translate between the port interface and the external system. Business rules belong in the core.
3. **Leaking adapter types** — returning SQLAlchemy models or HTTP response objects from adapters. Always return domain types.
4. **Forgetting the composition root** — if services directly instantiate their dependencies, you lose the swappability benefit.
