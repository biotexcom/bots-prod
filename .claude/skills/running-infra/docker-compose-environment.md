# Compose environment variables, resource limits and logging

## Contents

- [5. Environment Variables](#5-environment-variables)
- [6. Resource Limits](#6-resource-limits)
- [7. Logging Configuration](#7-logging-configuration)

## 5. Environment Variables

### Four sources (highest to lowest precedence)

1. `environment` block in compose.yaml
2. `env_file` directive
3. Shell environment (host)
4. `.env` file in project root (auto-loaded)

### environment block

```yaml
services:
  bot:
    environment:
      DATABASE_URL: "postgresql://user:pass@postgres:5432/db"
      DEBUG: "false"
      REDIS_URL:  # passes through from host/shell (no value = passthrough)
```

### env_file

```yaml
services:
  bot:
    env_file:
      - .env                # loaded first
      - .env.local          # overrides .env values
    env_file:
      - path: .env.optional
        required: false     # Compose 2.24+, no error if missing
```

### Variable substitution in compose.yaml

```yaml
services:
  bot:
    image: ghcr.io/org/app:${TAG:-latest}
    environment:
      DB_HOST: ${DB_HOST:?DB_HOST must be set}
```

| Syntax | Behavior |
|--------|----------|
| `${VAR}` | Value of VAR, empty string if unset |
| `${VAR:-default}` | default if VAR unset or empty |
| `${VAR-default}` | default only if VAR unset (empty string is a value) |
| `${VAR:?error msg}` | Error if VAR unset or empty |
| `${VAR?error msg}` | Error only if VAR unset |
| `${VAR:+replacement}` | replacement if VAR is set and non-empty, else empty |

## 6. Resource Limits

```yaml
services:
  bot:
    deploy:
      resources:
        limits:
          memory: 512M
          cpus: "1.0"
          pids: 100
        reservations:
          memory: 256M
          cpus: "0.5"
```

### GPU access

```yaml
services:
  ml-worker:
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1           # or "all"
              capabilities: [gpu]
```

### ulimits

```yaml
services:
  api:
    ulimits:
      nofile:
        soft: 65535
        hard: 65535
      nproc: 4096
      memlock: -1              # unlimited
```

## 7. Logging Configuration

**Always configure explicit log rotation.** `json-file` has NO default rotation — logs fill disk. Use `x-logging` extension so every service inherits the same config.

### DRY pattern with x-logging (recommended)

```yaml
x-logging: &logging
  logging:
    driver: json-file
    options:
      max-size: "10m"
      max-file: "3"

services:
  bot:
    <<: *logging
    # ... service config

  api:
    <<: *logging
    # ... service config
```

### journald alternative (systemd servers)

journald has built-in rotation via `/etc/systemd/journald.conf`. Even when using journald, **still define `x-logging` with json-file rotation** as a documented fallback and for portability:

```yaml
x-logging: &logging
  logging:
    driver: json-file
    options:
      max-size: "10m"
      max-file: "3"

# Override per-service if you prefer journald:
services:
  bot:
    <<: *logging           # inherits json-file rotation
    logging:               # override to journald
      driver: journald
      options:
        tag: "{{.Name}}"
```

### Common drivers

| Driver | Rotation | `docker logs` | Use case |
|--------|----------|---------------|----------|
| `json-file` | Manual (max-size/max-file) | Yes | **Default — always configure rotation** |
| `local` | Built-in (100MB compressed) | Yes | Good alternative to json-file |
| `journald` | Built-in (systemd) | Yes | systemd-based servers |
| `none` | N/A | No | Discard all logs |
| `fluentd` | N/A | No | Forward to Fluentd/Fluent Bit |

### Daemon-wide defaults (/etc/docker/daemon.json)

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

Per-service `logging` overrides daemon defaults entirely (not merged).
