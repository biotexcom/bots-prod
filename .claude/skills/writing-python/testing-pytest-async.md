# pytest-asyncio Configuration Reference

## pyproject.toml Configuration

```toml
[tool.pytest.ini_options]
asyncio_mode = "strict"                          # explicit markers required
asyncio_default_fixture_loop_scope = "function"   # safest default
asyncio_default_test_loop_scope = "function"      # safest default
asyncio_debug = true                              # detect slow callbacks
testpaths = ["tests"]
filterwarnings = [
    "error",
    "ignore::DeprecationWarning:httpx",
]
```

## Mode Comparison

| Mode | Behavior | Use when |
|------|----------|----------|
| `strict` | Must add `@pytest.mark.asyncio` to every async test | Preferred when the suite supports more than one async framework (asyncio + trio, …) |
| `auto` | All `async def test_*` collected automatically | Recommended default for projects using asyncio as their only async library |

## loop_scope Parameter

Controls which event loop the test/fixture runs in.

```python
import pytest
import pytest_asyncio

# Function scope (default) — fresh loop per test
@pytest.mark.asyncio(loop_scope="function")
async def test_isolated():
    ...

# Module scope — all tests in file share one loop
pytestmark = pytest.mark.asyncio(loop_scope="module")

# Class scope
@pytest.mark.asyncio(loop_scope="class")
class TestSharedLoop:
    async def test_a(self): ...
    async def test_b(self): ...  # same loop as test_a
```

**Supported:** `"function"`, `"class"`, `"module"`, `"package"`, `"session"`.

**Rule:** Fixture `loop_scope` must be >= fixture `scope`.

## Migration from 0.21 (Custom event_loop)

```python
# ❌ REMOVED in 1.0.0 — do not use
@pytest.fixture(scope="module")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()

# ✅ Use loop_scope on fixtures instead
@pytest_asyncio.fixture(loop_scope="module", scope="module")
async def shared_resource():
    resource = await create_resource()
    yield resource
    await resource.cleanup()
```

## Async Fixture Decorator

Always use `@pytest_asyncio.fixture` for async fixtures, never `@pytest.fixture`:

```python
# ✅ Correct
@pytest_asyncio.fixture
async def db_connection():
    conn = await connect()
    yield conn
    await conn.close()

# ❌ Wrong — pytest doesn't know this is async
@pytest.fixture
async def db_connection():
    ...
```
