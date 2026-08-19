# SOLID Principles & Anti-Patterns in Python

## Contents

- [SOLID Principles](#solid-principles)
- [Anti-Patterns](#anti-patterns)

## SOLID Principles

### Single Responsibility (SRP)

Applies at three levels: functions do one thing, classes have one reason to change, modules serve as natural namespace boundaries.

```python
# BAD: God class
class UserManager:
    def create_user(self, ...): ...
    def send_email(self, ...): ...
    def generate_report(self, ...): ...

# GOOD: Split by responsibility
class UserRepository: ...     # data access
class UserService: ...        # business logic
class EmailService: ...       # notifications
```

### Open/Closed (OCP)

Extend behavior through Protocol and first-class functions, not modification.

```python
# Strategy pattern IS OCP — add new strategies without changing existing code
VALIDATORS: dict[str, Callable[[str], bool]] = {
    "email": validate_email, "phone": validate_phone,
}
VALIDATORS["url"] = validate_url  # extending, not modifying
```

### Liskov Substitution (LSP)

Comes naturally through duck typing + Protocol.

```python
class Notifier(Protocol):
    async def send(self, user_id: str, message: str) -> None: ...

class EmailNotifier:
    async def send(self, user_id: str, message: str) -> None: ...

class TelegramNotifier:
    async def send(self, user_id: str, message: str) -> None: ...

# Both are valid Notifier substitutes without inheritance
async def notify_user(notifier: Notifier, user_id: str, msg: str) -> None:
    await notifier.send(user_id, msg)
```

### Interface Segregation (ISP)

Small, focused Protocols — not one large ABC.

```python
# BAD: fat interface
class DatabaseInterface(ABC):
    @abstractmethod
    def read(self): ...
    @abstractmethod
    def write(self): ...
    @abstractmethod
    def backup(self): ...

# GOOD: segregated protocols
class Readable(Protocol):
    async def read(self, id: str) -> dict: ...

class Writable(Protocol):
    async def write(self, id: str, data: dict) -> None: ...

# Consumers only depend on what they need
async def generate_report(source: Readable) -> Report: ...
```

### Dependency Inversion (DIP)

High-level modules depend on Protocols, low-level modules implement them.

```python
# High-level — depends on abstraction
class OrderService:
    def __init__(self, repo: OrderRepository, payment: PaymentGateway) -> None:
        self._repo = repo
        self._payment = payment

# Low-level — implements abstraction
class StripeGateway:  # matches PaymentGateway protocol
    async def charge(self, amount: Decimal, token: str) -> str: ...

# Wiring — at the composition root
service = OrderService(repo=SQLAlchemyOrderRepository(session), payment=StripeGateway(key))
```

## Anti-Patterns

### God Class / God Module

**Signs**: "Manager", "Handler", "Utils" in name. Hundreds of imports. 30+ methods.
**Fix**: Identify responsibilities → extract into focused services → wire via DI.

### Circular Imports

**Fix 1 — TYPE_CHECKING guard** (for type hints only):

```python
from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .user_service import UserService
```

**Fix 2 — Protocol breaks the cycle**:

```python
class UserProvider(Protocol):
    async def get_user(self, user_id: int) -> User: ...

class ContactService:
    def __init__(self, users: UserProvider) -> None:  # no circular import
        self._users = users
```

**Fix 3 — Enforce one-directional flow**: `routes → services → repositories → models`

### Over-Engineering / Premature Abstraction

**Rule of Three**: Don't abstract until you have 3 concrete cases.

```python
# BAD: Over-engineered from day 1
class AbstractNotificationFactoryBuilder(ABC): ...

# GOOD: Start simple, refactor when needed
async def send_notification(user_id: str, message: str) -> None:
    await bot.send_message(user_id, message)
```

### Service Locator

```python
# BAD: Hidden dependencies
class OrderService:
    def process(self, order):
        repo = ServiceLocator.get(IOrderRepo)  # hidden!

# GOOD: Explicit constructor injection
class OrderService:
    def __init__(self, repo: OrderRepository) -> None:
        self._repo = repo
```

### Unnecessary Class Creation

```python
# BAD: Class with just __init__ + one method
class Validator:
    def __init__(self, pattern: str):
        self.pattern = pattern
    def validate(self, value: str) -> bool:
        return bool(re.match(self.pattern, value))

# GOOD: Just a function (or functools.partial)
def validate(value: str, pattern: str) -> bool:
    return bool(re.match(pattern, value))

email_validator = partial(validate, pattern=r"^[\w.-]+@[\w.-]+\.\w+$")
```

**Rule**: If a class has only static methods → make it a module.
If it has one method + `__init__` → make it a function (or partial).
