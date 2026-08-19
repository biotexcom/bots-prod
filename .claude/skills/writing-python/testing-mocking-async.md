# Mocking Async Code

## AsyncMock Basics

```python
from unittest.mock import AsyncMock, MagicMock

# Async function
mock = AsyncMock(return_value={"id": 1})
result = await mock("arg")  # {"id": 1}
mock.assert_called_once_with("arg")

# Error simulation
mock = AsyncMock(side_effect=ConnectionError("timeout"))
with pytest.raises(ConnectionError):
    await mock()

# Sequential returns
mock = AsyncMock(side_effect=[result_a, result_b, None])
```

## Async Context Manager

```python
mock_client = AsyncMock()
mock_client.__aenter__.return_value = mock_client
mock_client.__aexit__.return_value = False

async with mock_client as client:
    assert client is mock_client
```

## Async Iterator

```python
async def mock_async_iter(items):
    for item in items:
        yield item

mock = MagicMock()
mock.__aiter__ = lambda self: mock_async_iter([1, 2, 3])

results = [item async for item in mock]
assert results == [1, 2, 3]
```

## Where to Mock

**Mock at the boundary — the injected dependency:**

```python
# ✅ Mock the repository (service's dependency)
@pytest.mark.asyncio
async def test_service_logic(mock_contact_repo):
    mock_contact_repo.get_by_id.return_value = Contact(id=1, name="Alice")
    service = ContactService(repo=mock_contact_repo)
    result = await service.get_contact(1, requester_id=10)
    assert result.name == "Alice"

# ❌ Don't mock internals (brittle, tests implementation not behavior)
with patch("app.repositories.contact_repo._driver.execute"):
    ...
```

## Verifying Calls

```python
# Exact call
mock.assert_called_once_with(42)

# Any call with specific arg
mock.assert_any_call(42)

# Check call args
args, kwargs = mock.call_args
assert kwargs["contact_id"] == 42

# Not called
mock.assert_not_called()

# Call count
assert mock.call_count == 3
```
