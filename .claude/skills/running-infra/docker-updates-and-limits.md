# Update strategies, OOM, security hardening and resource constraints

## Contents

- [5. Update Strategies](#5-update-strategies)
- [6. OOM Handling](#6-oom-handling)
- [7. Security Hardening](#7-security-hardening)
- [8. Resource Constraints](#8-resource-constraints)

## 5. Update Strategies

### Basic: pull and recreate
```bash
docker compose pull
docker compose up -d --remove-orphans
```
Downtime: seconds (old container stops, new starts). Acceptable for bots, workers, internal tools.

### Zero-downtime with docker-rollout
```bash
# Install: https://github.com/Wowu/docker-rollout
docker rollout api    # scales up new, health-checks, scales down old
```

Requires healthcheck and a reverse proxy (Caddy/nginx/Traefik) in front.

### Manual scale pattern (no extra tools)
```bash
# Scale up new instance alongside old
docker compose up -d --scale api=2 --no-recreate

# Wait for new instance to be healthy
docker compose exec api curl -sf http://localhost:8000/health

# Remove old instance
docker compose up -d --scale api=1 --force-recreate
```

### CI/CD deploy pattern
```bash
#!/bin/bash
set -euo pipefail
cd /opt/myapp
docker compose pull
docker compose up -d --remove-orphans
docker image prune -f    # clean old images
```

---

## 6. OOM Handling

### Memory limits
```yaml
services:
  app:
    deploy:
      resources:
        limits:
          memory: 512M      # hard limit - OOM kill above this
        reservations:
          memory: 128M      # guaranteed minimum by scheduler
```

### Swap config
Set `memswap_limit` equal to `memory` to disable swap (recommended for latency-sensitive services):
```yaml
    memswap_limit: 512M      # same as limits.memory = NO swap
```

### OOM prevention strategies
1. **Profile first**: run `docker stats` for 24+ hours under real load
2. **Set limits with 20-30% headroom**: if app peaks at 400M, set limit to 512M
3. **Monitor**: alert on memory > 80% of limit
4. **Never use `oom-kill-disable: true`**: if the container exceeds memory, the kernel OOM killer targets OTHER containers or the host itself

### Diagnosing OOM
```bash
docker inspect --format='{{.State.OOMKilled}}' container_name   # true if OOM
dmesg | grep -i "oom\|killed"                                    # host-level events
```

---

## 7. Security Hardening

### Compose security config
```yaml
services:
  app:
    read_only: true                              # read-only root filesystem
    security_opt:
      - "no-new-privileges:true"                 # prevent privilege escalation
    cap_drop:
      - ALL                                      # drop ALL Linux capabilities
    cap_add:
      - NET_BIND_SERVICE                         # only add what you need
    tmpfs:
      - "/tmp:mode=1777,size=64m"                # writable tmp
    user: "1001:1001"                            # non-root user
    deploy:
      resources:
        limits:
          pids: 100                              # prevent fork bombs
```

### Common capabilities

| Capability | Purpose | When needed |
|---|---|---|
| `NET_BIND_SERVICE` | Bind ports < 1024 | Nginx/Caddy on port 80/443 |
| `CHOWN` | Change file ownership | Build steps, init scripts |
| `SETUID` / `SETGID` | Change user/group | su, gosu in entrypoint |
| `DAC_OVERRIDE` | Bypass file permission checks | Accessing files owned by other users |
| `SYS_PTRACE` | Process tracing | Debugging only, never in prod |
| `NET_RAW` | Raw sockets | Ping, network diagnostics |

Custom seccomp: `security_opt: ["seccomp:custom-profile.json"]`. Default profile blocks ~44 dangerous syscalls.

**Docker socket warning**: mounting `/var/run/docker.sock` gives full daemon control. Only for monitoring tools (DIUN, Portainer). Always `:ro`.

---

## 8. Resource Constraints

### CPU
```yaml
services:
  app:
    deploy:
      resources:
        limits:
          cpus: "1.0"           # hard cap: max 1 CPU core
        reservations:
          cpus: "0.25"          # guaranteed minimum

    # Compose v2 service-level (alternative)
    cpu_shares: 512              # relative weight (default 1024)
    cpuset: "0,1"                # pin to specific cores
```

| Setting | Type | Behavior |
|---|---|---|
| `cpus` | Hard limit | Throttled above this |
| `cpu_shares` | Relative weight | Only matters under contention |
| `cpuset` | Core pinning | Reduces context switching, NUMA-aware |

### Memory
See [OOM Handling](#6-oom-handling) for details.

### PIDs limit
```yaml
deploy:
  resources:
    limits:
      pids: 100      # simple app (single process + threads)
      # pids: 500    # worker pools, multiple processes
```

### ulimits
```yaml
services:
  app:
    ulimits:
      nofile:
        soft: 65536
        hard: 65536
      nproc:
        soft: 4096
        hard: 4096
      memlock:
        soft: -1        # unlimited, for Elasticsearch/Redis
        hard: -1
```

| ulimit | Default | When to increase |
|---|---|---|
| `nofile` | 1024 | High-connection servers, Redis, databases |
| `nproc` | varies | Worker pools, multiprocessing |
| `memlock` | 64K | Elasticsearch, Redis (disable swap) |

---
