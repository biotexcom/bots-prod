# Dev Setup (Local Development)
## Prerequisites
- Python 3.13+, uv, Docker (for Postgres + Redis)
- A public HTTPS domain for the dev box (Telegram + Unitalk webhooks). The LAB/dev server uses `46-62-224-67.sslip.io` (sslip.io wildcard DNS → server IP → Caddy reverse-proxy → `localhost:8080`, auto Let's Encrypt). Set it via `DOMAIN` in `.env.test`. ngrok is gone.
- System locales (`ru_RU.UTF-8`, `uz_UZ.UTF-8`) are **no longer required** — the custom calendar renderer in `libs/telegram/calendar.py` uses hardcoded bilingual dictionaries.
## Running locally
1. Run: `ENV=test .venv/bin/uvicorn main:create_app --factory --port 8080 --reload` — bare `uvicorn` is not on PATH and exits 127; always invoke the venv's binary.
2. Caddy (already running on the server) reverse-proxies `https://{DOMAIN}` → `localhost:8080`.
3. On startup the bot registers its Telegram webhook at `https://{DOMAIN}/webhook/telegram`.
- Note: Postgres + Redis must be running. If not: `sudo systemctl start postgresql redis-server`
- Warning: the checked-in `.env.test` already sets `LAB__BOT_API_BASE_URL`, which makes the
  local Bot API server container (setup steps in the «Local Bot API server» section, further
  down this same file) REQUIRED at boot, not optional — with it down, startup dies in
  `setup_bot_info` with a `TelegramNetworkError` to `localhost:8081`. This is the authoritative
  statement of that requirement; the section below covers why the container exists and how to bring it up.
## Test database — dedicated per-worker Postgres container (always-on)
Tests run against a SEPARATE disposable Postgres in Docker — NOT the native systemd
Postgres (that one still serves `bots_dev` for the locally-run bot). The test container
is tuned for speed (data in tmpfs, durability off) and gives each xdist worker its own
database, so the suite uses all cores with zero cross-test races.

Bring it up ONCE — it then stays running across sessions and reboots:
    docker compose -f deployment/dev/compose.test.yaml up -d

Run tests as usual (nothing to start per run):
    pytest tests/...
It listens on :5433; `.env.test` points DATABASE_TEST_URL + DATABASE_TEST_ADMIN_URL there.

It is SAFE to leave running forever: separate port/process from the bot and the native
PG, ~a few hundred MB RAM, data auto-clears on restart (the template rebuilds in 1-2 s).
No per-run, per-session, or per-reboot action is needed — it bothers nobody.

Kill it for good (only if you want the RAM back):
    docker compose -f deployment/dev/compose.test.yaml down

If it is down, the suite skips the DB tests with a clear "bring up compose.test.yaml"
message (it never auto-starts Docker from pytest). There is no CI test job today; a future
CI test job would run pg-test as an explicit `docker run --tmpfs …` step (GitHub Actions
`services:` cannot cleanly tmpfs-mount).

Worker count: `-n auto` (= physical cores, 16 on LAB) is the committed default and the
fastest — full suite ~15 s vs the 32.5 s single-worker-group baseline. Light oversubscribe
(`-n 24`) measured ~3 s SLOWER (DB-bound tests contend on the pool), so keep `-n auto`.
## Local Bot API server — run it to exercise `apps/lab` file intake (dev)
<!-- harden: lab-one T21 §4.18 · guard `tests/apps/lab/services/test_lab_intake_video.py::test_a_big_file_on_a_cloud_session_is_refused_at_once` -->
Two separate facts, do not conflate them (they were once merged from two rule repairs):
- FUNCTIONALLY the container serves ONE thing — running `apps/lab`'s file intake with big files
  on your own box. Editing lab code and every other project need nothing from it.
- OPERATIONALLY, while your `.env.test` sets `LAB__BOT_API_BASE_URL`, the WHOLE app needs the
  container at boot — startup dies in `setup_bot_info` without it (the Warning bullet in
  «Running locally» above is the authoritative statement). To boot without the container,
  unset `LAB__BOT_API_BASE_URL` in your `.env.test` — then everything except big-file lab
  intake works on Telegram's cloud API.

On the cloud API a downloaded file's bytes stream through the bot and hit a size cap (the number
lives at `core.telegram.org/bots/api#getfile` — read it there). A УЗИ clip exceeds it, so the bot
answers «⚠️ Файл слишком большой для этого режима» and closes the file. That is the CORRECT
production answer for that transport (pinned by the guard test named in the marker above:
`test_a_big_file_on_a_cloud_session_is_refused_at_once`) — it just is not the path you meant to
exercise. With the container, downloads have no size limit and `getFile` returns an absolute
on-disk path, so the bytes never pass through the bot.

