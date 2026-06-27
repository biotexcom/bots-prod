# LAB2b — video УЗИ intake (local Bot API + ffmpeg) — DESIGN

> Phase `medtrack/LAB2b`. Design step of the cycle (`superpowers:brainstorming`).
> Source design: `docs/plans/2026-06-18-lab-system-unified-design.md` §3.6 (Video) / §3.10 / §3.14 (cited `design §X`).
> Builds on LAB2 (`docs/lab/intake.md` + `docs/lab/system/intake.md`) — the photo/PDF intake pipeline this phase
> extends at ONE seam. Build spine: `docs/plans/2026-06-25-medtrack-conduit-reuse-plan.md` (cited `reuse §X`).
>
> **This doc drafts BOTH specs** (manager `docs/lab/intake.md` additions + system `docs/lab/system/intake.md`
> additions) and the events/strings it adds — finalized as the FINAL Execute task. Markdown style per `CLAUDE.md`
> (no blank lines between bullets).

## 0. Scope, the keystone constraint, and what LAB2b owns

LAB2 shipped photo/PDF intake (`read_file` vision → slot/freshness/dedup → typed snapshot → AI «collected» →
no-picker queue+retry). It refuses video with `send_photo_not_video()` and routes nothing. The intake pipeline
is ALREADY generic over `file_kind` (`QueueRow.file_kind: Literal["photo","document","video"]`); the poller,
`apply_to_snapshot`, `record`/`mark_collected` need NO change for video. **LAB2b edits exactly one seam** —
`lab/features/board/handlers.py::_extract_file` (today returns `None` for video) — plus the file-acquisition
+ frame-extraction layer that feeds it.

### 0.1 The keystone constraint (verified 2026-06-27)

