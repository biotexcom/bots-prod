# Exporters and a complete monitoring stack

## Contents

- [Node Exporter](#node-exporter)
- [cAdvisor](#cadvisor)
- [Complete Monitoring Stack](#complete-monitoring-stack)

### Node Exporter

**Image:** `prom/node-exporter:v1.12`
**Volume:** Host filesystem (read-only bind mounts)
**Ports:** 9100
**Healthcheck:** `wget --spider -q http://localhost:9100/`

```yaml
services:
  node-exporter:
    image: prom/node-exporter:v1.12
    restart: unless-stopped
    command:
      - --path.rootfs=/host
    volumes:
      - /:/host:ro,rslave
    healthcheck:
      test: ["CMD", "wget", "--spider", "-q", "http://localhost:9100/"]
      interval: 15s
      timeout: 5s
      retries: 3
    network_mode: host     # Needs host networking for accurate metrics
    pid: host              # Host PID namespace for process metrics
    deploy:
      resources:
        limits:
          memory: 128m
```

**Key notes:**
- Needs `network_mode: host` for accurate network metrics
- `pid: host` for process-level metrics
- Read-only bind mount of entire host filesystem
- Exposes ~1000 Linux system metrics (CPU, memory, disk, network)

---

### cAdvisor

**Image:** `ghcr.io/google/cadvisor:v0.60.5`
**Volumes:** Docker socket + system mounts (read-only)
**Ports:** 8080
**Healthcheck:** `wget --spider -q http://localhost:8080/healthz`

```yaml
services:
  cadvisor:
    image: ghcr.io/google/cadvisor:v0.60.5
    restart: unless-stopped
    privileged: true
    volumes:
      - /:/rootfs:ro
      - /var/run:/var/run:ro
      - /sys:/sys:ro
      - /var/lib/docker/:/var/lib/docker:ro
      - /dev/disk/:/dev/disk:ro
    healthcheck:
      test: ["CMD", "wget", "--spider", "-q", "http://localhost:8080/healthz"]
      interval: 15s
      timeout: 5s
      retries: 3
    ports:
      - "127.0.0.1:8080:8080"
    deploy:
      resources:
        limits:
          memory: 256m
```

**Key notes:**
- Provides per-container resource usage metrics (CPU, memory, network, disk I/O)
- Exposes Prometheus metrics at `:8080/metrics`
- Needs privileged mode + host filesystem mounts for full container visibility
- Web UI at `http://localhost:8080`

---

### Complete Monitoring Stack

```yaml
services:
  prometheus:
    image: prom/prometheus:v3.13
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus_data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    networks:
      - monitoring

  grafana:
    image: grafana/grafana:13
    environment:
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_PASSWORD}
    volumes:
      - grafana_data:/var/lib/grafana
      - ./provisioning:/etc/grafana/provisioning:ro
    ports:
      - "127.0.0.1:3000:3000"
    depends_on:
      prometheus:
        condition: service_healthy
    networks:
      - monitoring

  alertmanager:
    image: prom/alertmanager:v0.34.0
    volumes:
      - ./alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
    ports:
      - "127.0.0.1:9093:9093"
    networks:
      - monitoring

  node-exporter:
    image: prom/node-exporter:v1.12
    command: --path.rootfs=/host
    volumes:
      - /:/host:ro,rslave
    network_mode: host
    pid: host

  cadvisor:
    image: ghcr.io/google/cadvisor:v0.60.5
    privileged: true
    volumes:
      - /:/rootfs:ro
      - /var/run:/var/run:ro
      - /sys:/sys:ro
      - /var/lib/docker/:/var/lib/docker:ro
    ports:
      - "127.0.0.1:8080:8080"
    networks:
      - monitoring

networks:
  monitoring:
    driver: bridge

volumes:
  prometheus_data:
  grafana_data:
```

---
