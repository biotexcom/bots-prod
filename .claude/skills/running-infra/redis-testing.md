# Redis Testing Patterns

## Contents

- [fakeredis (Primary Tool)](#fakeredis-primary-tool)
- [Testing TTL](#testing-ttl)
- [Testing Pipelines](#testing-pipelines)
- [Testing Pub/Sub](#testing-pubsub)

## fakeredis (Primary Tool)

In-memory Redis implementation for unit tests. No Redis server needed.

```bash
pip install fakeredis         # core
pip install fakeredis[lua]    # Lua scripting support
pip install fakeredis[json]   # RedisJSON module support
```

### Basic fixture pattern

```python
from fakeredis.aioredis import FakeRedis

@pytest.fixture
def redis() -> FakeRedis:
    """Fresh FakeRedis per test — automatic isolation."""
    return FakeRedis(decode_responses=True)

@pytest.fixture
def store(redis: FakeRedis) -> RedisCallState:
    return RedisCallState(redis)
```

Each `FakeRedis()` call in a function-scoped fixture creates isolated in-memory state. No cleanup needed between tests.

### Match production config

`decode_responses` must match production:
```python
# If production uses decode_responses=True
FakeRedis(decode_responses=True)   # returns str
# If production uses decode_responses=False (default)
FakeRedis()                         # returns bytes
```

Mismatch causes assertion failures: `b"value"` vs `"value"`.

### Shared state behavior (fakeredis v2.21.2, reverted in v2.21.3)

`FakeRedis()` instances are isolated by default (each gets its own `FakeServer`) — v2.21.2 (2024-03-10) briefly made instances with the same connection params share state by default, but that was reverted two days later in v2.21.3 (2024-03-12). For explicit isolation:

```python
# Option A: Different host per test (recommended)
from uuid import uuid4
FakeRedis(host=str(uuid4()))

# Option B: Explicit server isolation
server = FakeServer()
client = FakeRedis(server=server)
```

In function-scoped fixtures, the default behavior is usually fine because each test gets a fresh fixture.

### Simulating connection failure

```python
from fakeredis import FakeServer

def test_connection_error(redis: FakeRedis):
    server = redis.server  # access underlying FakeServer
    server.connected = False

    with pytest.raises(ConnectionError):
        await redis.get("key")

    server.connected = True  # restore
```

## Testing TTL

### Check TTL value, not actual expiration (no sleep needed)

```python
async def test_calling_flag_has_ttl(store: RedisCallState, redis: FakeRedis):
    await store.set_calling(telegram_id=42, contact_id=1)
    ttl = await redis.ttl("call:calling:42")
    assert ttl > 0  # has TTL

async def test_state_hash_no_ttl(store: RedisCallState, redis: FakeRedis):
    await store.set_result(telegram_id=42, contact_id=1, result="ANSWER")
    ttl = await redis.ttl("call:state:42")
    assert ttl == -1  # no TTL (persists until manual delete)
```

### If you must test actual expiration

```python
# Use short TTL + sleep (simple but slow)
async def test_key_expires():
    await r.set("key", "value", ex=1)
    await asyncio.sleep(1.1)
    assert await r.get("key") is None
```

Avoid this pattern when possible — it makes tests slow and potentially flaky.

## Testing Pipelines

```python
async def test_pipeline_saves_atomically(store: RedisCallState, redis: FakeRedis):
    """Verify pipeline sets both hash field and flag key."""
    await store.set_calling(telegram_id=42, contact_id=1)

    # Both keys should be set
    flag = await redis.exists("call:calling:42")
    state = await redis.hget("call:state:42", "1")
    assert flag
    assert state is not None

async def test_pipeline_partial_failure():
    """Non-transactional pipeline: each command independent."""
    async with redis.pipeline(transaction=False) as pipe:
        pipe.set("key", "value")
        pipe.lpush("key", "wrong_type")  # WRONGTYPE error
        pipe.get("key")
        results = await pipe.execute(raise_on_error=False)

    assert results[0] is True
    assert isinstance(results[1], Exception)
    assert results[2] == "value"
```

## Testing Pub/Sub

```python
async def test_pubsub_message():
    """Use unique channel names to avoid cross-test interference."""
    channel = f"test:{uuid4()}"
    received = []

    pubsub = redis.pubsub()
    await pubsub.subscribe(channel)

    # Consume subscription confirmation
    msg = await pubsub.get_message(timeout=1.0)
    assert msg["type"] == "subscribe"

    # Publish and receive
    await redis.publish(channel, "hello")
    msg = await pubsub.get_message(timeout=1.0)
    assert msg["type"] == "message"
    assert msg["data"] == "hello"

    await pubsub.unsubscribe(channel)
    await pubsub.aclose()
```

Always use `asyncio.wait_for(coro, timeout=N)` to prevent hanging tests if pub/sub breaks.