УЗИ videos exceed the cloud Bot API's 20 MB download cap, so a **local `telegram-bot-api` server** is required.
Telegram's hard rule (confirmed at [tdlib/telegram-bot-api](https://tdlib.github.io/telegram-bot-api/) +
[core.telegram.org/bots/api](https://core.telegram.org/bots/api)): **a bot must `logOut` from the cloud server
before it can use a local server; after that the SAME token works ONLY through the local server** (and cannot
re-login to the cloud for 10 minutes). Consequences, decided with the owner:
- **«Cloud for updates + local only for file downloads» one token = impossible.** Either the whole bot moves to
  the local server, or no large-file download at all.
- **MTProto** (Pyrogram/Telethon download >20 MB with no local server) is **forbidden by project rule** (`CLAUDE.md`
  / design §3.12 «No MTProto anywhere» — medical data + passports).
- **A second download-only bot token = useless:** `file_id` is bot-scoped; another bot cannot `getFile` our file.
- **The local server does NOT grant group creation.** It is still the Bot API — same method surface, no user-level
  methods. The one-time manual group bootstrap (design §3.12: a human creates the supergroup, enables Topics, makes
  the bot admin) STAYS. The local server only removes the file-size limit + returns on-disk paths + allows HTTP
  webhooks. (The `tdlight` fork adds user methods but drags in MTProto — out of bounds.)

**Decision (owner-approved, Variant A):** migrate the ENTIRE bot's Telegram transport onto a self-hosted
`telegram-bot-api --local` container. The local server becomes critical infra for the whole bot (not just video):
a crash silences the bot until `restart`+healthcheck recovers it. This is the price of admission for video; it is
NOT a speed optimisation (general latency is unchanged — the local server still proxies to Telegram's DCs over the
same internet hop; the only real win is large files: no 20 MB cap + on-disk path so ffmpeg reads directly).

### 0.2 LAB2b owns (Tier A only)

| In scope (LAB2b) | Out of scope (future / other phase) |
|---|---|
| Whole-bot migration to local Bot API server (container + aiogram wiring + webhook) | Splitting lab onto a second bot |
| ffmpeg frame-extract (uniform `fps` + `mpdecimate`, ≤2576px) → ONE montage per video | Tier-B reading/measuring УЗИ findings (12–24 frames, crop, Doppler, CLAHE) |
| Vision verify «is this an ultrasound?» via `read_file` (the LAB2 reader, unchanged) | New vision brain / new surface |
| Route the video into the УЗИ sub-slot (panels already split, LAB2); new `⚠️ not-an-ultrasound` verdict | Changing the slotting authority / freshness rules |
| Infra: ffmpeg in image, local-server container, mem 2→4 GB, instance →8 GB, secrets, migration script | Instance resize itself (owner action) |
| Mock parity for video `getFile`/download; opt-in real-ffmpeg test; vision bank video case | — |
| Spec-pair + logging-events refresh (FINAL task) | — |

**DO NOT deploy `master`→`main` this phase** (treatment.md / analyses.md brains changed-but-unwired, reuse §8);
**AND** the prod `logOut` migration is a separate, owner-gated, deliberate step AFTER post-work (§5.4). LAB2b ships
to `master` only; nothing about transport changes in prod until the owner runs the migration.

## 1. Architecture — the video branch (rides the LAB2 pipeline)

**The seam.** `lab/features/board/handlers.py::_extract_file` today:
```
if message.photo:    return file_id, "photo"
if message.document: return file_id, "document"
return None  # video is LAB2b
```
LAB2b adds the video branch → `return message.video.file_id, "video"`. `on_premature_file` then fires the EXISTING
`_fire_and_forget_intake(...)` with `file_kind="video"`. The `send_photo_not_video()` refusal is removed. Everything
downstream (operator run, `record_analysis`, reply, header, queue) is reused; only file-acquisition + an
extraction step differ, isolated in `LabIntakeService.intake_file`'s video path.

**Per video (background, fire-and-forget — same supervisor as photo):**
1. `intake_file(file_kind="video")` posts the placeholder reply `⏳ Yuklanmoqda…` (video stage texts in §3).
2. **Acquire (no re-download):** `bot.get_file(file_id)` against the local server returns `file_path` = an absolute
   on-disk path inside the shared volume. The video bytes are NOT streamed through the app.
3. **Extract → montage:** `lab/services/video_frames.py::extract_montage(local_path) -> Path` runs ffmpeg off the
   event loop (`asyncio.create_subprocess_exec`, hard timeout) producing ONE contact-sheet image (§1.2).
4. **Verify + slot:** the operator runs with the montage path as INPUT; it calls `read_file` («is this an
   ultrasound? which region?») → `record_analysis`. The video's `file_id` (NOT the montage) is what
   `record_analysis` stores, so `📂 Топик` rebuild re-posts the video. From here it is the LAB2 path verbatim.
5. **Cleanup:** delete the montage (scratch) AND the local server's stored video file (`finally`, best-effort) so
   the shared volume does not bloat (the local server keeps files until deleted — §5.3).

**Why a montage, not N separate frame files (decided).** Tier-A only answers «is this an ultrasound?». A single
contact sheet of 6 frames is plenty to recognise the fan-shaped greyscale sweep + probe UI. The montage makes the
video «just an image» so the ENTIRE downstream pipeline (operator prompt, `read_file`, reply, header) is reused
UNCHANGED — and it is one vision read = the smallest draw on the $200/mo pool (the only reason to cap at all).
Multiple frame files would force the operator/reader prompt + brain to handle multi-image reads for no Tier-A gain.

### 1.1 Local Bot API server — container + aiogram wiring + webhook

- **Container** `telegram-bot-api` (image `aiogram/telegram-bot-api:latest`, purpose-built): env `TELEGRAM_API_ID`
  / `TELEGRAM_API_HASH` (from my.telegram.org) + `TELEGRAM_LOCAL=true`; exposes `8081`; on the `backend` network;
  `restart: unless-stopped`; healthcheck on `:8081`. A **shared named volume** `tg-bot-api-data:/var/lib/telegram-bot-api`
  mounted on BOTH `telegram-bot-api` and `api` at the same path, so the app reads the on-disk `file_path` directly.
- **aiogram wiring** (`libs/providers/infra.py::bot`): when `settings.lab.bot_api_base_url` is set, build the `Bot`
  with `AiohttpSession(api=TelegramAPIServer.from_base(base_url, is_local=True))`. `is_local=True` makes
  `bot.download` / `get_file` treat `file_path` as a local path (read from disk, no HTTP fetch). Empty base url →
  today's cloud session (dev default — video stays refused; §6). The 28 s session timeout is kept.
- **Webhook — KEEP unchanged (lowest risk).** With a local server the server itself POSTs updates to whatever
  webhook URL is set, so the EXISTING `https://{domain}/webhook/telegram` (Caddy, `secret_token`, `ip_address`
  pinning) keeps working verbatim — the local server POSTs to the same public URL the cloud did. NO `main.py`
  webhook change is required for LAB2b. (An internal `http://api:8080/webhook/telegram` over the backend network —
  the local server allows HTTP — is a possible LATER optimisation that drops the Caddy hairpin for updates; it is
  explicitly DEFERRED, not done here.) NOTE: `.claude/rules/main.md` documents the webhook flow but **must NOT be
  edited** (CLAUDE.md forbids touching `.claude/rules/*`); since the flow is unchanged, no mirror edit is needed.
- **Boot order note:** the local server must be healthy before `bot.set_webhook` (lifespan step 7) — add a
  `depends_on: telegram-bot-api: service_healthy` on `api`, and the `bot.delete_webhook` shutdown step is unchanged.

### 1.2 Frame pipeline — `lab/services/video_frames.py` (off-loop, isolated)

- **Sampling = UNIFORM `fps` + `mpdecimate`** (design §3.6: ultrasound is a continuous sweep — neighbouring frames
  are dupes; scene-detection is wrong). Long edge ≤ 2576 px (Opus native vision; above that you pay visual tokens
  for nothing). Tier-A: ~1024 px per frame, no denoise/CLAHE (speckle + probe UI HELP recognition).
- **One montage** via ffmpeg `tile` (e.g. `2x3`), encoded once to JPEG q2, long edge of the montage capped ≤ 2576 px.
  Roughly: `ffmpeg -i <in> -vf "fps=N/dur,mpdecimate,scale='min(1024,iw)':-2,tile=2x3" -frames:v 1 -q:v 2 <out>.jpg`
  (exact filtergraph tuned in Execute against a real clip; `N` = `FRAME_COUNT`).
- **`FRAME_COUNT = 6` (default constant)**, owner-tunable; the EXACT value is confirmed by probing real УЗИ videos
  on the acceptance test (no real clips in-repo at design time → evidence-set later, per the handoff). The probe
  script reports «N frames still let Opus answer ultrasound? reliably».
- **Off the loop:** `asyncio.create_subprocess_exec("ffmpeg", ...)` with `asyncio.timeout(FFMPEG_TIMEOUT_S)` (native
  async subprocess — preferred over `to_thread` for spawning a binary; non-zero exit / timeout → raise → the intake
  catch-all parks the file for retry, §4). No shell string (injection-safe arg list).
- **Pure-ish + tested:** the filtergraph builder (`build_ffmpeg_args(in, out, frames)`) is a pure function (unit
  tested); the subprocess run is integration-tested behind an opt-in `@pytest.mark.video` marker on a tiny committed
  clip (real ffmpeg).

### 1.3 Vision verify + slot routing + new verdict

- **Verify** reuses the LAB2 `read_file` → `DocumentReaderService` (Opus vision) UNCHANGED. The operator's INPUT
  prompt for a video says: «ultrasound video frames (a montage) at `<path>`. Read with read_file: is this an
  ultrasound, and which region? Then record_analysis with the VIDEO file_id». The document-reader returns
  `doc_type` (e.g. `ultrasound` vs other) + any on-screen region text.
- **Routing.** Is-an-ultrasound → the operator maps to the УЗИ sub-slot exactly as it slots a photo (panels.py УЗИ
  sub-slots already exist from LAB2: surrogate 5, donor 2). Region undetermined → operator judgment, same tolerance
  as photos; CODE still owns the verdict. NOT an ultrasound → new verdict (below).
- **New `FileVerdict.NOT_AN_ULTRASOUND`** (+ `analysis_rejected` event) → reply `⚠️ Bu UZI videosi emas`
  («это не видео УЗИ», design §3.7). `apply_slotting` gains a branch: `is_form` repurposed semantics for video is
  awkward — instead the operator passes `is_ultrasound: bool` for video files and CODE rejects with
  `NOT_AN_ULTRASOUND` when false (decided at Plan whether to thread a new field or map onto the existing `is_form`
  with a `kind` discriminator; the pure authority stays the single decision point).
- **Freshness for video.** УЗИ videos rarely carry a printed form date → `form_date=None` is normal. The existing
  rule «a missing date never replaces a dated fill» applies; a dateless first fill is ACCEPTED (not stale). No new
  freshness logic.

## 2. Data

- **`file_kind="video"`** already in `QueueRow.file_kind` (LAB2) — no migration, no enum change there.
- **`FileVerdict.NOT_AN_ULTRASOUND`** added (`lab/models/enums.py`); status-line + reply string added.
- **Stored `file_id` = the video's** (not the montage) — `📂 Топик` rebuild re-posts the video via the LAB1
  `passport_files`/file-ref mechanism (extended to re-post a video file ref in the slot, if rebuild covers slots).
- **No new table.** The `lab_intake_queue` row already carries `file_kind`; a parked video re-runs the same video
  branch on poller retry (re-acquire from the local server → re-extract → verify).

## 3. Signalling (video stage texts)

Per-file reply, edited through stages (video variant, design §3.7): `⏳ Video yuklanmoqda…` → `🔎 UZI tekshirilmoqda…`
→ result. Result = a fixed status line + the operator's UZ «what I saw» line, exactly like photo. New/!changed
strings (RU dev-reference; UZ authored in `templates.py`, VERBATIM into the spec «All strings» at finalize):
- Video uploading: `⏳ Загружаю видео…` / `⏳ Video yuklanmoqda…`
- УЗИ checking: `🔎 Проверяю УЗИ…` / `🔎 UZI tekshirilmoqda…`
- Accepted (video): reuses `🟢 Принято` / `🟢 Qabul qilindi` (model line «видео УЗИ» / «UZI video»)
- Not an ultrasound: `⚠️ Это не видео УЗИ` / `⚠️ Bu UZI videosi emas`
- REMOVED: `🎞 Видео пока не принимается…` / `🎞 Video hozircha qabul qilinmaydi…` (video now accepted).

Header (N/M board↔topic) is unchanged — a slotted video ticks the УЗИ sub-slot like any other fill.

## 4. Resilience — reconcile §3.10 (transport vs processing)

The §3.10 line «video infra down → queue» is split into TWO distinct failure classes:
- **Transport (the local server itself) down** = the WHOLE bot is silent (it is the only transport now). Not a
  queue case — recovery is `restart: unless-stopped` + healthcheck on the container; nothing the app can do. Called
  out explicitly in the system spec so nobody expects «video queued while the bot keeps talking».
- **Processing failure (get_file path / ffmpeg / vision)** with the transport UP → the EXISTING LAB2 resilience:
  the file is parked (`enqueue`, `file_queued` event, `⏳ Tanishishni kutmoqda`), the poller retries with the
  category intervals (transient ~60 s; `credit_limit` ~1 h), throttled error-topic, `dead` at the cap. The intake
  catch-all already guarantees «never lose the file, never freeze the reply». ffmpeg timeout / non-zero exit raises
  → caught → parked (transient).
- **Disk hygiene:** processed/failed video files on the shared volume are deleted best-effort in `finally` (subject
  to the cross-uid constraint, §5.2 — the deleter must share the gid or a bot-api-side sweep does it); a periodic
  safety sweep (extend the existing APScheduler lab sweep, or a TTL) clears orphans so a 2 GB-cap volume never fills.
  Sized at Plan (volume size + sweep age + who owns the delete).

## 5. Infra

### 5.1 Dockerfile (`deployment/Dockerfile`)
- `apt-get install -y --no-install-recommends ffmpeg` (added to the existing runtime-deps heredoc). Adds ffmpeg +
  its codecs (~tens of MB). No Node/npm (engine still uses the SDK-bundled CLI).

### 5.2 compose (`deployment/compose.yaml`)
- New service `telegram-bot-api` (image, `TELEGRAM_API_ID`/`HASH`/`TELEGRAM_LOCAL=true`, `:8081`, backend network,
  `restart: unless-stopped`, healthcheck, `tg-bot-api-data` volume, `read_only` where possible + tmpfs, mem limit).
- `api`: mount `tg-bot-api-data:/var/lib/telegram-bot-api`; `depends_on: telegram-bot-api: service_healthy`; raise
  `deploy.resources.limits.memory` 2048M→4096M (design §3.10); env adds `LAB__TG_API_ID`/`HASH`/`BOT_API_BASE_URL`.
  tmpfs `/tmp` (montage scratch, small) stays 64m (video lives on the shared volume, not /tmp).
- New named volume `tg-bot-api-data`.
- **Cross-uid ownership (must solve at Plan).** The `aiogram/telegram-bot-api` image writes files as **uid 101 /
  gid 101**, while `api` runs as **uid 1001**. The app can READ the video (files are world-readable) but **cannot
  DELETE** it (no write on a dir owned by 101) — so the `finally` cleanup (§4) needs a shared-group / group-writable
  volume (e.g. run `api` with a supplementary gid 101 + group-writable umask on the bot-api side, or override the
  bot-api service `user:` to 1001), OR delegate cleanup to a bot-api-side sweep. Pick one at Plan; without it the
  shared volume bloats. Reading the path for ffmpeg is unaffected.

### 5.3 `.env` / `.env.test`
- `LAB__TG_API_ID`, `LAB__TG_API_HASH` (owner, my.telegram.org), `LAB__BOT_API_BASE_URL` (e.g.
  `http://telegram-bot-api:8081`). Added to `LabBindingConfig` (env prefix `LAB__`). `.env.test` leaves
  `BOT_API_BASE_URL` empty → dev stays on cloud, video refused (§6).

### 5.4 Migration script + deploy note (owner-gated)
- `scripts/migrate_to_local_bot_api.md` (or a small script): the one-time `logOut`-from-cloud → bring up
  `telegram-bot-api` → re-`set_webhook` to the EXISTING public URL (unchanged, §1.1). Document the rollback (logOut from local + 10-min cloud
  lockout). This runs ONLY at the owner-triggered prod deploy, AFTER post-work — never during Execute. Instance
  resize 4→8 GB (design §3.10) is an owner action recorded in `reference_deploy_server` memory.

## 6. Dev / test — feature flag

`LAB__BOT_API_BASE_URL` empty (dev default) → `Bot` uses the cloud session and video cannot be downloaded. So the
video branch must refuse gracefully when the local server is absent: `_extract_file` still recognises the video, but
`intake_file`'s video path first checks `settings.lab.bot_api_base_url`; empty → reply a NEW dev-only «video needs the
local server» line and return (no crash, no queue). This is a DIFFERENT string from the LAB2 «video not accepted»
refusal (which is removed for prod). So dev without API_ID/HASH runs the whole bot normally; only video is inert.
Prod sets the base url → the video branch runs. This keeps the transport migration a prod-only, deliberate switch.

## 7. Mock parity, tests, budget

- **Mock parity** (`testing.md`): video `getFile` returning an on-disk `file_path` + the local-path read is a NEW
  Telegram surface the mock doesn't serve. Add a mock route (kind-aware `getFile` → a local path to a committed tiny
  clip) + a mock-feature test + `/mock-sync`.
