# Design Patterns (Python 3.13+)
Before choosing or implementing patterns, read the skill:
- `~/.claude/skills/python-design-patterns/SKILL.md` and relevant `references/`
For layer contracts and ISP protocol naming: see `architecture.md`
## CRITICAL
1. **Function before class** — if pattern needs one method, use a function or `Callable`; class only for multi-method or state
2. **Protocol for polymorphism** — `Protocol` (not ABC) for Strategy, Observer, any duck-typed interface. Always `@runtime_checkable` on protocols used with DI — enables isinstance checks in tests and Dishka validation
3. **No unnecessary patterns** — Singleton (use module), Proxy (not needed in Python), Visitor, Command (use plain functions)
## HIGH
4. **Strategy = Protocol + swap** — `VerificationStrategy(Protocol)` with `verify()` method; swap implementations via DI
5. **State via FSM** — aiogram `StatesGroup` for Telegram flows; `StrEnum` + handler dict for simple transitions
6. **Factory for complex creation** — `create_provider()`, `build_keyboard()` functions; class-based Factory only when instance config varies
7. **Decorator = `functools.wraps`** — use Python decorators, not GoF Decorator pattern; compose via `@retry @log_calls`
## MEDIUM
8. **Observer = event bus** — `AsyncEventBus` for side effects (email, analytics); direct calls for core transactional flow
9. **SOLID principles** — SRP = one reason to change per class; OCP = new implementation, don't modify existing; LSP/ISP/DIP all use `Protocol`. No God classes (7+ methods or 3+ responsibilities → split)
