# Claude subscription switching — LAB & prod

There are exactly TWO Claude Max (20x) subscriptions:

| Profile | Account e-mail | Where it is used |
|---|---|---|
| `trainee` | <see /root/.claude-accounts/emails> | LAB (dev) only, on demand |
| `uzbekistan` | uzbekistan@biotexcom.com | LAB (dev) on demand · **prod, permanently** |

**Prod is PINNED to uzbekistan.** It runs on a long-lived setup-token inside a
Docker volume. There is no switching on prod, no script on prod, and the trainee
account must never appear there. All tooling lives on LAB; prod is managed from
LAB over ssh.

On LAB, switching changes **only the credentials key**. Claude Code history,
settings, projects and memory are shared between profiles and are not touched.
After a switch, everything on LAB — the interactive terminal AND the dev bot's
own Claude calls (normalizer, lab) — bills to the newly active account.

## Contract for the executing model (READ FIRST)

1. Follow the numbered steps exactly. Do not improvise, do not "fix" things.
2. NEVER print, log or commit token values (`sk-ant-...`, `accessToken`, ...).
3. If any step fails or output does not match the expectation written next to
   it: **STOP** and show the owner the exact output. Do not retry creatively.
4. Everything below runs on LAB (`selfopt-lab`). The script itself refuses to
   run elsewhere.

Script: `bash scripts/claude-account/claude-account.sh <command>`
(from the repo root `/root/clinic-bot`). Key store: `/root/.claude-accounts/`
(outside git on purpose — never move it into the repo).

---

## 1. See who is active

```
bash scripts/claude-account/claude-account.sh status
```

Shows: active profile, account e-mail, key expiry, whether the dev bot is
running, and which profiles have stored keys. Short access-token expiry (hours)
is NORMAL — the CLI auto-refreshes it.

## 2. Switch the dev account

```
bash scripts/claude-account/claude-account.sh switch trainee      # or: uzbekistan
```

- Expected output: `Switched: <old> -> <new> (<e-mail>)`.
- If it says the profile has no stored key → do section 4 (first-time login).
- If the dev bot is running, the script reminds you to restart it (use the
  usual run command from `.claude/rules/dev-setup.md`). Until restarted, the
  bot may keep billing the previous account.
- Restart any running Claude Code terminal sessions too — a session started
  under the old account keeps using it until restarted.
- Optional proof the new key works: `... claude-account.sh verify`.

## 3. Check prod

```
bash scripts/claude-account/claude-account.sh prod-status
```

Expected: `Account: uzbekistan@biotexcom.com`, expiry ~1 year ahead, type
`long-lived setup-token`. If Account shows UNKNOWN, the token predates this
tool — re-issue it (section 5) to make prod state self-describing.

## 4. First-time login for a dev profile (or when its key is dead/expired)

Uses a THROWAWAY config dir so the current LAB session is never disturbed.
The owner must be logged in on claude.com **in the browser** under the SAME
account you are importing (step 4 tells them which one).

```
# 1. Fresh throwaway dir + login process in tmux
TMPCFG=/root/.claude-accounts/.tmp-login
rm -rf $TMPCFG && mkdir -p $TMPCFG && chmod 700 $TMPCFG
tmux kill-session -t claude-login 2>/dev/null || true
tmux new-session -d -s claude-login "CLAUDE_CONFIG_DIR=$TMPCFG claude /login"

# 2. See the screen (repeat after each keystroke you send)
sleep 5 && tmux capture-pane -pt claude-login
```

3. Drive the TUI with `tmux send-keys -t claude-login <keys>`:
   - Theme picker → press `Enter` (any theme, it is throwaway).
   - Login method → select **"Claude account with subscription"** → `Enter`.
   - A long `https://claude.ai/oauth/authorize?...` URL appears (browser
     cannot open on a headless server — that is expected).

4. Relay to the owner: send them the FULL URL and say (in Russian) which
   account to be logged into on claude.com in the browser before opening it
   (<see /root/.claude-accounts/emails> for `trainee`, uzbekistan@biotexcom.com for
   `uzbekistan`). The browser page will show a code — they paste it back.

```
# 5. Enter the code the owner returned
tmux send-keys -t claude-login "<CODE>" Enter
sleep 5 && tmux capture-pane -pt claude-login   # expect: logged in / success

# 6. Import into the profile store (validates the e-mail matches!)
bash scripts/claude-account/claude-account.sh import-login $TMPCFG trainee  # or uzbekistan

# 7. Clean up
tmux kill-session -t claude-login
rm -rf $TMPCFG
```

