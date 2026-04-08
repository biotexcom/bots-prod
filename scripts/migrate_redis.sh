#!/usr/bin/env bash
# ===========================================
# One-time migration: Upstash Redis → local Docker Redis
# ===========================================
# Usage (from /opt/bots-prod):
#   SOURCE_REDIS_URL="rediss://default:PASSWORD@HOST:PORT" ./scripts/migrate_redis.sh
set -euo pipefail

if [ -z "${SOURCE_REDIS_URL:-}" ]; then
    echo "ERROR: SOURCE_REDIS_URL environment variable is required" >&2
    echo "  Set it to the Upstash Redis connection string" >&2
    exit 1
fi

COMPOSE_DIR="${COMPOSE_DIR:-/opt/bots-prod}"
TARGET_CMD="docker compose -f ${COMPOSE_DIR}/compose.yaml exec -T redis redis-cli"

echo "Source: ${SOURCE_REDIS_URL:0:40}..."
echo "Target: local Docker Redis"
echo ""

# Install redis-tools for redis-cli with TLS support (needed for Upstash rediss://)
# On the server, we'll use a Python one-liner inside the Docker container instead

echo "=== Running migration inside Docker container ==="

docker compose -f "${COMPOSE_DIR}/compose.yaml" run --rm \
    -e SOURCE_REDIS_URL="$SOURCE_REDIS_URL" \
    api python -c "
import asyncio
import os
from redis.asyncio import Redis

async def main():
    source_url = os.environ['SOURCE_REDIS_URL']
    target_url = 'redis://redis:6379/0'

    source = Redis.from_url(source_url, decode_responses=False)
    target = Redis.from_url(target_url, decode_responses=False)

    await source.ping()
    print('Source: connected')
    await target.ping()
    print('Target: connected')
    print()

    migrated = 0
    skipped = 0

    async for key in source.scan_iter(match='*', count=100):
        key_type = await source.type(key)
        key_type_str = key_type.decode() if isinstance(key_type, bytes) else key_type
        ttl = await source.ttl(key)

        if key_type_str == 'string':
            value = await source.get(key)
            if value is not None:
                await target.set(key, value)
        elif key_type_str == 'hash':
            data = await source.hgetall(key)
            if data:
                await target.hset(key, mapping=data)
        elif key_type_str == 'list':
            values = await source.lrange(key, 0, -1)
            if values:
                await target.delete(key)
                await target.rpush(key, *values)
        elif key_type_str == 'set':
            members = await source.smembers(key)
            if members:
                await target.delete(key)
                await target.sadd(key, *members)
        else:
            key_str = key.decode() if isinstance(key, bytes) else key
            print(f'  SKIP unknown type {key_type_str!r} for key: {key_str}')
            skipped += 1
            continue

        if ttl > 0:
            await target.expire(key, ttl)
        migrated += 1

    print(f'Done: {migrated} keys migrated, {skipped} skipped')
    print()

    # Key breakdown
    print('Key scan by prefix:')
    prefixes = {}
    async for key in target.scan_iter(match='*', count=100):
        key_str = key.decode() if isinstance(key, bytes) else key
        prefix = key_str.split(':')[0] if ':' in key_str else key_str
        prefixes[prefix] = prefixes.get(prefix, 0) + 1
    for prefix, count in sorted(prefixes.items()):
        print(f'  {prefix}:* — {count} keys')

    await source.aclose()
    await target.aclose()

asyncio.run(main())
"

echo ""
echo "Redis migration PASSED"
