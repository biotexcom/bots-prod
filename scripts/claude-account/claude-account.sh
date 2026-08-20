#!/usr/bin/env bash
# claude-account.sh — manage which Claude Max subscription is active.
#
#   LAB (dev):  profiles stored in /root/.claude-accounts/ (one dir per
#               subscription; the roster lives in the `emails` file there).
#               `switch` swaps ONLY the credentials key; Claude Code history,
#               settings and memory are shared and untouched.
#   PROD:       pinned to uzbekistan on a long-lived setup-token. No switching.
#               This script only inspects prod (`prod-status`) or installs a
#               freshly issued token (`prod-set-token`). Prod has no script.
#
# Full step-by-step procedures (incl. browser-login relays): README.md next to
# this file. NEVER print token values. On any unexpected error: stop and show
# the output to the owner — do not improvise.
set -euo pipefail

ACCOUNTS_DIR=/root/.claude-accounts
CLAUDE_JSON=/root/.claude.json
CREDS=/root/.claude/.credentials.json
LAB_HOSTNAME=selfopt-lab
PROD_SSH=prod
PROD_VOLUME=/var/lib/docker/volumes/bots-prod_claude-auth/_data
PROD_CONTAINER=bots-prod-api-1
PROD_CLAUDE_BIN=/app/.venv/lib/python3.13/site-packages/claude_agent_sdk/_bundled/claude
PROD_EMAIL="uzbekistan@biotexcom.com"

# profile name -> account e-mail. The map lives OUTSIDE git, next to the stored
# profiles ($ACCOUNTS_DIR/emails, one "profile email" pair per line), so no
# account address is ever committed to the repo.
profile_email() {
  local email
  email=$(awk -v p="$1" '$1 == p {print $2; exit}' "$ACCOUNTS_DIR/emails" 2>/dev/null)
  if [[ -z "$email" ]]; then
    echo "ERROR: unknown profile '$1' or missing $ACCOUNTS_DIR/emails (profiles = first column of that file)" >&2
    exit 1
  fi
  echo "$email"
}

require_lab() {
  if [[ "$(hostname)" != "$LAB_HOSTNAME" ]]; then
    echo "ERROR: this command runs ONLY on the LAB machine ($LAB_HOSTNAME). Refusing." >&2
    exit 1
  fi
}

active_profile() { cat "$ACCOUNTS_DIR/active" 2>/dev/null || echo "unknown"; }

creds_expiry() { # $1 = credentials.json path
  jq -r '.claudeAiOauth.expiresAt / 1000 | todate' "$1" 2>/dev/null || echo "unreadable"
}

dev_bot_running() { pgrep -f "uvicorn main:create_app" >/dev/null 2>&1; }

bot_restart_hint() {
  if dev_bot_running; then
    echo "NOTE: the dev bot is RUNNING. Restart it now — until restarted, its"
    echo "      Claude calls may keep billing the previous account."
  fi
}

cmd_status() {
  require_lab
  local active email tier expiry ui_email
  active=$(active_profile)
  # Authoritative identity = the active profile's stored account block.
  # (~/.claude.json is rewritten by running sessions and can lag behind.)
  email=$(jq -r '.emailAddress // "unknown"' "$ACCOUNTS_DIR/$active/account.json" 2>/dev/null || echo unknown)
  tier=$(jq -r '.organizationRateLimitTier // "unknown"' "$ACCOUNTS_DIR/$active/account.json" 2>/dev/null || echo unknown)
  expiry=$(creds_expiry "$CREDS")
  echo "Active profile : $active"
  echo "Account        : $email ($tier)"
  echo "Access token   : expires $expiry (auto-refreshed by the CLI — short expiry is normal)"
  ui_email=$(jq -r '.oauthAccount.emailAddress // "unknown"' "$CLAUDE_JSON")
  if [[ "$ui_email" != "$email" ]]; then
    echo "Note           : Claude Code UI still shows '$ui_email' — cosmetic lag, it"
    echo "                 converges on its own once sessions restart. Billing follows"
    echo "                 the key, i.e. the active profile above."
  fi
  echo "Dev bot        : $(dev_bot_running && echo running || echo not running)"
  echo
  echo "Stored profiles:"
  local p
  for p in $(awk 'NF {print $1}' "$ACCOUNTS_DIR/emails" 2>/dev/null); do
    if [[ -f "$ACCOUNTS_DIR/$p/credentials.json" ]]; then
      echo "  $p: key stored (access token expires $(creds_expiry "$ACCOUNTS_DIR/$p/credentials.json"))"
    else
      echo "  $p: NO KEY — needs first-time login (README, section 'First-time login')"
    fi
  done
}

