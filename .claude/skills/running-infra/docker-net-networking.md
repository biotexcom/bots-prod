# Docker Networking

## Contents

- [Network Drivers Overview](#network-drivers-overview)
- [Bridge Networks](#bridge-networks)
- [Network Isolation](#network-isolation)

## Network Drivers Overview

| Driver | Isolation | DNS | Port mapping | Use case |
|--------|-----------|-----|-------------|----------|
| `bridge` (custom) | Container-level | Yes | Yes | Default for single-host apps |
| `bridge` (default) | Container-level | **No** | Yes | Legacy — avoid |
| `host` | None | N/A | N/A | High-throughput, low-latency |
| `none` | Complete | No | No | Security-sensitive, manual networking |
| `macvlan` | VLAN-level | No | No | Containers need real network IPs |
| `ipvlan` | VLAN-level | No | No | Like macvlan, shared MAC address |
| `overlay` | Cross-host | Yes | Yes | Docker Swarm / multi-host |

## Bridge Networks

### Default bridge vs custom bridge

**Default bridge (`docker0`)**
- Created automatically by Docker
- Containers communicate by IP only — NO DNS resolution
- All containers share one network — no isolation between apps
- Kept for backward compatibility only

**Custom bridge (recommended)**
- Created explicitly via `docker network create` or Compose
- **Automatic DNS** — container names resolve to IPs
- Network-level isolation between different apps
- Containers can be connected/disconnected at runtime
- Better control over subnet and gateway

```bash
# Create custom bridge
docker network create --driver bridge my-app

# Run container on custom bridge
docker run -d --name web --network my-app nginx
docker run -d --name db --network my-app postgres:18

# 'web' can reach 'db' by name: ping db
```

### Docker Compose auto-creates custom bridge

Every `docker compose up` creates a custom bridge named `<project>_default`. All services join it automatically.

```yaml
# Implicit — Compose creates 'myapp_default' network
services:
  web:
    image: nginx
  api:
    image: python:3.13
  db:
    image: postgres:18
# All three can reach each other by service name
```

### DNS resolution internals

On custom bridges, every container gets `127.0.0.11` as its DNS server (Docker's embedded DNS). Resolution chain:
1. Container name / service name -> Docker DNS
2. Network aliases -> Docker DNS
3. External domains -> host DNS / configured upstream

```yaml
services:
  api:
    image: myapp
    networks:
      backend:
        aliases:
          - api-service
          - backend-api
# Container reachable as 'api', 'api-service', or 'backend-api'
```

DNS resolution only works between containers on the **same** network. Containers on different networks cannot resolve each other even if on the same host.

## Network Isolation

### Frontend/backend separation

The core pattern: backend services (databases, caches) live on an `internal` network with no external access. Only the API/proxy bridges both networks.

```yaml
services:
  caddy:
    image: caddy:2
    ports:
      - "80:80"
      - "443:443"
    networks:
      - frontend

  api:
    image: myapp
    networks:
      - frontend   # Caddy can reach API
      - backend    # API can reach DB + Redis

  postgres:
    image: postgres:18
    networks:
      - backend    # Only API can reach Postgres

  redis:
    image: redis:8-alpine
    networks:
      - backend    # Only API can reach Redis

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true   # No external access — no gateway
```

**How `internal: true` works:**
- No default gateway assigned to containers
- Containers cannot reach the internet
- Containers on the same internal network can still communicate
- Perfect for databases, caches, message brokers

### Multi-app isolation

Different applications should use separate networks. Even on the same Docker host, services on different networks cannot communicate.

```yaml
# app-a/compose.yaml
services:
  web:
    networks: [app-a]
  db:
    networks: [app-a]
networks:
  app-a:

# app-b/compose.yaml
services:
  web:
    networks: [app-b]
  db:
    networks: [app-b]
networks:
  app-b:
# app-a and app-b are completely isolated
```

### Cross-project communication

When two Compose projects need to share a network:

```yaml
# Project A creates the network
networks:
  shared:
    name: shared-network

# Project B joins the existing network
networks:
  shared:
    name: shared-network
    external: true
```
