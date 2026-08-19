# Docker Networking & Container Images

## Contents

- [CRITICAL](#critical)
- [HIGH](#high)
- [MEDIUM](#medium)
- [Detailed References](#detailed-references)

Comprehensive Docker networking patterns and production-ready container image configurations for compose-based deployments.

For PostgreSQL-specific Docker patterns -> `postgres-docker.md`

## CRITICAL

### 1. Always use custom bridge networks — never default bridge
Default bridge has NO DNS resolution between containers. Custom bridges provide automatic DNS (container name = hostname), better isolation, and on-the-fly connect/disconnect. Every `docker compose` automatically creates a custom bridge.
```yaml
networks:
  backend:
    driver: bridge
```
-> `docker-net-networking.md`

### 2. Bind ports to 127.0.0.1 for internal services
Default `-p 5432:5432` binds to `0.0.0.0` — exposed to the entire network. For databases, caches, and internal APIs: `127.0.0.1:5432:5432`. Only reverse proxies should bind to `0.0.0.0`.
```yaml
ports:
  - "127.0.0.1:5432:5432"  # localhost only
  - "80:80"                 # public (reverse proxy)
```
-> `docker-net-networking.md`

### 3. Every service needs a healthcheck
Without healthcheck, `depends_on` only waits for container start (not readiness). Use `condition: service_healthy` for correct startup ordering. Each image has a specific healthcheck command.
```yaml
depends_on:
  postgres:
    condition: service_healthy
```
-> `docker-net-images-postgres-redis-mysql.md`

### 4. Named volumes for all persistent data
Bind mounts break on macOS (slow), lack portability. Named volumes persist through `docker compose down` (only `-v` removes). Every database, cache, and stateful service needs a named volume.
```yaml
volumes:
  pgdata:
  redis_data:
  minio_data:
```
-> `docker-net-images-postgres-redis-mysql.md`

## HIGH

### 5. Network isolation — internal networks for backend services
Mark backend networks as `internal: true` to block external access. Frontend services bridge the gap by joining both networks.
```yaml
networks:
  frontend:
  backend:
    internal: true
```
-> `docker-net-networking.md`

### 6. DNS resolution — container names are hostnames
On custom bridges, Docker runs an embedded DNS server at `127.0.0.11`. Container names and service names resolve automatically. No hardcoded IPs needed.
-> `docker-net-networking.md`

### 7. `expose` vs `ports` — documentation vs publication
`expose` documents the port (container-to-container, no host mapping). `ports` publishes to the host. On a shared network, containers can reach each other on any port — `expose` is just metadata.
-> `docker-net-networking.md`

### 8. Resource limits on every container
Without limits, one runaway container consumes all host RAM. Set `deploy.resources.limits.memory` for every service.
-> `docker-net-images-postgres-redis-mysql.md`

### 9. Log rotation — prevent disk exhaustion
Docker `json-file` driver has no default rotation. Set `max-size` and `max-file`, or use `journald` driver.
```yaml
logging:
  driver: json-file
  options:
    max-size: "10m"
    max-file: "3"
```
-> `docker-net-images-postgres-redis-mysql.md`

## MEDIUM

### 10. Host networking — zero NAT overhead, no isolation
`network_mode: host` removes NAT but also removes port mapping and container isolation. Use only for high-throughput low-latency workloads (message brokers, metrics collectors). Linux only.
-> `docker-net-networking.md`

### 11. Macvlan/IPvlan — containers with real IPs
Macvlan gives each container its own MAC + IP on the physical network. IPvlan shares the host MAC. Use for legacy systems that need direct network visibility. Prefer bridge for everything else.
-> `docker-net-networking.md`

### 12. Network troubleshooting with netshoot
`nicolaka/netshoot` — Swiss army knife with curl, dig, nslookup, tcpdump, iperf, nmap. Attach to any container's network namespace for debugging.
-> `docker-net-networking.md`

### 13. Init scripts run only on first startup
Database images (`/docker-entrypoint-initdb.d/`) execute scripts only when data directory is empty. If init fails partway, must `docker compose down -v` to retry.
-> `docker-net-images-postgres-redis-mysql.md`

## Detailed References

- `docker-net-networking.md` — Bridge, host, macvlan, internal networks, DNS, port mapping, troubleshooting
- `docker-net-images-postgres-redis-mysql.md` — Databases, brokers, proxies, monitoring, logging, caches, CI/CD, utilities
