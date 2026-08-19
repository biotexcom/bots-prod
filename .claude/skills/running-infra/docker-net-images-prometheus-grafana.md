# Prometheus, Grafana and Alertmanager images

## Contents

- [Prometheus](#prometheus)
- [Grafana](#grafana)
- [Alertmanager](#alertmanager)

## Monitoring

### Prometheus

**Image:** `prom/prometheus:v3.13`
**Volume:** `/prometheus` (data)
**Ports:** 9090
**Healthcheck:** `wget --spider -q http://localhost:9090/-/healthy`

```yaml
services:
  prometheus:
    image: prom/prometheus:v3.13
    restart: unless-stopped
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=15d
      - --web.enable-lifecycle
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules:/etc/prometheus/rules:ro
      - prometheus_data:/prometheus
    healthcheck:
      test: ["CMD", "wget", "--spider", "-q", "http://localhost:9090/-/healthy"]
      interval: 15s
      timeout: 5s
      retries: 3
      start_period: 30s
    ports:
      - "127.0.0.1:9090:9090"
    deploy:
      resources:
        limits:
          memory: 512m

volumes:
  prometheus_data:
```

**prometheus.yml:**
```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: node
    static_configs:
      - targets: ["node-exporter:9100"]

  - job_name: cadvisor
    static_configs:
      - targets: ["cadvisor:8080"]

  - job_name: app
    static_configs:
      - targets: ["api:8000"]
    metrics_path: /metrics
```

---

### Grafana

**Image:** `grafana/grafana:13` or `grafana/grafana-oss:13`
**Env vars:** `GF_SECURITY_ADMIN_USER`, `GF_SECURITY_ADMIN_PASSWORD`, `GF_INSTALL_PLUGINS`
**Volume:** `/var/lib/grafana`
**Ports:** 3000
**Healthcheck:** `wget --spider -q http://localhost:3000/api/health`

```yaml
services:
  grafana:
    image: grafana/grafana:13
    restart: unless-stopped
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_PASSWORD}
      GF_INSTALL_PLUGINS: grafana-clock-panel,grafana-piechart-panel
      GF_SERVER_ROOT_URL: https://grafana.example.com
    volumes:
      - grafana_data:/var/lib/grafana
      - ./provisioning:/etc/grafana/provisioning:ro
    healthcheck:
      test: ["CMD", "wget", "--spider", "-q", "http://localhost:3000/api/health"]
      interval: 15s
      timeout: 5s
      retries: 3
      start_period: 30s
    ports:
      - "127.0.0.1:3000:3000"
    deploy:
      resources:
        limits:
          memory: 256m

volumes:
  grafana_data:
```

**Auto-provision datasource (`provisioning/datasources/prometheus.yml`):**
```yaml
apiVersion: 1
datasources:
  - name: Prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
```

---

### Alertmanager

**Image:** `prom/alertmanager:v0.34.0`
**Volume:** `/alertmanager`
**Ports:** 9093
**Healthcheck:** `wget --spider -q http://localhost:9093/-/healthy`

```yaml
services:
  alertmanager:
    image: prom/alertmanager:v0.34.0
    restart: unless-stopped
    command:
      - --config.file=/etc/alertmanager/alertmanager.yml
      - --storage.path=/alertmanager
    volumes:
      - ./alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
      - alertmanager_data:/alertmanager
    healthcheck:
      test: ["CMD", "wget", "--spider", "-q", "http://localhost:9093/-/healthy"]
      interval: 15s
      timeout: 5s
      retries: 3
    ports:
      - "127.0.0.1:9093:9093"

volumes:
  alertmanager_data:
```

**alertmanager.yml:**
```yaml
global:
  resolve_timeout: 5m

route:
  receiver: telegram
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

receivers:
  - name: telegram
    telegram_configs:
      - bot_token: ${TELEGRAM_BOT_TOKEN}
        chat_id: ${TELEGRAM_CHAT_ID}
        parse_mode: HTML
```

---
