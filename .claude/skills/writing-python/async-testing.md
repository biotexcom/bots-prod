# Async Testing Patterns

See the full `python-testing-strategies` skill for comprehensive testing guide. This reference covers async-specific patterns only.

## pytest-asyncio Setup

```toml
# pyproject.toml
[tool.pytest.ini_options]
asyncio_mode = "strict"
asyncio_default_fixture_loop_scope = "function"
```

```python
import pytest

@pytest.mark.asyncio
async def test_async_operation():
    result = await my_async_function()
    assert result == expected
```

## AsyncMock Quick Reference

```python
from unittest.mock import AsyncMock

# Basic async mock
mock_fn = AsyncMock(return_value=42)
result = await mock_fn()  # 42

# Error simulation
mock_fn = AsyncMock(side_effect=ConnectionError("timeout"))

# Sequential returns
mock_fn = AsyncMock(side_effect=[1, 2, 3])

# Async context manager
mock_cm = AsyncMock()
mock_cm.__aenter__.return_value = mock_cm
mock_cm.__aexit__.return_value = False
```

## Testing TaskGroup Code

```python
@pytest.mark.asyncio
async def test_taskgroup_error_handling():
    """Verify that ExceptionGroup is raised when tasks fail."""
    with pytest.raises(ExceptionGroup) as exc_info:
        async with asyncio.TaskGroup() as tg:
            tg.create_task(failing_task())

    assert len(exc_info.value.exceptions) == 1
```

## Testing Timeouts

```python
@pytest.mark.asyncio
async def test_timeout_behavior():
    with pytest.raises(TimeoutError):
        async with asyncio.timeout(0.01):
            await asyncio.sleep(10)
```

## Testing Cancellation

```python
@pytest.mark.asyncio
async def test_graceful_cancellation():
    task = asyncio.create_task(long_running_task())
    await asyncio.sleep(0.01)
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task
```
