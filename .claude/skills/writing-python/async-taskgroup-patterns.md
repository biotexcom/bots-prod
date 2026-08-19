# TaskGroup Patterns

## Contents

- [Basic Fan-Out with Result Collection](#basic-fan-out-with-result-collection)
- [Semaphore-Limited Concurrency](#semaphore-limited-concurrency)
- [Handling ExceptionGroup](#handling-exceptiongroup)
- [Nested TaskGroups](#nested-taskgroups)
- [Producer-Consumer with TaskGroup](#producer-consumer-with-taskgroup)
- [Python 3.13: Queue.shutdown() (replaces sentinel)](#python-313-queueshutdown-replaces-sentinel)

## Basic Fan-Out with Result Collection

```python
import asyncio

async def fan_out(ids: list[int]) -> list[Result]:
    async with asyncio.TaskGroup() as tg:
        tasks = [tg.create_task(fetch(id), name=f"fetch-{id}") for id in ids]
    return [t.result() for t in tasks]
```

## Semaphore-Limited Concurrency

```python
async def limited_fan_out(urls: list[str], limit: int = 10) -> list[str]:
    sem = asyncio.Semaphore(limit)

    async def bounded_fetch(url: str) -> str:
        async with sem:
            return await fetch(url)

    async with asyncio.TaskGroup() as tg:
        tasks = [tg.create_task(bounded_fetch(u)) for u in urls]
    return [t.result() for t in tasks]
```

## Handling ExceptionGroup

```python
try:
    async with asyncio.TaskGroup() as tg:
        tg.create_task(risky_a())
        tg.create_task(risky_b())
except* ValueError as eg:
    for exc in eg.exceptions:
        log.warning("value_error_in_group", error=str(exc))
except* ConnectionError as eg:
    for exc in eg.exceptions:
        log.error("connection_error_in_group", error=str(exc))
```

## Nested TaskGroups

Inner group failure propagates to outer group, which cancels all its tasks:

```python
async with asyncio.TaskGroup() as outer:
    async def inner_work():
        async with asyncio.TaskGroup() as inner:
            inner.create_task(step_a())  # if this fails...
            inner.create_task(step_b())  # ...this is cancelled

    outer.create_task(inner_work())      # inner failure propagates here
    outer.create_task(independent_work())  # ...and this is also cancelled
```

## Producer-Consumer with TaskGroup

```python
async def producer_consumer(items: list[Item]) -> None:
    queue: asyncio.Queue[Item | None] = asyncio.Queue(maxsize=10)

    async def producer():
        for item in items:
            await queue.put(item)
        await queue.put(None)  # sentinel

    async def consumer():
        while (item := await queue.get()) is not None:
            await process(item)
            queue.task_done()

    async with asyncio.TaskGroup() as tg:
        tg.create_task(producer())
        tg.create_task(consumer())
```

## Python 3.13: Queue.shutdown() (replaces sentinel)

```python
async def producer_consumer_313(items: list[Item]) -> None:
    queue: asyncio.Queue[Item] = asyncio.Queue(maxsize=10)

    async def producer():
        for item in items:
            await queue.put(item)
        queue.shutdown()  # no sentinel needed

    async def consumer():
        try:
            while True:
                item = await queue.get()
                await process(item)
        except asyncio.QueueShutDown:
            pass  # clean exit

    async with asyncio.TaskGroup() as tg:
        tg.create_task(producer())
        tg.create_task(consumer())
```