When boot succeeds, the transport the process ended up with is printed once:
`lab_transport_mode mode=local|cloud` (`cloud` is observable only with
`LAB__BOT_API_BASE_URL` unset — with it set, a missing container kills boot instead).

A `telegram-bot-api --local` container runs beside host uvicorn. The webhook is UNCHANGED
(`DOMAIN` → Caddy → uvicorn :8080).
- `.env.test`: `TELEGRAM_API_ID`/`TELEGRAM_API_HASH` (my.telegram.org),
  `LAB__BOT_API_BASE_URL=http://localhost:8081`, and set BOTH `TG_BOT_API_DIR` and
  `LAB__BOT_API_WORK_DIR` to the SAME absolute host path, `HOST_UID`/`HOST_GID` = your
  `id -u`/`id -g`. **Set both dir vars to the SAME path.** A mismatch stalls every intake permanently — the
  host has to open and unlink the exact path `getFile` returns, and a different path never
  resolves itself.
- One-time logOut (DEV token, NEVER prod): `curl ".../bot<DEV_TOKEN>/logOut"` — one-way for ~10 min.
- Up: `docker compose --env-file .env.test -f deployment/dev/compose.dev.yaml up -d`, then run uvicorn
  as usual. Teardown: same with `down`.
## Environment
- `.env` mirrors prod; `.env.test` for local dev (`ENV=test`).
- `.env.test` has `DEBUG=True`, local Postgres (`bots_dev`), local Redis (`localhost:6379/1`)
- `DOMAIN` in `.env.test` is the public host (e.g. `46-62-224-67.sslip.io`); the webhook URL is derived from it. No tunnel config.
## Webhook endpoints (all via the public domain → Caddy)
- Telegram: `https://{DOMAIN}/webhook/telegram`
- Unitalk: `https://{DOMAIN}/webhook/unitalk` (dev = the `CALL_END_TEST` Unitalk webhook)
- Mini App: `https://{DOMAIN}/webapp`
## Parallel sessions — one worktree each (MANDATORY, retro P1 2026-07-12)
- Two Claude sessions must NEVER share one working directory: a shared checkout has ONE git
  index, so one session's commit sweeps the other's staged files, and its dirty plan docs
  cross-trigger the plan gate (5 incidents in the 2026-07-11 retro window).
- HOOK-ENFORCED since 2026-07-20 (`checkout-claim-*` hooks + `lib-checkout-claim.sh`): the
  first session to WRITE claims the checkout (claim = `session-claim` in the checkout's git
  dir, PID-liveness + TTL); a write into a checkout freshly claimed by another live session
  is warned (advisory rollout) or blocked with a route to EnterWorktree (enforce mode —
  flip the default in `lib-checkout-claim.sh` on the owner's go). Read-only sessions never
  claim. Collisions journal to `.git/checkout-claim-log.txt` (the COMMON git dir — one log
  for the main checkout + all worktrees, survives worktree cleanup, never committed).
- A second parallel session runs via `claude --worktree <name>` — own directory AND own index
  under `.claude/worktrees/` (gitignored); commits/history stay shared, so nothing else changes.
- `.worktreeinclude` (repo root) auto-copies `.env.test` into every new worktree — gitignored
  files are not checked out otherwise, and without it the first test run fails on missing env.
- Worktrees with uncommitted changes survive session exit, and headless (`claude -p --worktree`)
  runs are never auto-cleaned: whenever `git worktree list` shows a stray entry, remove it —
  `git worktree remove <path>` (add `--force` if dirty), then `git worktree prune`.
- **Cycle stages never run in parallel with each other** — the active stage (Design / Plan /
  Execute / Post-work) owns the MAIN checkout on `master`. Worktrees are for AUXILIARY parallel
  sessions only (research, experiments, ad-hoc fixes).
- `settings.json` pins `worktree.baseRef = "head"` — worktrees branch from the local `master`
  tip. The default (`origin/HEAD`) points at `main` = PROD, ~950+ commits behind: an unpinned
  worktree session would silently work on month-old code (proven live 2026-07-12: a worktree
  agent saw `6478d6c4` of 2026-06-19).
- A worktree's `worktree-<name>` branch is a short-lived MECHANICAL exception to the no-branches
  rule: when its work is accepted, merge it into `master` locally (fast-forward preferred) and
  remove the worktree. Never push it.
