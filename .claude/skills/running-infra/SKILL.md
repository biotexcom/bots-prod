---
name: running-infra
description: "Running backend services in this monorepo: Docker, Postgres, Redis and FastAPI, split into parts. Use when writing Dockerfiles, compose.yaml, container lifecycle, volumes, log rotation and resource limits (docker-patterns); choosing a network driver or a ready-made image for postgres, redis, nginx, caddy, traefik, prometheus, grafana, loki or minio (docker-networking-images); writing repositories, SQL, migrations, indexes, JSONB, transactions, asyncpg pools or database tests (postgres-patterns); Redis data structures, caching, TTL, streams, pub/sub, Lua scripting, fakeredis tests and redis-py error handling (redis-patterns); and FastAPI routes, Dishka DI, response_model, request validation and webhook endpoints (fastapi-patterns). Use it even for a one-line compose tweak, a single SQL query or a quick Redis call that seems too small to look anything up — the defaults that bite (the postgres:18 data directory, log rotation, pool sizing, TTL policy) are all recorded here."
---

# Running Infra

A router, not a reference. Every part below is ≤250 lines and stands alone: open the ONE
its routing line names, not the group. Parts are terminal — none links to another.

Find a topic fast: `grep -il "<concept>" .claude/skills/running-infra/*.md`

## Parts

### Docker — images and builds

- [docker.md](docker.md) — open first for any container work: the CRITICAL and HIGH rules of this repo's Docker practice
- [docker-operations.md](docker-operations.md) — open for the MEDIUM rules and the map of the detailed parts
- [docker-dockerfile.md](docker-dockerfile.md) — open when writing a Dockerfile: multi-stage builds, base-image choice, layer caching
- [docker-buildkit.md](docker-buildkit.md) — open when the build is slow or the image is fat: BuildKit cache/secret/SSH mounts, size reduction, the non-root user
- [docker-entrypoint-and-copy.md](docker-entrypoint-and-copy.md) — open when the container starts wrongly: ENTRYPOINT vs CMD, HEALTHCHECK, COPY semantics, labels
- [docker-dockerignore-and-scanning.md](docker-dockerignore-and-scanning.md) — open when hardening a build: .dockerignore, security scanning, a complete production Dockerfile
- [docker-python.md](docker-python.md) — open when containerising Python: uv/pip/poetry in Docker, the multi-stage build for it
- [docker-python-serving.md](docker-python-serving.md) — open when serving Python in a container: dev vs prod images, uvicorn/gunicorn, migrations, testing in Docker
- [docker-python-advanced.md](docker-python-advanced.md) — open when a wheel will not build or the image needs locking down: C extensions, security

### Docker — running containers

- [docker-compose.md](docker-compose.md) — open when writing compose.yaml: file naming, service definitions, depends_on conditions, healthchecks
- [docker-compose-environment.md](docker-compose-environment.md) — open when wiring env, limits or logs into compose
- [docker-compose-composition.md](docker-compose-composition.md) — open when one compose file is not enough: profiles, extensions, secrets, override files
- [docker-compose-operations.md](docker-compose-operations.md) — open when running compose day to day: watch mode and the command quick reference
- [docker-lifecycle.md](docker-lifecycle.md) — open when a container restarts, hangs on stop, or exits oddly: restart policies, graceful shutdown, PID 1, exit codes
- [docker-updates-and-limits.md](docker-updates-and-limits.md) — open when deploying an update or bounding a container: update strategies, OOM, hardening, resource constraints
- [docker-systemd-and-cleanup.md](docker-systemd-and-cleanup.md) — open when the host must own the container: systemd units, cleanup, up/down reference
- [docker-volumes.md](docker-volumes.md) — open when data must survive: the container filesystem, named volumes vs bind mounts, read-only volumes
- [docker-volume-permissions-and-persistence.md](docker-volume-permissions-and-persistence.md) — open when a volume is unwritable or data vanishes: permissions and persistence
- [docker-volume-backup-and-dev.md](docker-volume-backup-and-dev.md) — open when backing volumes up or mounting source for development
- [docker-logging.md](docker-logging.md) — open when logs fill the disk or vanish: logging drivers, rotation, docker logs, 12-factor
- [docker-log-stacks.md](docker-log-stacks.md) — open when logs must leave the host: centralized stacks and container health monitoring
- [docker-debugging-and-alerts.md](docker-debugging-and-alerts.md) — open when debugging a container or the daemon, or wiring alerts

