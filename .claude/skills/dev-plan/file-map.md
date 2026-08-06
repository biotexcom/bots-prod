# dev-plan · File Map — topic -> skill (read with §2 of SKILL.md)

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
- `mock-telegram-server` — a NEW Telegram API surface (a `bot.<method>` production code did not
  call before) or a new update type. `testing.md` §Mock parity is MANDATORY and SAME-PHASE: the
  mock must route the method, and `tests/mock_server/tests/test_api_parity_drift.py` reds until
  it does. Added 2026-08-06 (owner) — the lab-two-rooms Plan found five unrouted methods only by
  grepping the mock's source by hand.
