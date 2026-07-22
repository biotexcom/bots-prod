#!/usr/bin/env bash
# Weekly UNATTENDED /process-retro run (SELFOPT design §15.8 interim automation).
# Fired by systemd timer (tooling/selfheal/systemd/selfheal-saturday.timer) every Saturday.
# Read-mostly: produces a proposals REPORT + accumulator bookkeeping; NEVER edits
# rules/skills/CLAUDE.md, NEVER commits. Applying proposals stays with the owner.
# Flags per official headless docs (code.claude.com/docs/en/headless, verified 2026-07-04):
# a /command inside the -p prompt string is expanded by Claude Code; --output-format json
# yields .result/.session_id/.total_cost_usd; --max-turns caps runaway loops (errors out).
set -euo pipefail

REPO=/root/clinic-bot
REPORT_DIR="$REPO/docs/development/retro-reports"
LOG_DIR="$REPO/others/retro"
DATE=$(date +%F)
REPORT="$REPORT_DIR/$DATE.md"
LOCK=/tmp/process-retro.lock

exec 9>"$LOCK"
flock -n 9 || { echo "process-retro already running"; exit 0; }

export HOME=/root
export PATH="/root/.local/bin:$PATH"
cd "$REPO"
mkdir -p "$REPORT_DIR" "$LOG_DIR"

# Pre-mine transcript stats OUTSIDE the sandbox (retro-P12): the headless session
# cannot read ~/.claude/projects itself, so this script mines the last-8-days
# transcripts here and hands the numbers over as a repo file the session CAN read.
STATS="$LOG_DIR/$DATE.stats.txt"
find /root/.claude/projects/-root-clinic-bot -maxdepth 1 -name '*.jsonl' -mtime -8 -print0 \
  | xargs -0 python3 "$REPO/others/retro_speed_mine.py" --stats > "$STATS" 2>&1 \
  || echo "miner failed — tokens: n/a" > "$STATS"

PROMPT="/process-retro UNATTENDED weekly run (no owner in the loop). Follow the command EXACTLY in its unattended mode:
1. The APPLY path is DISABLED — do NOT edit CLAUDE.md, .claude/rules/*, .claude/skills/*, .claude/commands/*, .claude/hooks/*; proposals go to the report ONLY.
2. Write the full ranked report to $REPORT — STRICTLY English, like every dev-cycle artifact. Top: a short owner summary (entry counts + one line per proposal), then the full proposals (dimension tag + exact file + before/after diff sketch + evidence + expected effect + how the next retro verifies it).
3. Still do the accumulator bookkeeping in docs/development/process-observations.md.
4. Inputs unavailable headless (e.g. claude-mem MCP) — skip them and note that in the report.
5. Do NOT run git commit or git push. Leave all files uncommitted for the owner's normal flow.
6. Pre-mined transcript stats for this window (token medians per stage + skill-run counts) are at $STATS — read that file for the step-8 token metric and the step-8b scoreboard; do NOT try to read ~/.claude/projects transcripts yourself (sandboxed).
ultrathink"

STATUS=ok
timeout 5400 claude -p "$PROMPT" \
  --output-format json \
  --max-turns 150 \
  --allowedTools "Skill" "Read" "Glob" "Grep" "Edit" "Write" "TodoWrite" \
    "Bash(git log:*)" "Bash(git diff:*)" "Bash(git show:*)" "Bash(git status:*)" \
    "Bash(ls:*)" "Bash(date:*)" \
  > "$LOG_DIR/$DATE.json" 2>"$LOG_DIR/$DATE.stderr" || STATUS=failed

SESSION_ID=$(jq -r '.session_id // "unknown"' "$LOG_DIR/$DATE.json" 2>/dev/null || echo unknown)
COST=$(jq -r '.total_cost_usd // "?"' "$LOG_DIR/$DATE.json" 2>/dev/null || echo "?")
jq -r '.result // empty' "$LOG_DIR/$DATE.json" > "$LOG_DIR/$DATE.result.txt" 2>/dev/null || true

if [[ "$STATUS" == "failed" && ! -s "$REPORT" ]]; then
  printf '# Process-retro %s — RUN FAILED\n\nsession_id: %s (resume: claude -p --resume %s)\nSee %s\n' \
    "$DATE" "$SESSION_ID" "$SESSION_ID" "$LOG_DIR/$DATE.stderr" > "$REPORT"
fi
# Run metadata footer — for the owner and for the next retro's self-grading.
printf '\n---\n_run: %s · session %s · cost $%s · %s_\n' "$STATUS" "$SESSION_ID" "$COST" "$DATE" >> "$REPORT"

# Telegram notify via the DEV bot — activates once RETRO_TG_CHAT_ID is set in .env.test.
BOT_TOKEN=$(grep -E '^BOT_TOKEN=' "$REPO/.env.test" | cut -d= -f2- || true)
CHAT_ID=$(grep -E '^RETRO_TG_CHAT_ID=' "$REPO/.env.test" | cut -d= -f2- || true)
if [[ -n "$BOT_TOKEN" && -n "$CHAT_ID" ]]; then
  SUMMARY=$(head -c 3000 "$REPORT" 2>/dev/null || echo "report missing")
  curl -s -o /dev/null --max-time 20 "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
    --data-urlencode "chat_id=${CHAT_ID}" \
    --data-urlencode "text=📋 Weekly process-retro (${STATUS}, \$${COST}): docs/development/retro-reports/${DATE}.md

${SUMMARY}" || true
fi

echo "process-retro ${STATUS}: ${REPORT} (session ${SESSION_ID}, \$${COST})"
