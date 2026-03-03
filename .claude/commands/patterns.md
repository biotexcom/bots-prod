Audit code for design pattern anti-patterns: God classes, unnecessary abstractions, SOLID violations.

## Scope

$ARGUMENTS — file, directory, or description of what to check.

If no argument given — check ALL production Python files (`call_bot/**/*.py`).

## Steps

Read skill `~/.claude/skills/python-design-patterns/SKILL.md` and `references/solid-and-antipatterns.md` before starting.

For each Python file in scope, check sequentially:

### 1. God Classes / God Modules

- Class with 7+ public methods → split by responsibility
- Class with 3+ unrelated responsibilities → split into focused services
- Module with 15+ top-level functions → split by domain
- "Manager", "Handler", "Utils" in class name → likely God class

### 2. Unnecessary Classes

- Class with only `__init__` + one method → replace with function or `functools.partial`
- Class with only `@staticmethod` methods → replace with module functions
- Single-method Protocol → replace with `Callable` type alias
- Wrapper class that just delegates → remove indirection

### 3. SOLID Violations

- **SRP**: Class changes for multiple reasons? → split
- **OCP**: Adding behavior requires modifying existing code? → use Strategy/dict dispatch
- **LSP**: Subclass breaks parent contract? → use Protocol instead of inheritance
- **ISP**: Consumer forced to depend on methods it doesn't use? → split Protocol
- **DIP**: High-level module imports low-level directly? → introduce Protocol

### 4. Pattern Misuse

- Singleton via `__new__` → use module-level instance or DI `Scope.APP`
- Service Locator (`container.get()` in business code) → use constructor injection
- Strategy class with single method → use function/Callable
- Factory for 1-2 simple types → use direct construction
- Abstract Factory → use Protocol + dict of constructors
- Builder for <5 params → use keyword args + dataclass defaults

### 5. Circular Dependencies

- Service A imports Service B and vice versa → introduce coordinator or Protocol
- Circular imports between modules → use `TYPE_CHECKING` guard or Protocol

### 6. Over-Engineering

- Abstraction used only once → inline it (Rule of Three)
- Multiple inheritance levels → flatten with composition
- Generic code that handles one case → make concrete

## Report Format

For each file with findings:

```
### `path/to/file.py`

**God Classes:** N findings
- ClassName: N methods, responsibilities: X, Y, Z → split into...

**Unnecessary Classes:** N findings
- ClassName: single method `do()` → replace with function

**SOLID:** N violations
- line X: [principle] description → fix

**Pattern Misuse:** N findings
- line X: description → better approach

**Circular Deps:** N findings
- module_a ↔ module_b → fix approach

**Over-Engineering:** N findings
- description → simplification
```

## Rules

1. Read the skill FIRST, then analyze files
2. Check only Python files (`.py`)
3. Don't touch tests (`tests/`) — production code only
4. Show report, DON'T apply fixes automatically
5. After report, ask: "Apply fixes?"
