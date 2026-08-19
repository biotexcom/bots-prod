# Redis Error Handling

## Contents

- [Exception Hierarchy (redis-py 8.x)](#exception-hierarchy-redis-py-8x)
- [Retryable vs Non-Retryable](#retryable-vs-non-retryable)
- [Retry Patterns](#retry-patterns)

## Exception Hierarchy (redis-py 8.x)

```
RedisError (base)
├── ConnectionError (NETWORK)
│   ├── AuthenticationError (AUTH) — wrong password / missing auth
│   ├── AuthorizationError (AUTH) — ACL denied
│   ├── BusyLoadingError (NETWORK) — server loading dataset from disk
│   ├── MaxConnectionsError — pool exhausted
│   └── ExternalAuthProviderError
├── TimeoutError (NETWORK) — NOT a subclass of ConnectionError
├── ResponseError (SERVER)
│   ├── NoScriptError — EVALSHA for unknown SHA
│   ├── OutOfMemoryError — maxmemory hit + noeviction policy
│   ├── ExecAbortError — MULTI/EXEC aborted (queued command error)
│   ├── ReadOnlyError — write to read-only replica
│   ├── NoPermissionError (AUTH) — ACL denied (subclass of ResponseError)
│   ├── ModuleError — Redis module error
│   ├── AskError — Cluster ASK redirect
│   │   └── MovedError — Cluster MOVED redirect
│   ├── ClusterCrossSlotError
│   ├── ClusterDownError (also ClusterError) — cluster is down
│   │   └── MasterDownError — master unavailable
│   ├── AuthenticationWrongNumberOfArgsError (AUTH) — AUTH called with wrong number of args
│   ├── NoSuchFieldsetError
│   └── TryAgainError — Cluster retry suggestion
├── InvalidResponse — malformed server response
├── DataError — client-side data validation (wrong types, bad args)
├── PubSubError — Pub/Sub protocol error
├── WatchError — WATCH key modified before EXEC
└── LockError (also ValueError) — lock acquire/release
    └── LockNotOwnedError — release/extend non-owned lock
```

All from `redis.exceptions`.

## Retryable vs Non-Retryable

| Exception | Retryable? | Why |
|-----------|-----------|-----|
| `ConnectionError` | Yes | Transient network issue, reconnect may succeed |
| `TimeoutError` | Yes | Server may be temporarily slow |
| `BusyLoadingError` | Yes | Server loading dataset, will be ready soon |
| `MaxConnectionsError` | Maybe | Pool exhausted — retry after backoff if connections freed |
| `OSError` / `ConnectionRefusedError` | Yes | Raw socket errors in async path (may not be wrapped) |
| `DataError` | No | Client-side bug: wrong argument types |
| `ResponseError` | No | Command error: wrong type, syntax error |
| `OutOfMemoryError` | No | Server OOM; retrying won't free memory |
| `AuthenticationError` | No | Wrong credentials won't become right |
| `WatchError` | Yes (special) | Optimistic lock conflict — use `r.transaction()` for auto-retry |
| `NoScriptError` | Yes (special) | Script evicted — `register_script()` handles automatically |

**Async gotcha**: The first exception from `redis.asyncio` on a failed connect may be a raw `OSError` or `socket.gaierror` rather than `ConnectionError`. Always catch `(ConnectionError, TimeoutError, OSError)` for maximum robustness.

## Retry Patterns

### stamina (recommended for business operations)

```python
import stamina
from redis.exceptions import ConnectionError, TimeoutError

@stamina.retry(on=(ConnectionError, TimeoutError, OSError), attempts=3, timeout=5)
async def get_state(self, tid: int) -> dict[str, str]:
    return await self._redis.hgetall(f"state:{tid}")

@stamina.retry(on=(ConnectionError, TimeoutError, OSError), attempts=3, timeout=10)
async def save_with_pipeline(self, tid: int, data: dict) -> None:
    async with self._redis.pipeline(transaction=False) as pipe:
        pipe.hset(f"state:{tid}", mapping=data)
        pipe.set(f"flag:{tid}", "1", ex=60)
        await pipe.execute()
```

### Built-in redis-py retry (connection-level)

```python
from redis.asyncio import Redis
from redis.backoff import ExponentialBackoff
from redis.retry import Retry

retry = Retry(ExponentialBackoff(cap=10, base=1), retries=3)

r = Redis(
    host="redis",
    port=6379,
    retry=retry,
    retry_on_error=[BusyLoadingError],  # adds to default set
    socket_timeout=5,
    socket_connect_timeout=10,
)
```

Available backoff strategies (`redis.backoff`):
- `NoBackoff` — 0 delay (testing)
- `ConstantBackoff(backoff)` — fixed delay
- `ExponentialBackoff(cap, base)` — `min(cap, base * 2^failures)`, no jitter
- `FullJitterBackoff(cap, base)` — `uniform(0, min(cap, base * 2^failures))`
- `EqualJitterBackoff(cap, base)` — half exponential + half random
- `DecorrelatedJitterBackoff(cap, base)` — correlated with previous
- `ExponentialWithJitterBackoff(cap, base)` — default: `min(cap, random() * base * 2^failures)`

### When to use which

| Scenario | Use |
|----------|-----|
| Single-command repo methods | Built-in retry sufficient |
| Multi-command pipeline operations | stamina around entire block (defensive; the redis-py #2973 pipeline retry bug was fixed in v5.0.2) |
| Consistent retry across Redis + HTTP + DB | stamina everywhere |
| FSM state ops (aiogram RedisStorage) | Built-in retry via `connection_kwargs` in constructor |
