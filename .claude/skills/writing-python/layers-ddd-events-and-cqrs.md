# Domain events, repositories, CQRS and DDD pitfalls

## Contents

- [Domain Events](#domain-events)
- [Repository Pattern](#repository-pattern)
- [CQRS (Command Query Responsibility Segregation)](#cqrs-command-query-responsibility-segregation)
- [When to Choose DDD](#when-to-choose-ddd)
- [Common Pitfalls](#common-pitfalls)

## Domain Events

Frozen dataclasses representing something that happened in the domain:

```python
@dataclass(frozen=True)
class DomainEvent:
    event_id: str = field(default_factory=lambda: str(uuid4()))
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))

@dataclass(frozen=True)
class OrderConfirmed(DomainEvent):
    order_id: UUID = field(default_factory=uuid4)
    total: Money = field(default_factory=lambda: Money(Decimal("0"), "USD"))

@dataclass(frozen=True)
class OrderCancelled(DomainEvent):
    order_id: UUID = field(default_factory=uuid4)
    reason: str = ""
```

**Event propagation pattern — collect then dispatch:**

```python
class OrderService:
    def __init__(self, repo: OrderRepository, events: EventPublisher) -> None:
        self._repo = repo
        self._events = events

    async def confirm_order(self, order_id: UUID) -> None:
        order = await self._repo.get_by_id(order_id)
        if order is None:
            raise NotFoundError("order", order_id)

        order.confirm()  # Aggregate collects events internally
        await self._repo.save(order)

        # Dispatch events AFTER persistence succeeds
        for event in order.collect_events():
            await self._events.publish(event)
```

## Repository Pattern

Repositories abstract persistence for aggregate roots. The domain defines the Protocol; infrastructure implements it:

```python
# domain/protocols.py
class OrderRepository(Protocol):
    async def save(self, order: Order) -> None: ...
    async def get_by_id(self, order_id: UUID) -> Order | None: ...
    async def list_by_customer(self, customer_id: int) -> list[Order]: ...

# infrastructure/postgres_order_repo.py
class PostgresOrderRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, order: Order) -> None:
        # Map aggregate to persistence model
        model = self._to_model(order)
        await self._session.merge(model)

    async def get_by_id(self, order_id: UUID) -> Order | None:
        model = await self._session.get(OrderModel, order_id)
        return self._to_domain(model) if model else None

    def _to_domain(self, model: OrderModel) -> Order:
        """Map persistence model → domain aggregate."""
        order = Order(id=model.id, customer_id=model.customer_id)
        order.status = model.status
        for line_model in model.lines:
            order.add_line(line_model.product_id, line_model.name, line_model.qty, ...)
        return order
```

**Key principle:** The repository maps between domain aggregates and persistence models. Don't use ORM models as domain entities — keep them separate.

## CQRS (Command Query Responsibility Segregation)

Separate read and write models. Write operations go through aggregates; read operations use optimized queries that bypass the domain model:

```python
# Write side — through aggregate
class ConfirmOrderCommand:
    async def execute(self, order_id: UUID) -> None:
        order = await self._repo.get_by_id(order_id)
        order.confirm()
        await self._repo.save(order)

# Read side — direct query, no aggregate
class OrderDetailsQuery:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def execute(self, order_id: UUID) -> OrderDetailsDTO:
        row = await self._session.execute(
            select(OrderModel, CustomerModel)
            .join(CustomerModel)
            .where(OrderModel.id == order_id)
        )
        return OrderDetailsDTO(...)  # Flat DTO for display
```

**When to use CQRS:** When read and write models diverge significantly. Not needed for simple CRUD.

## When to Choose DDD

**Good fit:**
- Complex business domains with domain experts
- Multiple bounded contexts (billing, shipping, inventory)
- Business invariants that must be enforced in code
- Long-lived projects with evolving business rules
- Teams that include domain experts

**Overkill:**
- Simple CRUD applications
- Data-centric applications (ETL, reporting)
- Projects without complex business rules
- Small teams without domain expertise

## Common Pitfalls

1. **Anemic domain model** — aggregates are just data bags with getters/setters; all logic lives in services. Fix: move business rules into aggregate methods.
2. **Too-large aggregates** — cramming everything into one aggregate. Fix: identify consistency boundaries; only include entities that must be consistent together.
3. **Skipping strategic DDD** — jumping to Aggregates and Value Objects without understanding bounded contexts. Fix: map the domain first.
4. **Using ORM models as entities** — SQLAlchemy models used directly in domain logic. Fix: separate persistence models from domain models; map in repositories.
5. **Event sourcing by default** — adding event sourcing when a simple database suffices. Fix: start with state-based persistence; add event sourcing only when you need the audit trail.
