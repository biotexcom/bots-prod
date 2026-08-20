---
name: writing-python
description: "Python backend craft for this monorepo, split into parts. Use when writing or reviewing Python: asyncio TaskGroup, cancellation, timeouts and blocking calls (async-python-patterns); exception hierarchies, raise-from, stamina retry, ExceptionGroup and except* (error-handling-patterns); Strategy, State, Observer, Factory, Protocol and SOLID (python-design-patterns); truthiness, walrus, EAFP, comprehensions and anti-patterns (python-idioms); layers, Clean, Hexagonal, DDD, repositories and where business logic goes (python-layered-architecture); data-structure choice, hot paths, caching and orjson (python-performance); pytest-asyncio, fixtures, mocking async and the testing pyramid (python-testing-strategies); structlog processors, context propagation and testing logs (structured-logging); Hypothesis property tests and mutmut mutation testing (test-quality). Reach for it even when the request never names these topics — not opening it means re-deciding what this repo settled."
---

# Writing Python

A router, not a reference. Every part below is ≤250 lines and stands alone: open the ONE
its routing line names, not the group. Parts are terminal — none links to another.

Find a topic fast: `grep -il "<concept>" .claude/skills/writing-python/*.md`

The doing-tools that used to live here are COMMANDS now: `/tighten-types`, `/try-except`,
`/pre-mortem`, `/test-quality`. Their knowledge halves are parts below.

## Parts

### Async

- [async.md](async.md) — open when writing asyncio: TaskGroup, as_completed, timeouts, cancellation, never blocking the event loop
- [async-task-lifecycle.md](async-task-lifecycle.md) — open when a task must be supervised, synchronized, or shut down gracefully: Lock/Semaphore/Event, contextvars across tasks, Queue.shutdown, eager task factory, async generators
- [async-taskgroup-patterns.md](async-taskgroup-patterns.md) — open when fanning out work: result collection, semaphore-limited concurrency, ExceptionGroup handling, nested groups, producer-consumer
- [async-cancellation.md](async-cancellation.md) — open when cancellation misbehaves: CancelledError as BaseException, shield, cleanup, uncancel
- [async-production-patterns.md](async-production-patterns.md) — open when running async in production: signal handling, deadline propagation, backpressure, health checks, background-task registry
- [async-testing.md](async-testing.md) — open when testing async code: pytest-asyncio setup, AsyncMock, testing TaskGroup, timeouts and cancellation

### Errors

- [errors.md](errors.md) — open when designing error handling: core principles, the handler matrix, the common anti-patterns
- [errors-exception-hierarchy.md](errors-exception-hierarchy.md) — open when designing an exception hierarchy: design principles and the base template
- [errors-domain-and-messages.md](errors-domain-and-messages.md) — open when naming domain errors or writing their messages: worked examples, the detailed handler matrix
- [errors-retry.md](errors-retry.md) — open when adding retry: stamina patterns, and choosing what may be retried at all
- [errors-resilience.md](errors-resilience.md) — open when a dependency can be down: circuit breakers, graceful degradation, testing retry logic
- [errors-async.md](errors-async.md) — open when errors cross an await: ExceptionGroup, except*, TaskGroup error handling
- [errors-async-tasks.md](errors-async-tasks.md) — open when a task fails silently: CancelledError, fire-and-forget safety, timeout patterns, background-task errors

### Design patterns

- [patterns.md](patterns.md) — open when choosing a pattern: the typing features behind them, Strategy, State, Observer, Factory, Decorator
- [patterns-composition.md](patterns-composition.md) — open when composing objects: Chain of Responsibility, Facade, Builder, Adapter, Singleton
- [patterns-modern-python.md](patterns-modern-python.md) — open when reaching for a GoF pattern in modern Python: actor model, t-string templates, the decision framework, patterns Python does not need
- [patterns-solid-and-antipatterns.md](patterns-solid-and-antipatterns.md) — open when reviewing a class: SOLID, God class, circular imports, service locator, premature abstraction
- [patterns-combinations.md](patterns-combinations.md) — open when several patterns meet in one flow: repository+service+DI, state+strategy, middleware+observer, facade

### Idioms

- [idioms.md](idioms.md) — open when writing everyday Python: truthiness, guard clauses, walrus, EAFP vs LBYL, unpacking, comprehensions, default values
- [idioms-strings-loops-context.md](idioms-strings-loops-context.md) — open when writing string, loop or context-manager code, or checking against the anti-idioms list
- [idioms-stdlib-patterns.md](idioms-stdlib-patterns.md) — open when the stdlib already has it: operator, functools, pathlib over os.path
- [idioms-python-313.md](idioms-python-313.md) — open when targeting 3.13: copy.replace, TypeIs, TypeVar defaults, ReadOnly TypedDict, queue shutdown, warnings.deprecated
- [idioms-python-314.md](idioms-python-314.md) — open when targeting 3.14: t-strings, deferred annotations, Placeholder, uuid7, and the version quick-reference table

### Layers and architecture

