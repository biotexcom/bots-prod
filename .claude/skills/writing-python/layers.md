# Python Backend Architecture

## Contents

- [Architecture Selection](#architecture-selection)
- [1. Layered Architecture (Default)](#1-layered-architecture-default)
- [2. Clean Architecture](#2-clean-architecture)
- [3. Hexagonal Architecture (Ports & Adapters)](#3-hexagonal-architecture-ports-adapters)

## Architecture Selection

Choose the simplest architecture that fits the project's actual complexity. Over-architecting a small project wastes time; under-architecting a large one creates tech debt.

```
Is the project a simple CRUD / bot / script?
  YES → Layered Architecture (default)
  NO ↓

Does it have complex business logic with domain invariants?
  YES → Does it have many bounded contexts (e.g. billing, shipping, accounts)?
    YES → DDD (Domain-Driven Design)
    NO → Clean Architecture
  NO ↓

Does it integrate with 3+ external APIs / data sources that may change?
  YES → Hexagonal Architecture (Ports & Adapters)
  NO → Layered Architecture (default)
```

### Quick Comparison

| Aspect | Layered | Clean | Hexagonal | DDD |
|--------|---------|-------|-----------|-----|
| **Core idea** | Layers call downward | Dependencies point inward | Ports (Protocol) + Adapters | Business terms drive structure |
| **Complexity** | Low | Medium | Medium | High |
| **Best for** | CRUD, bots, APIs | Large monoliths | Many external integrations | Complex business domains |
| **Python boundary** | Import rules | Protocol + DI | Protocol = Port | Aggregate + Value Object |
| **When overkill** | Never (it's the baseline) | Small CRUD apps | Few integrations | Simple business logic |

---

## 1. Layered Architecture (Default)

Strict layers for async Python services: **Handler → Service → Repository**. Each layer has one job, one dependency direction (down only), and specific return types.

```
┌─────────────────────────────────┐
│  Middleware / Filters            │  cross-cutting: auth, logging, error handling
├─────────────────────────────────┤
│  Handler (Presentation)         │  parse input → call service → format output
├─────────────────────────────────┤
│  Service (Business Logic)       │  orchestrate, validate rules, emit events
├─────────────────────────────────┤
│  Repository (Data Access)       │  CRUD, queries, data source abstraction
├─────────────────────────────────┤
│  External Clients               │  HTTP clients, SDK wrappers
└─────────────────────────────────┘
```

**Iron rule:** Dependencies point DOWN only. Never import upward.

### Folder Structure

```
src/
  app/
    handlers/          # Presentation layer
    services/          # Business logic
      protocols.py     # Protocol interfaces for repos
    repositories/      # Data access
    models/            # Pydantic models + frozen dataclasses
    middleware/         # Cross-cutting concerns
    providers/         # DI wiring (Dishka / FastAPI Depends)
```

### Layer Contracts

| Layer | Receives | Returns | Calls | Never Calls |
|-------|----------|---------|-------|-------------|
| Handler | Framework types | Framework response | Service | Repository |
| Service | Primitives / value objects | Frozen dataclass | Repository, Client | Handler, other Service |
| Repository | Primitives / Pydantic models | Pydantic BaseModel | Data source | Service, Handler |

### Interface Segregation with Protocols

Define repository interfaces as `Protocol` in the service layer. Concrete implementations in the repository layer:

```python
# services/protocols.py — interface lives with the consumer
class ContactReader(Protocol):
    async def get_by_id(self, contact_id: int) -> Contact | None: ...
    async def list_by_manager(self, manager_id: int, *, limit: int) -> list[Contact]: ...

# services/contact_service.py — depends on Protocol, not concrete class
class ContactService:
    def __init__(self, repo: ContactReader) -> None:
        self._repo = repo
```

### Cross-Service Communication

When business logic spans multiple aggregates:
1. **Preferred:** Create a coordinator service that depends on both repositories
2. **Alternative:** Domain events (service emits event, another handles)
3. **Never:** Service A calls Service B directly

### Common Mistakes

See `layers-common-violations.md` for full catalog. Top 3:
1. Business logic in handler (if/else on domain state)
2. Repository called from handler (bypassing service)
3. Framework types in service (passing Message/Request to service)

---

## 2. Clean Architecture

Same layers as above, but with a strict **dependency rule**: all dependencies point inward toward the domain center. The domain layer has zero external imports.

```
┌──────────────────────────────────────┐
│           Infrastructure             │  DB, HTTP, frameworks
│  ┌──────────────────────────────┐    │
│  │        Application           │    │  Use cases, orchestration
│  │  ┌──────────────────────┐    │    │
│  │  │       Domain          │    │    │  Entities, value objects, rules
│  │  └──────────────────────┘    │    │
│  └──────────────────────────┘    │
└──────────────────────────────────────┘
```

**Key difference from Layered:** In Clean Architecture, the domain defines Protocols (interfaces) that infrastructure implements. The domain never imports from outer layers — not even the database client type.

### Folder Structure

```
src/
  domain/              # Zero external imports
    models.py          # Entities, value objects (frozen dataclass / Pydantic)
    protocols.py       # Repository + Service Protocols
    exceptions.py      # Domain exceptions
    events.py          # Domain events
  application/         # Imports domain only
    use_cases/         # One class per use case
    dto.py             # Input/output DTOs
  infrastructure/      # Implements domain Protocols
    postgres/          # Repository implementations
    redis/
    http_clients/
  presentation/        # FastAPI / aiogram handlers
    api/
    bot/
```

**Dependency rule enforcement:** Domain imports nothing from application/infrastructure/presentation. Application imports domain only. Infrastructure implements domain Protocols.

For detailed patterns, code examples, and testing strategies, see `layers-clean-architecture.md`.

---

## 3. Hexagonal Architecture (Ports & Adapters)

The application is a hexagon with **ports** (Protocol interfaces) on its edges. Each port has one or more **adapters** (concrete implementations). Adapters are swappable without changing the core.

```
                    ┌─────────────┐
   HTTP Adapter ───→│ Input Port  │
   CLI  Adapter ───→│  (Protocol) │
                    │             │
                    │    CORE     │
                    │  (business  │
                    │   logic)    │
                    │             │
                    │ Output Port │───→ Postgres Adapter
                    │  (Protocol) │───→ Redis Adapter
                    └─────────────┘───→ Mock Adapter (tests)
```

**Ports** are Python `Protocol` classes — they define what the core needs without knowing how it's provided. **Adapters** are concrete classes implementing those Protocols.

### Folder Structure

```
src/
  core/
    domain/            # Entities, value objects
    ports/
      inbound.py       # Protocols for driving the app (use cases)
      outbound.py      # Protocols for driven side (repos, clients)
    services/          # Business logic (depends on ports only)
  adapters/
    inbound/
      fastapi_app.py   # HTTP adapter
      bot_handlers.py  # Telegram adapter
    outbound/
      postgres_repo.py # Driven adapter
      redis_cache.py
      mock_repo.py     # Test adapter
  config/              # DI wiring, settings
```

**When to choose Hexagonal:** Your project integrates with 3+ external systems (database, cache, message queue, third-party APIs) and you want to swap or test them independently.

For detailed patterns and adapter examples, see `layers-hexagonal-architecture.md`.

---