- **Tests:** default suite mocks `extract_montage` (canned montage path) + the reader → the video branch is unit +
  handler + E2E tested with NO ffmpeg/Opus. One opt-in `@pytest.mark.video` test runs REAL ffmpeg on a committed
  ~1 s synthetic clip → asserts a montage image is produced (gated so CI without ffmpeg skips). The vision bank gets
  one opt-in `@pytest.mark.vision` video-montage case («is this an ultrasound?» → yes).
- **Budget:** Tier-A = 1 montage image (one Opus vision read, low visual-token count) + 1 Sonnet operator turn per
  video — modest. Check the Usage «Agent SDK» line after the probe loop AND after deploy (the shared $200/mo pool).

## 8. Spec drafts (finalized as the FINAL Execute task)

LAB2b UPDATES the existing pair (does NOT create a new file). Below = the diffs to draft now.

### 8.1 Manager `docs/lab/intake.md` (additions)
- §1 «When a file is read»: change the video row — a **video** IS now read: the bot pulls the УЗИ video, checks a few
  frames, and if it is an ultrasound files it into the УЗИ slot; if not, replies «⚠️ This is not an ultrasound video».
- §2 stages: add the video stage wording (`⏳ Uploading video…` → `🔎 Checking ultrasound…`).
- §3 status table: add `⚠️ Not an ultrasound video`; note `🟢 Accepted` also covers an accepted УЗИ video.
- §7 «reader busy» already covers the queue — add that a heavy video that can't be processed right now also waits and
  is filed automatically (same behaviour).
