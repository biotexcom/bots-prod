# CI/CD tool images

## Contents

- [Gitea (self-hosted Git)](#gitea-self-hosted-git)
- [Drone CI](#drone-ci)
- [Jenkins](#jenkins)

## CI/CD Tools

### Gitea (self-hosted Git)

**Image:** `gitea/gitea:1.27`
**Env vars:** `GITEA__database__DB_TYPE`, `GITEA__database__HOST`, `GITEA__database__NAME`
**Volume:** `/data`
**Ports:** 3000 (web), 22 (SSH)
**Healthcheck:** `curl -sf http://localhost:3000/api/v1/version || exit 1`

```yaml
services:
  gitea:
    image: gitea/gitea:1.27
    restart: unless-stopped
    environment:
      GITEA__database__DB_TYPE: postgres
      GITEA__database__HOST: postgres:5432
      GITEA__database__NAME: gitea
      GITEA__database__USER: gitea
      GITEA__database__PASSWD: ${GITEA_DB_PASSWORD}
      GITEA__server__ROOT_URL: https://git.example.com
      GITEA__server__SSH_DOMAIN: git.example.com
    volumes:
      - gitea_data:/data
      - /etc/timezone:/etc/timezone:ro
      - /etc/localtime:/etc/localtime:ro
    healthcheck:
      test: ["CMD-SHELL", "curl -sf http://localhost:3000/api/v1/version || exit 1"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 30s
    ports:
      - "127.0.0.1:3000:3000"
      - "222:22"
    depends_on:
      postgres:
        condition: service_healthy
    deploy:
      resources:
        limits:
          memory: 512m

volumes:
  gitea_data:
```

**Key notes:**
- Lightweight Git hosting (~80MB memory)
- Environment variables map to `app.ini` sections: `GITEA__<section>__<key>`
- Supports PostgreSQL, MySQL, SQLite as backend database
- Integrates with Drone CI via OAuth2

---

### Drone CI

**Image:** `drone/drone:2`
**Env vars:** `DRONE_GITEA_SERVER`, `DRONE_GITEA_CLIENT_ID`, `DRONE_GITEA_CLIENT_SECRET`, `DRONE_RPC_SECRET`, `DRONE_SERVER_HOST`, `DRONE_SERVER_PROTO`
**Volume:** `/data`
**Ports:** 8080
**Healthcheck:** `curl -sf http://localhost/healthz || exit 1`

```yaml
services:
  drone:
    image: drone/drone:2
    restart: unless-stopped
    environment:
      DRONE_GITEA_SERVER: https://git.example.com
      DRONE_GITEA_CLIENT_ID: ${DRONE_GITEA_CLIENT_ID}
      DRONE_GITEA_CLIENT_SECRET: ${DRONE_GITEA_CLIENT_SECRET}
      DRONE_RPC_SECRET: ${DRONE_RPC_SECRET}
      DRONE_SERVER_HOST: drone.example.com
      DRONE_SERVER_PROTO: https
      DRONE_DATABASE_DRIVER: sqlite3
      DRONE_DATABASE_DATASOURCE: /data/database.sqlite
    volumes:
      - drone_data:/data
    healthcheck:
      test: ["CMD-SHELL", "curl -sf http://localhost/healthz || exit 1"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 30s
    ports:
      - "127.0.0.1:8080:80"

  drone-runner:
    image: drone/drone-runner-docker:1
    restart: unless-stopped
    environment:
      DRONE_RPC_PROTO: http
      DRONE_RPC_HOST: drone
      DRONE_RPC_SECRET: ${DRONE_RPC_SECRET}
      DRONE_RUNNER_CAPACITY: 2
      DRONE_RUNNER_NAME: runner-1
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock

volumes:
  drone_data:
```

**Key notes:**
- Container-native CI — each pipeline step runs in its own Docker container
- Drone server + Drone runner are separate services
- Runner needs Docker socket to spawn build containers
- Setup: create OAuth2 app in Gitea, use client ID/secret in Drone config

---

### Jenkins

**Image:** `jenkins/jenkins:lts-jdk21`
**Volume:** `/var/jenkins_home`
**Ports:** 8080 (web), 50000 (agents)
**Healthcheck:** `curl -sf http://localhost:8080/login || exit 1`

```yaml
services:
  jenkins:
    image: jenkins/jenkins:lts-jdk21
    restart: unless-stopped
    environment:
      JAVA_OPTS: "-Xmx512m -Xms256m"
    volumes:
      - jenkins_home:/var/jenkins_home
      - /var/run/docker.sock:/var/run/docker.sock   # Docker-in-Docker
    healthcheck:
      test: ["CMD-SHELL", "curl -sf http://localhost:8080/login || exit 1"]
      interval: 60s
      timeout: 10s
      retries: 3
      start_period: 120s
    ports:
      - "127.0.0.1:8080:8080"
      - "127.0.0.1:50000:50000"
    deploy:
      resources:
        limits:
          memory: 1g

volumes:
  jenkins_home:
```

**Key notes:**
- `start_period: 120s` — Jenkins is slow to start (Java, plugin loading)
- Docker socket mount enables Jenkins to run Docker builds
- Initial admin password: `docker exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword`
- Heavy resource usage — minimum 1GB RAM, 2GB recommended
- Consider Drone or Gitea Actions for lighter CI/CD needs

---
