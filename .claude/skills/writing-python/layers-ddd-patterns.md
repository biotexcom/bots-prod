# Domain-Driven Design (DDD) — Detailed Reference

## Contents

- [Strategic vs Tactical DDD](#strategic-vs-tactical-ddd)
- [Bounded Contexts](#bounded-contexts)
- [Value Objects](#value-objects)
- [Entities](#entities)
- [Aggregates](#aggregates)

## Strategic vs Tactical DDD

**Strategic DDD** (do this first): Identify bounded contexts, ubiquitous language, context mapping.
**Tactical DDD** (do this second): Aggregates, value objects, domain events, repositories.

Start with strategic DDD. Don't jump straight to tactical patterns — understanding the domain boundaries matters more than implementing Aggregate classes.

## Bounded Contexts

A bounded context is a boundary within which a particular domain model applies. Different contexts may have different models for the same real-world concept:

```
┌─────────────────┐    ┌──────────────────┐
│  Orders Context  │    │ Shipping Context  │
│                  │    │                   │
│  Order           │    │  Shipment         │
│    - items       │    │    - packages     │
│    - total       │    │    - tracking_id  │
│    - customer_id │    │    - address      │
│                  │    │                   │
│  Customer = ID   │    │  Customer = ID +  │
│                  │    │    address        │
└─────────────────┘    └──────────────────┘
```

Each bounded context gets its own folder, its own models, its own repository Protocols. Communication between contexts happens via domain events or an anti-corruption layer.

## Value Objects

Immutable, identity-less, compared by value. Use `@dataclass(frozen=True, slots=True)`:

```python
@dataclass(frozen=True, slots=True)
class Money:
    amount: Decimal
    currency: str

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError("Amount cannot be negative")
        if len(self.currency) != 3:
            raise ValueError("Currency must be 3-letter ISO code")

    def add(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise CurrencyMismatchError(self.currency, other.currency)
        return copy.replace(self, amount=self.amount + other.amount)

    def multiply(self, factor: int) -> "Money":
        return copy.replace(self, amount=self.amount * factor)


@dataclass(frozen=True, slots=True)
class Address:
    street: str
    city: str
    postal_code: str
    country: str


@dataclass(frozen=True, slots=True)
class EmailAddress:
    value: str

    def __post_init__(self) -> None:
        if "@" not in self.value:
            raise ValueError(f"Invalid email: {self.value}")
```

**Rules for value objects:**
- Always frozen — mutations return new instances via `copy.replace()` (Python 3.13+)
- Validation in `__post_init__` — invalid objects cannot exist
- Domain operations as methods (`add`, `multiply`, not bare functions)
- No identity field (no `id`)

## Entities

Have identity, compared by ID. Mutable within their aggregate boundary:

```python
@dataclass(slots=True)
class OrderLine:
    product_id: str
    product_name: str
    quantity: int
    unit_price: Money

    @property
    def total(self) -> Money:
        return self.unit_price.multiply(self.quantity)

    def change_quantity(self, new_qty: int) -> None:
        if new_qty <= 0:
            raise DomainError("Quantity must be positive")
        self.quantity = new_qty
```

## Aggregates

A cluster of entities and value objects with a single **aggregate root**. All external access goes through the root. The root enforces invariants across the cluster.

```python
class Order:
    """Aggregate root for Order aggregate."""

    __slots__ = ("id", "customer_id", "status", "_lines", "_events")

    def __init__(self, id: UUID, customer_id: int) -> None:
        self.id = id
        self.customer_id = customer_id
        self.status = OrderStatus.DRAFT
        self._lines: list[OrderLine] = []
        self._events: list[DomainEvent] = []

    @property
    def total(self) -> Money:
        if not self._lines:
            return Money(Decimal("0"), "USD")
        return reduce(lambda a, b: a.add(b), (line.total for line in self._lines))

    def add_line(self, product_id: str, name: str, qty: int, price: Money) -> None:
        if self.status != OrderStatus.DRAFT:
            raise DomainError("Cannot modify confirmed order")
        self._lines.append(OrderLine(product_id, name, qty, price))

    def confirm(self) -> None:
        if self.status != OrderStatus.DRAFT:
            raise DomainError(f"Cannot confirm order in {self.status}")
        if not self._lines:
            raise DomainError("Cannot confirm empty order")
        self.status = OrderStatus.CONFIRMED
        self._events.append(OrderConfirmed(order_id=self.id, total=self.total))

    def collect_events(self) -> list[DomainEvent]:
        events = list(self._events)
        self._events.clear()
        return events
```

**Aggregate rules:**
1. Only the root is referenced from outside the aggregate
2. External objects cannot hold references to internal entities (OrderLine)
3. Only the root can be fetched from the repository
4. Business invariants are enforced by the root
5. Aggregate boundary = transaction boundary
