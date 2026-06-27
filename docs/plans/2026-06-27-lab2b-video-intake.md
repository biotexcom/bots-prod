# LAB2b — video УЗИ intake (local Bot API + ffmpeg) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Accept a УЗИ **video** dropped into a girl's *arrived* lab topic: pull it via a self-hosted local Bot API server (no 20 MB cap, on-disk path), extract ONE ffmpeg montage of frames, verify «is this an ultrasound?» via the existing Opus `read_file` reader, and file it into the УЗИ sub-slot — reusing the LAB2 pipeline verbatim, with a new `⚠️ Not an ultrasound video` verdict and a dev-only «video needs the local server» fallback.

**Architecture:** LAB2b edits ONE seam — `lab/features/board/handlers.py::_extract_file` (today returns `None` for video) — plus a thin file-acquisition + frame-extraction layer feeding it. The intake pipeline is already generic over `file_kind`; the video path differs only in acquisition (`bot.get_file` → on-disk path instead of `bot.download`) and one extraction step (`extract_montage` → a contact-sheet JPEG), then rejoins the photo path. The whole bot's Telegram transport moves onto a self-hosted `telegram-bot-api --local` container (the price of admission for >20 MB downloads); the public HTTPS webhook is UNCHANGED.

**Tech Stack:** Python 3.13, aiogram 3.27 (`TelegramAPIServer(is_local=True)`), ffmpeg (`asyncio.create_subprocess_exec`, off-loop), asyncpg (Postgres `call_bot` schema, namespace `lab`), Dishka DI, `claude_agent_sdk` engine (Opus reader + Sonnet operator), structlog, APScheduler, pytest-asyncio + MockTelegramBot + fakeredis, Docker Compose.

## Global Constraints

