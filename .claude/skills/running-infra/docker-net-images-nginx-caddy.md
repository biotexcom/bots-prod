# Nginx and Caddy images

## Contents

- [Nginx](#nginx)
- [Caddy (automatic HTTPS)](#caddy-automatic-https)

## Reverse Proxies

### Nginx

**Image:** `nginx:1.31` or `nginx:1.31-alpine`
**Volume:** `/etc/nginx/conf.d/` (config), `/usr/share/nginx/html` (static)
**Ports:** 80, 443
**Healthcheck:** `curl -f http://localhost/ || exit 1`

```yaml
services:
  nginx:
    image: nginx:1.31-alpine
    restart: unless-stopped
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./conf.d:/etc/nginx/conf.d:ro
      - ./certs:/etc/nginx/certs:ro
    healthcheck:
      test: ["CMD-SHELL", "curl -sf http://localhost/health || exit 1"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 10s
    ports:
      - "80:80"
      - "443:443"
    deploy:
      resources:
        limits:
          memory: 128m
```

**Reverse proxy config (`conf.d/default.conf`):**
```nginx
upstream api {
    server api:8000;
}

server {
    listen 80;
    server_name example.com;

    location / {
        proxy_pass http://api;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /health {
        access_log off;
        return 200 "ok";
    }
}
```

**Key notes:**
- No automatic HTTPS — manual cert management or use with Let's Encrypt sidecar
- `nginx:alpine` lacks `curl` — install it or use `/bin/sh -c "[ -f /var/run/nginx.pid ]"` for healthcheck
- Reload config without restart: `docker exec nginx nginx -s reload`
- `nginx-proxy/nginx-proxy` image auto-discovers containers via Docker socket

---

### Caddy (automatic HTTPS)

**Image:** `caddy:2` or `caddy:2-alpine`
**Volume:** `/data` (certs + ACME state), `/config` (runtime config)
**Ports:** 80, 443, 443/udp (HTTP/3)
**Healthcheck:** `caddy validate --config /etc/caddy/Caddyfile`

```yaml
services:
  caddy:
    image: caddy:2-alpine
    restart: unless-stopped
    cap_add:
      - NET_BIND_SERVICE
    ports:
      - "80:80"
      - "443:443"
      - "443:443/udp"     # HTTP/3 (QUIC)
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile:ro
      - caddy_data:/data
      - caddy_config:/config
    healthcheck:
      test: ["CMD", "caddy", "validate", "--config", "/etc/caddy/Caddyfile"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 10s
    deploy:
      resources:
        limits:
          memory: 128m

volumes:
  caddy_data:
  caddy_config:
```

**Caddyfile (reverse proxy):**
```
example.com {
    reverse_proxy api:8000
}

api.example.com {
    reverse_proxy api:8000
    reverse_proxy /ws api:8000
}
```

**Key notes:**
- **Automatic HTTPS** — obtains and renews Let's Encrypt certs with zero config
- Caddyfile syntax is far simpler than nginx.conf
- `caddy_data` volume is critical — contains TLS certs. Losing it = re-issue certs (rate limits apply)
- For DuckDNS / custom DNS providers, use community images like `ghcr.io/serfriz/caddy-duckdns`
- HTTP/3 via QUIC on `443/udp`

---
