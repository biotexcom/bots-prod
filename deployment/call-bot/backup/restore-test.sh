#!/usr/bin/env bash
# ===========================================
# Restore Test — verify latest backup restores cleanly
# ===========================================
set -euo pipefail

COMPOSE_DIR="/opt/bots-prod"
BACKUP_DIR="${COMPOSE_DIR}/backups"
TEST_DB="bots_restore_test"

PG_CMD="docker compose -f ${COMPOSE_DIR}/compose.yaml exec -T postgres"

cleanup() {
    $PG_CMD psql -U bots -d bots -c "DROP DATABASE IF EXISTS ${TEST_DB};" 2>/dev/null || true
}
trap cleanup EXIT

LATEST=$(ls -t "${BACKUP_DIR}"/call_bot_*.dump 2>/dev/null | head -1)
if [ -z "$LATEST" ]; then
    echo "ERROR: No backup files found in ${BACKUP_DIR}" >&2
    exit 1
fi
echo "Restoring from: ${LATEST}"

# Create temp database
$PG_CMD createdb -U bots "$TEST_DB"

# Restore (pg_restore from stdin via pipe)
cat "$LATEST" | $PG_CMD pg_restore -U bots -d "$TEST_DB" --no-owner --no-acl

# Verify tables exist and show row counts
echo ""
echo "=== Row counts ==="
$PG_CMD psql -U bots -d "$TEST_DB" -t -c "
    SELECT 'contacts:       ' || count(*) FROM call_bot.contacts
    UNION ALL SELECT 'contact_phones:  ' || count(*) FROM call_bot.contact_phones
    UNION ALL SELECT 'contacts_trash:  ' || count(*) FROM call_bot.contacts_trash
    UNION ALL SELECT 'phones_trash:    ' || count(*) FROM call_bot.contact_phones_trash
    UNION ALL SELECT 'managers:        ' || count(*) FROM call_bot.managers;
"

# Cleanup handled by EXIT trap
echo ""
echo "Restore test PASSED"
