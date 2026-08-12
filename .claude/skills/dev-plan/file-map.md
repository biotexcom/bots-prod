# dev-plan · File Map — topic -> skill (read with §2 of SKILL.md)

Every row below is a terse pointer — no dates, no provenance, no session history.
MUST read in full when the change touches that topic; skip only with proof the topic is absent.
- `python-layered-architecture` — new modules / layer placement
- `python-design-patterns` — new abstraction / class / service
- `async-python-patterns` — TaskGroup / background / blocking / cancellation
- `telegram-features` — bot handlers / keyboards / FSM / webhooks
- `postgres-patterns` — SQL / migrations
- `redis-patterns` — Redis state
- `fastapi-patterns` — api/ routes
- `test-quality` — complex business logic (its own "when NOT" excludes thin CRUD / handlers / repos)
- `python-performance` — perf-sensitive / hot paths
- `docker-patterns` + `docker-networking-images` — deployment / compose
- `mock-telegram-server` — work on the mock server itself, or a Telegram API method / update
  type production did not use before (`testing.md` §Mock parity is MANDATORY in the SAME
  phase: route it in the mock, add a mock-feature test, run `/mock-sync`)