cmd_switch() {
  require_lab
  local target="$1" active
  profile_email "$target" >/dev/null   # validates name
  active=$(active_profile)
  if [[ "$target" == "$active" ]]; then
    echo "Profile '$target' is already active. Nothing to do."
    exit 0
  fi
  if [[ ! -f "$ACCOUNTS_DIR/$target/credentials.json" ]]; then
    echo "ERROR: profile '$target' has no stored key. Nothing was changed." >&2
    echo "Do the first-time login for it — README, section 'First-time login'." >&2
    exit 1
  fi
  # 1. Save the current key back into the outgoing profile. The CLI rotates
  #    refresh tokens on every renewal, so the live file is always the newest
  #    copy — skipping this step would leave a dead key in the profile.
  if [[ -f "$CREDS" && "$active" != "unknown" ]]; then
    cp "$CREDS" "$ACCOUNTS_DIR/$active/credentials.json.bak"
    cp "$CREDS" "$ACCOUNTS_DIR/$active/credentials.json"
    chmod 600 "$ACCOUNTS_DIR/$active"/credentials.json*
  fi
  # 2. Install the target key.
  cp "$ACCOUNTS_DIR/$target/credentials.json" "$CREDS"
  chmod 600 "$CREDS"
  # 3. Patch the account block in ~/.claude.json so /status shows the right
  #    e-mail (cosmetic; auth itself is only the credentials file). Atomic mv.
  if [[ -f "$ACCOUNTS_DIR/$target/account.json" ]]; then
    local tmp
    tmp=$(mktemp)
    jq --slurpfile acc "$ACCOUNTS_DIR/$target/account.json" \
       '.oauthAccount = $acc[0]' "$CLAUDE_JSON" > "$tmp" && mv "$tmp" "$CLAUDE_JSON"
  fi
  echo "$target" > "$ACCOUNTS_DIR/active"
  echo "Switched: $active -> $target ($(profile_email "$target"))"
  bot_restart_hint
}