If `import-login` reports a wrong e-mail: the owner's browser was on the wrong
account. Clean up (step 7) and redo from step 1.

## 5. Re-issue the prod token (yearly, or whenever prod auth is in doubt)

Same relay idea, but with `claude setup-token` (produces a 1-year
`sk-ant-oat01-...` token) and the browser MUST be on **uzbekistan@biotexcom.com**.

```
# 1. Throwaway dir + setup-token in tmux
TMPCFG=/root/.claude-accounts/.tmp-setup
rm -rf $TMPCFG && mkdir -p $TMPCFG && chmod 700 $TMPCFG
tmux kill-session -t claude-setup 2>/dev/null || true
# IMPORTANT: tee the output to a file — setup-token prints the token and
# exits immediately, killing the tmux pane (and the token with it) otherwise.
tmux new-session -d -s claude-setup \
  "CLAUDE_CONFIG_DIR=$TMPCFG claude setup-token 2>&1 | tee $TMPCFG/out.txt; sleep 600"

# 2. Read the screen; a https://claude.com/.../oauth/authorize?... URL appears
sleep 5 && tmux capture-pane -pt claude-setup
```

3. Relay the URL to the owner. Tell them (in Russian): open it in a browser
   logged into **uzbekistan@biotexcom.com** on claude.com; paste back the code.

```
# 4. Enter the code
tmux send-keys -t claude-setup "<CODE>" Enter
sleep 8
# Confirm the token was captured WITHOUT printing it:
grep -c "sk-ant-oat01" $TMPCFG/out.txt   # expect: 1 (or more)
# The token is in $TMPCFG/out.txt. Do NOT cat the file into chat/logs.

# 5. Install on prod — reads the token straight from the output file (it never
#    passes through chat/clipboard), backs up the old one, sets ownership,
#    writes passport.json and runs a live in-container verification call:
bash scripts/claude-account/claude-account.sh prod-set-token $TMPCFG/out.txt
# (without the file argument it prompts for the token with hidden input)

# 6. Clean up (removes the token from the tmux scrollback too)
tmux kill-session -t claude-setup
rm -rf $TMPCFG

# 7. Confirm
bash scripts/claude-account/claude-account.sh prod-status
```

If the final verification FAILS, the script prints the backup file name — show
the owner; restoring is `sudo cp <backup> <volume>/.credentials.json` on prod
plus `chown 1001:1001` + `chmod 600`. Do not attempt anything else.

## 6. Parallel sessions on BOTH subscriptions (second config dir)

Purpose: run two LAB terminal sessions at the same time, one billing each
subscription — rate limits are per-account, so this doubles the headroom.
Built + live-verified 2026-07-25.

Mechanism: a PERSISTENT second config dir `/root/.claude-trainee/` holds the
`trainee` key; everything else (skills, plugins, projects/memory, commands,
settings, global CLAUDE.md) is symlinked to `/root/.claude/`, so both sessions
share one estate. The main dir keeps billing whatever profile is `active`
(normally `uzbekistan`), and the dev bot's own Claude calls bill the main dir.

```
# One-time creation (or re-creation after the dir is lost)
mkdir -p /root/.claude-trainee && cd /root/.claude-trainee
cp /root/.claude-accounts/trainee/credentials.json .credentials.json
chmod 600 .credentials.json
for item in skills plugins projects commands CLAUDE.md english-practice.md settings.json; do
  ln -sfn /root/.claude/$item $item
done
cp /root/.claude.json /root/.claude-trainee/.claude.json   # skips first-run onboarding

# Launch a session on trainee (any tmux window)
CLAUDE_CONFIG_DIR=/root/.claude-trainee claude

# Proof of who a dir bills (works for either dir; expect the matching e-mail)
curl -s https://api.anthropic.com/api/oauth/profile \
  -H "Authorization: Bearer $(jq -r .claudeAiOauth.accessToken /root/.claude-trainee/.credentials.json)" \
  -H "anthropic-beta: oauth-2025-04-20" | jq -r .account.email
```

