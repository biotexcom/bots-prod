# Cache images

## Contents

- [Redis (see Databases section above)](#redis-see-databases-section-above)
- [Memcached](#memcached)
- [Varnish](#varnish)

## Caches

### Redis (see Databases section above)

Redis is both a cache and a database. See the Redis entry in the Databases section for full configuration. Key cache-specific settings:

```yaml
command: >
  redis-server
  --maxmemory 256mb
  --maxmemory-policy allkeys-lru
  --save ""
  --appendonly no
```

This configures Redis as a volatile LRU cache with no persistence.

---

### Memcached

**Image:** `memcached:1.6` or `memcached:1.6-alpine`
**Volume:** None (in-memory only — no persistence by design)
**Ports:** 11211
**Healthcheck:** `echo stats | nc localhost 11211`

```yaml
services:
  memcached:
    image: memcached:1.6-alpine
    restart: unless-stopped
    command: memcached -m 256 -c 1024 -t 4
    # -m 256   = max memory (MB)
    # -c 1024  = max connections
    # -t 4     = number of threads
    healthcheck:
      test: ["CMD-SHELL", "echo stats | nc -w 1 localhost 11211 | grep -q pid"]
      interval: 15s
      timeout: 5s
      retries: 3
    ports:
      - "127.0.0.1:11211:11211"
    deploy:
      resources:
        limits:
          memory: 320m    # Slightly more than -m to account for overhead

volumes: {}  # No volumes — memcached is volatile
```

**Key notes:**
- Pure volatile cache — no persistence, no replication
- Simpler than Redis but limited to key-value cache operations
- No data types (only string values), no pub/sub, no scripting
- Multi-threaded (unlike Redis single-threaded model) — can use all CPU cores
- Use Redis unless you specifically need memcached's simplicity or multi-threading

---

### Varnish

**Image:** `varnish:9.0.3` (the project renamed itself "Vinyl Cache" in early 2026; `varnish:7.6` is several majors behind)
**Volume:** None typically (in-memory cache)
**Ports:** 80 (HTTP), 6081 (management)
**Healthcheck:** `varnishadm ping`

```yaml
services:
  varnish:
    image: varnish:9.0.3
    restart: unless-stopped
    environment:
      VARNISH_SIZE: 256m
    volumes:
      - ./default.vcl:/etc/varnish/default.vcl:ro
    healthcheck:
      test: ["CMD", "varnishadm", "ping"]
      interval: 15s
      timeout: 5s
      retries: 3
    ports:
      - "80:80"
    tmpfs:
      - /var/lib/varnish/varnishd:exec
    deploy:
      resources:
        limits:
          memory: 512m
```

**default.vcl:**
```vcl
vcl 4.1;

backend default {
    .host = "api";
    .port = "8000";
    .probe = {
        .url = "/health";
        .interval = 5s;
        .timeout = 2s;
        .window = 5;
        .threshold = 3;
    }
}

sub vcl_recv {
    # Cache GET/HEAD only
    if (req.method != "GET" && req.method != "HEAD") {
        return (pass);
    }
}
```

**Key notes:**
- HTTP accelerator / CDN — caches HTTP responses in memory
- VCL (Varnish Configuration Language) for custom cache logic
- Best for content-heavy websites, APIs with cacheable responses
- Not a general-purpose cache like Redis — HTTP-specific

---