### Docker — networking and ready-made images

- [docker-net.md](docker-net.md) — open when choosing a network topology or a stock image: the entry point for both
- [docker-net-networking.md](docker-net-networking.md) — open when services cannot reach each other: network drivers, bridge DNS, isolation
- [docker-net-ports-and-host.md](docker-net-ports-and-host.md) — open when publishing ports or going host/macvlan/ipvlan
- [docker-net-troubleshooting.md](docker-net-troubleshooting.md) — open when the network is the suspect: netshoot and the compose network reference
- [docker-net-images-postgres-redis-mysql.md](docker-net-images-postgres-redis-mysql.md) — open for a ready Postgres, Redis or MySQL service block
- [docker-net-images-mongodb-clickhouse.md](docker-net-images-mongodb-clickhouse.md) — open for a ready MongoDB or ClickHouse service block
- [docker-net-images-brokers.md](docker-net-images-brokers.md) — open for a ready RabbitMQ, Kafka or NATS service block
- [docker-net-images-nginx-caddy.md](docker-net-images-nginx-caddy.md) — open for a ready Nginx or Caddy reverse proxy
- [docker-net-images-traefik-haproxy.md](docker-net-images-traefik-haproxy.md) — open for a ready Traefik or HAProxy reverse proxy
- [docker-net-images-prometheus-grafana.md](docker-net-images-prometheus-grafana.md) — open for a ready Prometheus, Grafana or Alertmanager block
- [docker-net-images-exporters.md](docker-net-images-exporters.md) — open when adding exporters or standing up the whole monitoring stack
- [docker-net-images-loki-fluentbit.md](docker-net-images-loki-fluentbit.md) — open for a ready Loki or Fluent Bit logging block
- [docker-net-images-fluentd-elastic.md](docker-net-images-fluentd-elastic.md) — open for a ready Fluentd, Elasticsearch or Kibana block
- [docker-net-images-caches.md](docker-net-images-caches.md) — open for a ready cache service block
- [docker-net-images-cicd.md](docker-net-images-cicd.md) — open for a ready CI/CD tool block (Gitea, Jenkins)
- [docker-net-images-storage-mail-utilities.md](docker-net-images-storage-mail-utilities.md) — open for object storage, dev mail or utility images, and the image-selection cheat sheet

### Postgres

- [postgres.md](postgres.md) — open first for any database work: this repo's asyncpg practice at a glance
- [postgres-asyncpg-api.md](postgres-asyncpg-api.md) — open when writing a query: pool creation, fetch/fetchrow/fetchval, $1 parameters
- [postgres-transactions-and-types.md](postgres-transactions-and-types.md) — open when a write spans statements or a type will not bind: transactions, bulk operations, type mapping
- [postgres-asyncpg-errors-and-di.md](postgres-asyncpg-errors-and-di.md) — open when asyncpg raises, or when wiring the pool through Dishka: error handling, prepared statements, pool anti-patterns
- [postgres-queries.md](postgres-queries.md) — open when a query is wrong or slow by shape: N+1, keyset pagination, UPSERT, batch inserts
- [postgres-query-composition.md](postgres-query-composition.md) — open for the heavier SQL: batch UPDATE, CTEs, window functions, SKIP LOCKED
- [postgres-schema-design.md](postgres-schema-design.md) — open when designing tables: types, keys, constraints, indexes
- [postgres-jsonb-fts.md](postgres-jsonb-fts.md) — open when using JSONB: operators, indexing, functions, and when to normalise instead
- [postgres-jsonb-asyncpg-and-fts.md](postgres-jsonb-asyncpg-and-fts.md) — open when reading or writing JSONB through asyncpg, or building full-text search
- [postgres-performance.md](postgres-performance.md) — open when tuning: indexes, plans, the measurements that matter
- [postgres-concurrency.md](postgres-concurrency.md) — open when two writers meet: FOR UPDATE, SKIP LOCKED, advisory locks, isolation levels
- [postgres-reliability.md](postgres-reliability.md) — open when the database must survive: backups and the monitoring queries
- [postgres-vacuum-migrations-replication.md](postgres-vacuum-migrations-replication.md) — open when vacuum, a migration or replication is the subject
- [postgres-security.md](postgres-security.md) — open when granting access or handling credentials
- [postgres-testing.md](postgres-testing.md) — open when setting up database tests: the pool fixture, cleanup between tests, factories, the Dishka test provider
- [postgres-testing-integration.md](postgres-testing-integration.md) — open when testing repositories, SQL functions or constraint violations against a real database
- [postgres-docker.md](postgres-docker.md) — open when running Postgres in Docker: the image, volumes, healthcheck, init scripts
- [postgres-docker-compose-and-ops.md](postgres-docker-compose-and-ops.md) — open for the full compose example, and for performance and backup inside Docker
- [postgres-pg18-whats-new.md](postgres-pg18-whats-new.md) — open when a PG18 feature is in question: uuidv7, virtual generated columns, RETURNING OLD/NEW, async I/O

