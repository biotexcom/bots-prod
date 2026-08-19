# MongoDB and ClickHouse images

## Contents

- [MongoDB](#mongodb)
- [ClickHouse](#clickhouse)

### MongoDB

**Image:** `mongo:8` or `mongo:7`
**Env vars:** `MONGO_INITDB_ROOT_USERNAME`, `MONGO_INITDB_ROOT_PASSWORD`, `MONGO_INITDB_DATABASE`
**Volume:** `/data/db` (data), `/data/configdb` (config)
**Init scripts:** `/docker-entrypoint-initdb.d/` (`.js`, `.sh`)
**Healthcheck:** `mongosh --eval 'db.runCommand("ping")'`

```yaml
services:
  mongodb:
    image: mongo:8
    restart: unless-stopped
    environment:
      MONGO_INITDB_ROOT_USERNAME: admin
      MONGO_INITDB_ROOT_PASSWORD: ${MONGO_PASSWORD}
      MONGO_INITDB_DATABASE: mydb
    volumes:
      - mongo_data:/data/db
      - ./init:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test: >
        mongosh --quiet --eval
        "try { db.adminCommand('ping') } catch(e) { quit(1) }"
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 30s
    ports:
      - "127.0.0.1:27017:27017"
    deploy:
      resources:
        limits:
          memory: 1g

volumes:
  mongo_data:
```

**Replica set for local dev:**
```yaml
services:
  mongodb:
    image: mongo:8
    command: ["--replSet", "rs0", "--bind_ip_all"]
    healthcheck:
      test: >
        mongosh --quiet --eval "
        try {
          rs.status().ok
        } catch(e) {
          rs.initiate({_id:'rs0', members:[{_id:0, host:'localhost:27017'}]});
        }"
      interval: 10s
      timeout: 10s
      retries: 5
      start_period: 30s
```

---

### ClickHouse

**Image:** `clickhouse/clickhouse-server:26.7` (official image only — `bitnami/clickhouse` moved to the unmaintained `bitnamilegacy` repo on 2025-08-28 and no longer receives updates; see https://github.com/bitnami/containers/issues/83267)
**Env vars:** `CLICKHOUSE_DB`, `CLICKHOUSE_USER`, `CLICKHOUSE_PASSWORD`, `CLICKHOUSE_DEFAULT_ACCESS_MANAGEMENT`
**Volume:** `/var/lib/clickhouse` (data), `/var/log/clickhouse-server` (logs)
**Init scripts:** `/docker-entrypoint-initdb.d/`
**Healthcheck:** `wget --spider -q localhost:8123/ping`

```yaml
services:
  clickhouse:
    image: clickhouse/clickhouse-server:26.7
    restart: unless-stopped
    environment:
      CLICKHOUSE_DB: analytics
      CLICKHOUSE_USER: app
      CLICKHOUSE_PASSWORD: ${CLICKHOUSE_PASSWORD}
      CLICKHOUSE_DEFAULT_ACCESS_MANAGEMENT: 1
    volumes:
      - clickhouse_data:/var/lib/clickhouse
      - clickhouse_logs:/var/log/clickhouse-server
    healthcheck:
      test: ["CMD", "wget", "--spider", "-q", "localhost:8123/ping"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 30s
    ports:
      - "127.0.0.1:8123:8123"   # HTTP interface
      - "127.0.0.1:9000:9000"   # Native TCP
    deploy:
      resources:
        limits:
          memory: 2g
    ulimits:
      nofile:
        soft: 262144
        hard: 262144

volumes:
  clickhouse_data:
  clickhouse_logs:
```

---
