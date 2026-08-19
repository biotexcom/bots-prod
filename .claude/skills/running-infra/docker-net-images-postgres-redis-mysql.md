# Popular Container Images & Stacks

## Contents

- [PostgreSQL](#postgresql)
- [Redis](#redis)
- [MySQL](#mysql)

Ready-to-use Docker Compose configurations for common infrastructure services. Each entry covers: image, key environment variables, volumes, healthcheck, and a complete compose snippet.

## Databases

### PostgreSQL

Full reference: `postgres-docker.md`

**Image:** `postgres:18` (Debian) or `postgres:18-alpine` (~121MB)
**Env vars:** `POSTGRES_PASSWORD` (required), `POSTGRES_USER`, `POSTGRES_DB`, `POSTGRES_INITDB_ARGS`
**Volume:** `/var/lib/postgresql/data`
**Init scripts:** `/docker-entrypoint-initdb.d/` (SQL, shell — run on first startup only)
**Healthcheck:** `pg_isready -U <user> -d <db>`

```yaml
services:
  postgres:
    image: postgres:18
    restart: unless-stopped
    shm_size: 256mb
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: mydb
      POSTGRES_INITDB_ARGS: "--data-checksums"
    volumes:
      - pgdata:/var/lib/postgresql/data
      - ./init:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d mydb"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 30s
    ports:
      - "127.0.0.1:5432:5432"
    deploy:
      resources:
        limits:
          memory: 1g
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

volumes:
  pgdata:
```

**Key notes:**
- `shm_size: 256mb` prevents "could not resize shared memory" (1.5-2x `shared_buffers`)
- `--data-checksums` enables corruption detection
- Custom config via `command: -c shared_buffers=256MB -c max_connections=100`
- tmpfs for test DBs: `tmpfs: /var/lib/postgresql/data` (fast, data lost on stop)

---

### Redis

**Image:** `redis:8-alpine` (~35MB) or `redis:8` (Debian)
**Env vars:** None built-in (use command args or config file)
**Volume:** `/data`
**Healthcheck:** `redis-cli ping`

```yaml
services:
  redis:
    image: redis:8-alpine
    restart: unless-stopped
    command: >
      redis-server
      --appendonly yes
      --appendfsync everysec
      --maxmemory 256mb
      --maxmemory-policy allkeys-lru
      --requirepass ${REDIS_PASSWORD}
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "-a", "${REDIS_PASSWORD}", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 10s
    ports:
      - "127.0.0.1:6379:6379"
    deploy:
      resources:
        limits:
          memory: 512m

volumes:
  redis_data:
```

**Persistence options:**

| Mode | Command | Durability | Performance |
|------|---------|------------|-------------|
| RDB only | `--save 60 1000` | Snapshots every 60s if 1000+ writes | Fast, may lose last snapshot |
| AOF everysec | `--appendonly yes --appendfsync everysec` | Lose max 1s of data | Good balance |
| AOF always | `--appendonly yes --appendfsync always` | Zero data loss | Slowest |
| Both | `--save 60 1000 --appendonly yes` | Best recovery | Production recommended |
| None | `--save "" --appendonly no` | Volatile cache only | Fastest |

**Custom config file:**
```yaml
volumes:
  - ./redis.conf:/usr/local/etc/redis/redis.conf:ro
command: redis-server /usr/local/etc/redis/redis.conf
```

---

### MySQL

**Image:** `mysql:9.7` (Oracle Linux 9 based — the 9.7 series has no Debian-based variant; use `mysql:9.7-oracle` or `mysql:9.7-oraclelinux9` for an explicit tag)
**Env vars:** `MYSQL_ROOT_PASSWORD` (required), `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`
**Volume:** `/var/lib/mysql`
**Init scripts:** `/docker-entrypoint-initdb.d/` (`.sql`, `.sql.gz`, `.sh`)
**Healthcheck:** `mysqladmin ping`

```yaml
services:
  mysql:
    image: mysql:9.7
    restart: unless-stopped
    environment:
      MYSQL_ROOT_PASSWORD: ${MYSQL_ROOT_PASSWORD}
      MYSQL_DATABASE: mydb
      MYSQL_USER: app
      MYSQL_PASSWORD: ${MYSQL_PASSWORD}
    volumes:
      - mysql_data:/var/lib/mysql
      - ./init:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test: ["CMD-SHELL", "mysqladmin ping -u root -p$$MYSQL_ROOT_PASSWORD"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 60s
    ports:
      - "127.0.0.1:3306:3306"
    deploy:
      resources:
        limits:
          memory: 1g

volumes:
  mysql_data:
```

**Key notes:**
- `$$` in healthcheck escapes `$` for Compose variable interpolation
- `start_period: 60s` — MySQL initialization is slow (index loading)
- Docker secrets: `MYSQL_ROOT_PASSWORD_FILE: /run/secrets/mysql_root_password`

---
