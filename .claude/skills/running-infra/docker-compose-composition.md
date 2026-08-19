# Compose profiles, extensions, secrets and override files

## Contents

- [8. Profiles](#8-profiles)
- [9. Extensions and YAML Anchors](#9-extensions-and-yaml-anchors)
- [10. Secrets and Configs](#10-secrets-and-configs)
- [11. Override Files](#11-override-files)

## 8. Profiles

Group services by use case. Services without profiles always start.

```yaml
services:
  bot:
    # no profile — always starts

  grafana:
    image: grafana/grafana:latest
    profiles: [monitoring]

  prometheus:
    image: prom/prometheus:latest
    profiles: [monitoring]

  test-db:
    image: postgres:18-alpine
    profiles: [test]

  debug-tools:
    image: nicolaka/netshoot
    profiles: [dev, debug]
```

### Activation

```bash
docker compose --profile monitoring up -d
docker compose --profile monitoring --profile test up -d
COMPOSE_PROFILES=monitoring,test docker compose up -d
```

A service with `profiles: [dev, test]` starts when either `dev` or `test` is active.
`depends_on` on a profiled service auto-activates that profile.

## 9. Extensions and YAML Anchors

### x- extension fields

Top-level keys starting with `x-` are ignored by Compose — use for shared fragments.

```yaml
x-common: &common
  restart: unless-stopped
  init: true
  logging:
    driver: json-file
    options:
      max-size: "10m"
      max-file: "3"

x-common-env: &common-env
  TZ: UTC
  PYTHONUNBUFFERED: "1"

services:
  bot:
    <<: *common
    image: mybot:latest
    environment:
      <<: *common-env
      BOT_TOKEN: ${BOT_TOKEN}

  api:
    <<: *common
    image: myapi:latest
    environment:
      <<: *common-env
      API_SECRET: ${API_SECRET}
```

### Multiple anchor merge

```yaml
x-base: &base
  init: true
  restart: unless-stopped

x-logging: &logging
  logging:
    driver: json-file
    options: { max-size: "10m", max-file: "3" }

services:
  bot:
    <<: [*base, *logging]    # merge multiple anchors
    image: mybot:latest
```

When keys conflict in `<<: [*a, *b]`, the first anchor wins.

## 10. Secrets and Configs

### Secrets (sensitive data)

```yaml
secrets:
  db_password:
    file: ./secrets/db_password.txt      # file-based
  api_key:
    environment: API_KEY                  # from host env (Compose 2.23+)

services:
  postgres:
    image: postgres:18-alpine
    secrets:
      - db_password
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password

  api:
    secrets:
      - source: api_key
        target: /run/secrets/api_key
        uid: "1000"
        gid: "1000"
        mode: 0400
```

Secrets mount to `/run/secrets/<name>` as read-only files (tmpfs, not on disk).
Use `_FILE` convention (supported by official Postgres/MySQL/Redis images).

### Configs (non-sensitive configuration)

```yaml
configs:
  caddy_config:
    file: ./Caddyfile
  nginx_conf:
    content: |
      server {
        listen 80;
        location / { proxy_pass http://api:8000; }
      }

services:
  caddy:
    configs:
      - source: caddy_config
        target: /etc/caddy/Caddyfile
```

## 11. Override Files

### Auto-merge

`compose.yaml` + `compose.override.yaml` are merged automatically.
No flags needed — just create both files.

### Multiple files

```bash
docker compose -f compose.yaml -f compose.prod.yaml up -d
```

Later files override earlier files. Merge rules:
- Scalars (image, command): replaced entirely
- Mappings (environment, labels): merged by key
- Sequences (ports, volumes): concatenated (duplicates possible)

### include directive (Compose 2.20+)

```yaml
include:
  - path: ./monitoring/compose.yaml
  - path: ./testing/compose.yaml
    env_file: ./testing/.env           # env for included file substitutions
    project_directory: ./testing       # resolve relative paths from here
```

Included services join the main project. Useful for modular stacks.

### Common pattern

```
compose.yaml              # base services (always)
compose.override.yaml     # dev overrides (auto-merged, gitignored)
compose.prod.yaml         # prod overrides (explicit -f)
compose.test.yaml         # test overrides (explicit -f)
```
