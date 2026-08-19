# Modern-Python patterns and the decision framework

## Pattern 11: Actor Model — parallel isolated workers (3.14+)

`concurrent.interpreters` provides subinterpreters: true parallelism with isolation
(no shared GIL). Each interpreter is an isolated worker communicating via message passing.

**InterpreterPoolExecutor (simplest — drop-in for ThreadPoolExecutor):**

```python
from concurrent.futures import InterpreterPoolExecutor

def cpu_heavy(data: bytes) -> bytes:
    # Each worker runs in isolated interpreter — true parallelism
    return process(data)

with InterpreterPoolExecutor(max_workers=4) as pool:
    results = list(pool.map(cpu_heavy, chunks))
```

**When**: CPU-bound work needing parallelism without multiprocessing overhead.
Subinterpreters sit between threads (shared state, GIL-bound) and processes (full isolation, heavy).
**Don't**: Use for I/O-bound work — asyncio is better. Use for tasks needing shared mutable state.

## Pattern 12: Safe Templates via t-strings (3.14+)

T-strings (PEP 750) capture interpolated values as structured data, not raw strings.
Use for safe SQL, HTML, or DSL construction — the template processor sanitizes values.

```python
from string.templatelib import Template

def safe_sql(tpl: Template) -> tuple[str, list]:
    """Convert t-string to parameterized query."""
    parts, params = [], []
    for item in tpl:
        if isinstance(item, str):
            parts.append(item)
        else:  # Interpolation
            parts.append("?")
            params.append(item.value)
    return "".join(parts), params

query, params = safe_sql(t"SELECT * FROM users WHERE name = {name}")
# ("SELECT * FROM users WHERE name = ?", ["Alice"])
```

**When**: Building SQL, HTML, shell commands from user input. Replaces f-strings where
injection safety matters. **Don't**: Use for simple string formatting — f-strings are fine there.

## Decision Framework

1. **Start with functions** → class only when you need state across methods
2. **Protocol over ABC** for all interfaces
3. **Three before abstracting** — wait for 3 concrete cases
4. **Modules are namespaces** — not classes with only static methods
5. **Domain logic stays framework-free** — no FastAPI/SQLAlchemy imports in services
6. **Manual DI first** → container (dishka) when trees grow deep
7. **In-process events** for side effects → brokers for cross-service
8. **Don't use a pattern** if you don't have the problem it solves

## Unnecessary GoF Patterns in Python

- **Bridge/Visitor/Flyweight/Composite** → duck typing, singledispatch, lru_cache, recursive dataclass
- **Abstract Factory** → Protocol + dict of constructors
- **Memento/Prototype** → copy.replace() with __replace__ protocol (3.13+) / copy.deepcopy()
- **Template Method** → pass callables as arguments

## Detailed References

- `patterns-solid-and-antipatterns.md` — SOLID principles mapped to Python, architectural anti-patterns
- `patterns-combinations.md` — real-world pattern combinations with full code examples
