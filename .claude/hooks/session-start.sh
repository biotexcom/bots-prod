#!/bin/bash
DATE=$(date +%Y-%m-%d)
echo "Today: $DATE"
# selfheal numbers line (D27.3): NUMBERS AND ENUM VALUES ONLY — never DB
# free-text (reason/evidence are injection channels). Silent when DB absent.
if command -v psql >/dev/null 2>&1; then
  # doors is the only NULLABLE field of the tuple, and psql renders NULL with
  # whatever `\pset null` says (psqlrc IS sourced here) — a null display holding
  # the '|' separator would shift every later field and misparse the numbers
  # line. coalesce to a quoted literal so NULL never reaches the shell.
  LINE=$(psql -d selfheal -tA -F'|' 2>/dev/null -c "SELECT
    coalesce((SELECT value FROM state WHERE key='doors'), '?'),
    (SELECT count(*) FROM repairs WHERE status='open'),
    (SELECT count(*) FROM repairs WHERE status='fixed'
       AND meta->>'reported_at' IS NULL)")
  if [ -n "$LINE" ]; then
    IFS='|' read -r DOORS OPEN FIXED <<< "$LINE"
    # Second half of the same guard, at the parse site: `read` splits
    # positionally from the LEFT, so anything the doors field renders as that
    # is not a bare enum word — a multi-field null display, a psqlrc banner —
    # shifts OPEN/FIXED and prints free text where numbers belong. Each field
    # is accepted only in its own shape; anything else falls back to the
    # placeholder. Same numbers-only law the pending-run field follows below.
    [[ "$DOORS" =~ ^[a-z_]+$ ]] || DOORS=""
    [[ "$OPEN"  =~ ^[0-9]+$ ]] || OPEN=""
    [[ "$FIXED" =~ ^[0-9]+$ ]] || FIXED=""
    echo "selfheal: doors=${DOORS:-?} open=${OPEN:-0} unreported-fixed=${FIXED:-0}"
  fi
  # A run whose report nobody rendered NAGS at every session start until it is
  # shown (design §4.8). Numbers only, from one extra query.
  PENDING=$(psql -d selfheal -tA 2>/dev/null \
    -c "SELECT value FROM state WHERE key='report_pending_run'")
  # state.value is free TEXT with no schema shape guarantee; splicing it back
  # into psql -c would execute whatever it holds. Numeric or nothing.
  [[ "$PENDING" =~ ^[0-9]+$ ]] || PENDING=""
  if [ -n "$PENDING" ]; then
    NUMS=$(psql -d selfheal -tA -F'|' 2>/dev/null -c "SELECT
      (SELECT count(*) FROM repairs WHERE run_id=${PENDING} AND status='fixed'),
      (SELECT count(*) FROM repairs WHERE run_id=${PENDING} AND status='waiting'),
      (SELECT count(*) FROM repairs WHERE run_id=${PENDING} AND status='reverted'),
      (SELECT skipped FROM runs WHERE id=${PENDING})")
    IFS='|' read -r DONE FAILED REVERTED SKIPPED <<< "$NUMS"
    echo "selfheal: run ${PENDING} report pending — done ${DONE:-0} failed ${FAILED:-0} reverted ${REVERTED:-0} skipped ${SKIPPED:-0}"
  fi
fi
exit 0
