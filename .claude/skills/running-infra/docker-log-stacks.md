# Centralized logging stacks and container health monitoring

## Contents

- [5. Centralized Logging Stacks](#5-centralized-logging-stacks)
- [6. Container Health Monitoring](#6-container-health-monitoring)
- [7. Resource Monitoring](#7-resource-monitoring)

## 5. Centralized Logging Stacks

| Feature | Loki + Grafana | Fluent Bit + Loki | EFK (Elastic) |
|---|---|---|---|
| Resource usage | Low (labels only) | Low (~5MB RAM) | High (full-text index) |
| Storage cost | ~10x less than Elastic | ~10x less | Large |
| Query language | LogQL | N/A (router) | KQL / Lucene |
| Full-text search | Limited | Depends on backend | Excellent |
| Best for | Small-medium | Resource-constrained | Large-scale, full-text |

### Loki + Promtail + Grafana

> ⚠️ Promtail reached end-of-life on 2026-03-02 (LTS since Feb 2025); Grafana Labs'
> guidance is to migrate log collection to Grafana Alloy. The compose below is kept
> as a LEGACY reference for existing deployments — do not build new stacks on Promtail.
```yaml
services:
  loki:
    image: grafana/loki:3
    command: -config.file=/etc/loki/local-config.yaml
    volumes: [loki-data:/loki]
    healthcheck:
      test: ["CMD-SHELL", "wget -qO- http://localhost:3100/ready || exit 1"]
      interval: 10s
      timeout: 5s
      retries: 5
  promtail:
    image: grafana/promtail:3
    volumes:
      - ./promtail-config.yml:/etc/promtail/config.yml:ro
      - /var/lib/docker/containers:/var/lib/docker/containers:ro
      - /var/run/docker.sock:/var/run/docker.sock:ro
    depends_on:
      loki: { condition: service_healthy }
  grafana:
    image: grafana/grafana:13
    ports: ["3000:3000"]
    volumes: [grafana-data:/var/lib/grafana]
    depends_on:
      loki: { condition: service_healthy }
volumes:
  loki-data:
  grafana-data:
```

### Key LogQL queries
```logql
{container_name="myapp"} |= "error"                          # text filter
{container_name="myapp"} | json | level="error"               # JSON field
rate({container_name="myapp"} |= "error" [1m])                # error rate
topk(10, sum by (event) (count_over_time(
  {container_name="myapp"} | json | level="error" [1h])))     # top errors
```

## 6. Container Health Monitoring

### States: `starting` -> `healthy` -> `unhealthy`

```yaml
services:
  api:
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 5s
      start_period: 10s
      retries: 3
  postgres:
    image: postgres:18
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 10s
      timeout: 5s
      retries: 5
  redis:
    image: redis:8-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 3s
      retries: 3
```

### depends_on with health condition
```yaml
services:
  app:
    depends_on:
      postgres: { condition: service_healthy }
      redis: { condition: service_healthy }
```

### Inspect health
```bash
docker inspect --format='{{.State.Health.Status}}' mycontainer
docker inspect --format='{{json .State.Health}}' mycontainer | jq .
docker events --filter event=health_status
```

## 7. Resource Monitoring

### docker stats
```bash
docker stats                                # live dashboard
docker stats --no-stream                    # snapshot for scripts
docker stats --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}"
```

### Prometheus + cAdvisor + node-exporter + Grafana
```yaml
services:
  prometheus:
    image: prom/prometheus:v3
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prom-data:/prometheus
    command: ['--config.file=/etc/prometheus/prometheus.yml', '--storage.tsdb.retention.time=30d']
  cadvisor:
    image: ghcr.io/google/cadvisor:v0.60.5
    volumes: [/:/rootfs:ro, /var/run:/var/run:ro, /sys:/sys:ro, /var/lib/docker:/var/lib/docker:ro]
    privileged: true
  node-exporter:
    image: prom/node-exporter:v1
    pid: host
    volumes: [/proc:/host/proc:ro, /sys:/host/sys:ro, /:/rootfs:ro]
    command: ['--path.procfs=/host/proc', '--path.sysfs=/host/sys', '--path.rootfs=/rootfs']
  grafana:
    image: grafana/grafana:13
    ports: ["3000:3000"]
    volumes: [grafana-data:/var/lib/grafana]
volumes:
  prom-data:
  grafana-data:
```

### prometheus.yml
```yaml
global:
  scrape_interval: 15s
scrape_configs:
  - job_name: cadvisor
    static_configs: [{ targets: ['cadvisor:8080'] }]
  - job_name: node-exporter
    static_configs: [{ targets: ['node-exporter:9100'] }]
```

### Key metrics and PromQL
| Metric | Source | Measures |
|---|---|---|
| `container_memory_usage_bytes / container_spec_memory_limit_bytes` | cAdvisor | Memory % of limit |
| `rate(container_cpu_usage_seconds_total{cpu="total"}[5m])` | cAdvisor | CPU cores used |
| `container_last_seen` | cAdvisor | Staleness = down |
| `container_oom_events_total` | cAdvisor | OOM kills |
| `node_filesystem_avail_bytes / node_filesystem_size_bytes` | node-exporter | Disk free % |
