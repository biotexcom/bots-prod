#!/usr/bin/env bash
# ===========================================
# Postgres Backup — daily pg_dump with 7-day rotation
# ===========================================
# Usage:  ./backup.sh
# Cron:   0 3 * * * /opt/bots-prod/backup/backup.sh >> /opt/bots-prod/backups/cron.log 2>&1
set -euo pipefail

COMPOSE_DIR="/opt/bots-prod"
BACKUP_DIR="${COMPOSE_DIR}/backups"
DAYS_TO_KEEP=7
DATE=$(date +%Y-%m-%d_%H%M%S)
BACKUP_FILE="${BACKUP_DIR}/call_bot_${DATE}.dump"

mkdir -p "$BACKUP_DIR"

# pg_dump custom format (compressed, supports parallel restore)
docker compose -f "${COMPOSE_DIR}/compose.yaml" exec -T postgres \
    pg_dump -U bots -d bots --schema=call_bot -Fc > "$BACKUP_FILE"

# Verify backup is non-empty (pg_dump returns 0 even on some errors)
if [ ! -s "$BACKUP_FILE" ]; then
    echo "$(date): ERROR — backup file is empty: $BACKUP_FILE" >&2
    rm -f "$BACKUP_FILE"
    exit 1
fi

# Validate dump is structurally intact (pipe into container)
if ! cat "$BACKUP_FILE" | docker compose -f "${COMPOSE_DIR}/compose.yaml" exec -T postgres \
    pg_restore --list /dev/stdin > /dev/null 2>&1; then
    echo "$(date): ERROR — backup file is corrupt: $BACKUP_FILE" >&2
    rm -f "$BACKUP_FILE"
    exit 1
fi

SIZE=$(du -h "$BACKUP_FILE" | cut -f1)
echo "$(date): backup created — ${BACKUP_FILE} (${SIZE})"

# Rotate: delete backups older than DAYS_TO_KEEP
DELETED=$(find "$BACKUP_DIR" -name "call_bot_*.dump" -type f -mtime +${DAYS_TO_KEEP} -delete -print | wc -l)
if [ "$DELETED" -gt 0 ]; then
    echo "$(date): rotated ${DELETED} old backup(s)"
fi
