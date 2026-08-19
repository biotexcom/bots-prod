# Test Quality (Hypothesis + Mutmut)

## Contents

- [Overview](#overview)
- [When to Use](#when-to-use)
- [Hypothesis: Property-Based Testing](#hypothesis-property-based-testing)
- [Mutmut: Mutation Testing](#mutmut-mutation-testing)
- [Quick Reference](#quick-reference)
- [Common Mistakes](#common-mistakes)

## Overview

Two complementary techniques for measuring and improving test quality:
- **Hypothesis** (property-based testing) — generates random inputs, finds edge cases humans miss
- **Mutmut** (mutation testing) — mutates production code, checks if tests detect the change

Together they answer: "Do my tests actually catch bugs?"

## When to Use

- After writing unit tests — verify they're not just "green for show"
- Service has complex validation or business rules
- Serialization/deserialization logic (roundtrip testing)
- State transitions with invariants
- Before refactoring — ensure test suite will catch regressions

**When NOT to use:**
- Simple CRUD without validation logic
- Handlers (thin layer, no business logic to mutate)
- Repository tests (test real DB, not logic)

## Hypothesis: Property-Based Testing

### Core Idea

Instead of specific inputs → expected outputs, define **properties** that hold for ALL valid inputs.

| Property | Pattern | Example |
|----------|---------|---------|
| Roundtrip | `deserialize(serialize(x)) == x` | Contact → JSON → Contact |
| Idempotence | `f(f(x)) == f(x)` | Normalize phone twice = same result |
| Invariant | `postcondition(f(x))` always true | Status after assign is never "unassigned" |
| Boundary | No crash for any valid input | Service handles any string length |
| Commutativity | `f(a, b) == f(b, a)` | Merge contacts order doesn't matter |

### Strategies

Central file `tests/strategies.py` — all domain strategies in one place.

```python
from hypothesis import strategies as st

# Primitives
phone_numbers = st.from_regex(r"\+7\d{10}", fullmatch=True)
contact_names = st.text(
    alphabet=st.characters(categories=("L", "Zs")),
    min_size=1,
    max_size=100,
)

# Domain objects via st.builds
contacts = st.builds(
    Contact,
    id=st.integers(min_value=1),
    name=contact_names,
    phone=phone_numbers,
    manager_id=st.integers(min_value=1),
    status=st.sampled_from(["active", "archived", "blocked"]),
)

# Composite for complex invariants
@st.composite
def call_result_with_duration(draw):
    started = draw(st.datetimes())
    duration = draw(st.integers(min_value=0, max_value=7200))
    return CallResult(
        contact_id=draw(st.integers(min_value=1)),
        started_at=started,
        duration_seconds=duration,
        status=draw(st.sampled_from(["answered", "no_answer", "busy"])),
    )
```

### Async + Hypothesis

No `hypothesis.extra.trio` module exists in Hypothesis (`hypothesis.extra` only has things like `pytestplugin`, `numpy`, `django`). Trio/async integration with `@given` is provided by separate third-party packages `pytest-trio` and `hypothesis-trio`, not by an `hypothesis.extra.trio` submodule. The example below wraps the async test with `@pytest.mark.asyncio` instead:

```python
from hypothesis import given, settings

@pytest.mark.asyncio
@given(name=contact_names, phone=phone_numbers)
@settings(max_examples=50)
async def test_create_contact_validates(
    contact_service, mock_repo, name, phone
):
    mock_repo.create.return_value = Contact(
        id=1, name=name, phone=phone, manager_id=1, status="active"
    )
    result = await contact_service.create_contact(
        name=name, phone=phone, manager_id=1
    )
    assert result.name == name
```

**Note:** Each hypothesis example reuses the same fixture instances. If your service has mutable state, reset in the test body.

### Settings

```python
from hypothesis import settings, HealthCheck

# In conftest.py — project-wide defaults
settings.register_profile(
    "ci", max_examples=200, deadline=None
)
settings.register_profile(
    "dev", max_examples=50, deadline=400
)
settings.load_profile(os.getenv("HYPOTHESIS_PROFILE", "dev"))
```

Suppress `too_slow` health check for async tests:
```python
@settings(suppress_health_check=[HealthCheck.too_slow])
```

## Mutmut: Mutation Testing

### Core Idea

Mutmut modifies production code (e.g., `>` → `>=`, `True` → `False`, removes lines) and re-runs tests. If tests still pass — the mutation "survived" — meaning tests don't cover that logic path.

### Configuration

```toml
# pyproject.toml
[tool.mutmut]
source_paths = ["src/services/"]
# tests_dir is deprecated; use pytest_add_cli_args_test_selection instead
# runner has had no effect since 3.0.0 (mutmut is pytest-only now)
```

### CLI

```bash
# mutmut's positional argument is a Unix-glob-style pattern over mutant/module/function names, not a file path (file-level scoping comes from source_paths / only_mutate / do_not_mutate)
mutmut run "contact_service*"

# View, retest, and apply mutants interactively (mutmut 3.x TUI)
mutmut browse

# Apply a specific mutant to disk
mutmut apply <mutant_id>
```

### Interpreting Results

| Status | Meaning | Action |
|--------|---------|--------|
| **killed** | Test caught the mutation | Good — test works |
| **survived** | Tests still pass with mutation | Write a test for this case |
| **timeout** | Test ran too long with mutation | Usually OK (infinite loop mutation) |
| **suspicious** | Exit code != 0 but not test failure | Investigate |

### Target Only Business Logic

Mutate `services/` — that's where business rules live. Skip:
- `repositories/` — data access, tested via integration tests with real DB
- `handlers/` — thin layer, no logic to mutate
- `models/` — Pydantic/dataclass definitions, no logic

### Analyzing Survived Mutants

```bash
$ mutmut browse   # select mutant 42 in the TUI to view its diff
--- src/services/contact_service.py
+++ src/services/contact_service.py (mutant 42)
@@ -15,7 +15,7 @@
     async def assign_manager(self, contact_id: int, manager_id: int) -> AssignResult:
-        if contact.status == "blocked":
+        if contact.status != "blocked":
             raise ValidationError("Cannot assign blocked contact")
```

This survived → tests never check that blocked contacts are rejected. Write:

```python
@pytest.mark.asyncio
async def test_assign_manager_rejects_blocked_contact(
    contact_service, mock_repo
):
    mock_repo.get_by_id.return_value = Contact(
        id=1, name="X", status="blocked", manager_id=None
    )
    with pytest.raises(ValidationError, match="blocked"):
        await contact_service.assign_manager(contact_id=1, manager_id=5)
```

### Mutation Score Target

Aim for **≥80%** mutation score on services. 100% is usually not worth the effort — some mutations are equivalent (semantically identical to original).

## Quick Reference

| Task | Tool | Command |
|------|------|---------|
| Write property tests | hypothesis | `@given(...)` + strategies |
| Find untested paths | mutmut | `mutmut run` (file scoping via `source_paths`; the positional arg is a name/module glob pattern, not a file path) |
| View survived mutants | mutmut | `mutmut browse` |
| Run only hypothesis tests | pytest | `pytest -k hypothesis` |
| CI profile (more examples) | hypothesis | `HYPOTHESIS_PROFILE=ci pytest` |

## Common Mistakes

| Mistake | Fix |
|---------|-----|
| Hypothesis test with DB side effects | Mock repos — hypothesis runs 50+ times |
| No `max_examples` limit in dev | Set profile: dev=50, ci=200 |
| Mutating repos/handlers | Target only `services/` — business logic |
| Ignoring survived mutants | Each one is a gap — write a test or justify skip |
| `@given` on sync function in async test | Use `@pytest.mark.asyncio` + `async def` |
| No central strategies file | Create `tests/strategies.py` — reuse across tests |
