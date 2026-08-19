# Clean Architecture — Detailed Reference

## Contents

- [The Dependency Rule](#the-dependency-rule)
- [Domain Layer — The Center](#domain-layer-the-center)
- [Application Layer — Use Cases](#application-layer-use-cases)
- [Infrastructure Layer — Implementations](#infrastructure-layer-implementations)
- [Presentation Layer — Framework Adapters](#presentation-layer-framework-adapters)
- [Testing Strategy](#testing-strategy)
- [When to Use Clean Architecture](#when-to-use-clean-architecture)
- [Common Pitfalls](#common-pitfalls)

## The Dependency Rule

All source code dependencies point inward. Nothing in an inner circle knows about anything in an outer circle.

```
Presentation → Application → Domain
Infrastructure → Application → Domain
```

Domain imports NOTHING from outer circles. Application imports Domain only. Infrastructure implements Domain Protocols.

## Domain Layer — The Center

Contains business entities, value objects, domain exceptions, and Protocol definitions for what the domain needs.

```python
# domain/models.py
from dataclasses import dataclass, field
from enum import StrEnum

class OrderStatus(StrEnum):
    DRAFT = "draft"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    CANCELLED = "cancelled"

@dataclass(frozen=True, slots=True)
class Order:
    id: int
    customer_id: int
    status: OrderStatus
    total: Decimal
    items: tuple[OrderItem, ...] = ()

    def confirm(self) -> "Order":
        if self.status != OrderStatus.DRAFT:
            raise DomainError(f"Cannot confirm order in status {self.status}")
        return copy.replace(self, status=OrderStatus.CONFIRMED)


# domain/protocols.py — interfaces the domain NEEDS
class OrderRepository(Protocol):
    async def save(self, order: Order) -> None: ...
    async def get_by_id(self, order_id: int) -> Order | None: ...

class PaymentGateway(Protocol):
    async def charge(self, customer_id: int, amount: Decimal) -> PaymentResult: ...
```

**Key principles:**
- Domain models are frozen (immutable). State transitions return new instances via `copy.replace()` (Python 3.13+)
- Business rules live as methods on entities or as domain services
- Protocols define interfaces — placed in domain, implemented in infrastructure
- No framework imports (no FastAPI, no aiogram, no SQLAlchemy)

## Application Layer — Use Cases

Orchestrates domain objects and infrastructure. Each use case is a single class with one public method.

```python
# application/use_cases/confirm_order.py
@dataclass(frozen=True, slots=True)
class ConfirmOrderResult:
    order_id: int
    status: str
    charged_amount: Decimal

class ConfirmOrderUseCase:
    def __init__(
        self,
        orders: OrderRepository,      # Protocol from domain
        payments: PaymentGateway,      # Protocol from domain
        events: AsyncEventBus,
    ) -> None:
        self._orders = orders
        self._payments = payments
        self._events = events

    async def execute(self, order_id: int) -> ConfirmOrderResult:
        order = await self._orders.get_by_id(order_id)
        if order is None:
            raise NotFoundError("order", order_id)

        confirmed = order.confirm()  # domain logic
        payment = await self._payments.charge(order.customer_id, order.total)
        await self._orders.save(confirmed)
        await self._events.publish(OrderConfirmed(order_id=order_id))

        return ConfirmOrderResult(
            order_id=order_id,
            status=confirmed.status,
            charged_amount=payment.amount,
        )
```

**Key principles:**
- One use case = one class with `execute()` method
- Depends on domain Protocols, not concrete implementations
- Returns DTOs (frozen dataclass), not domain entities
- Orchestrates but doesn't contain business rules

## Infrastructure Layer — Implementations

Implements domain Protocols with concrete technology.

```python
# infrastructure/postgres/order_repo.py
class PostgresOrderRepo:
    """Implements OrderRepository Protocol without inheriting from it."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, order: Order) -> None:
        stmt = insert(order_table).values(
            id=order.id, customer_id=order.customer_id,
            status=order.status, total=order.total,
        ).on_conflict_do_update(index_elements=["id"], set_={"status": order.status})
        await self._session.execute(stmt)

    async def get_by_id(self, order_id: int) -> Order | None:
        row = await self._session.get(OrderModel, order_id)
        return self._to_domain(row) if row else None
```

## Presentation Layer — Framework Adapters

Thin handlers that parse input, call use cases, format output.

```python
# presentation/api/orders.py
@router.post("/orders/{order_id}/confirm")
async def confirm_order(
    order_id: int,
    use_case: FromDishka[ConfirmOrderUseCase],
) -> ConfirmOrderResponse:
    result = await use_case.execute(order_id)
    return ConfirmOrderResponse(
        order_id=result.order_id,
        status=result.status,
    )
```

## Testing Strategy

Clean Architecture makes testing straightforward because each layer depends on Protocols:

```python
# tests/unit/test_confirm_order.py
class FakeOrderRepo:
    """In-memory implementation of OrderRepository Protocol."""
    def __init__(self) -> None:
        self._orders: dict[int, Order] = {}

    async def save(self, order: Order) -> None:
        self._orders[order.id] = order

    async def get_by_id(self, order_id: int) -> Order | None:
        return self._orders.get(order_id)

async def test_confirm_order():
    repo = FakeOrderRepo()
    repo._orders[1] = Order(id=1, customer_id=42, status=OrderStatus.DRAFT, total=Decimal("100"))
    payments = FakePaymentGateway()
    events = FakeEventBus()

    use_case = ConfirmOrderUseCase(orders=repo, payments=payments, events=events)
    result = await use_case.execute(order_id=1)

    assert result.status == "confirmed"
    assert events.published[0].order_id == 1
```

No mocking needed — just create fake implementations that satisfy the Protocol.

## When to Use Clean Architecture

**Good fit:**
- Large projects with 10+ use cases
- Projects that will live for years
- Teams of 3+ developers
- Complex business rules that need isolation from framework

**Overkill:**
- Simple CRUD APIs
- Telegram bots with straightforward handlers
- Scripts or CLI tools
- Prototypes / MVPs

## Common Pitfalls

1. **Anemic domain** — entities are just data containers with no behavior. Fix: move business rules into entity methods.
2. **Use case explosion** — creating a separate use case for every endpoint. Fix: group related operations.
3. **Leaking infrastructure** — SQLAlchemy models used as domain entities. Fix: map between infrastructure models and domain entities.
4. **Over-abstracting** — Protocol for every single class. Fix: only create Protocols at architecture boundaries.
