# Message-broker images — RabbitMQ, Kafka, NATS

## Contents

- [RabbitMQ](#rabbitmq)
- [Kafka (KRaft mode — no ZooKeeper)](#kafka-kraft-mode-no-zookeeper)
- [NATS (with JetStream)](#nats-with-jetstream)

## Message Brokers

### RabbitMQ

**Image:** `rabbitmq:4-management` (includes web UI) or `rabbitmq:4` (no UI)
**Env vars:** `RABBITMQ_DEFAULT_USER`, `RABBITMQ_DEFAULT_PASS`, `RABBITMQ_DEFAULT_VHOST`
**Volume:** `/var/lib/rabbitmq`
**Ports:** 5672 (AMQP), 15672 (management UI), 15692 (Prometheus metrics)
**Healthcheck:** `rabbitmq-diagnostics check_running`

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    restart: unless-stopped
    hostname: rabbitmq   # Important: RabbitMQ uses hostname for node name
    environment:
      RABBITMQ_DEFAULT_USER: app
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_PASSWORD}
      RABBITMQ_DEFAULT_VHOST: /
    volumes:
      - rabbitmq_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "check_running"]
      interval: 30s
      timeout: 10s
      retries: 5
      start_period: 40s
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    deploy:
      resources:
        limits:
          memory: 512m

volumes:
  rabbitmq_data:
```

**Key notes:**
- `hostname` is critical — RabbitMQ uses it for node naming. Without a stable hostname, data directory changes on restart
- Management UI at `http://localhost:15672`
- Enable additional plugins via config or environment: `RABBITMQ_ENABLED_PLUGINS_FILE=/etc/rabbitmq/enabled_plugins`
- Prometheus metrics at `:15692/metrics` — the `rabbitmq_prometheus` plugin is separate from the management plugin and is NOT enabled by default on standard RabbitMQ 4.x installs; enable it explicitly (e.g. `RABBITMQ_ENABLED_PLUGINS_FILE` or `rabbitmq-plugins enable rabbitmq_prometheus`). It ships auto-enabled only on Amazon MQ for RabbitMQ 4.2 and the Kubernetes RabbitMQ Operator, not in the plain `rabbitmq:4-management` image used above

---

### Kafka (KRaft mode — no ZooKeeper)

**Image:** `apache/kafka:4.3` (official) or `confluentinc/cp-kafka:8.3.0`
**Volume:** `/var/lib/kafka/data`
**Ports:** 9092 (client), 9093 (controller)
**Healthcheck:** `kafka-broker-api-versions.sh --bootstrap-server localhost:9092`

Since Kafka 4.0 (March 2025), ZooKeeper support is removed entirely. KRaft (Kafka Raft) is the only mode.

```yaml
services:
  kafka:
    image: apache/kafka:4.3
    restart: unless-stopped
    environment:
      KAFKA_NODE_ID: 1
      KAFKA_PROCESS_ROLES: broker,controller
      KAFKA_LISTENERS: PLAINTEXT://0.0.0.0:9092,CONTROLLER://0.0.0.0:9093
      KAFKA_ADVERTISED_LISTENERS: PLAINTEXT://kafka:9092
      KAFKA_CONTROLLER_LISTENER_NAMES: CONTROLLER
      KAFKA_LISTENER_SECURITY_PROTOCOL_MAP: CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT
      KAFKA_CONTROLLER_QUORUM_VOTERS: 1@kafka:9093
      KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR: 1
      KAFKA_LOG_DIRS: /var/lib/kafka/data
      CLUSTER_ID: "MkU3OEVBNTcwNTJENDM2Qk"
    volumes:
      - kafka_data:/var/lib/kafka/data
    healthcheck:
      test: ["CMD-SHELL", "kafka-broker-api-versions.sh --bootstrap-server localhost:9092 || exit 1"]
      interval: 30s
      timeout: 10s
      retries: 5
      start_period: 60s
    ports:
      - "127.0.0.1:9092:9092"
    deploy:
      resources:
        limits:
          memory: 1g

volumes:
  kafka_data:
```

**Generate CLUSTER_ID:**
```bash
kafka-storage.sh random-uuid
```

**Confluent image alternative:**
```yaml
services:
  kafka:
    image: confluentinc/cp-kafka:8.3.1
    environment:
      KAFKA_KRAFT_MODE: "true"
      # ... same KRaft config with KAFKA_ prefix
```

---

### NATS (with JetStream)

**Image:** `nats:2` or `nats:2-alpine`
**Volume:** `/data` (JetStream storage)
**Ports:** 4222 (client), 6222 (cluster), 8222 (monitoring HTTP)
**Healthcheck:** `wget --spider -q http://localhost:8222/healthz`

```yaml
services:
  nats:
    image: nats:2-alpine
    restart: unless-stopped
    command: >
      --jetstream
      --store_dir /data
      --http_port 8222
      --auth ${NATS_TOKEN}
    volumes:
      - nats_data:/data
    healthcheck:
      test: ["CMD", "wget", "--spider", "-q", "http://localhost:8222/healthz"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 10s
    ports:
      - "127.0.0.1:4222:4222"
      - "127.0.0.1:8222:8222"
    deploy:
      resources:
        limits:
          memory: 256m

volumes:
  nats_data:
```

**Key notes:**
- `--jetstream` enables persistence, exactly-once delivery, stream processing
- Without `--jetstream`, NATS is a pure pub/sub broker (no persistence)
- Monitoring dashboard at `http://localhost:8222`
- Custom config file: `-c /etc/nats/nats.conf` with volume mount

**With config file:**
```yaml
command: -c /etc/nats/nats.conf
volumes:
  - ./nats.conf:/etc/nats/nats.conf:ro
  - nats_data:/data
```

---
