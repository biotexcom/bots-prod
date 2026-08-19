# Loki and Fluent Bit images

## Contents

- [Loki](#loki)
- [Fluent Bit](#fluent-bit)

## Logging

### Loki

**Image:** `grafana/loki:3.7.6`
**Volume:** `/loki`
**Ports:** 3100
**Healthcheck:** `wget --spider -q http://localhost:3100/ready`

```yaml
services:
  loki:
    image: grafana/loki:3.7.6
    restart: unless-stopped
    command: -config.file=/etc/loki/loki-config.yml
    volumes:
      - ./loki-config.yml:/etc/loki/loki-config.yml:ro
      - loki_data:/loki
    healthcheck:
      test: ["CMD", "wget", "--spider", "-q", "http://localhost:3100/ready"]
      interval: 15s
      timeout: 5s
      retries: 5
      start_period: 30s
    ports:
      - "127.0.0.1:3100:3100"
    deploy:
      resources:
        limits:
          memory: 512m

volumes:
  loki_data:
```

**Minimal loki-config.yml:**
```yaml
auth_enabled: false

server:
  http_listen_port: 3100

common:
  path_prefix: /loki
  storage:
    filesystem:
      chunks_directory: /loki/chunks
      rules_directory: /loki/rules
  replication_factor: 1
  ring:
    kvstore:
      store: inmemory

schema_config:
  configs:
    - from: 2024-01-01
      store: tsdb
      object_store: filesystem
      schema: v13
      index:
        prefix: index_
        period: 24h
```

**Key notes:**
- Loki indexes labels only (not log content) — cost-effective vs Elasticsearch
- Pair with Grafana for visualization (add as datasource at `http://loki:3100`)
- LogQL query language (similar to PromQL)

---

### Fluent Bit

**Image:** `fluent/fluent-bit:5.1.1`
**Ports:** 24224 (forward input), 2020 (HTTP monitoring)
**Healthcheck:** `curl -sf http://localhost:2020/api/v1/health || exit 1`

```yaml
services:
  fluent-bit:
    image: fluent/fluent-bit:5.1.1
    restart: unless-stopped
    volumes:
      - ./fluent-bit.conf:/fluent-bit/etc/fluent-bit.conf:ro
      - ./parsers.conf:/fluent-bit/etc/parsers.conf:ro
    healthcheck:
      test: ["CMD-SHELL", "curl -sf http://localhost:2020/api/v1/health || exit 1"]
      interval: 15s
      timeout: 5s
      retries: 3
    ports:
      - "127.0.0.1:24224:24224"
      - "127.0.0.1:24224:24224/udp"
    deploy:
      resources:
        limits:
          memory: 128m
```

**fluent-bit.conf (send to Loki):**
```ini
[SERVICE]
    Flush        1
    Log_Level    info
    HTTP_Server  On
    HTTP_Listen  0.0.0.0
    HTTP_Port    2020
    Parsers_File parsers.conf

[INPUT]
    Name         forward
    Listen       0.0.0.0
    Port         24224

[INPUT]
    Name         tail
    Path         /var/log/containers/*.log
    Parser       docker
    Tag          docker.*

[OUTPUT]
    Name         loki
    Match        *
    Host         loki
    Port         3100
    Labels       job=fluent-bit
    Auto_Kubernetes_Labels on
```

**Use as Docker logging driver:**
```yaml
services:
  api:
    image: myapp
    logging:
      driver: fluentd
      options:
        fluentd-address: localhost:24224
        tag: api.access
```

**Key notes:**
- Fluent Bit is ~10x lighter than Fluentd (~450KB vs ~40MB)
- Written in C — minimal CPU/memory footprint
- Supports 100+ input/output plugins
- Use Fluent Bit for collection, Fluentd for complex routing/aggregation

---