### Redis

- [redis.md](redis.md) — open first for any Redis work: the CRITICAL and HIGH rules of this repo's practice
- [redis-operations.md](redis-operations.md) — open for the MEDIUM rules, the common gotchas and the map of the detailed parts
- [redis-data-structures.md](redis-data-structures.md) — open when choosing between String, Hash, Set, Sorted Set and List
- [redis-caching.md](redis-caching.md) — open when caching: cache-aside, TTL policy, invalidation, stampede protection
- [redis-streams-pubsub.md](redis-streams-pubsub.md) — open when messages must flow: streams, consumer groups, pub/sub
- [redis-error-handling.md](redis-error-handling.md) — open when redis-py raises: the exception hierarchy, what is retryable, retry patterns
- [redis-degradation.md](redis-degradation.md) — open when Redis is down and the app must survive: pipeline errors, degradation, circuit breakers, pool exhaustion
- [redis-performance.md](redis-performance.md) — open when Redis is the bottleneck: where the time actually goes
- [redis-batch-and-pooling.md](redis-batch-and-pooling.md) — open when round-trips dominate: MGET/MSET batching and pool sizing
- [redis-slowlog-and-memory.md](redis-slowlog-and-memory.md) — open when latency spikes or memory grows: SLOWLOG and fragmentation
- [redis-pipelining-and-hot-keys.md](redis-pipelining-and-hot-keys.md) — open when pipelining or hunting a hot key
- [redis-serialization.md](redis-serialization.md) — open when choosing how values are encoded
- [redis-lua-scripting.md](redis-lua-scripting.md) — open when an operation must be atomic: when Lua is warranted, read-modify-write
- [redis-lua-rate-limiting.md](redis-lua-rate-limiting.md) — open when writing a rate limiter in Lua
- [redis-lua-operations.md](redis-lua-operations.md) — open for Lua conditional and bulk operations
- [redis-lua-python-integration.md](redis-lua-python-integration.md) — open when calling Lua from redis-py, and for its performance characteristics
- [redis-lua-debugging.md](redis-lua-debugging.md) — open when a Lua script misbehaves
- [redis-lua-mistakes.md](redis-lua-mistakes.md) — open before shipping Lua: the common mistakes, available libraries, the quick reference
- [redis-testing.md](redis-testing.md) — open when testing Redis code: fakeredis, TTL, pipelines, pub/sub
- [redis-testing-di-and-limits.md](redis-testing-di-and-limits.md) — open when overriding Redis in the test container, and for the test anti-patterns
- [redis-docker.md](redis-docker.md) — open when running Redis in Docker: the production compose block and its configuration
- [redis-docker-operations.md](redis-docker-operations.md) — open when operating that Redis: backup, monitoring, security, troubleshooting

### FastAPI

- [fastapi.md](fastapi.md) — open when writing an endpoint: the five core patterns of this repo's FastAPI practice
- [fastapi-webhooks-and-factory.md](fastapi-webhooks-and-factory.md) — open when writing a webhook endpoint or the app factory, and for the decision framework
- [fastapi-dishka-integration.md](fastapi-dishka-integration.md) — open when injecting: DishkaRoute, FromDishka, and resolving inside a Depends function
- [fastapi-validation-patterns.md](fastapi-validation-patterns.md) — open when validating a request: Pydantic schemas, field validators, error codes
