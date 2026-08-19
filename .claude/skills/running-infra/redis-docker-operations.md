# Redis backup, monitoring, security and troubleshooting

## Contents

- [Backup Strategy](#backup-strategy)
- [Monitoring](#monitoring)
- [Security](#security)
- [Troubleshooting](#troubleshooting)

## Backup Strategy

### Daily RDB snapshot (simplest)

```yaml
services:
  redis-backup:
    image: alpine:3.20
    volumes:
      - redis-data:/data:ro
      - ./backups/redis:/backups
    command: >
      sh -c 'while true; do
        cp /data/dump.rdb /backups/dump_$(date +%Y%m%d_%H%M%S).rdb;
        find /backups -name "dump_*.rdb" -mtime +7 -delete;
        sleep 86400;
      done'
    restart: unless-stopped
```

### Trigger save before backup

```bash
# Force RDB save (blocks until complete)
redis-cli BGSAVE
# Wait for completion
while [ "$(redis-cli LASTSAVE)" == "$LAST" ]; do sleep 1; done
# Copy the RDB file
cp /data/dump.rdb /backups/dump_$(date +%Y%m%d).rdb
```

## Monitoring

### Key metrics to watch

```bash
# Memory usage
redis-cli INFO memory | grep used_memory_human
redis-cli INFO memory | grep mem_fragmentation_ratio
# >1.5 means fragmentation issue

# Connected clients
redis-cli INFO clients | grep connected_clients

# Operations per second
redis-cli INFO stats | grep instantaneous_ops_per_sec

# Keyspace info
redis-cli INFO keyspace

# Slow queries
redis-cli SLOWLOG GET 10
```

### Docker health monitoring

```bash
# Check container health
docker inspect --format='{{.State.Health.Status}}' redis

# View health check logs
docker inspect --format='{{json .State.Health}}' redis | python -m json.tool
```

## Security

### Production hardening

```yaml
command: >
  redis-server
  --requirepass ${REDIS_PASSWORD}
  --rename-command FLUSHALL ""
  --rename-command FLUSHDB ""
  --rename-command CONFIG ""
  --rename-command DEBUG ""
```

Connection URL with password:
```
REDIS_URL=redis://:${REDIS_PASSWORD}@redis:6379/0
```

### Network isolation

```yaml
services:
  redis:
    networks:
      - backend  # internal only, no external access
    # NO ports mapping in production

  app:
    networks:
      - backend
      - frontend

networks:
  backend:
    internal: true  # no external access
  frontend:
```

## Troubleshooting

### Redis won't start (OOM)

If Redis was killed by OOM and can't reload AOF (too much memory needed for replay):
1. Check container logs: `docker logs redis`
2. Increase container memory limit
3. Or start with `--appendonly no`, connect, manually BGREWRITEAOF to compact, then re-enable

### Slow startup

Large AOF file causes slow startup. Enable hybrid persistence:
```
--aof-use-rdb-preamble yes
```
This stores an RDB snapshot as the AOF base — much faster to load.

### Connection refused from app

1. Check Redis is healthy: `docker exec redis redis-cli ping`
2. Check DNS: `docker exec app nslookup redis`
3. Check network: both services must be on the same Docker network
4. Check password: if `requirepass` is set, URL must include password
