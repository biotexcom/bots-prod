# Mocking async code and this repo's test-stack conventions

## Contents

- [Mocking Async Code](#mocking-async-code)
- [Dishka Test Container **[stack]**](#dishka-test-container-stack)
- [stamina Testing Mode **[stack]**](#stamina-testing-mode-stack)
- [Parametrize Edge Cases](#parametrize-edge-cases)
- [conftest Layering](#conftest-layering)
- [No Sleep in Tests](#no-sleep-in-tests)
- [Migration Notes](#migration-notes)
- [Common Mistakes](#common-mistakes)

## Mocking Async Code

### AsyncMock basics

```python
from unittest.mock import AsyncMock, MagicMock

# Mock async function
mock_repo = AsyncMock()
mock_repo.get_by_id.return_value = Contact(id=1, name="Alice")

# Mock async context manager
mock_client = AsyncMock()
mock_client.__aenter__.return_value = mock_client
mock_client.__aexit__.return_value = False

# Mock with side effect (error simulation)
mock_repo.create.side_effect = DatabaseError("connection lost")

# Sequential returns
mock_repo.get_by_id.side_effect = [contact_a, contact_b, None]
```

### Where to mock

**Mock at service boundary** — replace the repository, not internals:

```python
# ✅ Mock the dependency (repository)
@pytest.mark.asyncio  # strict mode only — drop this line on an `auto` project
async def test_service(mock_contact_repo):
    service = ContactService(repo=mock_contact_repo)
    mock_contact_repo.get_by_id.return_value = Contact(id=1, name="Alice")
    result = await service.get_contact(1, requester_id=10)
    assert result.name == "Alice"

# ❌ Mock deep internals
@pytest.mark.asyncio  # strict mode only — drop this line on an `auto` project
async def test_service_bad():
    with patch("some_db_driver.AsyncClient.execute") as mock_execute:
        # Too deep, brittle, tests implementation not behavior
        ...
```

## Dishka Test Container **[stack]**

Override real providers with test doubles:

```python
from dishka import make_async_container, Provider, Scope, provide

class TestProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def contact_repo(self) -> ContactRepository:
        return AsyncMock(spec=ContactRepository)

@pytest_asyncio.fixture
async def container():
    container = make_async_container(TestProvider())
    yield container
    await container.close()
```

## stamina Testing Mode **[stack]**

Disable retries globally — tests should fail fast:

```python
# conftest.py
import stamina

@pytest.fixture(autouse=True)
def _disable_retries():
    stamina.set_testing(testing=True)
    yield
    stamina.set_testing(testing=False)
```

## Parametrize Edge Cases

```python
@pytest.mark.parametrize(
    "phone, expected_error",
    [
        ("", "Phone required"),
        ("+1", "Phone too short"),
        ("not-a-phone", "Invalid format"),
        ("+" + "1" * 20, "Phone too long"),
    ],
)
@pytest.mark.asyncio  # strict mode only — drop this line on an `auto` project
async def test_validate_phone_rejects_invalid(contact_service, phone, expected_error):
    with pytest.raises(ValidationError, match=expected_error):
        await contact_service.validate_phone(phone)
```

## conftest Layering

This shows how conftest files LAYER, not where tests must live — the directory scheme is the
project's (see the pyramid table's note). Any scheme layers the same way: a root conftest for
shared infra, one per subtree for what only that subtree needs.

```
tests/
  conftest.py              # shared: db/client mocks, factory fixtures, stamina disable
  <subtree>/
    conftest.py            # what only this subtree needs (e.g. mock repos, mock services)
    test_....py
  <other-subtree>/
    conftest.py            # e.g. real DB client, test DB setup
    test_....py
```

Each level adds fixtures. Inner conftest inherits outer.

## No Sleep in Tests

The anti-pattern is sleeping a FIXED duration to wait for something — it is flaky (too short
on a loaded machine) and slow (always pays the full wait). Wait on the actual condition
instead. `time.sleep()` is worse still: it blocks the event loop, so what you are waiting for
cannot even progress.

```python
# ❌ Flaky, slow — a guessed duration
await asyncio.sleep(1)
assert task.done()

# ❌❌ Worse — blocks the loop, the task can never finish
time.sleep(1)

# ✅ Wait on the condition
result = await asyncio.wait_for(task, timeout=5.0)
assert result == expected
```

## Migration Notes

- The `event_loop` fixture is **gone** — removed in pytest-asyncio 1.0.0 after a long
  deprecation. Overriding it is now a plain «no such fixture» error, not a warning, and no
  `filterwarnings` setting affects that. Use the `loop_scope` parameter on fixtures/markers.
- `asyncio_default_fixture_loop_scope` / `asyncio_default_test_loop_scope` config keys control
  the defaults; `pytest.mark.asyncio(scope=…)` was renamed to `loop_scope=…`.
- Anything else you hit while upgrading: read the changelog and the «migrate from 0.23» guide
  for the version the project actually pins — do not trust a version note in this file, which
  ages by definition.

## Common Mistakes

| Mistake | Fix |
|---------|-----|
| `@pytest.fixture` on async function | Use `@pytest_asyncio.fixture` |
| Missing `@pytest.mark.asyncio` in strict mode | Add marker to every async test (in `auto` mode: remove it — it is redundant) |
| Custom `event_loop` fixture | Remove; use `loop_scope` parameter |
| Mocking internals instead of boundaries | Mock the injected dependency (repo/client) |
| `time.sleep()` / `await asyncio.sleep(N)` to wait for something | Wait on the condition — `await asyncio.wait_for(task, timeout=…)` |
| Test doing too many things | Split: one concept = one test function |
| No `stamina.set_testing(True)` **[stack]** | Add autouse fixture in root conftest |
