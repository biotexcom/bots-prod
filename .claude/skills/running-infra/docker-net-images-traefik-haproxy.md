# Traefik and HAProxy images

## Contents

- [Traefik (auto-discovery)](#traefik-auto-discovery)
- [HAProxy](#haproxy)

### Traefik (auto-discovery)

**Image:** `traefik:v3.7`
**Volume:** `/var/run/docker.sock` (Docker socket for auto-discovery), `/letsencrypt` (certs)
**Ports:** 80, 443, 8080 (dashboard)
**Healthcheck:** `traefik healthcheck`

```yaml
services:
  traefik:
    image: traefik:v3.7
    restart: unless-stopped
    command:
      - --api.dashboard=true
      - --api.insecure=true
      - --providers.docker=true
      - --providers.docker.exposedbydefault=false
      - --entrypoints.web.address=:80
      - --entrypoints.websecure.address=:443
      - --certificatesresolvers.letsencrypt.acme.email=admin@example.com
      - --certificatesresolvers.letsencrypt.acme.storage=/letsencrypt/acme.json
      - --certificatesresolvers.letsencrypt.acme.httpchallenge.entrypoint=web
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - letsencrypt:/letsencrypt
    healthcheck:
      test: ["CMD", "traefik", "healthcheck"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 15s
    ports:
      - "80:80"
      - "443:443"
      - "127.0.0.1:8080:8080"
    deploy:
      resources:
        limits:
          memory: 256m

  # Example: auto-discovered service
  api:
    image: myapp
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.api.rule=Host(`api.example.com`)"
      - "traefik.http.routers.api.tls.certresolver=letsencrypt"
      - "traefik.http.services.api.loadbalancer.server.port=8000"

volumes:
  letsencrypt:
```

**How auto-discovery works:**
1. Traefik watches Docker socket for container start/stop events
2. Containers with `traefik.enable=true` label are picked up automatically
3. Routing rules defined via labels — no Traefik config changes needed
4. Adding a new service = add labels to its compose definition, `docker compose up -d`

**Key notes:**
- `exposedbydefault=false` requires explicit `traefik.enable=true` (safer)
- Dashboard at `http://localhost:8080` — bind to `127.0.0.1` in production
- Docker socket mount is a security concern — consider using socket proxy (`tecnativa/docker-socket-proxy`)
- Traefik v3 is the current major version (2024+)

---

### HAProxy

**Image:** `haproxy:3.4` or `haproxy:3.4-alpine`
**Volume:** `/usr/local/etc/haproxy/` (config)
**Ports:** varies by config
**Healthcheck:** `haproxy -c -f /usr/local/etc/haproxy/haproxy.cfg`

```yaml
services:
  haproxy:
    image: haproxy:3.4-alpine
    restart: unless-stopped
    volumes:
      - ./haproxy.cfg:/usr/local/etc/haproxy/haproxy.cfg:ro
    healthcheck:
      test: ["CMD", "haproxy", "-c", "-f", "/usr/local/etc/haproxy/haproxy.cfg"]
      interval: 30s
      timeout: 5s
      retries: 3
    ports:
      - "80:80"
      - "443:443"
      - "127.0.0.1:8404:8404"   # Stats page
    deploy:
      resources:
        limits:
          memory: 128m
```

**haproxy.cfg (basic reverse proxy):**
```
global
    log stdout format raw local0

defaults
    mode http
    timeout connect 5s
    timeout client 30s
    timeout server 30s
    log global

frontend http
    bind :80
    default_backend api_servers

backend api_servers
    balance roundrobin
    option httpchk GET /health
    server api1 api:8000 check inter 10s

listen stats
    bind :8404
    stats enable
    stats uri /stats
```

**Key notes:**
- Layer 4 (TCP) and Layer 7 (HTTP) load balancing
- Best-in-class performance for high-connection-count scenarios
- No automatic HTTPS — pair with certbot or use in front of another proxy
- Supports multiple balancing algorithms: roundrobin, leastconn, source (sticky)

---
