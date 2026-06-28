# DEV: run a local Telegram Bot API server (LAB2c, Variant A)

> Brings DEV to prod parity for file handling: one `telegram-bot-api --local`
> container runs BESIDE the host `uvicorn --reload`, so dev downloads >20 MB УЗИ
> videos and reads/deletes on-disk file paths exactly like prod. The Telegram
> webhook is UNCHANGED — it still arrives over the public HTTPS domain
> (`DOMAIN` in `.env.test` → sslip.io → Caddy → host uvicorn on :8080).
>
> A bot must `logOut` from the cloud server before it can use a local one; use
> the DEV bot token (`BOT_TOKEN` in `.env.test`), NEVER the prod token.

## 1. Prerequisites
- `TELEGRAM_API_ID` + `TELEGRAM_API_HASH` from https://my.telegram.org (owner,
  account-level). Put them in `.env.test`.
- An existing host dir for the shared work dir, e.g. `mkdir -p ~/tg-bot-api-files`.
  Set BOTH `TG_BOT_API_DIR` and `LAB__BOT_API_WORK_DIR` in `.env.test` to that
  SAME absolute path (the identical-path crux below).
- `HOST_UID` / `HOST_GID` = your `id -u` / `id -g` (so the host app can read AND
  unlink the files the container writes).
- `LAB__BOT_API_BASE_URL=http://localhost:8081` in `.env.test` (the host talks to
  the container's PUBLISHED port on localhost, not a Docker service name).

## 2. One-time DEV-bot logOut (cloud → local)
The DEV bot must leave the cloud Bot API before the local server accepts its token:
```
curl -s "https://api.telegram.org/bot<DEV_BOT_TOKEN>/logOut"   # expect {"ok":true}
```
One-way for that cloud session (the cloud rejects the token for ~10 min after).
The webhook keeps flowing via the public domain → Caddy → host uvicorn — unchanged.

## 3. Bring up
```
docker compose --env-file .env.test -f deployment/compose.dev.yaml up -d
docker compose -f deployment/compose.dev.yaml ps      # wait for healthy
```
Then run the app as usual (Postgres + Redis up first):
```
ENV=test uvicorn main:create_app --factory --port 8080 --reload
```
On startup the bot re-registers its webhook at `https://${DOMAIN}/webhook/telegram`
via the local server.

## 4. Verify path-sharing END TO END (the crux)
Drop a REAL УЗИ video into a lab topic, then confirm:
- the on-disk file appears under `${TG_BOT_API_DIR}/<token>/...` on the HOST at the
  SAME absolute path `getFile` returns (container path == host path);
- ffmpeg reads it (intake produces a montage, the slot fills);
- the file is gone after intake (fast-path `finally` unlink), and any orphan is
  swept by `lab-orphan-sweep` (every 30 min).
A path mismatch ⇒ host can't open the returned `file_path` ⇒ EVERY intake parks.
Do this with a real video before relying on dev video intake.

## 5. Fallback (if the image ignores `--dir`)
Drop the `command:` override in `deployment/compose.dev.yaml`, keep the image
default `/var/lib/telegram-bot-api`, set both `TG_BOT_API_DIR` and
`LAB__BOT_API_WORK_DIR` to `/var/lib/telegram-bot-api`, and `sudo chown -R
${HOST_UID}:${HOST_GID}` the host bind dir once so the host app can unlink.

## 6. Teardown
```
docker compose -f deployment/compose.dev.yaml down
```

## 7. Note
`logOut` is a one-time ops action (a direct cloud-API `curl`), NOT a bot handler —
no `tests/mock_server/` route is needed. No new production `bot.<method>` is
introduced; the `is_local` transport + `get_file`/`download` surface already
shipped in LAB2b.
