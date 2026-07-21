#!/usr/bin/env bash
# selfheal f1 — ONE-CLICK INSTALL of the prepared hook/rule batch.
# Run from the repo root, AFTER the owner's explicit go:
#   bash docs/development/selfheal-f1-batch/install.sh
# Idempotent: copies are overwrites, diffs are skipped when already applied, the
# CLAUDE.md splice is marker-anchored. Stops at the first failure (set -e).
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(git -C "$here" rev-parse --show-toplevel)"
cd "$root"
hooks="$root/.claude/hooks"

say() { printf '\n== %s\n' "$1"; }

say "0. authorization"
echo "This installer writes owner-governed paths (.claude/hooks, settings.json,"
echo ".claude/rules, CLAUDE.md, dev-hand-off skill). It must run only after the"
echo "owner's explicit go, with others/harden/marker.md in place."
if [ ! -f "$root/others/harden/marker.md" ]; then
  echo "WARNING: others/harden/marker.md is absent — the write-gate hook will"
  echo "block any Edit/Write into governed paths (this script uses cp/git apply,"
  echo "which the gate cannot see; the marker is the accountability record)." >&2
fi

say "1. new hooks"
for f in pre_compact_snapshot.sh session_start_compact_restore.sh \
         config-change-watchman.sh lib-config-sha.sh; do
  cp "$here/$f" "$hooks/$f"
  chmod +x "$hooks/$f"
  echo "installed $f"
done

say "2. session-start.sh replacement (numbers line)"
cp "$here/session-start.sh.new" "$hooks/session-start.sh"
chmod +x "$hooks/session-start.sh"
echo "installed session-start.sh"

say "3. patches (hooks, settings, dev-hand-off skill)"
for d in require-harden-marker.sh.diff dev-ledger-gate.sh.diff \
         settings.json.diff dev-hand-off-skill.diff; do
  if git apply --check "$here/$d" 2>/dev/null; then
    git apply "$here/$d"
    echo "applied  $d"
  elif git apply --reverse --check "$here/$d" 2>/dev/null; then
    echo "skipped  $d (already applied)"
  else
    echo "ERROR: $d does not apply and is not already applied — target drifted." >&2
    exit 1
  fi
done

say "4. governed rule texts"
cp "$here/selfheal.rule.md" "$root/.claude/rules/selfheal.md"
cp "$here/agent-models.rule.md" "$root/.claude/rules/agent-models.md"
echo "installed .claude/rules/{selfheal,agent-models}.md"

say "5. CLAUDE.md order block (marker-anchored, idempotent)"
python3 - "$root/CLAUDE.md" "$here/claude-md-order-block.md" <<'PY'
import sys
from pathlib import Path

target, block_file = (Path(a) for a in sys.argv[1:3])
block = block_file.read_text(encoding="utf-8").strip() + "\n"
text = target.read_text(encoding="utf-8")
heading = block.splitlines()[0]
if heading in text:
    print("skipped CLAUDE.md (block already present)")
    raise SystemExit(0)
anchor = "## Rules, skills & config are owner-governed"
if anchor not in text:
    raise SystemExit(f"anchor not found in {target}: {anchor}")
head, _, tail = text.partition(anchor)
target.write_text(head + block + "\n" + anchor + tail, encoding="utf-8")
print("spliced CLAUDE.md order block")
PY

say "6. regenerate the owner-approved config manifest"
bash "$hooks/lib-config-sha.sh" > "$root/.claude/approved-config.sha256"
echo "stamped $(cat "$root/.claude/approved-config.sha256")"

say "7. batteries + guards"
bash "$here/battery-compaction.sh"
bash "$here/battery-b.sh"
uv run pytest tests/test_selfheal_guards.py -q

say "DONE — go/no-go summary"
echo "hooks installed : pre_compact_snapshot, session_start_compact_restore,"
echo "                  config-change-watchman, lib-config-sha, session-start(new)"
echo "patched         : require-harden-marker (worktree exemption REMOVED),"
echo "                  dev-ledger-gate (self-review gate), settings.json,"
echo "                  dev-hand-off SKILL.md"
echo "texts           : .claude/rules/selfheal.md, agent-models.md, CLAUDE.md block"
echo "manifest        : .claude/approved-config.sha256 regenerated"
echo "next            : commit, then a FRESH session prints the selfheal numbers line"