`CLAUDE_CONFIG_DIR=/root/.claude-trainee` is a ONE-SHOT prefix for that single
launch command, NOT a persistent shell `export`. It is not inherited by any
later `claude` invocation in the same terminal. Exiting a trainee session
(`/exit`) and then restarting with a plain `claude` / `claude --resume`
(prefix omitted) silently lands back on the main dir's currently-`active`
profile (normally `uzbekistan`) — no warning, no error, just a different
account billing from then on. Live-hit 2026-07-25: an owner terminal exited a
trainee session and the next `--resume` silently continued on uzbekistan.
Always re-type the full prefix on every relaunch, or use a one-line shell
function/alias that does it for you.

Rules while this scheme is in use:
- **Never run two `claude` processes resumed on the SAME session ID at the
  same time** (e.g. one in the original window plus a second one launched via
  `CLAUDE_CONFIG_DIR=/root/.claude-trainee claude --resume <same-id>` to move
  that conversation onto trainee). Both processes append to the same session
  transcript file — with both alive, whichever one the owner happens to type
  into answers, the other goes stale but stays alive and un-aware, and if the
  owner flips between windows both sides answer independently and diverge.
  Live-hit 2026-07-25: exactly this happened, and the stale copy gave the
  owner an actively WRONG instruction (told them to kill the tmux window that
  was in fact the good, live one). The safe sequence is strictly ordered:
  fully exit the OLD process first (confirm the pid is gone), only THEN start
  the new one — never launch the replacement while the original is still up.
- **Do NOT run `switch trainee` on the main dir.** The LIVE trainee key now
  rotates inside `/root/.claude-trainee/`; the store copy in
  `/root/.claude-accounts/trainee/` goes stale after the first rotation, and
  installing it would activate a dead key (see Design notes: copies rotate
  each other's refresh tokens to death). The main dir stays on `uzbekistan`.
- **If the trainee dir's key dies** (401 from the proof call): redo section 4
  for `trainee` (login relay + `import-login`), then copy the fresh key into
  the dir: `cp /root/.claude-accounts/trainee/credentials.json
  /root/.claude-trainee/.credentials.json && chmod 600
  /root/.claude-trainee/.credentials.json`.
- **Retiring the scheme** (back to single-account switching): save the live
  key first — `cp /root/.claude-trainee/.credentials.json
  /root/.claude-accounts/trainee/credentials.json` — then remove
  `/root/.claude-trainee/`. Only after that is `switch trainee` safe again.
- `.credentials.json` and `.claude.json` in the second dir are COPIES on
  purpose, never symlinks (the CLI's atomic-rename refresh would replace a
  symlink; a shared `.claude.json` would mix account blocks).

## Troubleshooting

- **`switch` refused: no stored key** → section 4 for that profile.
- **Active key gives 401 / `verify` fails** → the OAuth session died (it can
  be revoked server-side). Redo section 4 for the ACTIVE profile, then
  `switch` to it again.
- **`status` notes the Claude Code UI shows a different e-mail** → cosmetic
  lag: running sessions rewrite `~/.claude.json` with the pre-switch account
  block. Billing follows the key (the active profile). It converges once
  sessions restart — do nothing.
- **Someone ran `/login` manually inside a session** (so the live key changed
  without `switch`) → sync the store with
  `... claude-account.sh save <profile-of-that-account>`. The script verifies
  the e-mail and refuses if it does not match.
- **Prod live call fails after `prod-set-token`** → restore the backup (the
  script printed its name) and show the owner all output.
- **Where subscription usage is visible** → claude.com → Settings → Usage,
  under the account that is/was active. The prod bot's spend appears on the
  uzbekistan account ("Agent SDK" line).

## Design notes (why it is built this way)

- Keys live OUTSIDE the repo (`/root/.claude-accounts/`) so tokens can never
  be committed. The repo holds only logic + this doc.
- `switch` copies files instead of symlinking: the CLI rewrites the
  credentials file on token refresh via atomic rename, which would silently
  replace a symlink.
- `switch` saves the live key BACK into the outgoing profile first — the CLI
  rotates refresh tokens, so the live file is always newer than the stored
  copy. Skipping save-back would eventually strand a profile with a dead key.
- Setup-tokens are anonymous (inference-only scope, no e-mail inside, profile
  API refuses them) — hence `passport.json` written next to the prod token at
  install time. Without it, "whose token is on prod?" is unanswerable (this
  actually happened on 2026-07-06).
- Dev profiles are separate OAuth logins (sessions), NOT copies of one
  session on two machines — copies rotate each other's refresh tokens to
  death (prod outage of 2026-07-04).