- «All strings (RU / UZ)»: add the two new video stage strings + the not-an-ultrasound line; REMOVE the
  «Video not accepted» pair (UZ VERBATIM from `templates.py` at finalize). ONE STRING = ONE TABLE; English prose +
  mock-ups; STRICT-RULE banner unchanged. Drift-lock suite already covers `lab`.

### 8.2 System `docs/lab/system/intake.md` (additions)
- §1 The seam: `_extract_file` now returns `(file_id,"video")`; the video branch in `intake_file` (get_file → local
  path → `extract_montage` → operator). §9 «video is LAB2b» note replaced by the shipped behaviour.
- New subsection «Transport (LAB2b)»: the whole bot runs on the local `telegram-bot-api` (the logOut constraint, the
  shared volume, the UNCHANGED public webhook + cross-uid file ownership, the migration/rollback). New `lab/services/video_frames.py` (filtergraph,
  off-loop, montage, FRAME_COUNT). The `NOT_AN_ULTRASOUND` verdict + freshness-for-video note. Resilience §4 split
  (transport vs processing). Disk hygiene (file cleanup + sweep). Mem/instance/secrets.
- §11 Events: add `lab_video_extract_started`/`lab_video_extract_completed` (frame pipeline, `flow_run_id`) +
  `lab_video_rejected` (not-an-ultrasound) to `logging-events.md`; NEVER log raw bytes (frame count + montage size).

