# Typing (Python 3.13+)
Before working with types, read the skill:
- `~/.claude/skills/tighten-types/SKILL.md`
## CRITICAL
1. **Strict mode** — mypy `strict = true`, pyright `"strict"`. Every `Any` requires `# type: ignore[reason]` or a justification comment
2. **Modern syntax** — `X | None` not `Optional[X]`, `list[int]` not `List[int]`, PEP 695 generics `class Foo[T]:` not `TypeVar`
3. **Protocol > ABC** — for duck typing use `Protocol`, not abstract classes
## HIGH
4. **TypeIs > TypeGuard** — `TypeIs` (3.13+) narrows type in both if/else branches
5. **ReadOnly** — immutable TypedDict fields: `ReadOnly[str]` for API responses and configs
6. **Type defaults** — `class Stack[T = int]:` instead of `T = TypeVar("T", default=int)`
7. **Pydantic BaseModel** — API boundaries and validation; `TypedDict` — internal data without validation
## MEDIUM
8. **@overload** — when return type depends on arguments (bool flag, Literal, input type)
9. **`warnings.deprecated()`** — mark deprecated code via type system + runtime
10. **`collections.abc`** — `Sequence`, `Mapping`, `Iterable` in parameters; concrete types in return
11. **`from __future__ import annotations`** — default approach for annotation-only imports. Makes all annotations strings → no runtime resolution → no `NameError`. Use in files where types are only needed for annotations, not runtime code
12. **`TYPE_CHECKING` only for circular imports** — `if TYPE_CHECKING: from models import Contact` when two modules import each other. Not needed if `from __future__ import annotations` is enough. Never combine both for the same import
