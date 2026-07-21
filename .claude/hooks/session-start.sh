#!/bin/bash
DATE=$(date +%Y-%m-%d)
echo "Today: $DATE"
# selfheal numbers line (D27.3): NUMBERS AND ENUM VALUES ONLY — never DB
# free-text (reason/evidence are injection channels). Silent when DB absent.
if command -v psql >/dev/null 2>&1; then
  LINE=$(psql -d selfheal -tA -F' ' 2>/dev/null -c "SELECT
    (SELECT value FROM state WHERE key='doors'),
    (SELECT count(*) FROM repairs WHERE status='open'),
    (SELECT count(*) FROM repairs WHERE status='fixed')")
  if [ -n "$LINE" ]; then
    set -- $LINE
    echo "selfheal: doors=${1:-?} open=${2:-0} unreviewed-fixed=${3:-0}"
  fi
fi
exit 0
