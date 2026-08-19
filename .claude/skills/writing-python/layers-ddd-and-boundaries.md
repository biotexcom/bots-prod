# DDD, protocol boundaries and where validation lives

## Contents

- [4. DDD (Domain-Driven Design)](#4-ddd-domain-driven-design)
- [Protocols as Architecture Boundaries](#protocols-as-architecture-boundaries)
- [Where Validation Lives](#where-validation-lives)
- [Detailed References](#detailed-references)

## 4. DDD (Domain-Driven Design)

Architecture organized around business terminology. The code structure mirrors the business domain, not technical layers. DDD adds tactical patterns — Aggregates, Value Objects, Domain Events, Repositories — on top of Clean or Hexagonal architecture.

```
┌─────────────────────────────────────────┐
│  Bounded Context: Orders                │
│  ┌─────────────┐  ┌──────────────────┐  │
│  │ Aggregates   │  │ Domain Services  │  │
│  │  Order       │  │  PricingService  │  │
│  │  OrderLine   │  └──────────────────┘  │
│  └─────────────┘                         │
│  ┌─────────────┐  ┌──────────────────┐  │
│  │ Value Objects│  │ Domain Events    │  │
│  │  Money       │  │  OrderPlaced     │  │
│  │  Address     │  │  OrderCancelled  │  │
│  └─────────────┘  └──────────────────┘  │
│  ┌─────────────────────────────────────┐ │
│  │ Repository Protocols                │ │
│  │  OrderRepository(Protocol)          │ │
│  └─────────────────────────────────────┘ │
└─────────────────────────────────────────┘
```

### Folder Structure

```
src/
  orders/                    # Bounded Context
    domain/
      aggregates/
        order.py             # Order aggregate root
      value_objects/
        money.py             # Immutable value object
        address.py
      events.py              # OrderPlaced, OrderCancelled
      protocols.py           # OrderRepository Protocol
      exceptions.py
    application/
      commands/              # CreateOrder, CancelOrder
      queries/               # GetOrderDetails
    infrastructure/
      postgres_order_repo.py
  shipping/                  # Another Bounded Context
    domain/ ...
    application/ ...
    infrastructure/ ...
  shared/                    # Shared kernel
    domain/
      value_objects/
        money.py
```

**When to choose DDD:** Complex business logic with domain experts, multiple bounded contexts, business invariants that must be enforced in code. Overkill for CRUD or simple APIs.

For Aggregate rules, Value Object patterns, and domain event implementation, see `layers-ddd-patterns.md`.

---

## Protocols as Architecture Boundaries

Across all 4 styles, Python `Protocol` is the primary tool for defining boundaries between layers/ports/contexts. This is structural subtyping — classes satisfy a Protocol by implementing its methods, without inheriting from it.

```python
# The boundary — defined where it's CONSUMED, not where it's implemented
class OrderRepository(Protocol):
    async def save(self, order: Order) -> None: ...
    async def get_by_id(self, order_id: UUID) -> Order | None: ...

# Any class with these methods satisfies the Protocol — no inheritance needed
class PostgresOrderRepo:
    async def save(self, order: Order) -> None: ...
    async def get_by_id(self, order_id: UUID) -> Order | None: ...
```

**Protocol placement rule:** Protocols live with the consumer (inner layer), not the implementer (outer layer). The service defines what interface it needs; the infrastructure satisfies it.

---

## Where Validation Lives

| Validation Type | Layer | Example |
|----------------|-------|---------|
| Input format | Handler / Presentation | Phone format, required fields |
| Data shape | Pydantic model | Field types, constraints |
| Business rules | Service / Domain | "Manager can only edit own contacts" |
| DB constraints | Repository / DB | Unique, foreign key, not null |

**Pydantic for structure, Service/Domain for rules.** Don't put business rules in Pydantic validators.

---

## Detailed References

| File | Topic |
|------|-------|
| `layers-contracts.md` | Return types, allowed/forbidden operations per layer |
| `layers-common-violations.md` | Full catalog of violations with before/after fixes |
| `layers-clean-architecture.md` | Clean Architecture patterns, use cases, testing |
| `layers-hexagonal-architecture.md` | Ports & Adapters patterns, adapter examples |
| `layers-ddd-patterns.md` | Aggregates, Value Objects, Domain Events, CQRS |
| `layers-unit-of-work.md` | Atomic multi-repo operations, SqlAlchemy UoW pattern |
| `layers-event-driven.md` | Domain events, async event bus, when events vs direct calls |
| `layers-dependency-injection.md` | Pure DI, FastAPI Depends, aiogram, Dishka container |
| `layers-middleware-patterns.md` | Outer/inner middleware, ContextVar for request-scoped data |