## 9. File map (proposed; refined at Plan)

| Path | Create/Modify | What |
|---|---|---|
| `lab/features/board/handlers.py` | Modify | `_extract_file` video branch; remove the video refusal |
| `lab/services/video_frames.py` | Create | `build_ffmpeg_args` (pure) + `extract_montage` (off-loop subprocess) |
| `lab/services/lab_intake_service.py` | Modify | video path in `intake_file`: get_file→local path→montage; cleanup; dev-flag refusal; video INPUT prompt in `_build_prompt` |
| `lab/models/enums.py` | Modify | `FileVerdict.NOT_AN_ULTRASOUND` |
| `lab/services/slotting.py` | Modify | video verdict branch (`is_ultrasound`/`kind`); pure, property-tested |
| `lab/features/board/templates.py` + `intake_render.py` | Modify | video stage strings + not-an-ultrasound status line (hard-UZ) |
| `libs/providers/infra.py` | Modify | `Bot` with `TelegramAPIServer(is_local=True)` when base url set |
| `libs/config.py` | Modify | `LabBindingConfig`: `tg_api_id`/`tg_api_hash`/`bot_api_base_url` |
| `main.py` | (likely NO change) | webhook URL UNCHANGED (§1.1); only verify boot order vs the new `depends_on` |
| `deployment/Dockerfile` | Modify | `ffmpeg` |
| `deployment/compose.yaml` | Modify | `telegram-bot-api` service + shared volume (+ cross-uid perms) + api mem 4 GB + depends_on |
| `scripts/migrate_to_local_bot_api.md` | Create | owner migration + rollback runbook |
| `tests/mock_server/...` | Modify | kind-aware `getFile` local-path + mock-feature test + `/mock-sync` |
| `tests/lab/...` | Create | video branch unit/handler/E2E (mocked ffmpeg+reader) + opt-in `@pytest.mark.video` real-ffmpeg + vision-bank case |
| `docs/lab/intake.md` + `docs/lab/system/intake.md` | Modify | spec-pair video additions (FINAL task) |
| `docs/lab/system/logging-events.md` + events-catalog | Modify | new video events (FINAL task) |

