# Object storage, mail and utility images, and the selection cheat sheet

## Contents

- [S3-Compatible Storage](#s3-compatible-storage)
- [Development Email](#development-email)
- [Utility Images](#utility-images)
- [Image Selection Cheat Sheet](#image-selection-cheat-sheet)

## S3-Compatible Storage

### MinIO

**Image:** `minio/minio:latest` or `quay.io/minio/minio:latest`
**Env vars:** `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD`
**Volume:** `/data`
**Ports:** 9000 (API), 9001 (console)
**Healthcheck:** `mc ready local`

```yaml
services:
  minio:
    image: quay.io/minio/minio:latest
    restart: unless-stopped
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: ${MINIO_ROOT_USER}
      MINIO_ROOT_PASSWORD: ${MINIO_ROOT_PASSWORD}
    volumes:
      - minio_data:/data
    healthcheck:
      test: ["CMD", "mc", "ready", "local"]
      interval: 15s
      timeout: 5s
      retries: 5
      start_period: 15s
    ports:
      - "127.0.0.1:9000:9000"    # S3 API
      - "127.0.0.1:9001:9001"    # Web console
    deploy:
      resources:
        limits:
          memory: 512m

volumes:
  minio_data:
```

**Key notes:**
- Drop-in S3-compatible API — works with any S3 SDK (boto3, aws-sdk)
- Web console at `http://localhost:9001` for bucket management
- On 2025-10-15 MinIO stopped publishing updated images to both Docker Hub and Quay.io and moved to source-only distribution; the community repository was archived on 2026-02-12 ("THIS REPOSITORY IS NO LONGER MAINTAINED") and re-archived on 2026-04-25 after a brief unarchive — the OSS project is now fully archived/discontinued, not merely in a maintenance-mode holding pattern; `quay.io/minio/minio:latest` is a frozen, unpatched image, not an actively-updated one
- `mc` (MinIO Client) CLI included in the image
- Create bucket on startup via init script or `mc mb` command

**Auto-create bucket with init container:**
```yaml
services:
  minio-init:
    image: quay.io/minio/mc:latest
    depends_on:
      minio:
        condition: service_healthy
    entrypoint: >
      /bin/sh -c "
      mc alias set local http://minio:9000 $${MINIO_ROOT_USER} $${MINIO_ROOT_PASSWORD};
      mc mb --ignore-existing local/my-bucket;
      exit 0;
      "
    environment:
      MINIO_ROOT_USER: ${MINIO_ROOT_USER}
      MINIO_ROOT_PASSWORD: ${MINIO_ROOT_PASSWORD}
```

---

## Development Email

### Mailpit (recommended — replaces MailHog)

**Image:** `axllent/mailpit:latest`
**Env vars:** `MP_SMTP_AUTH_ACCEPT_ANY`, `MP_SMTP_AUTH_ALLOW_INSECURE`, `MP_DATABASE`
**Volume:** `/data` (optional — for persistent email storage)
**Ports:** 1025 (SMTP), 8025 (web UI)
**Healthcheck:** `wget --spider -q http://localhost:8025/livez || exit 1`

```yaml
services:
  mailpit:
    image: axllent/mailpit:latest
    restart: unless-stopped
    environment:
      MP_SMTP_AUTH_ACCEPT_ANY: 1       # Accept any SMTP credentials
      MP_SMTP_AUTH_ALLOW_INSECURE: 1   # Allow plain auth without TLS
      MP_DATABASE: /data/mailpit.db    # Persistent storage (optional)
      MP_MAX_MESSAGES: 1000            # Auto-prune old messages
    volumes:
      - mailpit_data:/data
    healthcheck:
      test: ["CMD", "wget", "--spider", "-q", "http://localhost:8025/livez"]
      interval: 15s
      timeout: 5s
      retries: 3
    ports:
      - "127.0.0.1:1025:1025"    # SMTP
      - "127.0.0.1:8025:8025"    # Web UI
    deploy:
      resources:
        limits:
          memory: 64m

volumes:
  mailpit_data:
```

**Key notes:**
- Drop-in replacement for MailHog (same default ports)
- Actively maintained (MailHog abandoned since 2020)
- Features: full-text search, TLS support, REST API, SMTP relay
- ~2x faster, ~50% smaller Docker image than MailHog
- Web UI at `http://localhost:8025`
- Configure your app to use `mailpit:1025` as SMTP server

**App SMTP config example:**
```python
SMTP_HOST = "mailpit"
SMTP_PORT = 1025
SMTP_USE_TLS = False
```

---

## Utility Images

### alpine

**Image:** `alpine:3.24` (~8MB)

Minimal Linux distribution. Base for custom images. Contains `apk` package manager.

```bash
# Quick debugging shell
docker run -it --rm alpine:3.24 sh

# Install tools on the fly
docker run -it --rm alpine:3.24 sh -c "apk add curl && curl http://api:8000/health"

# Attach to network for debugging
docker run -it --rm --network my-app_default alpine:3.24 sh
```

---

### busybox

**Image:** `busybox:1.38.0` (~4MB) — this tag is an UNSTABLE/dev release per busybox.net's own release notes; check https://www.busybox.net/news.html for the current stable release before pinning

Even smaller than Alpine. Single binary with 300+ Unix utilities (sh, wget, ping, vi, tar, gzip, etc.).

```bash
# Quick network test
docker run --rm --network my-app_default busybox wget -qO- http://api:8000/health

# DNS test
docker run --rm --network my-app_default busybox nslookup postgres
```

---

### nicolaka/netshoot

**Image:** `nicolaka/netshoot:latest` (~350MB)

Network troubleshooting Swiss army knife. Contains 40+ tools: curl, dig, nslookup, tcpdump, iperf3, nmap, netcat, traceroute, mtr, wireshark (tshark), strace, and more. See `docker-net-networking.md` for detailed usage.

```bash
# Attach to container's network namespace
docker run -it --rm --net container:my-app nicolaka/netshoot

# Run on a Docker network
docker run -it --rm --network my-app_default nicolaka/netshoot

# One-shot DNS test
docker run --rm --network my-app_default nicolaka/netshoot dig api
```

---

## Image Selection Cheat Sheet

| Need | Image | Memory | Notes |
|------|-------|--------|-------|
| Relational DB | `postgres:18` | 512MB-2GB | Best general-purpose, rich ecosystem |
| Cache / session store | `redis:8-alpine` | 64MB-512MB | Persistence optional |
| Document DB | `mongo:8` | 512MB-2GB | Replica set for change streams |
| Analytics DB | `clickhouse/clickhouse-server:26.7` | 1GB-4GB | Column-oriented, fast aggregations |
| Message queue | `rabbitmq:4-management` | 256MB-512MB | AMQP, routing, dead-letter queues |
| Event streaming | `apache/kafka:4.3` | 512MB-2GB | KRaft mode, no ZooKeeper |
| Lightweight pub/sub | `nats:2-alpine` | 32MB-256MB | JetStream for persistence |
| Reverse proxy (auto-HTTPS) | `caddy:2-alpine` | 32MB-128MB | Zero-config TLS |
| Reverse proxy (auto-discover) | `traefik:v3.7` | 64MB-256MB | Docker labels routing |
| Reverse proxy (manual) | `nginx:1.31-alpine` | 16MB-128MB | Maximum control |
| Load balancer (TCP/HTTP) | `haproxy:3.4-alpine` | 32MB-128MB | Best for high connections |
| Metrics collection | `prom/prometheus:v3.13` | 256MB-1GB | Pull-based, PromQL |
| Dashboards | `grafana/grafana:13` | 128MB-256MB | Prometheus/Loki/ES datasource |
| Log aggregation (light) | `grafana/loki:3.7.6` | 256MB-512MB | Label-indexed, cost-effective |
| Log aggregation (full-text) | `elasticsearch:9.5.1` | 2GB-4GB | Full-text search, heavy |
| Log collection | `fluent/fluent-bit:5.1.1` | 32MB-128MB | Lightweight, C-based |
| S3 storage | `quay.io/minio/minio` | 256MB-512MB | Drop-in S3 API |
| Dev email | `axllent/mailpit` | 32MB-64MB | Replaces MailHog |
| Self-hosted Git | `gitea/gitea:1.27` | 256MB-512MB | Lightweight GitHub alternative |
| CI/CD (light) | `drone/drone:2` | 128MB-256MB | Container-native pipelines |
| CI/CD (heavy) | `jenkins/jenkins:lts-jdk21` | 1GB-2GB | Plugin ecosystem, Java-heavy |
| Network debug | `nicolaka/netshoot` | ~350MB | 40+ network tools |
| Minimal shell | `alpine:3.24` | ~8MB | `apk` package manager |
| Tiny utilities | `busybox:1.38.0` | ~4MB | 300+ Unix tools, single binary; 1.38.0 is unstable — see busybox.net/news.html for the current stable tag |