- [layers.md](layers.md) — open when deciding project structure: choosing an architecture, then Layered, Clean, Hexagonal
- [layers-ddd-and-boundaries.md](layers-ddd-and-boundaries.md) — open when drawing a boundary: DDD in brief, Protocols as boundaries, where validation lives
- [layers-clean-architecture.md](layers-clean-architecture.md) — open when applying Clean Architecture: the dependency rule and what belongs in each layer
- [layers-hexagonal-architecture.md](layers-hexagonal-architecture.md) — open when writing ports and adapters: inbound/outbound ports, composition root, testing
- [layers-ddd-patterns.md](layers-ddd-patterns.md) — open when modelling a domain: bounded contexts, value objects, entities, aggregates
- [layers-ddd-events-and-cqrs.md](layers-ddd-events-and-cqrs.md) — open when the domain must publish: domain events, repository pattern, CQRS, pitfalls
- [layers-contracts.md](layers-contracts.md) — open when deciding what a layer may return: the contract table, return types, DI scopes, file organization
- [layers-common-violations.md](layers-common-violations.md) — open when reviewing for leakage: logic in handlers, repos called from handlers, framework types in services
- [layers-dependency-injection.md](layers-dependency-injection.md) — open when wiring dependencies: constructor DI, FastAPI Depends, aiogram context data, Dishka
- [layers-unit-of-work.md](layers-unit-of-work.md) — open when one operation spans repositories and must be atomic
- [layers-event-driven.md](layers-event-driven.md) — open when choosing events over direct calls: frozen event dataclasses, an async event bus
- [layers-middleware-patterns.md](layers-middleware-patterns.md) — open when writing middleware: outer vs inner layers, ContextVar for request-scoped data

### Performance

- [perf.md](perf.md) — open when something is slow: when to optimize at all, the data-structure decision table, the top anti-patterns
- [perf-time-complexity.md](perf-time-complexity.md) — open when choosing a container: operation costs for list, tuple, dict, set, deque, str, heapq, bisect, Counter
- [perf-memory.md](perf-memory.md) — open when memory is the problem: sizes of scalars, strings and containers, `__slots__`, lazy vs materialized
- [perf-profiling.md](perf-profiling.md) — open when you need a measurement: timeit, cProfile, line_profiler, tracemalloc, py-spy, startup time
- [perf-itertools.md](perf-itertools.md) — open when building a data pipeline: itertools patterns, yield from, O(1)-memory ETL, the memory traps
- [perf-modern-cpython.md](perf-modern-cpython.md) — open when the runtime version matters: 3.11-3.14 speedups, specializing interpreter, JIT and free-threading status
- [perf-reference-tables.md](perf-reference-tables.md) — open when comparing options: record types, exception cost, serialization, memoization, concurrency choice

### Testing

- [testing.md](testing.md) — open when planning tests: the pyramid, pytest configuration, AAA structure, async fixtures
- [testing-stack-and-conventions.md](testing-stack-and-conventions.md) — open when writing tests in THIS repo: mocking async, Dishka test container, stamina testing mode, parametrize, conftest layering, no sleep
- [testing-pyramid.md](testing-pyramid.md) — open when unit-testing a service or a worker: fixtures and worked examples
- [testing-integration.md](testing-integration.md) — open when integration-testing a handler or a repository
- [testing-e2e.md](testing-e2e.md) — open when writing an E2E scenario: the harness and the MockTelegramBot architecture
- [testing-fixture-patterns.md](testing-fixture-patterns.md) — open when designing fixtures: conftest layering, factory fixtures, async cleanup, scope rules
- [testing-mocking-async.md](testing-mocking-async.md) — open when mocking async: AsyncMock, async context managers, async iterators, where to mock, verifying calls
- [testing-pytest-async.md](testing-pytest-async.md) — open when configuring pytest-asyncio: modes, loop_scope, async fixture decorators, migration from 0.21

### Logging

- [logging.md](logging.md) — open when adding logs: quick setup, the processor chain, context propagation, what to log and what never to
- [logging-structlog-config.md](logging-structlog-config.md) — open when configuring structlog: production JSON via ProcessorFormatter, dev console, performance
- [logging-context-propagation.md](logging-context-propagation.md) — open when a log line lacks context: middleware binding, bound_contextvars, propagation across tasks and threads
- [logging-testing-logs.md](logging-testing-logs.md) — open when asserting on log output: capture_logs, LogCapture, the cache_logger_on_first_use gotcha
- [logging-stdlib-and-testing.md](logging-stdlib-and-testing.md) — open when a third-party library logs through stdlib, or when checking structlog version notes

### Test quality

- [test-quality.md](test-quality.md) — open when tests pass but prove little: Hypothesis property testing and mutmut mutation testing
- [test-quality-examples.md](test-quality-examples.md) — open when writing the strategies file or the first property test: worked examples and mutmut configuration
- [test-quality-survived-mutants.md](test-quality-survived-mutants.md) — open when a mutant survived: how to read it and write the test that kills it

### Audit-tool knowledge (the commands read these)

- [try-except-checklist.md](try-except-checklist.md) — the five checks `/try-except` runs over every block
- [try-except-patterns.md](try-except-patterns.md) — the catch shapes `/try-except` flags: KeyError, AttributeError, TypeError, ValueError, broad Exception
- [pre-mortem-fragility-catalogue.md](pre-mortem-fragility-catalogue.md) — the ten fragility patterns `/pre-mortem` looks for
