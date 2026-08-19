# Docker Volumes and Storage

## Contents

- [1. Container Filesystem and Copy-on-Write](#1-container-filesystem-and-copy-on-write)
- [2. Named Volumes vs Bind Mounts](#2-named-volumes-vs-bind-mounts)
- [3. Volume Lifecycle](#3-volume-lifecycle)
- [4. tmpfs Mounts](#4-tmpfs-mounts)
- [5. Read-Only Volumes and Root Filesystem](#5-read-only-volumes-and-root-filesystem)

## 1. Container Filesystem and Copy-on-Write

Docker images use overlay2 (default storage driver) with layered copy-on-write (CoW):
- Each image layer is read-only; the container adds a thin writable layer on top
- First write to a file from a lower layer triggers a full copy to the writable layer (CoW penalty)
- The writable layer is ephemeral -- lost when the container is removed
- Heavy write workloads (databases, logs) on CoW are slow: every new block copies the entire file

**Why volumes matter for databases:** bypass overlay2 entirely (no CoW penalty), data persists beyond container lifecycle, enable backup/migration independent of the container.

## 2. Named Volumes vs Bind Mounts

| Dimension | Named Volume | Bind Mount |
|---|---|---|
| Syntax (compose) | `pgdata:/var/lib/postgresql/data` | `./data:/app/data` |
| Syntax (CLI) | `-v pgdata:/data` | `-v $(pwd)/data:/data` |
| Lifecycle | Survives `down`; removed with `down -v` | Host directory lifecycle |
| Portability | Docker-managed, cross-platform | Host-path dependent |
| Performance macOS | Good (no file-sharing overhead) | Slow (VirtioFS/gRPC-FUSE) |
| Performance Linux | Native speed | Native speed |
| Permissions | Docker manages ownership | Host UID/GID must match container |
| Backup | `docker run --rm -v vol:/data alpine tar` | Regular host file backup |
| Use case | **Production data** (DB, Redis, certs) | **Dev source code**, local config |
| First-run behavior | Copies image content into volume | Host content shadows image |
| Security | No host filesystem access | Exposes host directories |
| Inspection | `docker volume inspect pgdata` | `ls -la ./data` |
| Pruning | `docker volume prune` removes dangling | Manual host cleanup |

### Compose declaration

```yaml
services:
  postgres:
    volumes:
      - pgdata:/var/lib/postgresql/data      # named volume
      - ./init:/docker-entrypoint-initdb.d:ro  # bind mount

volumes:
  pgdata:           # default driver (local)
  pgdata-custom:    # specific host path as named volume
    driver: local
    driver_opts:
      type: none
      o: bind
      device: /mnt/ssd/pgdata
```

### CLI equivalents

```bash
docker run -v pgdata:/var/lib/postgresql/data postgres:18          # named volume
docker run --mount type=bind,source=$(pwd)/data,target=/app/data myapp  # bind mount (long form)
docker run -v /var/lib/postgresql/data postgres:18                  # anonymous volume (avoid)
```

## 3. Volume Lifecycle

```bash
docker volume create pgdata                    # create
docker volume ls                               # list all
docker volume ls --filter dangling=true        # unused volumes
docker volume inspect pgdata                   # details (Mountpoint, Driver, etc.)
docker volume rm pgdata                        # remove specific
docker volume prune -f                         # remove all dangling
docker compose down -v                         # remove compose volumes
docker system prune --volumes -f               # nuclear: reclaim all unused storage
```

**Dangling volumes** accumulate when containers are removed without `-v`. They consume disk silently. Run `docker system df -v` to find large ones.

## 4. tmpfs Mounts

RAM-backed filesystems -- data exists only in memory, never written to disk.

```yaml
services:
  api:
    tmpfs:
      - /tmp:mode=1777,size=64m
      - /run:size=16m
  test-db:
    tmpfs:
      - /var/lib/postgresql/data:size=512m  # RAM database for tests
```

```bash
docker run --tmpfs /tmp:rw,noexec,nosuid,size=100m myapp
```

**When to use:** test databases (fast, disposable), secrets at runtime (never touches disk), build caches, `/tmp` and `/run` with read-only root.

**Options:** `size` (max, supports k/m/g), `mode` (permissions, e.g. `1777`), `noexec`, `nosuid`.

## 5. Read-Only Volumes and Root Filesystem

```yaml
services:
  api:
    read_only: true                    # entire rootfs read-only
    tmpfs:
      - /tmp:mode=1777,size=64m        # writable tmp in RAM
      - /run:size=16m
    volumes:
      - app-data:/app/data             # explicit writable named volume

  postgres:
    read_only: true
    tmpfs:
      - /tmp:size=64m
      - /run/postgresql:size=16m       # PG socket directory
    volumes:
      - pgdata:/var/lib/postgresql/data
    shm_size: 256mb
```

**Benefits:** prevents runtime tampering, forces explicit writable paths, catches unintended writes, security hardening.

Common writable dirs to add back: `/tmp`, `/run`, `/var/log`, `/var/cache`.

Use `:ro` flag on bind mounts for config/init scripts: `./config:/app/config:ro`.
