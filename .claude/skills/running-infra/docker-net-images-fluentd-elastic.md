# Fluentd, Elasticsearch and Kibana images

## Contents

- [Fluentd](#fluentd)
- [Elasticsearch + Kibana](#elasticsearch-kibana)

### Fluentd

**Image:** `fluent/fluentd:v1.19.3`
**Volume:** `/fluentd/log` (buffer)
**Ports:** 24224 (forward), 5140 (syslog)
**Healthcheck:** `curl -sf http://localhost:24220/api/plugins.json || exit 1`

```yaml
services:
  fluentd:
    image: fluent/fluentd:v1.19.3
    restart: unless-stopped
    volumes:
      - ./fluent.conf:/fluentd/etc/fluent.conf:ro
      - fluentd_buffer:/fluentd/log
    healthcheck:
      test: ["CMD-SHELL", "curl -sf http://localhost:24220/api/plugins.json || exit 1"]
      interval: 15s
      timeout: 5s
      retries: 3
    ports:
      - "127.0.0.1:24224:24224"
      - "127.0.0.1:24224:24224/udp"
    deploy:
      resources:
        limits:
          memory: 512m

volumes:
  fluentd_buffer:
```

**Key notes:**
- Heavier than Fluent Bit but more plugins and better routing flexibility
- Ruby-based plugin ecosystem vs Fluent Bit's C-based
- For custom plugins, build a custom image from `fluent/fluentd` and `gem install`

---

### Elasticsearch + Kibana

**Elasticsearch image:** `elasticsearch:9.5.1`
**Kibana image:** `kibana:9.5.1`
**ES volume:** `/usr/share/elasticsearch/data`
**ES ports:** 9200 (HTTP), 9300 (transport)
**Kibana ports:** 5601
**ES healthcheck:** `curl -sf http://localhost:9200/_cluster/health || exit 1`

```yaml
services:
  elasticsearch:
    image: elasticsearch:9.5.1
    restart: unless-stopped
    environment:
      discovery.type: single-node
      xpack.security.enabled: "false"     # Dev only — enable in production
      ES_JAVA_OPTS: "-Xms512m -Xmx512m"
      ELASTIC_PASSWORD: ${ELASTIC_PASSWORD}
    volumes:
      - es_data:/usr/share/elasticsearch/data
    healthcheck:
      test: ["CMD-SHELL", "curl -sf http://localhost:9200/_cluster/health || exit 1"]
      interval: 15s
      timeout: 10s
      retries: 10
      start_period: 60s
    ports:
      - "127.0.0.1:9200:9200"
    deploy:
      resources:
        limits:
          memory: 2g
    ulimits:
      memlock:
        soft: -1
        hard: -1

  kibana:
    image: kibana:9.5.1
    restart: unless-stopped
    environment:
      ELASTICSEARCH_HOSTS: http://elasticsearch:9200
    healthcheck:
      test: ["CMD-SHELL", "curl -sf http://localhost:5601/api/status || exit 1"]
      interval: 15s
      timeout: 10s
      retries: 10
      start_period: 60s
    ports:
      - "127.0.0.1:5601:5601"
    depends_on:
      elasticsearch:
        condition: service_healthy
    deploy:
      resources:
        limits:
          memory: 1g

volumes:
  es_data:
```

**Key notes:**
- Elasticsearch needs significant memory (minimum 2GB, JVM heap = 50% of container memory)
- `ulimits.memlock` prevents swapping (critical for performance)
- `discovery.type: single-node` for dev/small deployments
- Elasticsearch 8.x has security enabled by default — disable with `xpack.security.enabled: false` for dev
- **Loki is much lighter** for log aggregation if you don't need full-text indexing on log contents

---