cmd_save() {
  # Store the CURRENT live key into the NAMED profile. Use ONLY right after a
  # deliberate manual /login in the main config (not after `switch` — switch
  # already keeps the store in sync). The explicit profile name + e-mail check
  # prevent writing one account's key into the other profile.
  require_lab
  local target="$1" email expected
  expected=$(profile_email "$target")
  email=$(jq -r '.oauthAccount.emailAddress // "unknown"' "$CLAUDE_JSON")
  if [[ "$email" != "$expected" ]]; then
    echo "ERROR: refusing to save. ~/.claude.json says the logged-in account is" >&2
    echo "'$email' but profile '$target' expects '$expected'." >&2
    echo "If you did NOT just run /login manually, there is nothing to save —" >&2
    echo "the store is already in sync. Stop and show the owner this output." >&2
    exit 1
  fi
  cp "$CREDS" "$ACCOUNTS_DIR/$target/credentials.json"
  jq '.oauthAccount' "$CLAUDE_JSON" > "$ACCOUNTS_DIR/$target/account.json"
  chmod 600 "$ACCOUNTS_DIR/$target"/*.json
  echo "$target" > "$ACCOUNTS_DIR/active"
  echo "Saved live key into profile '$target' ($email). Active profile: $target."
}

cmd_import_login() {
  # Import a login made in a throwaway CLAUDE_CONFIG_DIR (README relay flow).
  # $1 = throwaway config dir, $2 = profile name.
  require_lab
  local dir="$1" target="$2" email expected
  expected=$(profile_email "$target")
  if [[ ! -f "$dir/.credentials.json" ]]; then
    echo "ERROR: $dir/.credentials.json not found — login did not complete." >&2
    exit 1
  fi
  email=$(jq -r '.oauthAccount.emailAddress // "unknown"' "$dir/.claude.json" 2>/dev/null)
  if [[ "$email" != "$expected" ]]; then
    echo "ERROR: throwaway login belongs to '$email', expected '$expected'." >&2
    echo "Wrong browser account was used. Delete $dir and redo the login." >&2
    exit 1
  fi
  cp "$dir/.credentials.json" "$ACCOUNTS_DIR/$target/credentials.json"
  jq '.oauthAccount' "$dir/.claude.json" > "$ACCOUNTS_DIR/$target/account.json"
  chmod 600 "$ACCOUNTS_DIR/$target"/*.json
  echo "Imported key for profile '$target' ($email). You can now: $0 switch $target"
}

cmd_verify() {
  # Live 1-token ping with the ACTIVE key. Proves the key actually works.
  require_lab
  echo "Pinging the API with the active key (may take ~10s)..."
  local out
  if out=$(timeout 90 claude -p "Reply with exactly: OK" 2>&1); then
    echo "OK — active key works. Model replied: $out"
  else
    echo "FAILED — active key did not work. Output:"; echo "$out"; exit 1
  fi
}

cmd_prod_status() {
  require_lab
  echo "Prod token (via ssh $PROD_SSH):"
  ssh -o ConnectTimeout=10 "$PROD_SSH" "
    if sudo test -f $PROD_VOLUME/passport.json; then
      sudo jq -r '\"  Account : \" + .account_email + \"\\n  Issued  : \" + .issued_at' $PROD_VOLUME/passport.json
    else
      echo '  Account : UNKNOWN — no passport.json (token predates this tool). Re-issue to fix (README).'
    fi
    echo \"  Expires : \$(sudo jq -r '.claudeAiOauth.expiresAt / 1000 | todate' $PROD_VOLUME/.credentials.json)\"
    echo \"  Type    : \$(sudo jq -r '.claudeAiOauth.accessToken[0:12]' $PROD_VOLUME/.credentials.json | grep -q oat && echo 'long-lived setup-token (no auto-rotation)' || echo 'OAuth session token')\"
  " 2>&1 | grep -v "^\*\*"
}

cmd_prod_set_token() {
  # Install a freshly issued setup-token on prod. Token is read from a hidden
  # prompt (never echoed, never in shell history). Prod is PINNED to uzbekistan.
  require_lab
  local token expires_ms stamp tmp
  echo "Prod is pinned to: $PROD_EMAIL"
  if [[ -n "${1:-}" ]]; then
    # --from-file mode: extract the token from a setup-token output file so it
    # never travels through a chat, clipboard or command line.
    token=$(grep -oE 'sk-ant-oat01-[A-Za-z0-9_-]+' "$1" | head -1 || true)
    [[ -n "$token" ]] || { echo "ERROR: no sk-ant-oat01 token found in $1" >&2; exit 1; }
  else
    read -rsp "Paste the sk-ant-oat01-... token and press Enter (input hidden): " token
    echo
  fi
  if [[ "$token" != sk-ant-oat01-* ]]; then
    echo "ERROR: that does not look like a setup-token (must start with sk-ant-oat01-)." >&2
    exit 1
  fi
  expires_ms=$(( ($(date +%s) + 364 * 86400) * 1000 ))
  stamp=$(date -u +%F)
  tmp=$(mktemp); chmod 600 "$tmp"
  jq -n --arg t "$token" --argjson e "$expires_ms" \
    '{claudeAiOauth: {accessToken: $t, refreshToken: "", expiresAt: $e, scopes: ["user:inference"], subscriptionType: "max"}}' > "$tmp"
  ssh -o ConnectTimeout=10 "$PROD_SSH" "
    sudo cp $PROD_VOLUME/.credentials.json $PROD_VOLUME/.credentials.json.bak-$stamp 2>/dev/null || true
    sudo tee $PROD_VOLUME/.credentials.json >/dev/null
    sudo chown 1001:1001 $PROD_VOLUME/.credentials.json
    sudo chmod 600 $PROD_VOLUME/.credentials.json
    echo '{\"account_email\": \"$PROD_EMAIL\", \"issued_at\": \"$(date -u +%FT%TZ)\", \"issued_via\": \"claude-account.sh prod-set-token\"}' | sudo tee $PROD_VOLUME/passport.json >/dev/null
    sudo chown 1001:1001 $PROD_VOLUME/passport.json && sudo chmod 600 $PROD_VOLUME/passport.json
  " < "$tmp" > /dev/null 2>&1 || { rm -f "$tmp"; echo "ERROR: ssh install failed." >&2; exit 1; }
  rm -f "$tmp"
  echo "Token installed on prod. Verifying with a live in-container call (may take ~30s)..."
  local out
  if out=$(ssh -o ConnectTimeout=10 "$PROD_SSH" \
      "sudo docker exec -u 1001 $PROD_CONTAINER timeout 120 $PROD_CLAUDE_BIN -p 'Reply with exactly: OK' --model opus" 2>&1 | grep -v "^\*\*"); then
    echo "OK — prod answers with the new token: $out"
  else
    echo "FAILED — prod live call did not succeed. Backup of the previous token:"
    echo "  $PROD_VOLUME/.credentials.json.bak-$stamp  (restore it and show the owner this output)"
    echo "$out"
    exit 1
  fi
}

case "${1:-help}" in
  status)         cmd_status ;;
  switch)         cmd_switch "${2:?usage: $0 switch <profile>}" ;;
  save)           cmd_save "${2:?usage: $0 save <profile> (only after a manual /login)}" ;;
  import-login)   cmd_import_login "${2:?config dir}" "${3:?profile}" ;;
  verify)         cmd_verify ;;
  prod-status)    cmd_prod_status ;;
  prod-set-token) cmd_prod_set_token "${2:-}" ;;
  *)
    cat <<'EOF'
Usage: claude-account.sh <command>

Dev (LAB) commands:
  status                    Who is active, key expiry, stored profiles, bot state
  switch <profile>          Swap the active subscription key (history/settings untouched)
  save <profile>            Store the live key into that profile (only after manual /login)
  import-login <dir> <p>    Import a throwaway-config login into profile <p>
  verify                    Live 1-token ping with the active key

Prod commands (run FROM LAB; prod itself has no tooling):
  prod-status               Which account+expiry the prod token has
  prod-set-token            Install a freshly issued setup-token on prod (uzbekistan only)

Step-by-step procedures (browser-login relays, troubleshooting): README.md
EOF
    ;;
esac
