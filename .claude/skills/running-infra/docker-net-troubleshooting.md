# Network troubleshooting and the compose network reference

## Contents

- [Network Troubleshooting](#network-troubleshooting)
- [Compose Network Configuration Reference](#compose-network-configuration-reference)

## Network Troubleshooting

### docker network inspect

```bash
# List all networks
docker network ls

# Inspect network details (subnet, gateway, connected containers)
docker network inspect my-app_default

# See which networks a container is on
docker inspect --format='{{json .NetworkSettings.Networks}}' my-container
```

### nicolaka/netshoot

Swiss army knife for network debugging. Contains: curl, dig, nslookup, tcpdump, iperf3, nmap, netcat, traceroute, mtr, ip, ss, strace, and 40+ more tools.

```bash
# Attach to a running container's network namespace
docker run -it --net container:my-app nicolaka/netshoot

# Run on a specific Docker network
docker run -it --network my-app_default nicolaka/netshoot

# One-shot DNS test
docker run --rm --network my-app_default nicolaka/netshoot dig api

# TCP connectivity test
docker run --rm --network my-app_default nicolaka/netshoot \
  curl -sf http://api:8080/health
```

### Common debugging commands inside netshoot

```bash
# DNS resolution
dig api                        # Full DNS query
nslookup db                    # Simple lookup
drill api @127.0.0.11          # Query Docker's embedded DNS directly

# Connectivity
ping db                        # ICMP test
curl -v http://api:8080/health # HTTP test with verbose output
nc -zv db 5432                 # TCP port check (is port open?)

# Traffic analysis
tcpdump -i eth0 port 5432      # Capture Postgres traffic
tcpdump -i eth0 -A port 80     # Capture HTTP traffic in ASCII

# Network configuration
ip addr show                   # Container's IP addresses
ip route show                  # Routing table
ss -tlnp                       # Listening TCP ports

# Performance
iperf3 -c api -p 5201          # Bandwidth test between containers
mtr db                         # Traceroute with packet loss stats
```

### Common issues and solutions

| Symptom | Cause | Fix |
|---------|-------|-----|
| Container name doesn't resolve | Default bridge network | Switch to custom bridge |
| Can't reach container from host | App binds to `127.0.0.1` inside container | Bind to `0.0.0.0` inside container |
| Port already in use | Another container/process on same port | Change host port or stop conflicting service |
| Containers on different networks can't communicate | Network isolation (by design) | Add shared network or join both to same network |
| `internal: true` network can't reach internet | Internal networks have no gateway | Expected behavior — use for backend isolation |
| Slow DNS resolution | Docker DNS timeout | Check `dns:` config in compose, add external DNS servers |

### Inspecting Docker's iptables rules

```bash
# See Docker's NAT rules (port mapping)
sudo iptables -t nat -L DOCKER -n

# See Docker's filter rules (inter-container)
sudo iptables -L DOCKER -n

# Watch real-time connection tracking
sudo conntrack -E
```

## Compose Network Configuration Reference

### Full network options

```yaml
networks:
  frontend:
    driver: bridge
    driver_opts:
      com.docker.network.bridge.name: br-frontend
    ipam:
      driver: default
      config:
        - subnet: 172.28.0.0/16
          ip_range: 172.28.5.0/24
          gateway: 172.28.5.254

  backend:
    driver: bridge
    internal: true            # No external access
    enable_ipv6: true
    labels:
      com.example.description: "Backend network"

  existing:
    external: true            # Must already exist
    name: shared-network      # Actual network name
```

### Service network configuration

```yaml
services:
  api:
    networks:
      frontend:
        aliases:
          - api-v2
          - backend-api
        ipv4_address: 172.28.5.10
      backend:
        priority: 1000        # Higher = resolved first for default route
    dns:
      - 8.8.8.8
      - 8.8.4.4
    dns_search:
      - example.com
    extra_hosts:
      - "host.docker.internal:host-gateway"  # Access host from container
```

### Accessing host from container

```yaml
services:
  app:
    extra_hosts:
      - "host.docker.internal:host-gateway"
    # Inside container: curl http://host.docker.internal:3000
```

On Docker Desktop (macOS/Windows), `host.docker.internal` works by default. On Linux, use `host-gateway` to auto-resolve to the host's IP.