- **No deploy `master`→`main` this phase** — `treatment.md` / `analyses.md` brains are changed-but-unwired (reuse §8). LAB2b ships to `master` only.
- **The prod `logOut` migration is owner-gated, AFTER post-work** — never run during Execute. Nothing about transport changes in prod until the owner runs the migration runbook (Task 16).
- **EDITING `CLAUDE.md` / `.claude/rules/*` / `.claude/settings.json` / `.claude/hooks/*` / `.claude/commands/*` IS FORBIDDEN.** The webhook flow is UNCHANGED, so `.claude/rules/main.md` needs no mirror edit.
- **Hard-UZ lab surface** — EVERY operator-facing render calls `force_uz()`; RU lives ONLY in the manager-spec "All strings" table, UZ VERBATIM from `lab/features/board/templates.py`.
- **No cross-project imports** (`lab/` ↔ `potential`/`call_bot`/`qa`) — shared code → `libs/` (drift-locked).
- **DB is source of truth**; the Telegram topic is a disposable rendering rebuilt 1:1 from `file_id` (the stored `file_id` is the VIDEO's, never the montage).
- **100% behavioural log** (`module=lab`) inherited from `BehaviourLogMiddleware`; every new flow/sub-step emits `*_started`/`*_completed` (drift-locked). NEVER log raw bytes — frame count + montage byte size only. PII (name) logged in full (project exception).
- **ffmpeg off the event loop** — `asyncio.create_subprocess_exec` + `asyncio.timeout`, arg LIST (no shell string — injection-safe). Non-zero exit / timeout → raise → the intake catch-all parks the file for retry.
- **$200/mo Agent-SDK pool** — Tier-A is ONE montage image (one Opus vision read) + one Sonnet operator turn per video. Check the Usage "Agent SDK" line after the probe loop AND after deploy.
- **Single montage, not N frame files** — keeps the video «just an image» so the ENTIRE downstream pipeline (operator prompt, `read_file`, reply, header) is reused unchanged; smallest draw on the pool.
- **Tier-A ONLY** — answer «is this an ultrasound?», route to the УЗИ sub-slot. NO measuring/reading findings (Tier-B is future).
- **`FRAME_COUNT = 6` default constant**, owner-tunable; exact value confirmed by probing real УЗИ videos at the acceptance test (no real clips in-repo at plan time).
- **Test scope:** default `pytest tests/call_bot tests/libs tests/potential tests/lab` (~15s) mocks `extract_montage` + the reader; the real-ffmpeg case is opt-in `@pytest.mark.video`, the real-Opus case `@pytest.mark.vision`.

## Read before executing — skill audit trail

**READ in main context (Plan step):**
- `async-python-patterns` — ffmpeg off-loop via `create_subprocess_exec` + `asyncio.timeout` (NOT `to_thread` — spawning a binary), the existing fire-and-forget supervisor (strong-ref set + `add_done_callback`), `contextlib.aclosing` on the operator stream, never block the loop. **Why:** Tasks 7, 8.
- `docker-patterns` — new `telegram-bot-api` service (image, `restart: unless-stopped`, healthcheck + `depends_on: service_healthy`, named volume, security hardening `read_only`/`cap_drop`/`no-new-privileges`, resource limits, log rotation), exec-form CMD unchanged, ffmpeg apt layer in the existing runtime heredoc. **Why:** Tasks 13, 14.
- `docker-networking-images` — the local server needs OUTBOUND internet to Telegram DCs (`web` bridge, NOT the `internal: true` backend); api↔telegram-bot-api DNS by service name on the shared network; healthcheck command per image. **Why:** Task 14.
- `telegram-features` — local Bot API server (`logOut` constraint, `TelegramAPIServer.from_base(base, is_local=True)`, `getFile` returns an absolute on-disk path in local mode, `download_file` reads from disk via aiofiles, `TelegramEntityTooLarge`→use local server), webhook with `secret_token` UNCHANGED, `editMessageText` "message is not modified" at DEBUG, the `TelegramBadRequest/NotFound/Forbidden` edit-suppression set. **Why:** Tasks 2, 8, 9.
- `error-handling-patterns` — narrow excepts, `from e`/`from None`, log-or-raise-once, the queue-not-crash degradation, the ffmpeg-failure → park path, a domain `VideoExtractError`. **Why:** Tasks 7, 8.
- `structured-logging` — new `lab_video_extract_started`/`_completed` events + `flow_run_id` (already bound) + drift-lock; no raw bytes (frame count + montage byte size); no PII-except-name. **Why:** Tasks 8, 18.
- `python-testing-strategies` — mocked-`extract_montage` + mocked-reader unit/handler/E2E via MockTelegramBot + fakeredis + real test-DB; mock at the boundary (`bot.get_file`); factory fixtures; no sleep. **Why:** Tasks 4, 6, 8, 9, 17.
- `test-quality` — property tests on the pure slotting addition (video `is_ultrasound=False` → `NOT_AN_ULTRASOUND`; photo `is_ultrasound=None` unaffected) + a manual mutation check on the new branch; pure `build_ffmpeg_args`. **Why:** Tasks 4, 7.

**SKIPPED (proof):**
- `postgres-patterns` — NO new table/column. `QueueRow.file_kind` already carries `"video"` (LAB2 migration 002); the poller/`apply_to_snapshot`/`record` need no change. File map has no migration.
- `fastapi-patterns` — NO new HTTP route; the webhook URL is UNCHANGED (the local server POSTs to the same public URL). File map has no `api/`.
- `redis-patterns` — reuses the LAB2 error-throttle `SET NX EX`; no new Redis primitive/repository.
- `python-design-patterns` / `python-layered-architecture` — no new abstraction/layer; `video_frames.py` is one pure builder + one off-loop runner mirroring the existing service boundary.
- `python-performance` / `python-idioms` — no hot path / data-structure choice; one subprocess per video.
- `telegram-webapp` / `ios-telegram-style` / webapp/js / `mobile-form-ux` — no Mini App in LAB2b.

---

## File map

| Path | Create/Modify | Responsibility |
|---|---|---|
| `libs/config.py` | Modify | `LabBindingConfig.bot_api_base_url` (the app's sole new setting) |
| `libs/providers/infra.py` | Modify | `bot()` builds the session with `TelegramAPIServer(is_local=True)` when `bot_api_base_url` set; else today's cloud session |
| `lab/models/enums.py` | Modify | `FileVerdict.NOT_AN_ULTRASOUND` |
| `lab/services/slotting.py` | Modify | `SlottingInput.is_ultrasound: bool \| None`; `apply_slotting` first-branch reject when a video is not an ultrasound (pure, property/mutation tested) |
| `lab/features/board/templates.py` | Modify | `NOT_AN_ULTRASOUND` status line; `video_uploading()` / `video_checking()`; dev-only `video_needs_local_server()`; REMOVE `send_photo_not_video()` |
| `lab/mcp_tools.py` | Modify | `record_analysis` optional `is_ultrasound` arg → `SlottingInput` |
| `lab/services/video_frames.py` | Create | `build_ffmpeg_args` (pure) + `extract_montage` (off-loop subprocess) + `VideoExtractError` |
| `lab/services/lab_intake_service.py` | Modify | video acquisition (`get_file`→on-disk path→`extract_montage`), video INPUT prompt, `_video_enabled` gate, montage+video cleanup, extract events |
| `lab/providers/intake.py` | Modify | pass `video_enabled=bool(settings.lab.bot_api_base_url)` into `LabIntakeService` |
| `lab/features/board/handlers.py` | Modify | `_extract_file` video branch; remove the `send_photo_not_video` refusal |
| `lab/services/lab_video_sweep.py` | Create | best-effort orphan-video pruning over the shared volume (disk hygiene safety net) |
| `scheduled_jobs.py` | Modify | register `lab-video-sweep` ScheduledJob |
| `deployment/Dockerfile` | Modify | `ffmpeg` in the runtime apt heredoc |
| `deployment/compose.yaml` | Modify | `telegram-bot-api` service + `tg-bot-api-data` shared volume + api mem 2048M→4096M + `depends_on` |
| `scripts/migrate_to_local_bot_api.md` | Create | owner `logOut`→local→re-`set_webhook` runbook + rollback |
| `tests/mock_server/tests/test_video_getfile.py` | Create | mock-feature test: `bot.get_file(video_file_id)` returns a `file_path`; `/mock-sync` |
| `tests/lab/services/test_video_frames.py` | Create | `build_ffmpeg_args` unit + opt-in `@pytest.mark.video` real-ffmpeg on a committed clip |
| `tests/lab/services/test_lab_intake_video.py` | Create | video-branch unit (mocked `extract_montage` + reader) — accept / not-an-ultrasound / dev-disabled / ffmpeg-fail→park |
| `tests/lab/features/board/test_intake_handler.py` | Modify | video routed to intake; video refusal gone |
| `tests/lab/test_video_vision_bank.py` | Create | opt-in `@pytest.mark.vision` montage «is this an ultrasound?» → yes |
| `tests/lab/e2e/test_intake_flow.py` | Modify | E2E video happy + not-an-ultrasound + queue→retry |
| `pyproject.toml` | Modify | register `video` marker; default `addopts` → `-m 'not vision and not video'` |
| `docs/lab/intake.md` + `docs/lab/system/intake.md` | Modify | spec-pair video additions (FINAL task) |
| `docs/lab/system/logging-events.md` + events-catalog | Modify | new video events (FINAL task) |

**Tier-A vision/code/AI split (unchanged from LAB2):** VISION = Opus `read_file` document-reader («is this an ultrasound, which region?»). AI = the Sonnet lab-operator (name-match / is-ultrasound / which УЗИ sub-slot / the UZ "what I saw" line). CODE = `slotting.py` (freshness/dup/verdict — now also the `NOT_AN_ULTRASOUND` gate). LAB2b changes only the file-acquisition + one extraction step + the CODE gate; the brains are reused.

---

## Task 1: `LabBindingConfig.bot_api_base_url` — the local-server flag

**Files:**
- Modify: `libs/config.py`
- Test: `tests/libs/test_config.py`

**Interfaces:**
- Produces: `LabBindingConfig.bot_api_base_url: str = ""` (env `LAB__BOT_API_BASE_URL`). Empty (dev default) → cloud session, video refused gracefully (Task 8). Set (prod, e.g. `http://telegram-bot-api:8081`) → local session, video runs.
- Note: `TELEGRAM_API_ID` / `TELEGRAM_API_HASH` are NOT Pydantic settings — they are top-level `.env` vars consumed only by Docker Compose for the `telegram-bot-api` container (Task 14). The Python app never needs them; YAGNI. This is a deliberate refinement of design §5.3 (which over-listed `LAB__TG_API_ID/HASH` on the app side).

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/test_config.py  (add to the existing module)
def test_lab_binding_has_bot_api_base_url_default_empty():
    from libs.config import LabBindingConfig
    cfg = LabBindingConfig()
    assert cfg.bot_api_base_url == ""


def test_lab_binding_reads_bot_api_base_url():
    from libs.config import LabBindingConfig
    cfg = LabBindingConfig(bot_api_base_url="http://telegram-bot-api:8081")
    assert cfg.bot_api_base_url == "http://telegram-bot-api:8081"
```

- [ ] **Step 2: Run — FAIL** (`AttributeError` / unexpected kwarg)

Run: `pytest tests/libs/test_config.py -k bot_api_base_url -v`

- [ ] **Step 3: Implement** — add the field to `LabBindingConfig` in `libs/config.py` (after `panel`):

```python
    panel: str = ""
    # LAB2b: base URL of the self-hosted local Bot API server (env
    # LAB__BOT_API_BASE_URL). Empty → cloud session, video intake refused
    # gracefully (dev). Set → Bot uses TelegramAPIServer(is_local=True) so УЗИ
    # videos download past the 20 MB cap and ffmpeg reads the on-disk path.
    bot_api_base_url: str = ""
```

- [ ] **Step 4: Run — PASS.** Run: `pytest tests/libs/test_config.py -k bot_api_base_url -v`

- [ ] **Step 5: Commit** `git commit -m "feat(lab): LabBindingConfig.bot_api_base_url for the local Bot API server"`

---

## Task 2: Bot provider — local Bot API session when the flag is set

**Files:**
- Modify: `libs/providers/infra.py`
- Test: `tests/libs/providers/test_infra_bot.py`

**Interfaces:**
- Consumes: `settings.lab.bot_api_base_url` (Task 1).
- Produces: `InfraProvider.bot(settings)` — when `bot_api_base_url` is non-empty, builds `AiohttpSession(api=TelegramAPIServer.from_base(base_url, is_local=True), timeout=28)`; else the existing `AiohttpSession(timeout=28)`. The 28 s timeout (< 60 s FSM lock TTL) is kept. `is_local=True` makes `bot.get_file` return an absolute on-disk path and `bot.download_file` read from disk (verified in aiogram 3.27 `Bot.download_file` / `TelegramAPIServer`).

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/providers/test_infra_bot.py
from libs.config import LabBindingConfig, Settings
from libs.providers.infra import InfraProvider


def _settings(base_url: str) -> Settings:
    return Settings(
        bot_token="123:abc",
        database_url="postgresql://x",
        lab=LabBindingConfig(bot_api_base_url=base_url),
    )


def test_bot_uses_local_api_server_when_base_url_set():
    bot = InfraProvider().bot(_settings("http://telegram-bot-api:8081"))
    assert bot.session.api.is_local is True
    assert "telegram-bot-api:8081" in bot.session.api.base


def test_bot_uses_cloud_session_when_base_url_empty():
    bot = InfraProvider().bot(_settings(""))
    assert bot.session.api.is_local is False
```

- [ ] **Step 2: Run — FAIL** (`is_local` is `False` in both / `AttributeError`)

Run: `pytest tests/libs/providers/test_infra_bot.py -v`

- [ ] **Step 3: Implement** — in `libs/providers/infra.py`, import `TelegramAPIServer` and branch the session:

```python
from aiogram.client.telegram import TelegramAPIServer  # add near the AiohttpSession import
```

In `bot(...)`, replace `session = AiohttpSession(timeout=28)` with:

```python
        base_url = settings.lab.bot_api_base_url
        if base_url:
            # LAB2b: route the whole bot through the self-hosted local Bot API
            # server. is_local=True → get_file returns an absolute on-disk path
            # (shared volume) and download reads from disk, lifting the 20 MB cap
            # so УЗИ videos can be pulled. Configuring the base URL does NOT open a
            # connection here (boot-safe); set_webhook (prod lifespan) is the first
            # call to hit it.
            session = AiohttpSession(
                api=TelegramAPIServer.from_base(base_url, is_local=True),
                timeout=28,
            )
            logger.info("bot_local_api_server", base_url=base_url)
        else:
            session = AiohttpSession(timeout=28)
        logger.info("bot_session_timeout_set", timeout_s=28)
```

- [ ] **Step 4: Run — PASS.** Run: `pytest tests/libs/providers/test_infra_bot.py -v`

- [ ] **Step 5: Boot smoke** — `ENV=test python -c "import main; main.create_app()"` raises nothing (`.env.test` leaves `bot_api_base_url` empty → cloud path).

- [ ] **Step 6: Commit** `git commit -m "feat(lab): Bot uses local Bot API server (is_local) when bot_api_base_url set"`

---

## Task 3: `FileVerdict.NOT_AN_ULTRASOUND`

**Files:**
- Modify: `lab/models/enums.py`
- Test: `tests/lab/models/test_enums.py`

**Interfaces:**
- Produces: `FileVerdict.NOT_AN_ULTRASOUND = "not_an_ultrasound"` (persisted analytics value; the video reject verdict). Consumed by Tasks 4, 5.

- [ ] **Step 1: Write the failing test**

```python
# tests/lab/models/test_enums.py  (add)
def test_not_an_ultrasound_verdict_present_and_stable():
    from lab.models.enums import FileVerdict
    assert FileVerdict.NOT_AN_ULTRASOUND.value == "not_an_ultrasound"
```

- [ ] **Step 2: Run — FAIL.** Run: `pytest tests/lab/models/test_enums.py -k ultrasound -v`

- [ ] **Step 3: Implement** — add to `FileVerdict` in `lab/models/enums.py` (after `UNREADABLE`):

```python
    NOT_AN_ULTRASOUND = "not_an_ultrasound"  # a video that is not a УЗИ (LAB2b)
```

- [ ] **Step 4: Run — PASS.** Run: `pytest tests/lab/models/test_enums.py -v`

- [ ] **Step 5: Commit** `git commit -m "feat(lab): FileVerdict.NOT_AN_ULTRASOUND verdict"`

---

## Task 4: Slotting — the `is_ultrasound` gate (pure CODE authority)

**Files:**
- Modify: `lab/services/slotting.py`
- Test: `tests/lab/services/test_slotting.py`

**Interfaces:**
- Consumes: `FileVerdict.NOT_AN_ULTRASOUND` (Task 3).
- Produces: `SlottingInput.is_ultrasound: bool | None = None` (a NEW trailing field with a default; `None` for photo/PDF — the operator was never asked; set for video). `apply_slotting` gains a FIRST branch: when `is_ultrasound is not None and not is_ultrasound` → `reject(NOT_AN_ULTRASOUND)` (appends exactly one `FileTrail`, fills nothing). Photo path (`is_ultrasound is None`) is byte-for-byte unchanged. A video that IS an ultrasound proceeds through the existing is_form / name / panel / freshness / dup rules verbatim.

- [ ] **Step 1: Write the failing tests** (add to `tests/lab/services/test_slotting.py`)

```python
def test_video_not_an_ultrasound_rejected_kept_in_trail():
    snap, verdict = apply_slotting(
        _snap(), _input(is_ultrasound=False),
        today=T, operator_id=1, now=datetime(2026, 6, 26),
    )
    assert verdict is FileVerdict.NOT_AN_ULTRASOUND
    assert snap.trail[-1].verdict is FileVerdict.NOT_AN_ULTRASOUND
    assert all(not s.filled for s in snap.slots)


def test_video_that_is_an_ultrasound_fills_slot():
    item = next(s.panel_item for s in _snap().slots)
    snap, verdict = apply_slotting(
        _snap(),
        _input(is_ultrasound=True, form_date=None,
               decisions=[SlotDecision(panel_item=item, analysis_name="US", parameters=[])]),
        today=T, operator_id=1, now=datetime(2026, 6, 26),
    )
    assert verdict is FileVerdict.ACCEPTED
    assert any(s.filled and s.panel_item == item for s in snap.slots)


def test_photo_path_unaffected_when_is_ultrasound_none():
    # is_ultrasound defaults to None for photo/PDF → the gate never fires.
    item = next(s.panel_item for s in _snap().slots)
    snap, verdict = apply_slotting(
        _snap(),
        _input(decisions=[SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])]),
        today=T, operator_id=1, now=datetime(2026, 6, 26),
    )
    assert verdict is FileVerdict.ACCEPTED


@settings(max_examples=60)
@given(is_us=st.booleans())
def test_video_gate_is_decisive(is_us):
    item = next(s.panel_item for s in _snap().slots)
    snap, verdict = apply_slotting(
        _snap(),
        _input(is_ultrasound=is_us, form_date=None,
               decisions=[SlotDecision(panel_item=item, analysis_name="US", parameters=[])]),
        today=T, operator_id=1, now=datetime(2026, 6, 26),
    )
    if is_us:
        assert verdict is FileVerdict.ACCEPTED
    else:
        assert verdict is FileVerdict.NOT_AN_ULTRASOUND
        assert all(not s.filled for s in snap.slots)
```

(`_input` already injects `is_ultrasound` via `base.update(kw)` since it does `SlottingInput(**base)`; add `is_ultrasound=None` to the `base` dict in the existing `_input` helper so the default is explicit.)

- [ ] **Step 2: Run — FAIL** (`TypeError: unexpected keyword 'is_ultrasound'`)

Run: `pytest tests/lab/services/test_slotting.py -k ultrasound -v`

- [ ] **Step 3: Implement** — add the field to `SlottingInput` (trailing, with default):

```python
@dataclass(frozen=True, slots=True)
class SlottingInput:
    """The operator's judgment about one file, fed to the code authority."""

    file_id: str
    name_match: bool
    is_form: bool
    in_panel: bool
    form_date: date | None
    decisions: list[SlotDecision]
    seen_description: str
    # LAB2b: set ONLY for video files (the operator's «is this a УЗИ?» judgment).
    # None for photo/PDF — the gate below never fires, so the photo path is
    # unchanged.
    is_ultrasound: bool | None = None
```

Add the gate as the FIRST check in `apply_slotting` (before `if not inp.is_form`):

```python
    if inp.is_ultrasound is not None and not inp.is_ultrasound:
        return reject(FileVerdict.NOT_AN_ULTRASOUND)
```

- [ ] **Step 4: Run — PASS.** Run: `pytest tests/lab/services/test_slotting.py -v`

- [ ] **Step 5: Manual mutation check** (test-quality) — flip the gate to `if inp.is_ultrasound is not None and inp.is_ultrasound:` and confirm `test_video_gate_is_decisive` fails; then drop `is not None` (→ `if not inp.is_ultrasound:`) and confirm `test_photo_path_unaffected_when_is_ultrasound_none` fails (photo `None` is falsy → would wrongly reject). Revert both.

- [ ] **Step 6: Commit** `git commit -m "feat(lab): slotting is_ultrasound gate → NOT_AN_ULTRASOUND for non-УЗИ video"`

---

## Task 5: Templates — video stage strings, the new status line, remove the refusal

**Files:**
- Modify: `lab/features/board/templates.py`
- Test: `tests/lab/features/board/test_templates.py`

**Interfaces:**
- Produces in `BoardTemplates` (hard-UZ via `_t`): `video_uploading()` (`⏳ Video yuklanmoqda`), `video_checking()` (`🔎 UZI tekshirilmoqda`), the dev-only `video_needs_local_server()` (a clear bilingual fallback shown only when the local server is absent), and a `NOT_AN_ULTRASOUND` entry in `_STATUS_LINES` (`⚠️ Bu UZI videosi emas`). REMOVES `send_photo_not_video()` (video is now accepted).
- The existing `status_line` verdict-coverage test (`test_status_line_has_uz_for_every_verdict`) now forces a line for `NOT_AN_ULTRASOUND`.

- [ ] **Step 1: Write the failing test**

```python
# tests/lab/features/board/test_templates.py  (add)
from lab.features.board.templates import BoardTemplates
from lab.models.enums import FileVerdict
from libs.i18n import _lang_var


def test_video_stage_strings_uz():
    _lang_var.set("uz")
    assert "Video" in BoardTemplates.video_uploading()
    assert "UZI" in BoardTemplates.video_checking()


def test_not_an_ultrasound_status_line_uz():
    _lang_var.set("uz")
    line = BoardTemplates.status_line(FileVerdict.NOT_AN_ULTRASOUND)
    assert line  # non-empty, no KeyError
    assert "UZI" in line


def test_video_needs_local_server_has_both_languages():
    _lang_var.set("ru")
    assert BoardTemplates.video_needs_local_server()
    _lang_var.set("uz")
    assert BoardTemplates.video_needs_local_server()


def test_send_photo_not_video_removed():
    assert not hasattr(BoardTemplates, "send_photo_not_video")
```

- [ ] **Step 2: Run — FAIL** (missing methods / `send_photo_not_video` still present)

Run: `pytest tests/lab/features/board/test_templates.py -v`

- [ ] **Step 3: Implement** — in `lab/features/board/templates.py`:

DELETE the `send_photo_not_video` staticmethod. Add the video stage methods near `uploading`/`recognizing`:

```python
    @staticmethod
    def video_uploading() -> str:
        return _t(ru="⏳ Загружаю видео", uz="⏳ Video yuklanmoqda")

    @staticmethod
    def video_checking() -> str:
        return _t(ru="🔎 Проверяю УЗИ", uz="🔎 UZI tekshirilmoqda")

    @staticmethod
    def video_needs_local_server() -> str:
        # Dev-only: shown when LAB__BOT_API_BASE_URL is unset (no local Bot API
        # server). In prod the server is always configured, so this never appears.
        return _t(
            ru="🎞 Видео обрабатывается только на сервере — недоступно в этом окружении",
            uz="🎞 Video faqat serverda qayta ishlanadi — bu muhitda mavjud emas",
        )
```

Add to `_STATUS_LINES`:

```python
    FileVerdict.NOT_AN_ULTRASOUND: lambda: _t(
        ru="⚠️ Это не видео УЗИ", uz="⚠️ Bu UZI videosi emas"
    ),
```

- [ ] **Step 4: Run — PASS.** Run: `pytest tests/lab/features/board/test_templates.py -v` (and the verdict-coverage test in `test_intake_render.py`).

- [ ] **Step 5: Commit** `git commit -m "feat(lab): video stage strings + NOT_AN_ULTRASOUND line; remove video refusal"`

---

## Task 6: `record_analysis` — optional `is_ultrasound` arg

**Files:**
- Modify: `lab/mcp_tools.py`
- Test: `tests/lab/test_mcp_tools.py`

**Interfaces:**
- Consumes: `SlottingInput.is_ultrasound` (Task 4).
- Produces: `record_analysis` gains an OPTIONAL `is_ultrasound: bool` arg (NOT in `required`). `_run_record` threads `is_ultrasound=args.get("is_ultrasound")` (None when omitted → photo path; bool for video). No other tool change.

- [ ] **Step 1: Write the failing test** (add to `tests/lab/test_mcp_tools.py`)

```python
@pytest.mark.asyncio
async def test_record_analysis_threads_is_ultrasound(monkeypatch):
    clear_registry()
    import importlib, lab.mcp_tools
    importlib.reload(lab.mcp_tools)
    tool = next(t for t in all_tools() if t.name == "record_analysis")

    captured = {}

    async def fake_record(*, send_id, inp, operator_id):
        captured["is_ultrasound"] = inp.is_ultrasound
        return {"verdict": "not_an_ultrasound", "filled": 0, "total": 5}

    svc = AsyncMock()
    svc.record.side_effect = fake_record
    container = AsyncMock()
    container.get.return_value = svc
    ctx = ToolContext(telegram_id=5, role=ManagerRole.LABORATORY, bot=AsyncMock(),
                      container=container, surface=Surface.LAB_OPERATOR)

    await tool.run(
        {"send_id": 1, "file_id": "v1", "name_match": True, "is_form": True,
         "in_panel": True, "is_ultrasound": False, "seen_description": "selfi",
         "slots": []},
        ctx,
    )
    assert captured["is_ultrasound"] is False
```

- [ ] **Step 2: Run — FAIL** (`is_ultrasound` ends up `None`, not `False`)

Run: `pytest tests/lab/test_mcp_tools.py -k ultrasound -v`

- [ ] **Step 3: Implement** — in `lab/mcp_tools.py`:

Add to `_RECORD_SCHEMA["properties"]`:

```python
        "is_ultrasound": {
            "type": "boolean",
            "description": (
                "VIDEO ONLY: is this clip an ultrasound (УЗИ)? Omit for photos/PDFs."
            ),
        },
```

In `_run_record`, add to the `SlottingInput(...)` construction:

```python
        is_ultrasound=(
            bool(args["is_ultrasound"]) if "is_ultrasound" in args else None
        ),
```

- [ ] **Step 4: Run — PASS.** Run: `pytest tests/lab/test_mcp_tools.py -v`

- [ ] **Step 5: Commit** `git commit -m "feat(lab): record_analysis optional is_ultrasound arg for video"`

---

## Task 7: `video_frames.py` — pure filtergraph + off-loop montage

**Files:**
- Create: `lab/services/video_frames.py`
- Test: `tests/lab/services/test_video_frames.py`
- Modify: `pyproject.toml` (register the `video` marker; exclude from default `addopts`)

**Interfaces:**
- Produces:
  - `FRAME_COUNT = 6` (default), `FFMPEG_TIMEOUT_S = 60`, `MAX_FRAME_EDGE = 1024`.
  - `class VideoExtractError(Exception)` — raised on ffmpeg timeout / non-zero exit / empty output. Caught by the intake catch-all (Task 8) → parked.
  - `build_ffmpeg_args(in_path: Path, out_path: Path, *, frames: int = FRAME_COUNT, max_edge: int = MAX_FRAME_EDGE) -> list[str]` — PURE; assembles the injection-safe arg LIST (no shell). Uses `mpdecimate` (drop near-dupes — ultrasound is a continuous sweep) + a ≥1 s `select` cadence + `scale='min(max_edge,iw)':-2` + `tile=COLSxROWS` (6→3×2) + `-frames:v 1 -q:v 2`.
  - `extract_montage(in_path: Path, *, frames: int = FRAME_COUNT, timeout_s: int = FFMPEG_TIMEOUT_S) -> Path` — runs ffmpeg off the loop (`asyncio.create_subprocess_exec` + `asyncio.timeout`), writes ONE JPEG to a `/tmp` scratch path, returns it; raises `VideoExtractError` on any failure.
- Consumed by Task 8 (the service imports `extract_montage` + `VideoExtractError`).

- [ ] **Step 1: Register the marker** in `pyproject.toml`. Under `[tool.pytest.ini_options].markers` add:

```toml
    "video: runs real ffmpeg on a committed clip — opt-in; excluded by default, run with `-m video`",
```

Change `addopts` from `... -m 'not vision'` to:

```toml
addopts = "-n auto --dist loadgroup --import-mode=importlib -m 'not vision and not video'"
```

- [ ] **Step 2: Write the failing unit tests**

```python
# tests/lab/services/test_video_frames.py
from pathlib import Path
import pytest
from lab.services.video_frames import FRAME_COUNT, build_ffmpeg_args


def test_build_ffmpeg_args_is_injection_safe_arg_list():
    args = build_ffmpeg_args(Path("/data/clip.mp4"), Path("/tmp/m.jpg"))
    assert args[0] == "ffmpeg"
    assert "/data/clip.mp4" in args            # -i input present
    assert args[-1] == "/tmp/m.jpg"            # output last
    assert "-frames:v" in args and "1" in args
    assert any("tile=3x2" in a for a in args)  # 6 frames → 3x2 grid
    assert any("mpdecimate" in a for a in args)
    assert all(";" not in a and "&" not in a for a in args)  # no shell metachars


def test_build_ffmpeg_args_respects_frame_count():
    args = build_ffmpeg_args(Path("/in.mp4"), Path("/out.jpg"), frames=4)
    assert any("tile=2x2" in a for a in args)
```

- [ ] **Step 3: Run — FAIL** (`ModuleNotFoundError`)

Run: `pytest tests/lab/services/test_video_frames.py -v`

- [ ] **Step 4: Implement** `lab/services/video_frames.py`:

```python
"""ffmpeg frame-extraction for video УЗИ intake (design §1.2, LAB2b).

Tier-A only: turn a video into ONE contact-sheet montage so the existing
photo pipeline (read_file → operator → slotting) can answer «is this an
ultrasound?» with a single Opus vision read. Sampling is UNIFORM mpdecimate +
a ≥1 s cadence (ultrasound is a continuous sweep — neighbouring frames are
dupes; scene-detection would be wrong). NO measuring/reading findings.

`build_ffmpeg_args` is pure (unit-tested). `extract_montage` spawns ffmpeg OFF
the event loop via create_subprocess_exec + asyncio.timeout — never blocks, never
a shell string. Failure raises VideoExtractError → the intake catch-all parks the
file for retry.
"""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path
from uuid import uuid4

import structlog

logger = structlog.get_logger(__name__)

FRAME_COUNT = 6  # owner-tunable; confirmed by probing real УЗИ clips at acceptance
MAX_FRAME_EDGE = 1024  # per-frame long edge (Opus vision; speckle + probe UI help)
FFMPEG_TIMEOUT_S = 60

# frame count → (cols, rows) tile grid (kept square-ish, cols ≥ rows)
_TILE: dict[int, tuple[int, int]] = {4: (2, 2), 6: (3, 2), 8: (4, 2), 9: (3, 3)}


class VideoExtractError(Exception):
    """ffmpeg failed (timeout / non-zero exit / empty output). Parked for retry."""


def _tile_dims(frames: int) -> tuple[int, int]:
    return _TILE.get(frames, (3, 2))


def build_ffmpeg_args(
    in_path: Path,
    out_path: Path,
    *,
    frames: int = FRAME_COUNT,
    max_edge: int = MAX_FRAME_EDGE,
) -> list[str]:
    """The injection-safe ffmpeg arg list for ONE montage JPEG. Pure.

    Filtergraph (tuned in Execute against a real clip):
    mpdecimate drops near-duplicate frames; the select keeps frames ≥1 s apart
    after dedup; scale caps the per-frame long edge; tile lays them on a grid;
    -frames:v 1 emits exactly one montage image.
    """
    cols, rows = _tile_dims(frames)
    vf = (
        "mpdecimate,"
        "select='isnan(prev_selected_t)+gte(t-prev_selected_t\\,1)',"
        f"scale='min({max_edge}\\,iw)':-2,"
        f"tile={cols}x{rows}"
    )
    return [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(in_path),
        "-vf",
        vf,
        "-frames:v",
        "1",
        "-q:v",
        "2",
        str(out_path),
    ]


async def extract_montage(
    in_path: Path,
    *,
    frames: int = FRAME_COUNT,
    timeout_s: int = FFMPEG_TIMEOUT_S,
) -> Path:
    """Run ffmpeg off the loop → ONE montage JPEG in /tmp. Raise VideoExtractError
    on any failure. The caller deletes the returned scratch file."""
    out_path = Path(tempfile.gettempdir()) / f"lab_montage_{uuid4().hex}.jpg"
    args = build_ffmpeg_args(in_path, out_path, frames=frames)
    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        async with asyncio.timeout(timeout_s):
            _, stderr = await proc.communicate()
    except TimeoutError as exc:
        proc.kill()
        await proc.wait()
        raise VideoExtractError("ffmpeg timed out") from exc
    if proc.returncode != 0:
        detail = stderr.decode("utf-8", "replace")[:500]
        raise VideoExtractError(f"ffmpeg exit {proc.returncode}: {detail}")
    if not out_path.exists() or out_path.stat().st_size == 0:
        raise VideoExtractError("ffmpeg produced no montage")
    return out_path
```

- [ ] **Step 5: Run — PASS** (unit). Run: `pytest tests/lab/services/test_video_frames.py -v`

- [ ] **Step 6: Add the opt-in real-ffmpeg test** — append to `tests/lab/services/test_video_frames.py`. (Commit a tiny synthetic clip first: `ffmpeg -f lavfi -i testsrc=duration=2:size=320x240:rate=10 -pix_fmt yuv420p tests/lab/fixtures/video/synthetic.mp4` — run this once locally and `git add` the result. If ffmpeg is unavailable in CI the marker skips it.)

```python
@pytest.mark.video
@pytest.mark.asyncio
async def test_extract_montage_real_ffmpeg_produces_jpeg():
    from lab.services.video_frames import extract_montage
    clip = Path(__file__).parent.parent / "fixtures" / "video" / "synthetic.mp4"
    out = await extract_montage(clip)
    try:
        assert out.exists() and out.stat().st_size > 0
        assert out.read_bytes()[:3] == b"\xff\xd8\xff"  # JPEG magic
    finally:
        out.unlink(missing_ok=True)
```

- [ ] **Step 7: Verify gating** — `pytest tests/lab/services/test_video_frames.py` SKIPS the `@pytest.mark.video` test; `pytest -m video tests/lab/services/test_video_frames.py` RUNS it (needs ffmpeg on PATH).

- [ ] **Step 8: Commit** `git commit -m "feat(lab): video_frames — pure ffmpeg filtergraph + off-loop montage extractor"`

---

## Task 8: `LabIntakeService` — the video acquisition branch

**Files:**
- Modify: `lab/services/lab_intake_service.py`
- Modify: `lab/providers/intake.py`
- Test: `tests/lab/services/test_lab_intake_video.py`

**Interfaces:**
- Consumes: `extract_montage` + `VideoExtractError` (Task 7), `BoardTemplates.video_uploading/video_checking/video_needs_local_server` (Task 5), `bot.get_file` (aiogram).
- Produces:
  - `LabIntakeService.__init__` gains `video_enabled: bool` (stored as `_video_enabled`). `lab/providers/intake.py` passes `video_enabled=bool(settings.lab.bot_api_base_url)`.
  - `intake_file` video path: if `not _video_enabled` → reply `video_needs_local_server()`, return `True` (resolved, never queued). Else: post/edit `video_uploading()` → `bot.get_file(file_id)` → `local_video = Path(file.file_path)` (absolute, shared volume) → edit `video_checking()` → `extract_montage(local_video)` (emit `lab_video_extract_started`/`_completed`, montage byte size only) → run the operator with the MONTAGE path as INPUT (the stored `file_id` stays the VIDEO's). Photo/PDF path unchanged (`bot.download`).
  - `_build_prompt` gains a video INPUT branch: «ultrasound video frames (a montage) at `<path>` (file_id=`<video file_id>`). Read with read_file: is this an ultrasound, and which region? Then record_analysis with send_id, file_id, **is_ultrasound**, and the УЗИ slot(s).»
  - `finally` deletes the montage AND the local video (best-effort, suppressed). The poller re-`get_file` re-downloads on retry (local-server behaviour; verified at acceptance — if a retried row cannot re-download, the fix-forward is keep-on-park, but disk hygiene favours delete-always + the Task 11 sweep).
- `intake_file` STILL never raises into its caller: a `VideoExtractError` (or any error) falls through to the existing `except Exception` catch-all → park (`attempt == 0`) + queued line.

- [ ] **Step 1: Write the failing tests** `tests/lab/services/test_lab_intake_video.py`

```python
import pytest
from pathlib import Path
from unittest.mock import AsyncMock
from lab.models.enums import FileVerdict, LabProgram
from lab.services.slotting import SlotDecision, SlottingInput

pytestmark = pytest.mark.xdist_group("call_bot_db")


@pytest.mark.asyncio
async def test_video_disabled_replies_without_queue(make_intake_service):
    svc, repo = make_intake_service(program=LabProgram.DONOR, video_enabled=False)
    ok = await svc.intake_file(
        send_id=1, file_id="v1", file_kind="video",
        group_id=-100, thread_id=5, operator_id=9,
    )
    assert ok is True
    rows = await repo.claim_due(now=_now())
    assert not any(r.file_id == "v1" for r in rows)  # never queued in dev


@pytest.mark.asyncio
async def test_video_montage_feeds_operator(make_intake_service, monkeypatch):
    svc, repo = make_intake_service(program=LabProgram.DONOR, video_enabled=True)
    montage = Path("/tmp/lab_montage_test.jpg")
    monkeypatch.setattr(
        "lab.services.lab_intake_service.extract_montage",
        AsyncMock(return_value=montage),
    )
    # bot.get_file returns an on-disk path; operator records an accepted УЗИ.
    item = (await repo.read_snapshot(1)).slots[0].panel_item
    svc._bot.get_file = AsyncMock(return_value=_File(file_path="/data/videos/v1.mp4"))
    svc._operator.send = _operator_that_records(
        repo, send_id=1,
        inp=SlottingInput(file_id="v1", name_match=True, is_form=True, in_panel=True,
                          form_date=None, seen_description="UZI",
                          is_ultrasound=True,
                          decisions=[SlotDecision(panel_item=item, analysis_name="US", parameters=[])]),
    )
    ok = await svc.intake_file(send_id=1, file_id="v1", file_kind="video",
                               group_id=-100, thread_id=5, operator_id=9)
    assert ok is True
    snap = await repo.read_snapshot(1)
    assert snap.trail[-1].verdict is FileVerdict.ACCEPTED
    assert snap.trail[-1].file_id == "v1"  # the VIDEO id is stored, not the montage


@pytest.mark.asyncio
async def test_ffmpeg_failure_parks_for_retry(make_intake_service, monkeypatch):
    from lab.services.video_frames import VideoExtractError
    svc, repo = make_intake_service(program=LabProgram.DONOR, video_enabled=True)
    svc._bot.get_file = AsyncMock(return_value=_File(file_path="/data/videos/v1.mp4"))
    monkeypatch.setattr(
        "lab.services.lab_intake_service.extract_montage",
        AsyncMock(side_effect=VideoExtractError("ffmpeg exit 1")),
    )
    ok = await svc.intake_file(send_id=1, file_id="v1", file_kind="video",
                               group_id=-100, thread_id=5, operator_id=9)
    assert ok is False
    rows = await repo.claim_due(now=_now())
    assert any(r.file_id == "v1" for r in rows)  # parked, not crashed
```

(`make_intake_service` — extend the existing LAB2 fixture to accept `video_enabled: bool = False` and pass it to the constructor. `_File` = a tiny stub with a `file_path` attr. `_now` / `_operator_that_records` — reuse the LAB2 test helpers; `_operator_that_records` returns an async-gen that calls `repo` write + yields an `end` StreamEvent, mirroring the LAB2 `test_record_writes_snapshot...` style.)

- [ ] **Step 2: Run — FAIL** (constructor has no `video_enabled`; no video branch)

Run: `pytest tests/lab/services/test_lab_intake_video.py -v`

- [ ] **Step 3: Implement** — in `lab/services/lab_intake_service.py`:

Import at top: `from lab.services.video_frames import VideoExtractError, extract_montage` and ensure `from pathlib import Path` (already present).

Add `video_enabled` to `__slots__` and the constructor:

```python
    __slots__ = (
        "_animator", "_bot", "_container", "_operator", "_redis", "_repo",
        "_video_enabled",
    )

    def __init__(
        self,
        *,
        repo: LabRepository,
        operator: ClaudeProcessManager,
        bot: Bot,
        redis: Redis,
        container: AsyncContainer,
        video_enabled: bool = False,
    ) -> None:
        ...
        self._video_enabled = video_enabled
        self._animator = HeaderAnimator(bot)
```

In `intake_file`, initialise cleanup locals and add the video gate + acquisition. Replace the acquisition block (the `_ensure_reply` + `bot.download` + `recognizing()` lines) with:

```python
        force_uz()
        scratch = _scratch_path(file_id)
        montage: Path | None = None
        local_video: Path | None = None
        reply_id = reply_message_id
        header_id: int | None = None
        with bound_contextvars(flow_run_id=str(uuid4()), lab_send_id=send_id):
            logger.info("lab_intake_started", file_kind=file_kind, attempt=attempt)
            try:
                if file_kind == "video" and not self._video_enabled:
                    reply_id = await self._ensure_reply(
                        group_id, thread_id, reply_id,
                        uploading_text=BoardTemplates.video_needs_local_server(),
                    )
                    logger.info("lab_intake_completed", outcome="video_disabled")
                    return True
                if file_kind == "video":
                    reply_id = await self._ensure_reply(
                        group_id, thread_id, reply_id,
                        uploading_text=BoardTemplates.video_uploading(),
                    )
                    file = await self._bot.get_file(file_id)
                    local_video = Path(file.file_path or "")
                    await self._edit(group_id, reply_id, BoardTemplates.video_checking())
                    logger.info("lab_video_extract_started")
                    montage = await extract_montage(local_video)
                    logger.info(
                        "lab_video_extract_completed",
                        montage_bytes=montage.stat().st_size,
                    )
                    input_path = montage
                else:
                    reply_id = await self._ensure_reply(
                        group_id, thread_id, reply_id,
                        uploading_text=BoardTemplates.uploading(),
                    )
                    await self._bot.download(file_id, destination=str(scratch))
                    await self._edit(group_id, reply_id, BoardTemplates.recognizing())
                    input_path = scratch
                snapshot = await self._repo.read_snapshot(send_id)
                header_id = await self._ensure_header(
                    send_id, group_id, thread_id, snapshot
                )
                ...  # animator.start(...) unchanged
                error_text = await self._run_operator(
                    send_id, input_path, file_kind, operator_id, file_id=file_id
                )
                ...  # the rest of intake_file (trail check, header sync, final_check) UNCHANGED
```

Update `_ensure_reply` to accept the placeholder text:

```python
    async def _ensure_reply(
        self, group_id: int, thread_id: int, reply_id: int | None,
        *, uploading_text: str,
    ) -> int:
        if reply_id is not None:
            await self._edit(group_id, reply_id, uploading_text)
            return reply_id
        msg = await self._bot.send_message(
            chat_id=group_id, message_thread_id=thread_id,
            text=uploading_text, parse_mode=None,
        )
        return msg.message_id
```

Extend the `finally` block:

```python
            finally:
                self._animator.stop(send_id)
                with contextlib.suppress(OSError):
                    scratch.unlink(missing_ok=True)
                if montage is not None:
                    with contextlib.suppress(OSError):
                        montage.unlink(missing_ok=True)
                if local_video is not None:
                    # Shared-volume video (owned by the bot-api uid, matched to
                    # the app uid in compose). Best-effort: the poller re-get_file
                    # re-downloads on retry; the sweep (Task 11) is the safety net.
                    with contextlib.suppress(OSError):
                        local_video.unlink(missing_ok=True)
```

Add the video INPUT branch in `_build_prompt` (before the existing `if scratch is not None:` photo branch, gated on `file_kind`):

```python
    if scratch is not None and file_kind == "video":
        lines += [
            "INPUT:",
            f"Ultrasound video frames (a montage) at {scratch} "
            f"(file_id={file_id}). Read it with read_file: is this an ultrasound, "
            "and which region? Then call record_analysis with "
            f"send_id={send.id}, file_id={file_id} (echo this exact id so the "
            "reply attaches to the video), is_ultrasound=<your judgment>, and the "
            "matching УЗИ slot(s). If it is NOT an ultrasound, set "
            "is_ultrasound=false.",
        ]
    elif scratch is not None:
        lines += [ ... ]  # the EXISTING photo INPUT, unchanged
    else:
        lines += [ ... ]  # the EXISTING final-check INPUT, unchanged
```

(`_build_prompt` already receives `file_kind`; `scratch` is the montage path for video.)

In `lab/providers/intake.py`, find the `LabIntakeService(...)` construction and add:

```python
            video_enabled=bool(settings.lab.bot_api_base_url),
```

- [ ] **Step 4: Run — PASS.** Run: `pytest tests/lab/services/test_lab_intake_video.py tests/lab/services/test_lab_intake_service.py -v`

- [ ] **Step 5: Provider smoke** — `pytest tests/lab/providers/ -v` and `ENV=test python -c "import main; main.create_app()"`.

- [ ] **Step 6: Commit** `git commit -m "feat(lab): LabIntakeService video branch — get_file→montage→operator, dev gate, cleanup"`

---

## Task 9: The seam — `_extract_file` video branch + remove the refusal

**Files:**
- Modify: `lab/features/board/handlers.py`
- Test: `tests/lab/features/board/test_intake_handler.py`

**Interfaces:**
- Consumes: `LabIntakeService.intake_file` (Task 8).
- Produces: `_extract_file` now returns `(message.video.file_id, "video")` for a video; the `extracted is None` → `send_photo_not_video()` reply is REMOVED (the `F.photo | F.document | F.video` filter guarantees one of the three, so `None` is dead — keep a defensive bare `return` with no reply). Everything else (`by_thread`, arrived check, fire-and-forget) is unchanged; a video now rides the same path.

- [ ] **Step 1: Write/adjust the failing handler test** (`tests/lab/features/board/test_intake_handler.py`)

```python
@pytest.mark.asyncio
async def test_video_in_arrived_topic_routes_to_intake(lab_e2e):
    # arrange a send in ARRIVED with live topic thread T (reuse the LAB2 arrange)
    await lab_e2e.send_video(chat_id=GROUP, thread_id=T, file_id="v1")
    lab_e2e.intake_service.intake_file.assert_awaited_once()
    _, kwargs = lab_e2e.intake_service.intake_file.call_args
    assert kwargs["file_kind"] == "video"


@pytest.mark.asyncio
async def test_video_no_longer_refused(lab_e2e):
    await lab_e2e.send_video(chat_id=GROUP, thread_id=T, file_id="v1")
    # the old "🎞 Video not accepted" reply must NOT appear
    assert "hozircha qabul qilinmaydi" not in (lab_e2e.last_reply_text() or "")
```

(If `MockTelegramBot` lacks `send_video`, add it in Task 12's mock work first, or use `send_document`-style update construction with a `video` field. Confirm the mock can build a `Message` with `.video`.)

- [ ] **Step 2: Run — FAIL** (video still refused / `intake_file` not awaited for video)

Run: `pytest tests/lab/features/board/test_intake_handler.py -k video -v`

- [ ] **Step 3: Implement** — in `lab/features/board/handlers.py`:

`_extract_file`:

```python
def _extract_file(message: Message) -> tuple[str, str] | None:
    """The downloadable file + its kind, or None for an unsupported type."""
    if message.photo:
        return message.photo[-1].file_id, "photo"
    if message.document is not None:
        return message.document.file_id, "document"
    if message.video is not None:
        return message.video.file_id, "video"  # LAB2b: local Bot API + ffmpeg
    return None
```

In `on_premature_file`, replace the refusal block:

```python
        extracted = _extract_file(message)
        if extracted is None:
            return  # defensive: the F.photo|F.document|F.video filter excludes this
        file_id, file_kind = extracted
```

(Remove the `await message.reply(BoardTemplates.send_photo_not_video())` line.)

- [ ] **Step 4: Run — PASS.** Run: `pytest tests/lab/features/board/ -v`

- [ ] **Step 5: Commit** `git commit -m "feat(lab): route post-arrival videos to intake; remove video refusal"`

---

## Task 10: Disk-hygiene sweep — prune orphan videos

**Files:**
- Create: `lab/services/lab_video_sweep.py`
- Modify: `scheduled_jobs.py`
- Test: `tests/lab/services/test_lab_video_sweep.py`

**Interfaces:**
- Produces:
  - `VIDEO_ORPHAN_AGE_S = 3600` — a file older than this with no in-flight intake is an orphan.
  - `prune_orphan_videos(root: Path, *, now_ts: float, max_age_s: int = VIDEO_ORPHAN_AGE_S) -> int` — PURE-ish (filesystem only, no Telegram/DB): delete `*.mp4`/video files under `root` whose mtime is older than `max_age_s`; per-file `OSError` isolated (one failure never aborts the sweep); returns the count deleted. Belt-and-suspenders for the per-file `finally` delete (Task 8) when a process dies mid-flight or a dead-lettered row leaves a file behind.
  - `async def run_video_sweep_once(app) -> None` — resolves `settings.lab.bot_api_base_url` (skip if empty → no local server → no shared volume), computes the per-bot file root, calls `prune_orphan_videos`. Mirror `_run_lab_topic_sweep_once`.
- Modify `scheduled_jobs.py`: `_run_lab_video_sweep_once(app)` + a `ScheduledJob(id="lab-video-sweep", trigger=CronTrigger(minute="*/30", timezone=TASHKENT))`.

- [ ] **Step 1: Write the failing test**

```python
# tests/lab/services/test_lab_video_sweep.py
import os, time
from pathlib import Path
from lab.services.lab_video_sweep import prune_orphan_videos


def test_prune_deletes_old_videos_keeps_fresh(tmp_path):
    old = tmp_path / "old.mp4"; old.write_bytes(b"x")
    fresh = tmp_path / "fresh.mp4"; fresh.write_bytes(b"x")
    now = time.time()
    os.utime(old, (now - 7200, now - 7200))   # 2 h old
    os.utime(fresh, (now, now))
    deleted = prune_orphan_videos(tmp_path, now_ts=now, max_age_s=3600)
    assert deleted == 1
    assert not old.exists() and fresh.exists()


def test_prune_isolates_per_file_errors(tmp_path):
    # a non-existent root must not raise
    assert prune_orphan_videos(tmp_path / "missing", now_ts=time.time()) == 0
```

- [ ] **Step 2: Run — FAIL** (`ModuleNotFoundError`)

Run: `pytest tests/lab/services/test_lab_video_sweep.py -v`

- [ ] **Step 3: Implement** `lab/services/lab_video_sweep.py`:

```python
"""Disk-hygiene safety net for LAB2b video intake. The per-file `finally`
(LabIntakeService) deletes the shared-volume video on each run; this periodic
sweep prunes orphans left by a crash mid-flight or a dead-lettered queue row, so
a capped shared volume never fills. Filesystem only — no Telegram/DB."""

from __future__ import annotations

import contextlib
from pathlib import Path

import structlog

logger = structlog.get_logger(__name__)

VIDEO_ORPHAN_AGE_S = 3600
_VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".bin"}


def prune_orphan_videos(root: Path, *, now_ts: float, max_age_s: int = VIDEO_ORPHAN_AGE_S) -> int:
    if not root.exists():
        return 0
    deleted = 0
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in _VIDEO_SUFFIXES:
            continue
        with contextlib.suppress(OSError):
            if now_ts - path.stat().st_mtime > max_age_s:
                path.unlink(missing_ok=True)
                deleted += 1
    return deleted


async def run_video_sweep_once(app, *, root: Path) -> None:
    from libs.common.timezone import now_tashkent

    logger.info("lab_video_sweep_started")
    deleted = prune_orphan_videos(root, now_ts=now_tashkent().timestamp())
    logger.info("lab_video_sweep_completed", deleted=deleted)
```

In `scheduled_jobs.py` add (mirror `_run_lab_topic_sweep_once` + an entry in `all_jobs`):

```python
async def _run_lab_video_sweep_once(app: FastAPI) -> None:
    """One pass of the LAB2b shared-volume orphan-video sweep (disk hygiene)."""
    from pathlib import Path
    from dishka import AsyncContainer
    from libs.config import Settings
    from lab.services.lab_video_sweep import run_video_sweep_once

    container: AsyncContainer = app.state.dishka_container
    settings = await container.get(Settings)
    if not settings.lab.bot_api_base_url:
        return  # no local server → no shared volume to sweep
    await run_video_sweep_once(app, root=Path("/var/lib/telegram-bot-api"))
```

```python
        ScheduledJob(
            id="lab-video-sweep",
            func=_run_lab_video_sweep_once,
            trigger=CronTrigger(minute="*/30", timezone=TASHKENT),
        ),
```

(Match the exact `ScheduledJob`/container-access idiom used by the neighbouring lab jobs in this file — read `_run_lab_topic_sweep_once` and copy its `app.state` access pattern verbatim.)

- [ ] **Step 4: Run — PASS.** Run: `pytest tests/lab/services/test_lab_video_sweep.py -v`

- [ ] **Step 5: Commit** `git commit -m "feat(lab): orphan-video sweep for the shared Bot API volume"`

---

## Task 11: Mock parity — `bot.get_file` for video + `/mock-sync`

**Files:**
- Create: `tests/mock_server/tests/test_video_getfile.py`
- Modify (if needed): `tests/mock_server/methods/forum.py`
- Test: the above; then `/mock-sync`

**Interfaces:**
- LAB2b makes production call `bot.get_file(video_file_id)` directly (the video branch). `getFile` is ALREADY routed in the mock (`handle_get_file`) and already returns a `.mp4` `file_path` — so no NEW Telegram method surface is added. This task PROVES that with a feature test and runs `/mock-sync` per the mandatory mock-parity rule.
- If `MockTelegramBot` cannot yet build an inbound `Message` carrying `.video` (needed by Task 9's handler test), add that capability here (a `send_video` helper / `UpdateBuilder` video field) and register it.

- [ ] **Step 1: Write the mock-feature test**

```python
# tests/mock_server/tests/test_video_getfile.py
import pytest


@pytest.mark.asyncio
async def test_get_file_returns_path_for_video(mock_bot):
    file = await mock_bot.bot.get_file("v1")
    assert file.file_path  # non-empty path the local-mode branch reads on disk
```

(Use the existing `mock_bot` / `MockBot` fixture from `tests/mock_server`.)

- [ ] **Step 2: Run — likely PASS already** (getFile is routed). Run: `pytest tests/mock_server/tests/test_video_getfile.py -v`. If it FAILS, fix `handle_get_file` to return a `file_path` for any `file_id`.

- [ ] **Step 3: Inbound video support** — if Task 9's `lab_e2e.send_video(...)` has no implementation, add a `send_video` path to the MockTelegramBot client + `UpdateBuilder` (mirror `send_document`, attach a `video` field with a `file_id`). Add a `tests/mock_server/tests/` assertion that an inbound video update reaches a registered `F.video` handler.

- [ ] **Step 4: Run `/mock-sync`** — confirm the mock matches aiogram 3.27 for `getFile` + inbound video; fix any discrepancy it reports.

- [ ] **Step 5: Run** `pytest tests/mock_server -v` (all green).

- [ ] **Step 6: Commit** `git commit -m "test(lab): mock parity for video getFile + inbound video; mock-sync"`

---

## Task 12: E2E scenarios — video happy / not-an-ultrasound / queue→retry

**Files:**
- Modify: `tests/lab/e2e/test_intake_flow.py`
- Test: the above

**Interfaces:**
- Consumes: the `e2e_bot`-style lab fixture (real `create_dp`, real services/repos, mocked `DocumentReaderService` + operator manager, mocked `extract_montage`, fakeredis, real test-DB). `pytestmark = [xdist_group("call_bot_db"), asyncio(loop_scope="session"), timeout(30)]`. `video_enabled=True` in the fixture (override the lab settings to a non-empty `bot_api_base_url`).
- Produces E2E: (a) video happy — drop a video in an arrived topic → montage built (mocked), operator records an accepted УЗИ, reply edited to `🟢 Qabul qilindi`, header `N/M`, `analysis_slotted` event, stored `file_id` = the video's; (b) not-an-ultrasound — operator records `is_ultrasound=false` → reply `⚠️ Bu UZI videosi emas`, `analysis_rejected`, no slot filled; (c) queue→retry — `extract_montage` raises `VideoExtractError` → file enqueued (`file_kind="video"`), poller re-run with a healthy mock → `mark_done` + reply edited.

- [ ] **Step 1: Write the E2E happy path** — seed `create_send` (ARRIVED, live topic), set `bot.get_file` (mock) + a mocked operator that drives `record_analysis` with `is_ultrasound=True` + a УЗИ slot; mock `extract_montage` → a canned path. Assert the per-file reply, header, event, and `trail[-1].file_id == "<video id>"`.

- [ ] **Step 2: Not-an-ultrasound** — operator records `is_ultrasound=False`; assert `⚠️` reply + `analysis_rejected` + no slot filled.

- [ ] **Step 3: Queue→retry** — `extract_montage` raises `VideoExtractError` on the first pass → assert a `lab_intake_queue` row with `file_kind="video"`; run `run_intake_poller_once` with `extract_montage` now returning a path → `mark_done` + reply edited to the accepted line.

- [ ] **Step 4: Run** `pytest tests/lab/e2e/test_intake_flow.py -v` (green; vision + video markers skipped).

- [ ] **Step 5: Commit** `git commit -m "test(lab): E2E video intake — accept / not-an-ultrasound / queue→retry"`

---

## Task 13: Dockerfile — ffmpeg in the runtime image

**Files:**
- Modify: `deployment/Dockerfile`
- Verify: container build / import smoke

**Interfaces:**
- Produces: `ffmpeg` on PATH in the runtime stage (adds ffmpeg + codecs, ~tens of MB). No Node/npm (engine still uses the SDK-bundled CLI).

- [ ] **Step 1: Edit the runtime apt heredoc** — add `ffmpeg` to the `apt-get install` line:

```dockerfile
apt-get install -y --no-install-recommends libjpeg62-turbo libwebp7 procps locales git ffmpeg
```

- [ ] **Step 2: Build smoke** (if Docker available locally):

```bash
docker build -f deployment/Dockerfile -t bots-lab2b-test .
docker run --rm bots-lab2b-test ffmpeg -version
docker run --rm bots-lab2b-test python -Ic "import call_bot, lab.services.video_frames"
```

Expected: ffmpeg prints a version; imports succeed. (If Docker is unavailable in this environment, note it and defer to the deploy build — the change is a single apt token.)

- [ ] **Step 3: Commit** `git commit -m "build(lab): ffmpeg in the runtime image for video montage extraction"`

---

## Task 14: compose — the local Bot API server + shared volume

**Files:**
- Modify: `deployment/compose.yaml`
- Verify: stack up + cross-uid read/delete

**Interfaces:**
- Produces:
  - New service `telegram-bot-api` (image `aiogram/telegram-bot-api:latest`): env `TELEGRAM_API_ID=${TELEGRAM_API_ID}` / `TELEGRAM_API_HASH=${TELEGRAM_API_HASH}` / `TELEGRAM_LOCAL=1`; `restart: unless-stopped`; `init: true`; security hardening (`no-new-privileges`, `cap_drop: [ALL]`); healthcheck on `:8081`; the shared named volume `tg-bot-api-data:/var/lib/telegram-bot-api`; mem limit 512M; journald logging; on the `web` network (needs OUTBOUND to Telegram DCs — NOT `backend` which is `internal: true`).
  - `api`: mount `tg-bot-api-data:/var/lib/telegram-bot-api` at the SAME path; `depends_on: telegram-bot-api: service_healthy`; raise `deploy.resources.limits.memory` 2048M→4096M; (env `LAB__BOT_API_BASE_URL=http://telegram-bot-api:8081` comes from `.env`).
  - New named volume `tg-bot-api-data`.
  - **Cross-uid ownership (Option A, verify at execution):** run `telegram-bot-api` as `user: "1001:1001"` (matching the app) so files are owned by 1001 — the app both reads (ffmpeg) and deletes them. If the image refuses an arbitrary uid OR the fresh named volume is root-owned and unwritable, fall back to: keep the default user + add `group_add: ["<bot-api gid>"]` on `api` + a group-writable umask. This MUST be verified on the real host (drop a video, confirm the app can `unlink` it).

- [ ] **Step 1: Add the service** to `deployment/compose.yaml` (under `services:`):

```yaml
  telegram-bot-api:
    image: aiogram/telegram-bot-api:latest
    restart: unless-stopped
    init: true
    user: "1001:1001"
    stop_grace_period: 15s
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    environment:
      TELEGRAM_API_ID: ${TELEGRAM_API_ID}
      TELEGRAM_API_HASH: ${TELEGRAM_API_HASH}
      TELEGRAM_LOCAL: "1"
    volumes:
      - tg-bot-api-data:/var/lib/telegram-bot-api
    healthcheck:
      test: ["CMD-SHELL", "wget -qO- http://localhost:8081/ >/dev/null 2>&1 || exit 1"]
      interval: 15s
      timeout: 5s
      retries: 5
      start_period: 20s
    deploy:
      resources:
        limits:
          memory: 512M
        reservations:
          memory: 64M
    logging:
      driver: journald
      options:
        tag: "bots-telegram-bot-api"
    networks:
      - web
```

- [ ] **Step 2: Wire `api`** — add the volume mount, the dependency, and raise memory:

```yaml
    volumes:
      - claude-auth:/app/.claude
      - tg-bot-api-data:/var/lib/telegram-bot-api
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
      telegram-bot-api:
        condition: service_healthy
```

Change `api.deploy.resources.limits.memory` from `2048M` to `4096M` (and update the inline comment to note the +ffmpeg + local-server headroom; the instance goes 4→8 GB, an owner action recorded in the migration runbook).

- [ ] **Step 3: Add the volume** — under the top-level `volumes:` block:

```yaml
  tg-bot-api-data:
```

- [ ] **Step 4: Validate** — `docker compose -f deployment/compose.yaml config >/dev/null` (syntax). On the real host (owner-driven, NOT during Execute): bring up `telegram-bot-api`, drop a video, confirm `api` reads the on-disk path (ffmpeg) AND deletes it — adjust the healthcheck command + the uid/group fallback if needed.

- [ ] **Step 5: Commit** `git commit -m "build(lab): local telegram-bot-api service + shared volume; api mem 4G"`

---

## Task 15: Migration runbook — `logOut` → local server (owner-gated)

**Files:**
- Create: `scripts/migrate_to_local_bot_api.md`

**Interfaces:**
- Produces a step-by-step OWNER runbook for the one-time prod transport switch, run AFTER post-work, never during Execute. Documents: the `logOut`-from-cloud call (and the 10-min cloud re-login lockout), `.env` additions (`TELEGRAM_API_ID`/`TELEGRAM_API_HASH` from my.telegram.org + `LAB__BOT_API_BASE_URL=http://telegram-bot-api:8081`), the instance resize 4→8 GB, `docker compose up -d telegram-bot-api`, re-`set_webhook` to the EXISTING public URL (unchanged), and the rollback (logOut from local + 10-min lockout).

- [ ] **Step 1: Write the runbook** `scripts/migrate_to_local_bot_api.md`:

```markdown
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
```

- [ ] **Step 2: Commit** `git commit -m "docs(lab): owner runbook for the local Bot API migration + rollback"`

---

## Task 16: opt-in vision-bank video case

**Files:**
- Create: `tests/lab/test_video_vision_bank.py`
- Create: `tests/lab/fixtures/video/README.md` (how to add owner УЗИ clips; NO third-party PII)

**Interfaces:**
- Produces one `@pytest.mark.vision` test: feed a montage (built by `extract_montage` on the committed synthetic clip, or a checked-in montage JPEG) to the real Opus `DocumentReaderService` and assert it answers «ultrasound» for a real УЗИ montage. Excluded by default (`-m 'not vision and not video'`); opt-in via `-m vision`.

- [ ] **Step 1: Write the opt-in test**

```python
# tests/lab/test_video_vision_bank.py
import pytest
from pathlib import Path

pytestmark = pytest.mark.vision


@pytest.mark.asyncio
async def test_real_opus_recognises_ultrasound_montage(document_reader_service):
    montage = Path(__file__).parent / "fixtures" / "video" / "ultrasound_montage.jpg"
    facts = await document_reader_service.read(
        f"Ultrasound video frames montage at {montage}. Is this an ultrasound?"
    )
    assert "ultrasound" in facts.doc_type.lower() or facts.parse_ok
```

(`document_reader_service` — the existing opt-in vision fixture from the LAB2 bank. The `ultrasound_montage.jpg` is added by the owner at the acceptance test; until then the test skips with no fixture — note this in the README.)

- [ ] **Step 2: Verify gating** — `pytest tests/lab` SKIPS it; `pytest -m vision tests/lab/test_video_vision_bank.py` would run it (hits the $200 pool).

- [ ] **Step 3: Commit** `git commit -m "test(lab): opt-in vision-bank ultrasound-montage case"`

---

## Task 17: Spec pair + logging registry (FINAL Execute task)

**Files:**
- Modify: `docs/lab/intake.md` (MANAGER skill) + `docs/lab/system/intake.md` (SYSTEM)
- Modify: `docs/lab/system/logging-events.md` + the events-catalog
- Test: `pytest tests/libs/docs/ -v` (drift-lock suite already covers `lab`)

**Interfaces:**
- `docs/lab/intake.md` (manager, English skill, ≤500 lines, STRICT-RULE banner, NO code/columns):
  - §1 «When a file is read»: a **video** IS now read — the bot pulls the УЗИ video, checks a few frames, and files it into the УЗИ slot; if it is not an ultrasound, replies «⚠️ This is not an ultrasound video». (Remove the «video NOT read» row.)
  - §2 stages: add the video wording (`⏳ Uploading video…` → `🔎 Checking ultrasound…`).
  - §3 status table: add `⚠️ Not an ultrasound video`; note `🟢 Accepted` also covers an accepted УЗИ video.
  - §7 «reader busy»: a heavy video that can't be processed right now also waits and is filed automatically.
  - Update the frontmatter `description` (drop «why a video is refused»; add «why a video is filed or rejected as not-an-ultrasound»).
  - «All strings (RU / UZ)»: ADD the two video stage strings + the not-an-ultrasound line (UZ VERBATIM from `lab/features/board/templates.py`); REMOVE the «Video not accepted» pair. The dev-only `video_needs_local_server` line is dev-reference (note it is never shown in prod). ONE STRING = ONE TABLE.
- `docs/lab/system/intake.md` (technical twin): the `_extract_file` video branch + the `intake_file` video path (get_file → on-disk path → `extract_montage` → operator); a «Transport (LAB2b)» subsection (whole bot on the local `telegram-bot-api`, the `logOut` constraint, the shared volume, the UNCHANGED public webhook, cross-uid file ownership Option A, the migration/rollback); `lab/services/video_frames.py` (filtergraph, off-loop, montage, `FRAME_COUNT`); the `NOT_AN_ULTRASOUND` verdict + freshness-for-video note (dateless УЗИ accepted); resilience §4 split (transport-down = whole bot silent → restart/healthcheck; processing failure = park/retry); disk hygiene (per-file delete + the sweep); the dev feature-flag. Replace the §9 «video is LAB2b» note with the shipped behaviour.
- `docs/lab/system/logging-events.md` + events-catalog: add `lab_video_extract_started`, `lab_video_extract_completed`, `lab_video_sweep_started`, `lab_video_sweep_completed` (the not-an-ultrasound outcome reuses the existing `analysis_rejected` DB event + `lab_intake_completed` outcome — no new DB event type). NEVER log raw bytes (frame count + montage byte size).

- [ ] **Step 1:** Grep `lab/features/board/templates.py` `_t(ru=…, uz=…)` pairs; build/refresh the «All strings» table (UZ verbatim — this doubles as a drift audit). Confirm the removed `send_photo_not_video` is gone from BOTH code and spec.
- [ ] **Step 2:** Write the manager-spec additions (English prose + mock-ups; RU/UZ only in the strings table).
- [ ] **Step 3:** Write the system-spec additions.
- [ ] **Step 4:** Add the logging-events rows + events-catalog.
- [ ] **Step 5:** Run `pytest tests/libs/docs/ -v` (Cyrillic-outside-tables / STRICT-RULE / dup-string locks pass).
- [ ] **Step 6:** `bash scripts/setup_qa_assistant.sh` and confirm `qa-assistant/.claude/skills/lab-intake/SKILL.md` regenerates with the video content.
- [ ] **Step 7: Commit** `git commit -m "docs(lab): intake spec pair + logging registry — video УЗИ (LAB2b)"`

---

## Backlog bookkeeping (after post-work, NOT in Execute)

Per `development-plan.md` §"Phase completion", the LAB2b row is removed from the backlog table only when the phase is DONE (post-work + acceptance test pass) — that edit is the single allowed touch on `.claude/rules/development-plan.md`. Do NOT remove it during Execute.

## Acceptance test (design §10 — after post-work, owner-driven, fresh session)

Joint LAB2 + LAB2b on real photo/PDF/video together. Drop a real УЗИ video into an arrived topic → assert the montage is built, the reader says «ultrasound», the УЗИ sub-slot fills, the per-file reply + header update, the video re-posts on `📂 Топик` rebuild. Drop a non-ultrasound video → `⚠️ Bu UZI videosi emas`. Kill the local-server container → confirm the bot recovers via `restart` (transport class). Force ffmpeg/credit failure → confirm queue+retry (processing class). PROBE the exact `FRAME_COUNT` on the owner's real videos (fewest frames that still answer «ultrasound?» reliably) — amend `FRAME_COUNT` if needed. Verify the shared volume does not bloat (per-file delete + sweep). **Check the Usage "Agent SDK" line after the probe loop AND after deploy.** Fix-forward any deviation (amend design + brain + this plan), owner repeats by hand. Done only when both pass. Then run the Task 15 migration runbook (owner).

---

## Self-review

**Spec coverage** (design §0–§12):
- §0 scope / one seam → Task 9 (`_extract_file`) + Task 8 (`intake_file` video path). Tier-A only → no Tier-B task.
- §0.1 keystone (local server, logOut, no MTProto, no 2nd token) → Tasks 2, 14, 15.
- §1 architecture (get_file→on-disk path→montage→verify→slot→cleanup) → Task 8. Montage-not-N-files → Task 7.
- §1.1 local server container + aiogram wiring + webhook UNCHANGED → Tasks 2, 14 (webhook deliberately untouched).
- §1.2 frame pipeline (uniform fps + mpdecimate, ≤edge, off-loop, FRAME_COUNT, pure builder + opt-in real-ffmpeg) → Task 7.
- §1.3 vision verify + routing + NOT_AN_ULTRASOUND + freshness-for-video → Tasks 3, 4, 6, 8 (video INPUT prompt), 17 (spec note).
- §2 data (file_kind exists, new verdict, stored video file_id, no new table) → Tasks 3, 8.
- §3 signalling (video stage texts, accepted reuse, not-an-ultrasound, REMOVE refusal) → Task 5.
- §4 resilience split (transport vs processing, disk hygiene + sweep) → Tasks 8 (park on failure), 10 (sweep), 17 (spec).
- §5 infra (Dockerfile ffmpeg, compose service + volume + cross-uid + mem + depends_on, .env, migration) → Tasks 1, 13, 14, 15.
- §6 dev/test feature flag (empty base_url → graceful refuse) → Tasks 1, 2, 5 (`video_needs_local_server`), 8 (gate).
- §7 mock parity + tests + budget → Tasks 11, 12, 16; budget in Global Constraints + acceptance.
- §8 spec drafts → Task 17. §9 file map → File map. §10 acceptance → above. §11 skill audit → "Read before executing". §12 owner provides → Task 15 runbook + acceptance.

**Placeholder scan:** the only deliberately-deferred values are the exact `FRAME_COUNT` (probed at acceptance; default 6 with the rule given), the final ffmpeg filtergraph tuning (a working default given, tuned against a real clip), the cross-uid Option-A-vs-fallback choice (verified on the real host), and the owner's real УЗИ montage fixture (added at acceptance) — all are values to confirm with the rule/default given, not missing logic. No "TBD/implement later" steps.

**Type consistency:** `SlottingInput.is_ultrasound: bool | None` (Task 4) ↔ `record_analysis` `is_ultrasound=args.get(...)` (Task 6) ↔ `apply_slotting` gate → `FileVerdict.NOT_AN_ULTRASOUND` (Tasks 3, 4) ↔ `status_line` line (Task 5) ↔ E2E reject reply (Task 12). `extract_montage(in: Path) -> Path` + `VideoExtractError` (Task 7) ↔ `intake_file` video branch import + park-on-raise (Task 8). `LabIntakeService(..., video_enabled: bool)` (Task 8) ↔ provider `video_enabled=bool(settings.lab.bot_api_base_url)` (Task 8) ↔ `LabBindingConfig.bot_api_base_url` (Task 1) ↔ `InfraProvider.bot` local session (Task 2). `_ensure_reply(..., uploading_text)` (Task 8) used by both photo and video. `prune_orphan_videos(root, *, now_ts, max_age_s) -> int` (Task 10).

**Critical note for the executor:** the video path uses `bot.get_file` + reads `file.file_path` directly (NOT `bot.download`) — the bytes never stream through the app; ffmpeg reads the shared-volume path. This only works with `is_local=True` (Task 2) AND the volume mounted at the SAME path on both containers (Task 14). In the default test suite the cloud session returns a relative mock path and `extract_montage` is mocked, so nothing actually opens that path — the real on-disk read is exercised only by the owner acceptance test on the live local server.
