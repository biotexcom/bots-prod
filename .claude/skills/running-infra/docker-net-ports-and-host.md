# Port mapping, host networking, macvlan and ipvlan

## Contents

- [Port Mapping](#port-mapping)
- [Host Networking](#host-networking)
- [Macvlan & IPvlan](#macvlan-ipvlan)

## Port Mapping

### Syntax variants

```yaml
ports:
  # HOST:CONTAINER
  - "8080:80"                  # Host 8080 -> Container 80 (all interfaces)
  - "127.0.0.1:8080:80"       # Localhost only
  - "192.168.1.10:8080:80"    # Specific interface
  - "8080:80/udp"             # UDP protocol
  - "8080-8090:80-90"         # Port range

  # CONTAINER only (random host port)
  - "80"                      # Docker assigns random host port

  # IPv6
  - "[::1]:8080:80"           # IPv6 localhost only
```

### `expose` vs `ports`

| Feature | `expose` | `ports` |
|---------|----------|---------|
| Host access | No | Yes |
| Container-to-container | Already works on shared network | Also works |
| Purpose | Documentation / metadata | Publish to host |
| Security | Safe — no host exposure | Must bind carefully |

```yaml
services:
  db:
    image: postgres:18
    expose:
      - "5432"         # Documents the port, no host mapping
    # Other containers on same network reach db:5432 regardless of expose

  api:
    image: myapp
    ports:
      - "127.0.0.1:8080:8080"   # Host can reach API
```

**Key insight:** On a shared Docker network, containers can access ANY port on other containers — `expose` and `ports` are irrelevant for container-to-container communication. `ports` only matters for host access.

### Security: binding to interfaces

```yaml
# DANGEROUS — accessible from entire network
ports:
  - "5432:5432"        # Equivalent to 0.0.0.0:5432:5432

# SAFE — localhost only
ports:
  - "127.0.0.1:5432:5432"

# PRODUCTION PATTERN
# Only reverse proxy binds publicly
services:
  caddy:
    ports:
      - "80:80"          # Public
      - "443:443"        # Public
  api:
    # No ports — only reachable via Caddy on shared network
  postgres:
    ports:
      - "127.0.0.1:5432:5432"   # Dev access only
```

### Application binding vs Docker port mapping

Docker port mapping and application binding are separate concepts:
- Docker maps `host:container` ports via iptables NAT
- The application inside the container must bind to `0.0.0.0` (not `127.0.0.1`) for Docker port mapping to work
- If the app binds to `127.0.0.1` inside the container, Docker's port mapping cannot reach it

```yaml
# CORRECT — app binds to 0.0.0.0 inside container
command: ["uvicorn", "app:main", "--host", "0.0.0.0", "--port", "8000"]
ports:
  - "127.0.0.1:8000:8000"   # Docker restricts host-side access
```

## Host Networking

### When to use

```yaml
services:
  app:
    image: myapp
    network_mode: host
```

**How it works:** Container shares the host's network namespace. No NAT, no bridge, no port mapping. Container binds directly to host ports.

**Performance:** Eliminates iptables NAT overhead. Throughput improvement measurable only at high packet rates (millions/sec). For most web applications, the difference is negligible.

**Trade-offs:**

| Aspect | Bridge | Host |
|--------|--------|------|
| Isolation | Full | None |
| Port conflicts | Impossible (mapping) | Possible (direct bind) |
| DNS between containers | Automatic | Must use localhost |
| Performance | NAT overhead (~negligible) | Zero overhead |
| `ports:` directive | Works | Ignored |
| Platform | All | Linux only |

**Good candidates for host networking:**
- Prometheus node-exporter (needs host network metrics)
- High-throughput message brokers (millions of msg/sec)
- Network monitoring / packet capture tools
- Performance benchmarking

**Avoid for:**
- Web applications, APIs (bridge is fine)
- Databases (need isolation)
- Multi-container apps (port conflicts)

## Macvlan & IPvlan

### Macvlan — containers with real network IPs

Each container gets its own MAC address and IP on the physical network. Appears as a separate physical device to the network.

```yaml
networks:
  macvlan_net:
    driver: macvlan
    driver_opts:
      parent: eth0
    ipam:
      config:
        - subnet: 192.168.1.0/24
          gateway: 192.168.1.1
          ip_range: 192.168.1.128/25  # Containers use .128-.255

services:
  legacy-app:
    image: legacy-app
    networks:
      macvlan_net:
        ipv4_address: 192.168.1.200
```

**Use cases:**
- Legacy applications requiring a unique IP on the LAN
- DHCP servers (need unique MAC)
- Network appliances that must appear as physical hosts
- IoT / home automation devices on the LAN

**Limitations:**
- Container cannot communicate with the host directly (need bridge for that)
- Some cloud providers block multiple MACs per interface
- More complex networking setup

### IPvlan — shared MAC, separate IPs

Like macvlan but all containers share the host's MAC address. Only IP addresses differ.

```yaml
networks:
  ipvlan_net:
    driver: ipvlan
    driver_opts:
      parent: eth0
      ipvlan_mode: l2
    ipam:
      config:
        - subnet: 192.168.1.0/24
```

**Use over macvlan when:**
- Network switch limits MAC addresses per port (port security)
- Running in environments that restrict MAC changes (some VMs, cloud)
- Don't need DHCP (DHCP requires unique MAC)

**Recommendation:** If your application works with bridge or overlay, prefer those. Macvlan/IPvlan are for specific network integration requirements.
