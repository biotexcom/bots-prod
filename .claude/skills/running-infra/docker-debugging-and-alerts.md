# Debugging containers, daemon logging and alert patterns

## Contents

- [8. Debugging Containers](#8-debugging-containers)
- [9. Docker Daemon Logging](#9-docker-daemon-logging)
- [10. Alert Patterns (Alertmanager)](#10-alert-patterns-alertmanager)

## 8. Debugging Containers

### Running containers
```bash
docker exec -it mycontainer bash             # shell in
docker exec -it mycontainer sh               # alpine/minimal
docker exec mycontainer env                  # check environment
docker debug mycontainer                     # Docker Desktop only (Pro/Teams/Business, GA since 4.33) -- not Docker Engine
```

### Crashed / stopped containers
```bash
docker inspect --format='{{.State.ExitCode}}' mycontainer
docker inspect --format='{{.State.OOMKilled}}' mycontainer
docker logs mycontainer --tail 50            # last logs before crash
docker cp mycontainer:/app/data.log ./       # copy from stopped container
docker commit mycontainer debug-image        # snapshot for investigation
docker run -it debug-image sh
```

### Exit codes
| Code | Meaning | Common cause |
|---|---|---|
| 0 | Clean exit | Normal shutdown |
| 1 | App error | Unhandled exception, bad config |
| 127 | Not found | Wrong entrypoint path |
| 137 | SIGKILL (128+9) | OOM killed or `docker kill` |
| 143 | SIGTERM (128+15) | `docker stop` (graceful) |

### Network debugging
```bash
docker exec mycontainer nslookup postgres    # DNS resolution
docker exec mycontainer curl -v http://api:8000/health
nsenter -t $(docker inspect --format '{{.State.Pid}}' mycontainer) -n ss -tlnp
```

## 9. Docker Daemon Logging

### daemon.json
```json
{ "log-level": "info", "debug": false }
```
Levels: `debug`, `info`, `warn`, `error`, `fatal`.

### Log locations
| OS | Location |
|---|---|
| Linux (systemd) | `journalctl -u docker.service` |
| Linux (other) | `/var/log/docker.log` |
| macOS Desktop | `~/Library/Containers/com.docker.docker/Data/log/` |

### SIGUSR1 debug toggle (no restart)
```bash
sudo kill -SIGUSR1 $(pidof dockerd)          # enable debug
sudo kill -SIGUSR1 $(pidof dockerd)          # disable (toggle)
```

### System diagnostics
```bash
docker system info                           # full system info
docker system df                             # disk usage summary
docker system df -v                          # detailed breakdown
docker events --filter type=container        # real-time events
```

## 10. Alert Patterns (Alertmanager)

### Alert rules
```yaml
groups:
  - name: container-alerts
    rules:
      - alert: ContainerDown
        expr: time() - container_last_seen{name=~".+"} > 60
        for: 1m
        labels: { severity: critical }
        annotations: { summary: "Container {{ $labels.name }} is down" }
      - alert: ContainerOOMKilled
        expr: increase(container_oom_events_total{name=~".+"}[5m]) > 0
        labels: { severity: critical }
        annotations: { summary: "{{ $labels.name }} OOM killed" }
      - alert: ContainerRestartLoop
        expr: increase(container_restart_count{name=~".+"}[1h]) > 5
        for: 5m
        labels: { severity: warning }
        annotations: { summary: "{{ $labels.name }} restarted {{ $value }}x in 1h" }
      - alert: ContainerHighMemory
        expr: container_memory_usage_bytes{name=~".+"} / container_spec_memory_limit_bytes{name=~".+"} > 0.9
        for: 5m
        labels: { severity: warning }
      - alert: ContainerHighCPU
        expr: rate(container_cpu_usage_seconds_total{name=~".+", cpu="total"}[5m]) > 0.9
        for: 10m
        labels: { severity: warning }
      - alert: DiskSpaceLow
        expr: node_filesystem_avail_bytes{mountpoint="/"} / node_filesystem_size_bytes{mountpoint="/"} < 0.1
        for: 5m
        labels: { severity: critical }
      - alert: ContainerUnhealthy
        expr: engine_daemon_container_states_containers{state="unhealthy"} > 0
        for: 3m
        labels: { severity: warning }
  - name: host-alerts
    rules:
      - alert: HostHighMemory
        expr: (1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes) > 0.9
        for: 5m
        labels: { severity: warning }
      - alert: HostHighCPU
        expr: 100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100) > 90
        for: 10m
        labels: { severity: warning }
```

### Alertmanager config
```yaml
route:
  receiver: telegram
  group_by: ['alertname', 'name']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
receivers:
  - name: telegram
    telegram_configs:
      - bot_token: "${BOT_TOKEN}"
        chat_id: ${CHAT_ID}
        parse_mode: HTML
```

### Alertmanager in compose
```yaml
services:
  alertmanager:
    image: prom/alertmanager:v0.34.0
    volumes: [./alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro]
```

Add to prometheus.yml:
```yaml
alerting:
  alertmanagers:
    - static_configs: [{ targets: ['alertmanager:9093'] }]
rule_files: ['/etc/prometheus/alert-rules.yml']
```
