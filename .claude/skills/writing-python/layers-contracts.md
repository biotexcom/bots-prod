# Layer Contracts Reference

## Quick Reference Table

| Property | Handler | Service | Repository |
|----------|---------|---------|------------|
| **Receives** | Framework types (Update, CallbackQuery) | Primitive args or value objects | Primitive args or Pydantic models |
| **Returns** | Framework response (Message, dialog state) | Frozen dataclass | Pydantic BaseModel \| None |
| **Calls** | Service | Repository, External Client | Data source (Supabase) |
| **Never calls** | Repository, External Client | Handler, other Service | Service, Handler |
| **Knows about** | aiogram, aiogram-dialog | Domain models, protocols | Supabase client, Pydantic models |
| **Never imports** | repository modules | handler modules, aiogram | service modules, handler modules |
| **Error handling** | Catches service exceptions → user message | Raises domain exceptions | Raises/wraps DB exceptions |
| **Validation** | Input parsing (format) | Business rules | Schema constraints |
| **State** | Stateless (per-request) | Stateless (per-request) | Stateless (per-request) |
| **DI Scope** | REQUEST | REQUEST | REQUEST |

## Return Type Guidelines

### Repository → Pydantic BaseModel
```python
class Contact(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: int
    name: str
    phone: str | None
    manager_id: int
    status: ContactStatus
    created_at: datetime
```

Why Pydantic: validated data from untrusted source (database), field coercion, serialization.

### Service → Frozen Dataclass
```python
@dataclass(frozen=True, slots=True)
class ContactResult:
    contact_id: int
    name: str
    status: ContactStatus
    can_edit: bool
```

Why frozen dataclass: immutable business result, no validation overhead (data already validated by repo), lightweight, type-safe.

### Handler → Framework Response
Handlers return whatever the framework expects (None for aiogram handlers, dialog state for aiogram-dialog windows).

## Dependency Injection Scopes

| Component | Dishka Scope | Why |
|-----------|-------------|-----|
| Settings, Supabase client | APP | shared, long-lived |
| Repository | REQUEST | per-request, lightweight |
| Service | REQUEST | per-request, depends on repos |
| External client (HTTP) | APP | connection pooling |

## File Organization

```
src/
  bot/
    handlers/          # Handler layer
      __init__.py
      contacts.py      # contact-related handlers
      deals.py
    services/          # Service layer
      __init__.py
      protocols.py     # Protocol definitions for repos
      contact_service.py
      deal_service.py
    repositories/      # Repository layer
      __init__.py
      contact_repo.py
      deal_repo.py
    models/            # Shared models
      __init__.py
      contact.py       # Pydantic models
      deal.py
      results.py       # Frozen dataclasses
    middleware/         # Cross-cutting
      __init__.py
      logging.py
      auth.py
    providers/         # Dishka DI providers
      __init__.py
      repositories.py
      services.py
```
