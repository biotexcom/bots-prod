# systemd integration, cleanup and the compose up/down reference

## Contents

- [9. systemd Integration](#9-systemd-integration)
- [10. Cleanup and Maintenance](#10-cleanup-and-maintenance)
- [11. Compose Up/Down Lifecycle](#11-compose-updown-lifecycle)
- [Quick Reference: Production Checklist](#quick-reference-production-checklist)

## 9. systemd Integration

### Standard unit file (recommended)
```ini
[Unit]
Description=MyApp Docker Compose
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/opt/myapp
ExecStart=/usr/bin/docker compose up -d --remove-orphans
ExecStop=/usr/bin/docker compose down --timeout 30
TimeoutStartSec=120

[Install]
WantedBy=multi-user.target
```

- `Type=oneshot` + `RemainAfterExit=yes`: systemd considers service "active" after `docker compose up -d` exits
- `TimeoutStartSec=120`: allow time for image pulls on first start

Alternative: `Type=simple` + `ExecStart=docker compose up --abort-on-container-exit` + `Restart=on-failure` when you want systemd to restart the stack on exit.

### Template unit for multiple projects
```ini
# /etc/systemd/system/compose@.service
[Unit]
Description=Docker Compose - %i
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/opt/%i
ExecStart=/usr/bin/docker compose up -d --remove-orphans
ExecStop=/usr/bin/docker compose down --timeout 30

[Install]
WantedBy=multi-user.target
```

Usage:
```bash
systemctl enable compose@myapp
systemctl enable compose@monitoring
systemctl start compose@myapp
```

---

## 10. Cleanup and Maintenance

### Disk usage and prune
```bash
docker system df              # summary
docker container prune -f     # stopped containers
docker image prune -a -f --filter "until=168h"   # unused images >7d
docker builder prune -f --filter "until=168h"     # build cache >7d
docker network prune -f       # unused networks
# docker volume prune -f      # DANGEROUS: data loss!
```

### Automated weekly cleanup script
```bash
#!/bin/bash
# /etc/cron.weekly/docker-cleanup
set -euo pipefail

docker container prune -f
docker image prune -a -f --filter "until=168h"
docker builder prune -f --filter "until=168h"
docker network prune -f

# NEVER auto-prune volumes -- data loss risk
# docker volume prune -f  # DO NOT UNCOMMENT
```

### Log rotation (mandatory)
```yaml
    logging:
      driver: json-file
      options: { max-size: "10m", max-file: "3" }
```
Without rotation, container logs grow unbounded and fill the disk.

---

## 11. Compose Up/Down Lifecycle

### Common up patterns
```bash
# Standard deploy -- recreate changed, remove deleted services
docker compose up -d --remove-orphans

# Force recreate all containers (even if config unchanged)
docker compose up -d --force-recreate

# Restart only one service, skip dependencies
docker compose up -d --no-deps api

# Build and deploy
docker compose up -d --build --remove-orphans

# Pull latest images and deploy
docker compose pull && docker compose up -d --remove-orphans
```

### Down patterns
```bash
docker compose down                  # stop + remove containers + networks
docker compose down --timeout 30     # graceful with explicit timeout
docker compose down -v               # DANGEROUS: removes named volumes (DATA LOSS)
docker compose down --rmi all        # also remove images
```

### Flags reference

| Flag | Effect | Use case |
|---|---|---|
| `--remove-orphans` | Remove containers for deleted services | Every deploy |
| `--force-recreate` | Recreate even unchanged containers | Force config reload |
| `--no-deps` | Skip starting dependencies | Restart single service |
| `--build` | Build images before starting | Code changes |
| `--wait` | Wait until containers are healthy | CI/CD scripts |
| `--timeout N` | Seconds before SIGKILL on down | Graceful shutdown |

### Lifecycle hooks (Compose 2.30+)
```yaml
services:
  api:
    image: myapp:latest
    post_start:
      - command: ["python", "-m", "db_migrate"]
        user: appuser
    pre_stop:
      - command: ["python", "-c", "import app; app.drain()"]
```

- `post_start`: runs inside container after it starts (migrations, seed data, warmup)
- `pre_stop`: runs inside container before SIGTERM (drain connections, deregister from LB)
- Commands run with `docker exec` semantics
- Failure in `post_start` does NOT stop the container (it logs a warning)

---

## Quick Reference: Production Checklist

```yaml
services:
  app:
    restart: unless-stopped
    init: true
    stop_grace_period: 30s
    read_only: true
    security_opt: ["no-new-privileges:true"]
    cap_drop: ["ALL"]
    user: "1001:1001"
    tmpfs: ["/tmp:mode=1777,size=64m"]
    healthcheck:
      test: ["CMD", "curl", "-sf", "http://localhost:8000/health"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 10s
    deploy:
      resources:
        limits:
          memory: 512M
          pids: 100
        reservations:
          memory: 128M
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
```

### Auto-updates note
Watchtower is dead (incompatible with Docker 28+). Use DIUN (notify only, no auto-pull) or CI/CD-driven deploys.
