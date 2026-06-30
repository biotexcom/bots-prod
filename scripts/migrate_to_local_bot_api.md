# One-time migration: cloud → self-hosted local Bot API server (LAB2b)

> OWNER-GATED. Run ONLY at the prod deploy, AFTER post-work. NOT during Execute.
> A bot must logOut from the cloud server before it can use a local server; the
> SAME token then works ONLY through the local server (and cannot re-login to the
> cloud for 10 minutes). This is the price of admission for >20 MB УЗИ video
> downloads. The public HTTPS webhook is UNCHANGED.

## Prerequisites (owner)
- `API_ID` + `API_HASH` from https://my.telegram.org (account-level; only the owner).
- Instance resized 4 → 8 GB (design §3.10). Record in `reference_deploy_server`.

## Steps
1. Add to prod `.env`:
   - `TELEGRAM_API_ID=<id>`
   - `TELEGRAM_API_HASH=<hash>`
   - `LAB__BOT_API_BASE_URL=http://telegram-bot-api:8081`
2. logOut from the cloud server (so the token can use the local server):
   `curl -s "https://api.telegram.org/bot<TOKEN>/logOut"`  → `{"ok":true,...}`
   (After this, the cloud rejects the token for ~10 minutes.)
3. Pull + bring up the local server:
   `docker compose pull && docker compose up -d telegram-bot-api`
   Wait for `docker compose ps` → `telegram-bot-api` healthy.
   - If the container is unhealthy because the fresh `tg-bot-api-data` volume is
     root-owned and the `user: "1001:1001"` process cannot write it, either
     `chown -R 1001:1001` the volume once, OR fall back to the default image user
     plus `group_add: ["<bot-api gid>"]` on `api` (cross-uid Option A fallback,
     compose Task 14 §4). Confirm the app can later `unlink` a processed video.
   - **Better (bake it in):** build a small `telegram-bot-api` image that `chown`s
     `/var/lib/telegram-bot-api` to uid 1001 (or runs as 1001 with the dir
     pre-owned), so the volume is writable on first boot and this manual `chown`
     step is unnecessary.
4. Recreate `api` (now reads `LAB__BOT_API_BASE_URL`):
   `docker compose up -d api`
   The lifespan `set_webhook` re-registers the SAME public URL via the local server.
5. Verify: send a photo (still works) and a УЗИ video (now slotted) into a test
   arrived topic; check the Usage "Agent SDK" line.

## Rollback (if the local server misbehaves)
1. logOut from the local server:
   `curl -s "http://<host>:8081/bot<TOKEN>/logOut"`
2. Clear `LAB__BOT_API_BASE_URL` in `.env`, `docker compose up -d api`.
3. Wait out the 10-minute cloud lockout; the bot returns to the cloud session.
   Video intake reverts to the dev-only «needs the local server» reply.
