# Redis Streams & Pub/Sub

## Contents

- [Pub/Sub](#pubsub)
- [Streams](#streams)
- [Pub/Sub vs Streams Decision Matrix](#pubsub-vs-streams-decision-matrix)

## Pub/Sub

Fire-and-forget messaging. Messages are NOT persisted — if no subscriber is connected, the message is lost forever.

### Basic usage

```python
# Publisher
await r.publish("events:user", json.dumps({"action": "signup", "user_id": 42}))

# Subscriber
pubsub = r.pubsub()
await pubsub.subscribe("events:user")
async for msg in pubsub.listen():
    if msg["type"] == "message":
        data = json.loads(msg["data"])
        await process(data)
```

### Pattern subscriptions

Match multiple channels with glob patterns:

```python
await pubsub.psubscribe("events:*")  # matches events:user, events:order, etc.
async for msg in pubsub.listen():
    if msg["type"] == "pmessage":
        channel = msg["channel"]  # actual channel name
        pattern = msg["pattern"]  # matching pattern
```

### Reliability limitations

1. **No persistence**: messages exist only in transit
2. **No replay**: missed messages during disconnect are gone
3. **No consumer groups**: all subscribers receive all messages (no load balancing)
4. **Slow subscriber disconnect**: if subscriber can't keep up, Redis buffers up to `client-output-buffer-limit pubsub`, then disconnects the subscriber
5. **Global scope**: pub/sub is NOT isolated by database number — `SELECT 5` doesn't help

### Async reconnection (mandatory)

`redis.asyncio` PubSub does NOT auto-reconnect on `get_message()` failure. You must implement a reconnection loop:

```python
async def listen_with_reconnect(redis: Redis, channel: str) -> None:
    while True:
        try:
            pubsub = redis.pubsub()
            await pubsub.subscribe(channel)
            async for msg in pubsub.listen():
                if msg["type"] == "message":
                    await process(msg["data"])
        except (ConnectionError, TimeoutError, OSError) as e:
            log.warning("pubsub_reconnecting", error=str(e))
            await asyncio.sleep(1)  # backoff
        finally:
            try:
                await pubsub.aclose()
            except Exception:
                pass
```

### When to use Pub/Sub

- Cache invalidation signals (stale data is acceptable briefly)
- Real-time UI notifications (user will refresh if missed)
- Coordination signals between processes (idempotent actions)
- Any scenario where message loss is acceptable

## Streams

Append-only log with consumer groups, acknowledgment, and persistence. Messages persist in the stream even after consumption.

### Adding messages

```python
# Auto-generated ID (timestamp-based)
msg_id = await r.xadd("orders", {"type": "new", "order_id": "123", "amount": "99.50"})
# msg_id = "1712345678901-0" (ms timestamp + sequence)

# With max length (approximate for performance)
await r.xadd("logs", {"level": "info", "msg": "started"}, maxlen=100000, approximate=True)

# With MINID trimming (remove entries older than ID)
await r.xadd("events", {"type": "click"}, minid="1712300000000-0")
```

### Simple reading (no consumer group)

```python
# Read from beginning
messages = await r.xread(streams={"orders": "0"}, count=10)

# Block until new messages (polling)
messages = await r.xread(streams={"orders": "$"}, count=10, block=5000)
# "$" = only new messages after the XREAD call
```

### Consumer groups

Consumer groups distribute messages across multiple consumers. Each message goes to exactly one consumer in the group. Messages are acknowledged with XACK.

```python
# 1. Create consumer group (once, at startup)
try:
    await r.xgroup_create("orders", "processors", id="0", mkstream=True)
except redis.ResponseError as e:
    if "BUSYGROUP" not in str(e):
        raise  # group already exists — ignore

# 2. Consume messages
async def consume(redis: Redis, group: str, consumer: str) -> None:
    while True:
        results = await redis.xreadgroup(
            groupname=group,
            consumername=consumer,
            streams={"orders": ">"},  # ">" = undelivered messages only
            count=10,
            block=2000,  # block 2s if no messages
        )
        for stream_name, messages in results:
            for msg_id, fields in messages:
                try:
                    await process_order(fields)
                    await redis.xack("orders", group, msg_id)
                except Exception:
                    log.exception("order_processing_failed", msg_id=msg_id)
                    # Don't XACK — message stays in PEL for recovery
```

### Pending Entry List (PEL) recovery

Unacknowledged messages are tracked in the PEL. If a consumer crashes, another consumer can claim them:

```python
async def recover_pending(redis: Redis, group: str, recovery_consumer: str) -> None:
    """Claim messages idle for >30s and reprocess them."""
    pending = await redis.xpending_range(
        "orders", group,
        min="-", max="+",
        count=100,
        idle=30000,  # idle >30s
    )
    if not pending:
        return

    msg_ids = [entry["message_id"] for entry in pending]
    claimed = await redis.xclaim(
        "orders", group, recovery_consumer,
        min_idle_time=30000,
        message_ids=msg_ids,
    )
    for msg_id, fields in claimed:
        try:
            await process_order(fields)
            await redis.xack("orders", group, msg_id)
        except Exception:
            log.exception("recovery_failed", msg_id=msg_id)
```

### Stream trimming

Streams grow indefinitely unless trimmed. Two strategies:

```python
# By count (keep last N entries)
await r.xtrim("orders", maxlen=100000, approximate=True)
# approximate=True: may keep slightly more than maxlen (faster, uses macro nodes)

# By ID (remove entries older than timestamp)
cutoff_ms = int((time.time() - 86400) * 1000)  # 24h ago
await r.xtrim("orders", minid=f"{cutoff_ms}-0")
```

Or set maxlen/minid on XADD (trims on every write):
```python
await r.xadd("orders", fields, maxlen=100000, approximate=True)
```

### Stream info

```python
info = await r.xinfo_stream("orders")
# length, first-entry, last-entry, groups count

groups = await r.xinfo_groups("orders")
# name, consumers, pending, last-delivered-id per group

consumers = await r.xinfo_consumers("orders", "processors")
# name, pending, idle per consumer
```

## Pub/Sub vs Streams Decision Matrix

| Requirement | Pub/Sub | Streams |
|-------------|---------|---------|
| Message persistence | No | Yes |
| Consumer groups (load balancing) | No | Yes |
| Acknowledgment | No | Yes (XACK) |
| Replay from position | No | Yes (XREAD from any ID) |
| Message ordering | Within channel | Global per stream |
| Latency | Lowest (~0.1ms) | Low (~0.5ms) |
| Memory usage | None (transit only) | Grows with retained messages |
| Guaranteed delivery | At-most-once | At-least-once (with XACK) |
| Dead letter queue | No | Via PEL + XCLAIM |
| Multiple consumer groups | No | Yes (each group independently) |

### Choose Pub/Sub when
- Ultra-low latency matters more than reliability
- Message loss is acceptable (notifications, cache invalidation)
- All subscribers need all messages (broadcast)
- No need for message history

### Choose Streams when
- Messages must not be lost
- Need consumer groups for work distribution
- Need message replay or audit trail
- Need acknowledgment and retry on failure
- Need dead letter handling