## 10. Acceptance test (after post-work, owner-driven, joint LAB2 + LAB2b)

On real photo/PDF/video together: drop a real УЗИ video into an arrived topic → assert the montage is built, the
reader says «ultrasound», the УЗИ sub-slot fills, the per-file reply + header update, the video re-posts on `📂 Топик`
rebuild. Drop a non-ultrasound video → `⚠️ Not an ultrasound video`. Kill the local-server container → confirm the bot
recovers via restart (transport class). Kill ffmpeg/credit → confirm queue+retry (processing class). PROBE the exact
`FRAME_COUNT` on the owner's real videos (fewest frames that still answer «ultrasound?» reliably). Check the Usage
«Agent SDK» line. Fix-forward any deviation (amend design + brain), owner repeats by hand. Done only when both pass.

## 11. Skill audit — to READ in MAIN CONTEXT at the Plan step

Likely RELEVANT (read): `docker-patterns` + `docker-networking-images` (new `telegram-bot-api` service, shared
volume, healthcheck, depends_on, mem limits, read-only/tmpfs, internal webhook networking), `async-python-patterns`
(ffmpeg off-loop via `create_subprocess_exec` + `asyncio.timeout`, fire-and-forget already in place, no blocking),
`telegram-features` (local Bot API server, `TelegramAPIServer`/`is_local`, `getFile` local path, webhook with secret),
`error-handling-patterns` (ffmpeg failure → park, narrow excepts, no silent loss), `structured-logging` (new video
events + drift-lock, no raw bytes), `python-testing-strategies` + `test-quality` (mocked-ffmpeg unit + opt-in real
ffmpeg + mock parity). Likely SKIP (justify at Plan): `postgres-patterns` (no new table/column — `file_kind` exists),
`fastapi-patterns` (no new route, webhook URL unchanged), `redis-patterns` (reuses the LAB2 throttle), webapp/ios
skills (no Mini App).

## 12. What the owner must provide

- **`API_ID` + `API_HASH`** from my.telegram.org (account-level; only the owner can create) → `.env` (+ `.env.test`
  if testing video locally). Without them the local server cannot start.
- **Instance 4 → 8 GB** (design §3.10) — owner resizes the cloud instance.
- **Trigger the prod deploy + the one-time `logOut` migration** (§5.4), accepting the 10-min rollback lockout.
- **1–2 real УЗИ videos** for the frame-count probe (else `FRAME_COUNT=6` default, validated on the acceptance test).
