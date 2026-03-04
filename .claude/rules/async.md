# Async (Python 3.13+)
Before writing async code, read the skill:
- `~/.claude/skills/async-python-patterns/SKILL.md` and relevant `references/`
## CRITICAL
1. **No fire-and-forget tasks** — never bare `create_task()` without `await`, `TaskGroup`, or `add_done_callback`. For intentional fire-and-forget (e.g. `schedule_delete`), track in `_pending: set[Task]` + `task.add_done_callback(_pending.discard)` to prevent GC and ensure cleanup
2. **`asyncio.timeout()` not `wait_for()`** — context manager, composable, re-schedulable
3. **Never block in async** — no `time.sleep()`, sync file I/O, or CPU work; use `asyncio.to_thread()`
## HIGH
4. **TaskGroup for parallel work** — structured concurrency; cancels siblings on error; handle `ExceptionGroup` with `except*`
5. **contextvars propagate automatically** — `create_task()` copies context; `to_thread()` propagates; no manual passing needed
6. **Graceful shutdown** — cancel all tasks, `await gather(*tasks, return_exceptions=True)`, handle `CancelledError` cleanup
7. **Always re-raise CancelledError** — it's `BaseException`; cleanup then `raise`; never swallow
## MEDIUM
8. **`eager_task_factory`** — set at startup for high-throughput paths; 2-5x faster for tasks that complete without suspend
9. **`aclosing()` for async generators** — prevents resource leaks on early iteration stop
10. **`Queue.shutdown()` (3.13+)** — replaces sentinel pattern for producer-consumer termination
