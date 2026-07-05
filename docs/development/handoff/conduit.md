# Hand-off — medtrack conduit (foundation-first redesign)

> Cross-session hand-off for the medical conduit. A fresh `/clear`'d session reads THIS file first,
> then acts. Updated + committed at the end of every cycle step. Backlog row:
> `docs/development/backlog.md` → ### medtrack. Freely editable + auto-committed.
> SEEDED 2026-07-02 when the conduit was RE-DESIGNED foundation-first (owner brainstorm).
> This REPLACES the old `lab3-manager-wiring.md` hand-off (deleted).
> LANGUAGE: this hand-off (and every dev-cycle artifact) is English-only (owner rule 2026-07-03).

## State
- **Conveyor-0 · Foundation — DESIGN DONE** → `docs/development/plans/2026-07-02-conduit-0-foundation-design.md`.
  SOLE source of truth. Now includes **§9А** (doctor-verdict + analysis-data, first stage;
  collision-checked against §3/§6/§7/§8/§9/§10/§15). It has NO own Plan/Execute — it is built inside the phases.
- **Future project "AI verdict (doctor copy)"** — DESIGN (ROADMAP) → `2026-07-02-ai-verdict-design.md`
  (precondition = the §9А corpus has accumulated; a backlog row exists). NOT built now.
- **harvest — DONE 2026-07-02:** 2000 messages · 1328 files · 29 GB in `others/harvest/data/` on LAB
  (git-ignored, NOT in git). `roles.json` labelled (incl. 2 former managers = manager). Findings: ~65 direct
  media→verdict pairs (golden-set seed; more without a reply link), donor threads exist, AMH lives inside
  the blood PDF panels (not in text), 74 ultrasound videos (29.5 GB). Script `others/harvest/harvest.py`
  (resumable — a re-run tops up).
- Phases queued: ~~harvest~~ DONE → **Conveyor-1 Analyses** (SPLIT into 1a/1b/1c/1d; **1a+1b+1c
  COMPLETE 2026-07-04; 1d Design+Plan DONE 2026-07-05 → 1d NEXT (Execute)**) → 2 Doctor
  → 3 Treatment → 4 Other.

## Conveyor-1 SPLIT into 4 sub-phases (2026-07-03, agreed with owner)
The Conveyor-1 build-map as a monolith is forbidden (`dev-design` §9) → 4 sub-phases, each its own cycle:
- **1a · Foundation "vision + capture + storage"** — **COMPLETE 2026-07-03** (Design→Plan→Execute→Post-work;
  suite 5435✓; post-work `0fa58fde`; NOT deployed). Its design + plan are deleted — `git log` is the archive.
- **1b · Manager brain — PLUMBING — COMPLETE 2026-07-04** (Design→Plan→Execute→Post-work; suite
  5442✓ 1xfail; post-work fixes `5160750e`; NOT deployed). Its design + plan are DELETED — `git log`
  is the archive. Scope shipped: (1) unify the 2
  normalizer subclasses onto `SurfaceConfig` — a `build_normalizer_config` builder + a NEW
  `SurfaceConfig.memory_namespace` field; register surfaces `MANAGER_ANALYSES` + `TREATMENT` pointing at
  the EXISTING `potential-normalizer` brain (**the `manager-operator` IS that brain — no new folder**);
  the two Dishka keys + the ≈20 flow injections + `NormalizerKillMiddleware` STAY untouched. (2) author
  `conductor.md` (**NOT attached in 1b** — attached in 1c). (3) enum-cleanup (owner-proposal #2):
  `FileRecord.category`/`.source` → enums coerced in `file_record_from_row`; `LlmUsageRecorder.record`
  provider/surface/purpose → enums + a small `LlmPurpose`; thread `Surface` through the vision read path.
  **BEHAVIOUR-NEUTRAL · NO DB migration · NO user-visible change.** Carries proposal #7 (PyCharm lint on
  the 1a diff). **The `managers` split MOVED OUT (Option B, owner 2026-07-03):** `lab_partners` → 1c;
  `doctor_partners`/`nurses`/`doctor_nurse` → Conveyor-2 — each built at its FIRST reader, not
  speculatively in 1b (the manager brain is tool-less here → reads no partner table). Foundation §9
  end-state (full split) unchanged; §17 build-map already scopes the split to Conveyor-1 broadly.
- **1c · Producer (D1–D4) — COMPLETE 2026-07-04** (Design→Plan→Execute→Post-work `5ea1ccff`; suite
  5559✓ 1xfail; NOT deployed, big-bang §17). Shipped: buttonless brain-conducted producer
  (`brain_dialog` engine in `libs/flows/` with 6 lab-ready seams + dialog-collapse), 4 MCP tools
  (`send_to_lab`/`link_by_passport`/`set_switch_program`/`search_identity`) with code seatbelts,
  `SENT_TO_LAB` event, `contact_passports`+DOB+MRZ (mig conduit/003, C-Exec-1), `lab_partners` split
  (mig call_bot/019), `libs/lab_link` port (mig lab/003 + Post-work lab/004 FK fix + conduit/004
  indexes), conductor.md attach + `dialog-output.md`, md→HTML links, vision parser hardening.
  The DESIGN `docs/development/plans/2026-07-04-conduit-1c-producer-design.md` STAYS until 1d
  (the 1d lab-engine migration reads it); the 1c PLAN is deleted — `git log` is the archive.
- **1d · Receive + Q&A + analysis data** — lab events → fold, deviations / colours / 💬 badge, composer §5,
  `deliver_to_topic`; §9А(в) analysis data (`record_analysis` / `Slot.parameters` + `unit` /
  `reference_range`-as-printed / `lab_source` / `ref_version` / `extraction_confidence`, FHIR form from
  `fhir.resources`).
  **+ (owner-fixed 2026-07-04 at 1c Design): migrate the LAB surface onto the `brain_dialog` engine** —
  the lab adapter over the engine's six seams (chat target = group+topic, dialog_key = topic/send,
  collapse = draft-cleanup policy, input feed = the intake queue); the engine ships in 1c proven on the
  manager producer; 1d also replaces the transitional ACTIVE-stage manual flows (🟢 Сдала / 📅 / ❌
  buttons) with the brain + receive events (D5b semantics).
  **+ GCS-failure reconciliation (moved here from 1a — owner 2026-07-03, folds with the linking copy+delete):**
  a background job that (a) re-uploads `files` rows left with `gs_uri=NULL` after a GCS-upload failure
  (crash/outage between `capture`'s insert and `set_gs_uri`, or a swallowed `GoogleAPIError`/`GoogleAuthError`)
  and (b) reaps orphan GCS objects whose row never got a `gs_uri`. Until then a GCS-upload-failed file simply
  PARKS + is retried by the intake poller (the file is not lost — `telegram_file_id` remains). RELATED
  code-review finding (F1): the lab `read_file` path rebuilds `FileRef` from the row with `local_path=None`,
  so on the failed turn NEITHER eye can read it — the true "no-GCS → read the local disk copy" fallback needs
  either the row to persist a local path OR this re-upload job. Design it here. **While reworking `FileRef`
  here, also settle owner-proposal #3: `FileRef.size` is unused + fabricates `0` on the DB path → drop it or
  make it `int | None`.**
  **+ Vision infra-error escalation to the error topic (owner-decided 2026-07-03 — a MUST before the big-bang
  deploy):** build the full agreed spec in "## ⚠️ Owner — proposals" item 1 (shared vision-layer
  `DocumentFacts.infra_error` cause + the 4-line message taxonomy + throttle via Redis `SET nx ex`, key
  source+cause, `ex=3600` / 1h, first-hit-instant, credit/auth "serious → immediately", per-surface
  kill-switch). Design + build it in this sub-phase.
  **+ TWO producer seatbelt gaps found post-1c (owner-directed 2026-07-04 — design them here):**
  (a) **`confirmed` flag in ToolContext.** Nothing in CODE stops the brain from calling a WRITE
  tool (`send_to_lab`/`link_by_passport`/`set_switch_program`) mid-dialog, BEFORE the manager
  pressed ✅ — the "writes only after confirm" rule lives only in the brain's text rules today
  (`8-producer.md`). Fix: the adapter sets `ToolContext.confirmed=True` ONLY on the ✅
  (`CONFIRMED`) turn; every write tool refuses when it is not set (read-only tools unaffected).
  ~15 lines + tests; retrofit the lab write tools in the same pass when the lab moves onto the
  `brain_dialog` engine here.
  (b) **The ✅ outcome check verifies PRESENCE, not CONTENT.** The snapshot proves "a trace
  appeared in the DB", not "the trace matches what the confirm screen showed" — the brain could
  display «придёт 5 июля» yet call the tool with the 6th. Design a deterministic content
  cross-check: compare the new `SENT_TO_LAB` payload's cheap keys (appointment_date · lab_id ·
  program) against what the confirm carried; mismatch → ERROR to the topic + banner instead of
  the success toast.
- golden-set / `reason_code` seeding is folded into each sub-phase's Post-work, not a separate sub-phase.

## Conveyor-1b — COMPLETE 2026-07-04 (Design→Plan→Execute→Post-work; reference only)
Design + plan are DELETED (`git log` is the archive: design `f6129429`, plan `834c3d92`, Execute
`28a13555`…`a1bf19a4`, Post-work `5160750e`). Behaviour-neutral, NOT deployed (big-bang §17).

**POST-WORK SUMMARY (2026-07-04, commit `5160750e`).** Strict sequential gate ran clean and mostly
CONFIRMED the Execute shift-left pass rather than repairing. Steps: 0 verify (5439✓ at entry; no
reward-hacking — the re-pointed drift-lock is strengthened, not weakened) · 1 lint (ruff + full-repo
mypy 505 files clean; PyCharm leg skipped — IDE MCP down, proposal #7) · 2 gates (`/db-audit` clean —
enum `.value` byte-identical, no SQL/migration change; `/mock-sync` & `/e2e` not triggered; `/perf`
neutral; 4 specs + `conductor.md` re-verified against code) · 3 test-quality (added a C4 fail-loud
guard test, parametrized over category+source) · 4 audit (radon A2.42, vulture/bandit/pip-audit clean,
gitleaks no leaks) · 5 review-pr (6 orthogonal subagents on `8ef964c8..HEAD`). Review triage:
**FIXED** — persisted the §2.7 Opus/pool/tools behaviour-neutrality guard on both provider-resolution
tests (was only a manual Execute spot-check; a dropped `cfg.model` forward would silently downgrade to
the Sonnet class default with the grep still green), the None-surface→DOCUMENT_READER fallback test,
and a `max_turns` comment-accuracy fix. **DEFERRED (owner call, unchanged)** — the `memory: bool`
redundancy (= Execute code-review finding [3]) was independently corroborated by the type-design
reviewer (unrepresentable illegal state + the provider assert becomes dead code) but STAYS deferred:
collapsing it edits `libs/providers/vision.py` + both other builders = out-of-1b scope. The `Surface`
name-collision (already aliased `MemoryNamespace`) + loosely-typed `tools: str` are pre-existing 1a,
also deferred. Final verify: 5442✓ 1xfail, mypy 505 clean. Full step ledger: `docs/development/ledger.md`.

### Original Execute context (kept for 1c/1d reference)
8-task TDD plan; Execute Clarify log had an added **C3b** discovery.
- [x] Design · commit `f6129429`
- [x] Plan · commit `834c3d92`
- [x] Execute · commits `28a13555` … `a1bf19a4`
- [x] Post-work · commit `5160750e` (fixes) + this docs commit (close)

**EXECUTE SUMMARY (2026-07-04).** All 8 tasks shipped BEHAVIOUR-NEUTRAL; **suite 5439 passed, 1 xfailed**;
full-repo `mypy libs apps` (505 files) CLEAN; ruff clean. Behaviour-neutrality spot-check confirmed both
managers resolve `model=opus` · `session_store._surface == "norm"` · `pool is DEFAULT_POOL` · `tools=""` ·
`DENY_ALL_FS` · brain injected. **NOT deployed / NOT pushed** (big-bang §17). Shipped: `SurfaceConfig`
gained `memory_namespace` (typed `MemoryNamespace | None`, the store's `Literal["qa","norm"]`);
`build_normalizer_config` builder; both normalizer providers built from it registering
`MANAGER_ANALYSES`/`TREATMENT` (2 Dishka keys + ≈20 flow injections + kill-middleware UNCHANGED);
`ai/common/rules/conductor.md` authored (NOT attached — 1c); enum-typed `FileRecord`/`insert`/`capture`
(coerce at the DB boundary, fail-loud C4), the vision read path incl. the `VisionReader` PORT
(`read(*, …, surface: Surface)`), and `LlmUsageRecorder.record` (+ new `LlmPurpose`); 4 system specs synced.

**EXECUTE DEVIATIONS from the plan (both justified, in git history):**
- **C3b (added to the plan Clarify log).** Two MORE container tests — `test_providers.py` +
  `test_other_service_provider.py` — build `make_async_container(_StubInfra(), *get_all_providers())`;
  Dishka validates the WHOLE graph at BUILD time, so the new `claude_pool: ClaudePool` dep made the
  build raise `GraphMissingFactoryError` (11 errors) even though these tests never resolve the
  normalizer. Fixed by adding `ClaudePoolProvider()` to both fixtures (same standalone provider as C3).
- **Task 7 extra:** also fixed the two stale test paths in `read-file-service.md`'s Tests section
  (`tests/libs/services/…`/`tests/libs/mcp/…` → `tests/libs/llm/…`) — a file already being edited.

**CODE-REVIEW (`/code-review` workflow, high, `8ef964c8..HEAD`) — 4 findings, all triaged:**
- **[0] CONFIRMED bug → FIXED (`a1bf19a4`).** The `VisionReader` Protocol port
  (`libs/vision/reader.py`) was left `surface: str` while both readers + the caller moved to
  `Surface` → `mypy libs/providers/vision.py` failed (2 errors, `arg-type`). The per-task mypy only
  checked EDITED files, not the consumer `providers/vision.py`; the FULL-REPO mypy now added to the
  gate catches it. Fixed the port → `surface: Surface`; full-repo mypy clean.
- **[1] PLAUSIBLE = the intentional C4 fail-loud** (`file_record_from_row` coerces category/source →
  ValueError on an out-of-enum value). DELIBERATE + owner-decided (proposal #2): column is `NOT NULL`,
  `files` is new + undeployed, 1a only writes `'unclassified'`; the reviewer's cross-deploy concern
  doesn't apply (conduit is big-bang single-deploy §17). Forward-compat discipline = add-member-first.
  No change.
- **[2] cleanup (CONFIRMED) — NOT actioned (plan-deliberate).** The two normalizer `@provide` blocks are
  near-identical; the plan Task 2 wrote them out IN FULL on purpose ("do NOT copy one for the other")
  and project DRY = rule-of-three (only 2 sites). Optional future helper — owner call.
- **[3] cleanup (PLAUSIBLE) — NOT actioned (out of 1b scope).** `memory: bool` is now derivable from
  `memory_namespace`; but `memory` is a PRE-EXISTING 1a field set by all three builders — collapsing it
  is speculative + touches out-of-1b code. Optional future cleanup — owner call.

**PLAN-SESSION resolutions (closed forks — the plan's Clarify log C1–C8; do NOT re-open at Execute):**
- **C1** `SurfaceConfig.memory_namespace` typed `MemoryNamespace | None` where
  `from libs.llm.engine.redis_session_store import Surface as MemoryNamespace` (its `Literal["qa","norm"]`),
  NOT `str | None` — a plain `str` is not assignable to that Literal under `mypy --strict` when passed to
  `RedisSessionStore(...)`. Provider narrows via `assert cfg.memory_namespace is not None`.
- **C2** `FilesRepository.insert` types BOTH `category: FileCategory` + `source: FileSource` and applies
  `.value` INSIDE `insert`; `capture.py` passes enum members (coerce at the DB boundary, both sides).
- **C3** `tests/apps/potential/providers/test_normalizer_brain.py` MUST gain `ClaudePoolProvider()` in its
  two minimal containers (the new `claude_pool: ClaudePool` dep) — the design did not name this test.
- **C8** Task ORDER matters: thread `Surface` (Task 5) BEFORE typing `record` (Task 6) so every commit is
  mypy-green (`StrEnum <: str` makes enum→str-param assignable; the reverse is not). Do not reorder.
- Type-tightening tasks are anchored on `is <enum-member>` assertions (Task 4 coercion, Task 5 read_file
  forward, Task 6 recorder args) — `StrEnum <: str` means `==`-string assertions stay green either way.
- xdist isolates the module-global `SURFACES` per WORKER process → no register race (Gemini-confirmed);
  the `if cfg.surface not in SURFACES` guard covers within-worker repeats.

**LOCKED (owner 2026-07-03 — do NOT re-litigate):**
- **Option B** split-timing: `managers` split → 1c (`lab_partners`) / Conveyor-2 (`doctor_partners`/
  `nurses`/`doctor_nurse`), each at its FIRST reader. 1b ships NO migration.
- **`manager-operator` = the existing `potential-normalizer` brain** (surfaces `MANAGER_ANALYSES` +
  `TREATMENT`), NOT a new brain/folder. The 2 Dishka keys + ≈20 flow injections + kill-middleware stay.
- **1b is a SEPARATE phase** (not folded into 1c) — a clean pure-refactor commit (foundation §17).
- **`conductor.md` is SHARED** (all operators): authored in 1b, attached to manager + retrofitted to
  `lab-operator` in 1c; doctor in Conveyor-2.
- **Analyses auto-commit** (no per-form confirm) — lab safety is the single end-of-panel "collected"
  approval; conductor step 5 is phrased to allow surface-defined auto-commit.

**GOTCHAS for Plan/Execute:**
- Drift-lock `tests/apps/potential/providers/test_normalizer_provider.py::test_both_providers_wire_opus`
  greps `normalizer.py` for `model=MODEL_OPUS` ×2 → it BREAKS. Re-point to the builder; keep the Opus lock
  greppable (the builder uses the named `MODEL_OPUS`, not `"opus"`). The two normalizer drift-locks +
  treatment-injection lock are UNAFFECTED (they grep flow files / cli / kill / handlers — untouched).
- `SurfaceConfig` gains `memory_namespace` — typed `MemoryNamespace | None` (the RedisSessionStore
  `Literal["qa","norm"]` alias, NOT `str | None` — see plan C1); the `"norm"` store is built in the
  PROVIDER from `cfg.memory_namespace` (both normalizer surfaces → `"norm"`, one memory per manager,
  narrowed by `assert cfg.memory_namespace is not None`). Pool stays `DEFAULT_POOL` (the injected
  `ClaudePool` IS `DEFAULT_POOL` — verified); `max_turns` default 3 preserved.
- Enum coercion in `file_record_from_row` is FAIL-LOUD (no silent fallback — would mask corruption). New
  `FileCategory` values must be added to the enum BEFORE a writer emits them (add-member-first).
- Thread `Surface` through the vision read path (`read_file.py:48` → `ctx.surface or Surface.DOCUMENT_READER`,
  `document_reader.read`, `gemini_reader.read/_record_usage`, `claude_reader.read`). Only `gemini_reader`
  calls `record` (Claude fallback records NO usage). NOTE (plan C6): `tests/apps/lab/test_vision_bank.py`
  / `test_video_vision_bank.py` have NO hard-coded `surface=` and are ALREADY STALE from 1a (old
  `DocumentReaderService(reader)` ctor + `.read()` with no `file_id`/`surface`), hidden by `@pytest.mark.vision`
  (excluded from the green suite) — 1b leaves them UNTOUCHED (owner-proposal below), does not "fix" them.
- Knowledge-sync 4 specs: `surfaces.md`, `potential-normalizer-lifecycle.md`, `llm-normalization.md`,
  `read-file-service.md`. No manager-facing change → no manager-skill update.
- **Plan asks the owner NOTHING** (owner rule 2026-07-03) — every fork is closed in the design.

## Conveyor-1a — COMPLETE 2026-07-03 (Design→Plan→Execute→Post-work)
- [x] Design · commit `05b69c33` (+ `26d7cc2a` DI §15 reconciliation)
- [x] Plan · commit `8430c727`
- [x] Execute · commits `63590156` … `b802afd9` (16 TDD tasks + owner decisions + code-review fixes)
- [x] Post-work · commit `0fa58fde` (gate chain + 6-subagent review; ledger `docs/development/ledger.md`)

**Shipped (invisible foundation — no manager UI):** `VisionReader` port + `FileRef`; `GeminiVisionReader`
(native `gs://` on Vertex, **safety = OFF×4 — corrected from `BLOCK_NONE` at Post-work**, `llm_usage` row,
fallback signals) + `ClaudeVisionReader` fallback (Opus manager + ffmpeg montage, NO usage recording);
`DocumentReaderService` on the port (resolves the `FileRef` by `ctx.file_id`, primary→fallback→dead-letter);
total capture (`FileCaptureService` → one `call_bot.files` row + one GCS blob per file, **on attempt 0 only**);
`LlmUsageRecorder` (Gemini-only); migration namespace `conduit` + `files` + `llm_usage`; lab intake rewired
(captures every file; **video read Gemini-native, montage → fallback**; `mime` threaded); 4 APP-scope
providers in `get_libs_providers()`; old `DocumentReaderProvider` retired. Spec:
`docs/system/libs/vision/vision-capture.md` (+ `apps/lab/intake.md` synced). Suite: **5435 passed, 1 xfailed**.
NOT deployed, NOT pushed (big-bang §17 — one deploy at the end of Conveyor-1). LAB acceptance with real GCP
creds (deep panel + 8–14 min `gs://` clip + Claude-fallback path) — carry into the LATER cross-phase acceptance.

## ⚠️ Owner — proposals (from 1a Post-work review; NONE applied without your go)
1. **[HIGH — DECIDED with owner 2026-07-03; BUILD in Conveyor-1d, a MUST before the big-bang deploy] Vision
   infra-error escalation to the error topic.** Today a TOTAL vision-infra outage (Gemini `APIError` after
   retries · Claude fallback stream error · **$200/mo credit exhaustion** · auth) logs at WARNING → never
   reaches the owner error topic (`TelegramErrorHandler` is ERROR+); the dead-letter cannot tell infra-failure
   from a genuinely-unreadable blurry photo (owner decision F4 kept unreadable = WARNING), so it stays WARNING
   for both. The `document_reader` dead-letter comment already states this gap honestly (no code behaviour
   change shipped in 1a). **Agreed design for 1d (build it in the SHARED vision layer `libs/vision` /
   `document_reader` so it works identically on EVERY surface — lab now, doctor/manager/potential later; never
   re-written per phase):**
   - Carry the failure CAUSE out of the adapters: a `DocumentFacts.infra_error` reason (enum, e.g.
     `gemini_api` / `claude_stream` / `credit` / `auth`; `None` = a genuine business-unreadable). Set it in the
     adapters' APIError / stream-error / credit / auth branches; leave it `None` for a blurry-photo unreadable.
   - Message taxonomy to the topic (each line names the SURFACE + contact/file + source + cause):
     1. **Gemini down but the Claude fallback DID read it** → a degradation notice to the topic (throttled):
        "Gemini vision unavailable (APIError/Vertex), running on the Claude fallback". The read still succeeded.
     2. **Claude fallback broke** (stream error / **credit** / auth) → ERROR to the topic with the cause; route
        through `log_claude_error` (templates.md §14) so credit/auth are classified. Credit + auth are the
        "serious → immediately" categories (foundation §11-12).
     3. **BOTH eyes down, document not read** (dead-letter with `infra_error` set) → ERROR to the topic:
        "document not read: Gemini=<cause>, Claude=<cause>" (the "all together" case).
     4. **Both returned unreadable for a BUSINESS reason** (`infra_error is None` — blurry photo, non-medical
        file) → stays WARNING, does NOT go to the topic (owner decision F4). No noise from bad photos.
   - **Throttle = reuse the intake pattern** (`_throttled_error_topic` in `lab_intake_service`: Redis
     `SET nx ex`), but LIFT it into the shared vision layer. Key by **source+cause**
     (`vision:err:gemini:api` / `vision:err:claude:credit` / …), NOT per-surface — one Vertex outage = one
     line per window, while "Gemini down" and "Claude credit" stay independent signals. `nx/ex` means the
     FIRST hit fires INSTANTLY and only repeats inside the window are suppressed (so "serious → immediately"
     and throttle do not conflict).
   - **Interval = 1 hour** (`ex=3600`), consistent with the existing intake throttle (owner chose 1h over 20m).
   - Plus a per-surface kill-switch (foundation §11-12).
2. **[MED — DECIDED 2026-07-03 → fold into Conveyor-1b as a cleanup step] Enum-typed boundaries.** The new
   `LlmProvider`/`FileSource`/`FileCategory` StrEnums are passed as raw `str` at every port/model/recorder
   seam. Type them (esp. `FileRecord.category`/`.source`, validated in `file_record_from_row`; a small
   `LlmPurpose` for the `purpose` magic string). `StrEnum` is `str` → zero DB churn; `file_record_from_row`
   becomes the validation gate. Lands naturally in 1b (which already unifies the normalizers onto
   `SurfaceConfig` and reworks the managers/enum surface).
3. **[LOW — DECIDED 2026-07-03 → fold into Conveyor-1d] `FileRef.size` is unused** and on the DB path
   fabricates `0` from a NULL `size_bytes` → drop it (or make `int | None`). Decide it in 1d, where `FileRef`
   is already reworked for the true no-GCS local-read fallback (`local_path`).
4. **[LOW — DECIDED 2026-07-03 → fold into Conveyor-1d together with #1] `DocumentFacts.unreadable()` factory**
   — 9 duplicated `DocumentFacts(doc_type="unreadable", …)` sites across the 3 vision files → a classmethod +
   a hoisted `_UNREADABLE` constant. Do it in the same 1d pass as #1 (which already touches `DocumentFacts`
   and all 9 construction sites to add `infra_error`).
5. **[advisory — DONE 2026-07-03, commit `57fcb7fb`] aiohttp CVEs cleared.** The 11 `aiohttp 3.13.5` CVEs
   were blocked by aiogram 3.27's `aiohttp<3.14` cap → bumped aiogram 3.27→3.29.1 (relaxes to `aiohttp<3.15`)
   + aiohttp→3.14.1. pip-audit now clean; full suite green (5435✓); `/mock-sync` clean; aiogram 3.28/3.29
   breaking-change review = only `EditMessageText.text` optional (no code impact).
6. **F7 (carried from Execute) — DECIDED 2026-07-03: KEEP hashing.** `content_hash` (SHA-256) stays on the
   intake path (streamed, off-loop, no memory pressure). Owner has a concrete future need: detect a REPEATED
   video (a patient re-sending the same "taking my meds" clip to fake compliance) — `content_hash` gives
   instant byte-identical match, and keeping it from day 1 avoids a later backfill of thousands of clips.
   **Honest boundary (roadmap note):** `content_hash` catches ONLY a byte-identical re-send; a re-encoded /
   re-filmed "similar" video has different bytes → needs a PERCEPTUAL video hash (pHash/TMK — compare the
   picture, not the bytes). That perceptual-match capability is a separate, heavier FUTURE feature; log it as
   a roadmap item when the "medication-adherence video / repeated-clip" feature is designed.
7. **[CANCELLED by owner 2026-07-04] PyCharm lint sub-step.** Owner removed the PyCharm leg from the
   quality gates ENTIRELY (it was permanently unavailable anyway): `/lint` = ruff + mypy only now;
   `dev-post-work` step 1 + `CLAUDE.md` updated (owner-authorized edits, same date). Also: `/lint` now
   runs ONLY at Post-work — the per-task `/lint` in `dev-execute` §3 is removed (owner call: no double
   gate; Execute's TDD/verify/`/code-review` unchanged).
8. **[DONE 2026-07-03 — owner-authorised one-line edit] Stale citation fixed.** `.claude/rules/
   dependency-injection.md` §15 pointed at the deleted 1a design → owner explicitly authorised the single edit;
   repointed to `docs/system/libs/vision/vision-capture.md`. No other change to the owner-governed rule.
9. **[LOW — from 1b Plan; for the LAB real-vision acceptance / cleanup pass] The two `-m vision` bank tests
   are STALE since 1a.** `tests/apps/lab/test_vision_bank.py` + `test_video_vision_bank.py` construct the OLD
   `DocumentReaderService(reader)` single-arg ctor (real ctor is `(*, primary, fallback, files_repo)`) and
   call `.read()` with no `file_id`/`surface`. They are excluded from the green suite by `@pytest.mark.vision`
   (+ skip-when-unconfigured), so they never run and never went red. 1b leaves them untouched (out of scope;
   fixing needs real FileRef/file_id fixtures). Fix them during the LAB acceptance pass with real vision.
10. **[DONE 2026-07-04 — owner-authorized] Stale `libs/services/…` doc paths fixed** (`3e86e0b8`):
    19 stale references across 9 docs (system specs + the 2026-06-18 archive design) repointed to
    the real post-reorg paths (`libs/llm/engine/…`, `libs/topics/…`, `tests/libs/llm/engine/…`,
    `tests/libs/topics/…`); every target verified to exist. ONE exception: the ARCHIVE
    `2026-06-25-medtrack-conduit-reuse-plan-archive.md` (renamed per retro P3b 2026-07-04: `-archive.md` is hook-exempt, stale refs now fixable) — the `require-selfverify.sh`
    plan-gate hook blocks ANY commit touching a `*-plan.md` without a Self-verify block, and
    writing one into an archive doc would be gaming the gate. Owner options (his call): exempt
    archive docs in the hook / delete the archive (git log keeps it) / leave as-is.

**Deviations from 1a design (justified, in git history):** `BlobStorageProvider` (name collision with the FSM
`StorageProvider`); `vision_montage_*` events (montage left intake for the fallback); `intake_file(mime=…)`
default; capture guarded to attempt 0 (Post-work — prevents duplicate-row/blob + shadowing on poller retry);
the true no-GCS local-read fallback + orphan-GCS re-upload reconciliation → **1d scope** (unchanged).

## LOCKED (from the foundation — do NOT re-litigate; read the doc for the why)
Read `2026-07-02-conduit-0-foundation-design.md` in full. Headlines:
- **Brain-as-conductor** (§3): the brain sees role + history, self-classifies, self-calls MCP. The manager is
  NO LONGER code-driven. One brain = conductor + translator + normalizer.
- **MCP-vs-code split** (§3): the brain does judgment + MCP; CODE holds only 2 seatbelts (money arithmetic,
  the irreversible DIF/flight gate) + the fold. The gate is LIGHT first (Claude may pass with a recorded
  justification event + flag), hardened later from data.
- **Brains = Variant B** (§4): a per-surface thin brain (`lab-operator`, `doctor-operator`, `manager-operator`;
  1st/2nd doctor = one brain, role in STATE) + a shared `conductor.md` (a method, NOT a brain).
  `document-reader` = a one-shot vision eye.
- **Vision → Gemini** (§7): docs → `gemini-3.1-pro`, ultrasound video → `gemini-3.5-flash` (native, no
  frame-slicing; frames = a dynamic libs fallback). `safety_settings=OFF×4` (NOT BLOCK_NONE). Neutral
  extraction prompt (never "diagnose"). Empty/SAFETY reply → fallback to Opus vision. Confirm models + that
  medical content passes via a SPIKE on real files (DONE, see NEXT). Separate GCP bill.
- **Data** (§9): partner registry = split `call_bot.managers` → `staff` / `lab_partners` / `doctor_partners`
  (+ `nurses` + `doctor_nurse` M2M). Doctor: `medical_role` {chief / gynecologist / nurse} +
  `handles_surrogate` / `handles_donor`; surrogate/donor & 1st/2nd are STATE, not columns. Routing = a MODEL
  via MCP on the girl's data (city / program / prior sends), NO code auto-default. Identity: anchor
  `contact_id`; passport = verify + list; background discover-and-link (contact↔contact "same person") by
  passport № / DOB / phone / wa_id, no merge yet. Append-only + compensating events (never delete); idempotent
  key; order-robust fold; row-lock.
- **Capture** (§10): CODE saves EVERY inbound file/message unconditionally (even screenshots); the model only
  labels each (Gemini Flash, dedup by content_hash). `files` is a table (not JSONB), two sources (telegram
  file_id + `gs_uri`). **Storage = GCS** (⚠️ revised 2026-07-03: Drive rejected — the Workspace domain blocks
  an external SA in a Shared Drive; GCS has no barrier + Vertex reads `gs://` directly; lifecycle
  Standard→Coldline→Archive). `llm_usage` table (provider = gemini/claude, 100%).
- **UX** (§11–12): templates on the Potential base; formatting vocab (bold=key, italic=secondary,
  expandable=detail, a link only if tappable). No pings; a pull "needs attention" list; the manager reminds a
  partner via `deliver_to_topic`. Errors: a per-type banner + Cancel on the card; EVERY LLM error → owner
  topic; serious (credit/auth) immediately. A kill-switch per surface.
- **Rollout** (§17): big-bang — build all on `master`, validate per-phase on LAB, ONE deploy master→main at the
  end (audit + acceptance). DB additive-only; refactors as pure-move commits.
- **Validation** (§16): trace-logs (every step), AI-driven then human acceptance in each phase's Post-work on
  LAB; corpus = real + TG-harvest golden-set + synthetic/mutated fixtures.

## build-map (§17) — who builds the shared foundation
- **Conveyor-1 (Analyses) builds:** `libs/lab_link` ports · a Gemini vision adapter behind `read_file` ·
  the `MANAGER_ANALYSES` surface config · unify the 2 normalizer subclasses onto `SurfaceConfig` ·
  `conductor.md` · manager+lab tools (`send_to_lab`, `link_by_passport`, `send_to_doctor`, `set_switch_program`,
  `deliver_to_topic`) · extract dedup+video into `libs/` · split `call_bot.managers` · rewrite the 🧪 surface
  (`apps/potential/.../track_b`).
- **Conveyor-2 (Doctor) builds:** `apps/doctor/` + a `doctor-operator` brain + the `DOCTOR_OPERATOR` surface
  config + doctor tools (`record_response`, `set_program_gate`).
- Later phases only EXTEND (a new surface row + brain + own tools), never rewrite the common core.

## OPEN for the owner (foundation §18)
- Storage — ⚠️ RE-DECIDED 2026-07-03: **GCS** (was Drive). The Biotexcom Workspace domain blocks an external SA
  as a Shared Drive member → Drive dropped. GCS: SA native in the project, Vertex reads `gs://` directly,
  lifecycle Standard→Coldline→Archive (~$1–4/mo·TB). Setup (owner) DONE: 2 buckets prod/dev (`europe-central2`)
  + SA Storage Object Admin + lifecycle. See 1a design §2.3.
- Final event-name list (fixed at the first phase that writes them).
- Chief-doctor authority (a label now; resolved in Conveyor-2).
- Money-gate strictness per type (Conveyor-3/4).

## Captured design inputs (harvest session 2026-07-02/03, owner — do NOT lose)
- **The doctor decision capture MUST record the REASON, not just the outcome** (Conveyor-2): reject→why,
  accept/fit→why/conditions, treatment→what is prescribed + why. Phase-2 ONLY saves it (reason = a first-class
  field on the decision event). Rationale: cases REPEAT → later Claude pre-issues the verdict and the doctor
  only CONFIRMS ("Claude = a copy of the doctor"; it may catch what the doctor missed). The auto-verdict engine
  is trained LATER on this corpus + ~1 year of groups. See [[project_doctor_verdict_copy_vision]].
- **Ultrasound = raw VIDEO** in "Первичка Узбекистан" (30 MB–1 GB clips); the manager sends "take a look, does
  she fit?", the gynecologist reviews the video directly; the doctor pings "where is the ultrasound video?"
  when it is missing. Confirms foundation §7 (ultrasound video → Gemini native). Some girls have no ultrasound
  video → a screening gate.
- **The harvest sample is rich** (recent 400/2000): manager 230 · translator 84 · gynecologist 74 · chief 5;
  media 181 PDF (analyses, machine-readable — verified DiaLab PAP/PCR) · 71 jpg · 13 mp4 (ultrasound). The
  doctor gives a reasoned reject/accept + treatments (euthyrox, iron, COC, trichomoniasis treatment). Donor
  analyses are expected deeper in the 2000 → a strong golden-set seed.
- **Owner research ask (when there is time):** who already does "AI pre-verdict, clinician confirms" for
  medical intake + what it takes to build it (a deep-research pass).
- **Ultrasound → doctor: deliver as ONE BLOCK so the doctor does NOT open files (Conveyor-1/2).** Video present
  → [ultrasound video + conclusion file] + **the conclusion text below it**, in one block message. No video →
  [conclusion document] + a description text below it. The file is still attached (for cross-check), but the
  conclusion text is already written below the video/document. (Extends the delivery form, foundation §11.)
- **Uzbek→Russian translation for the doctor** — confirmed by `messaging.md` specifically for
  ultrasound/conclusions/analyses (the doctor group is Russian-speaking). **Uzbek quality is a separate ROADMAP
  design** `docs/development/plans/2026-07-03-uz-translation-quality-design.md` (glossary + few-shot / an
  external Uzbek MT Tilmoch/Yandex / back-translation QA / UzLiB; after the phases). During Conveyor-1 it is
  worth starting to expand the glossary `ai/surfaces/potential-normalizer/.claude/rules/2-glossary.md`
  IMMEDIATELY (translation is central there).
- **Manager re-verify on an uncertain/foreign source:** if the manager sends an ultrasound/conclusion "from
  elsewhere" (a foreign lab / unsure) → the system RE-ASKS the manager for the exact conclusion and asks them
  to re-check the reading from Uzbek. A data-quality gate BEFORE sending to the doctor.
- **Golden-set sewing — NOT only by reply_to.** The doctor often answered not as a reply but as the next
  message → analysis↔verdict pairs cannot be stitched by reply_to; read SEQUENTIALLY (message by message) +
  by the girl's name/context. For the phase that builds the golden-set/backfill.
- **Ultrasound facts (frame analysis 2026-07-02):** a gynecological pelvic ultrasound (the screen in **GYN**
  mode, measurements, date); **the video = a PHONE FILMING A MONITOR** (not DICOM: the room + TV in frame,
  overlay in Uzbek) → Gemini must extract values from the "screen recording"; the doctor **cross-checks the
  video against the written conclusion** ("the ultrasound and the conclusion describe different things" — a
  real case). Donor: the doctor requires "all hormones + **AMH** → to the reproductologist" (AMH is real for a
  donor — §9А program criteria).
- **Ultrasound form — VIDEO-dominant (harvest 2026-07-02):** 74 videos; a separate WRITTEN ultrasound
  conclusion as a document is RARE. Check: "a doc next to the ultrasound" mostly catches analysis forms, not
  ultrasound conclusions (one example read turned out to be a "blood group" from Zilola). The exact split is a
  Gemini classification in the phase; `document-reader` (`ai/mcp/document-reader/CLAUDE.md`) distinguishes by
  content: `analysis form` vs `medical conclusion` (a written conclusion) vs `ultrasound video` (+ region:
  pelvis/abdomen/kidneys+bladder/thyroid/breast). The "no video → conclusion document" delivery branch is real
  but rarer than "video".
- **Ultrasound video = OFTEN ONE clip for SEVERAL organs (montage analysis 2026-07-03):** 66/74 clips are
  >3 min (8–14 min, 1–1.5 GB) — ONE continuous sweep across many regions: a linear probe (thyroid/breast) →
  a convex probe (abdomen/kidneys) → a transvaginal probe (pelvis). So ONE clip covers several/all `us_*` slots,
  NOT "one clip = one region" (only 4 short clips 38–73 s = one region). The device is a Mindray. **There is NO
  conclusion text on the video** — only raw stills + an overlay (date, MI/TIS). **Design impact
  (Conveyor-1/2):** Gemini must SEGMENT the long video → which regions + timecodes → fill SEVERAL `us_*` slots
  from one clip (the lab-intake rule "one clip fills several slots" = the DOMINANT case, a heavy 8–14 min vision
  task). For doctor delivery: the conclusion text below the single video must cover ALL shown regions.
- **A written ultrasound conclusion DOES EXIST — when a finding is present (confirmed 2026-07-03):** the kidney
  case (Ibragimova Khumora) — the file `751737.jpg` = a screenshot of the PDF "Ibragimova Khumora **kidney**.pdf"
  = a real renal ultrasound report (Zilola/Star Med): "a 0.6×0.5 cm stone… Conclusion: urolithiasis, a stone in
  the right kidney". This is the source of the doctor's "a stone in the kidney". → **The owner's hypothesis is
  CORRECT:** the sonographer writes a conclusion WHEN they find a deviation; when normal — probably only video
  (verify across cases in the phase).
- **Doctor delivery rule (clarified by the owner 2026-07-03):** everything in **ONE message** — the file(s)
  (video / PDF / ultrasound screenshot where the sonographer saw it + the conclusion) + the **FULL
  description/conclusion in RUSSIAN below, 100% complete** (text = not a summary but the whole meaning of the
  file), so the doctor **does NOT open the file at all**. **The filename says briefly WHAT it is** (organ/type:
  "kidney", "pelvis", "cytology"), **WITHOUT the girl's name** (her topic already sets that). An ultrasound
  conclusion also arrives as a SCREENSHOT/photo of a PDF, not only a clean PDF. (Extends the delivery form,
  foundation §11.)
- **Conveyor-1 Design — re-check on real samples in `others/harvest/data`:** does the girl have an ultrasound
  conclusion in the files (in addition to the video), what do the forms/conclusions look like. The full required
  catalog of analyses + ultrasound is in `apps/lab/features/board/panels.py` (per-program); 897 PDFs in the
  folder are mostly image scans (no text layer) → full reading = Gemini in the phase, not by hand.
- **The analyses + ultrasound catalog EXISTS, per-program (a correction of an earlier note):** a hard checklist
  in `apps/lab/features/board/panels.py` → `PANEL_ITEMS[LabProgram]` (English keys — which is why an earlier
  Russian grep missed it; I was wrong that "there is no list"). Ultrasound per program: **Surrogate** =
  pelvis/abdomen/kidneys+bladder/thyroid/breast (5); **Donor** = `us_pelvis_afc` (pelvis + antral follicle count)
  + breast + an AMH analysis; **Surrogate+Donor** = the 5 surrogate + AMH + smears + fluorography. Surrogate
  analyses: CBC, blood group + Rh, HIV/hep B/C/syphilis, PCR gono/urea/trich/myco/chlam, PAP, TORCH
  (toxo/rubella/CMV), TSH/T4/T3/anti-TPO/prolactin, coagulogram, glucose/HbA1c/HOMA-IR, bilirubin/ALT/AST.
  `document-reader` reads a CONCRETE form generically (norms FROM the form, §9А(в)); slotting matches what was
  read to these slots. Verified forms: DiaLab cytology, Zilola blood group.

## READ-FIRST (next session)
- `.claude/rules/process.md` + the `dev-design`/`dev-plan` skill + `CLAUDE.md`.
- `docs/development/plans/2026-07-02-conduit-0-foundation-design.md` — the foundation (all of it).
- Detailed flow behaviour (until replaced): `docs/development/plans/2026-06-18-lab-system-unified-design.md`
  §4/§5/§4.7a (manager+lab), §13 (doctor). Archive/reference only.
- Code anchors: `libs/llm/mcp/` (MCP framework) · `libs/llm/engine/` (engine, document_reader,
  normalizer_surface, pools) · `ai/surfaces/lab-operator/` + `ai/mcp/document-reader/` (brain templates) ·
  `ai/common/rules/messaging.md` + `purchase-control.md` · `apps/lab/` (reference impl) · `apps/potential/`
  (tracks, fold, candidate_events) · `libs/llm/gemini/` (Vertex client, today a dev-only text reviewer — the
  multimodal path is net-new) · `call_bot.managers` (mig 001 + 017).

## harvest — DONE 2026-07-02 (reference)
Result: 2000 messages · 1328 files · 29 GB in `others/harvest/data/` (LAB, git-ignored, NOT in git). Script
`others/harvest/harvest.py` (Telethon, resumable: `send-code`→`sign-in`→`dialogs`→`participants`→
`messages --limit N`). Group "Первичка Узбекистан" (id=4871337970). `roles.json` labelled by the owner (incl.
2 former managers = manager). ~65 direct media→verdict pairs, donor threads exist, AMH inside the PDF panels,
74 ultrasound videos (29.5 GB). The full golden-set/stitching is done inside the phases. The how-to detail is
in the harvest script + git log.

## Конвейер-1в (conduit-1c) — COMPLETE 2026-07-04

**Design:** `docs/development/plans/2026-07-04-conduit-1c-producer-design.md` (STAYS until 1d —
the lab-engine migration reads its §4.1 seams).
**Plan:** — deleted at Post-work per lifecycle (`git log` `dfe3ea48`/`cc7217ee` is the archive;
its Clarify log C1–C20 + C-Exec-1/2 closed every fork — do NOT re-open).

### Checklist
- [x] Design · commit `22ce48dc`
- [x] Plan · commit `dfe3ea48` (+ verification pass 2 `cc7217ee` — owner-requested full
  re-check: 11 stale cross-task refs fixed, Task 4 fixtures made genuinely red, 3 paths
  pinned, external context7+web re-verify)
- [x] Execute · commits `2d410678` … `79724058` (16 TDD tasks + code-review fix pass)
- [x] Post-work · commit `5ea1ccff` (fixes) + this docs commit (close)

### POST-WORK SUMMARY (2026-07-04, commit `5ea1ccff`) — strict gate 0→8
- **0 verify:** suite green at entry (5513✓); test-diff audit = strengthening only (−18/+60
  asserts, all removals = retired button-flow behaviour); no reward-hacking. The Execute flake
  reappeared ONCE (1 failure in run 2 of ~10 total full runs), then 6 consecutive green runs —
  test name never captured (output not saved on the red run); residual below.
- **1 /lint:** 27 ruff errors + 24 unformatted phase files at ENTRY (the review-fix pass landed
  unlinted — see process-observation) → fixed/formatted; full-repo mypy 517→518 files clean.
- **2 gates:** `/db-audit` → 3 findings FIXED: mig `lab/004` (lab_sends.contact_id FK had NO
  ON DELETE → `move_to_trash` would raise FK violation for any girl with a send; now SET NULL +
  real-move_to_trash regression test) · mig `conduit/004` (partial index on
  `contacts.date_of_birth` for the identity DOB arm + `contact_passports.file_id` FK index) ·
  fresh-DB migration count 26→28. Advisory (recorded, no change): bandit 2×B608 false-positive
  (constant `_COLUMNS`); `identity_search` SQL in services/ (precedent: `services/report/`);
  `contact_passports` ON DELETE CASCADE wipes passport history on trash (design-approved DDL —
  1d discover-and-link may want SET NULL, decide there). `/mock-sync` NOT triggered (all 3 new
  `bot.*` methods already served). `/e2e` → coverage adequate (happy+failure E2E + 12 handler
  tests). `/perf` NOT triggered (LLM-bound; identity search = 1 indexed round-trip). Doc
  re-verify → producer-dialog citations all live; UZ skill strings byte-match; `[[CONFIRM]]`
  contract matches engine; `track-b.md` was STALE (still documented the deleted program screen)
  → resynced; `lab-link.md` +SET NULL note.
- **3 /test-quality:** hypothesis property tests (mrz ×3 incl. single-digit-tamper-always-caught ·
  sentinel reference-semantics ×2 · display_age full-years oracle · parser never-raises +
  wrapped-recovery) + frozen-clock donor-age boundary (31 passes / 32 refuses, by DOB AND by
  anketa age — the old age tests ran on the REAL clock, would rot).
- **4 /audit:** radon avg A(2.46); new C-blocks = the two tool guard ladders (tested, accepted);
  vulture/bandit/pip-audit/gitleaks clean. Pre-existing debt noted: `build_detail_rows` F(62)
  predates 1c (+1 branch here).
- **5 review (6 subagents) → fix pass `5ea1ccff`, all fixes test-first:** ① `except KeyError`
  around the whole dispatch narrowed to a NEW `LabNotLoadedError` (raised by SendService BEFORE
  any insert) — a deep KeyError from the post-commit snapshot/board path (e.g. `PANEL_ITEMS`)
  was misdiagnosed as "lab not loaded" + traceback lost + duplicate-send hazard; ② `program`
  runtime whitelist in BOTH write tools (MCP input_schema enums are ADVISORY — verified down to
  the SDK: never enforced server-side) + `_PROGRAMS` derived from the `LabLinkProgram` Literal +
  drift-lock pinning both app enums; ③ PRESENT-but-garbage `dob` now refuses in
  link_by_passport + search_identity (was silently NULL → weakened donor gate + lost DOB arm);
  ④ `on_confirm` 7 DI deps → 5 (handlers.md §2 CRITICAL): C7 snapshot/outcome extracted to
  `services/producer_outcome.py::ProducerOutcomeService` (every arm unit-tested incl. the
  pre-snapshot-id `>` edge); ⑤ a broken `on_success` AFTER a verified outcome no longer shows
  the failure banner (invited a duplicating re-✅; link_by_passport has NO idempotency seatbelt)
  → new «✅ Сохранено, но экран не обновился…» + `brain_dialog_success_render_failed` ERROR +
  dialog ends; ⑥ `parse_document_reply` accepts only facts-shaped objects — a stray leading
  JSON snippet can no longer masquerade as a successful "unknown" read (was skipping fallback +
  dead-letter); ⑦ engine ledger `append_dialog_msgs` public (capture-failure reply now updates
  `last_bot_msg_id` — collapse-anchor invariant, one writer); ⑧ `PassportRepository.insert`
  re-validates doc_type fail-loud (one bad row bricked every future read of that contact);
  `DOC_TYPES` single-sourced; `age_from_dob` extracted (leap-sensitive formula existed twice);
  file-row-missing WARNING; `card_gone` field on cancel; stale comments fixed (mig 018 →
  conduit/003 ×2, board `__init__` docstring, dead `popup_donor_rejected` deleted). New guard
  tests: engine turn-send failure / outcome_ok crash / fatal-category Cancel-only /
  OUTPUT-LANGUAGE pin; on_edit brain-dispatch (both directions) + BrainDialogSG ContentRule
  registration pin; advisor-context degrade; PDF document branch; passport apply
  conn-threading; identity phone normalization. PUSHED BACK (reasoned): `thread_id` plumb-now
  (documented 1d decision — comment added instead); `LabPartner.language`/`panel` "dead fields"
  (readers arrive in 1d); merging fold branches + `BrainTurnDeps` helper (rule of three).
- **6 final verify:** suite **5559 passed, 1 xfailed ×2** (+46 tests); mypy 518 clean; ruff +
  format clean (repo-wide; only out-of-phase `tests/libs/llm/gemini/test_review.py` left
  unformatted — owner's parallel `4b2065cb` file, not touched).
- Process-observations appended this session: **2** (Execute-end lint gap; unfrozen-clock age
  tests). Step ledger: `docs/development/ledger.md`.

### LOCKED (owner 2026-07-04 — do NOT re-litigate)
- **Buttonless surface**: 🧪 entry = header + bold «Напиши, что сделать, или задай мне вопрос» in
  «» + single `[◀ Назад]`; NO program buttons, NO ✍️ button, NO calendar; the brain conducts.
- **Engine = Variant B**: NEW `libs/flows/brain_dialog.py` with SIX lab-ready seams;
  `text_input_cli` + its ~20 flows UNTOUCHED; **lab-engine migration = 1d** (adapter over the
  seams), NOT 1c.
- **❓/💬/⚠️ fixed markers; all gaps in ONE message** (no sequential interrogation); 💬 optional may
  hang on the confirm and be ignored.
- **Confirm frame = boundaries, not a template**; the brain composes the text + picks emojis; code
  renders `[✅][✏️][◀]`; NO worked examples in brain rules.
- **Payloads `full_ru`/`full_uz` ONLY** (short_* is legacy-read-only).
- **Dialog-collapse** (edit last bot msg → fresh card, bulk-delete rest, update Redis anchor) = a
  standing shared feature — the ending of EVERY brain dialog from now on.
- **Lab note**: never ritually asked; included when the manager wrote one; UZ after ✅.
- ACTIVE-stage manual flows (🟢 Сдала / 📅 / ❌) stay AS-IS until 1d.

### EXECUTE SUMMARY (2026-07-04) — all 16 tasks shipped
Suite **5513 passed, 1 xfailed** (twice in a row); full-repo mypy 517 files clean;
`short_ru` grep = legacy read-fallbacks only. One commit per task:
`2d410678` md-links · `38be5018` MRZ · `ddb135bb` lab_link port · `e742448c` parser ·
`55034c3d` dialog_collapse · `fcdef2fc` brain_dialog engine · `bdd50d0d` passports+DOB
(+C-Exec-1) · `aa65f170` events · `3324d059` lab_partners registry · `26384328`
LABORATORY retired · `9788847c` LabDispatcher adapter · `1da063a0` identity search ·
`931d9c7d` producer tools · `751a8fbc` producer rewrite+E2E (+C-Exec-2) · `14364114`
brains+common · `9b2bf17b` knowledge-sync · `79724058` code-review fix pass.
Step ledger: `docs/development/ledger.md`. Process-observations appended this
session: **5+1 correction** (tighten-types/try-except NOT missing — they exist with
`disable-model-invocation: true`, so Execute cannot invoke them · cross-namespace migration
FK blindspot · plan vs no-fsm-read lock conflict · `git add -A` unsafe under parallel
owner session · a "verified" plan fact wrong — `data_key` is `trainee`).

**EXECUTE DEVIATIONS (both amended INTO the plan's Clarify log before coding):**
- **C-Exec-1** — the passports migration lives at `db/migrations/conduit/003_passports_dob.sql`,
  NOT `call_bot/018`: `MIGRATION_NAMESPACES` applies call_bot→potential→lab→conduit, and the
  DDL FKs `call_bot.files` (created by `conduit/001`) — a fresh DB (test template; the future
  big-bang prod apply) crashes otherwise. DDL itself verbatim per design §4.7.
- **C-Exec-2** — `producer_dialog.py` NOT added to `test_card_no_fsm_read._SCOPE` (the lock
  bans every `state.get_data()`; the dialog is a FLOW with sanctioned per-flow FSM scratch).
  The CANCEL drift-lock glob addition stands.

**CODE-REVIEW (workflow, high, `834fd60c..HEAD`, 34 agents) — 10 findings, ALL confirmed
real → fixed in `79724058`** (tests stash-proven RED against pre-fix code):
passport OWNERSHIP check in send_to_lab · deterministic B10 donor-REJECTED gate restored
in send_to_lab + set_switch_program (was dropped with the button flow) · ✅ toast says
«Отправлено в лабораторию» ONLY when a SENT_TO_LAB event actually appeared, else
«✅ Сохранено» (a link/program-only outcome must not claim a dispatch) · DOB `COALESCE`
(a dob-less passport re-read never wipes a verified DOB) · event-write failure AFTER the
committed send returns success + pages the topic (`producer_tool_send_event_write_failed`)
— a crash would cause a retry DUPLICATE send · a lab added after boot (live-table seatbelt
passes, SendService boot snapshot misses) → clean "restart required" refusal instead of
KeyError · marker-only `[[CONFIRM]]` reply falls back to the bare confirm question (never
an empty message 400) · engine records reply ids BEFORE reopening input (id-append race
closed; the last-resort guard carries the never-stranded invariant) ·
`linked_contact_id` validated BEFORE the passport transaction · the dispatched program is
persisted via ProgramTypeSetter when the brain skipped set_switch_program.

**Residual (for 1d — honest boundaries):**
- The send-row + SENT_TO_LAB event are still TWO transactions (a Telegram post sits
  between them by design) — the failure path is now loud + duplicate-safe, but true
  atomicity needs the 1d receive/reconciliation work.
- On a refused send after a successful link, the brain's refusal TEXT is discarded by the
  collapse (the manager sees «✅ Сохранено» + the un-changed card) — a 1d refinement could
  surface the refusal reason on the fresh card.
- A rare full-suite flake exists: 2 occurrences across ~10 full runs (once at Execute, once
  at Post-work entry), NEVER twice in a row, name never captured (save `pytest` output to a
  file on every full run so the next red run identifies it).
- The ✅ toast (`callback_answer.text`) is set AFTER a 10–60s LLM confirm turn — Telegram has
  usually expired the callback query by then, so «✅ Отправлено в лабораторию» likely never
  displays in prod (swallowed as `stale_callback_query_ignored` at DEBUG). The collapsed
  fresh card remains the real feedback. Verify on LAB acceptance; owner call in the
  proposals block below.

## Конвейер-1г (conduit-1d) — Plan DONE 2026-07-05

**Design:** `docs/development/plans/2026-07-05-conduit-1d-receive-design.md` (the full spec,
19 numbered changes; owner-approved 2026-07-05; Gemini cross-review ran on the full
doc — 5 findings applied, 2 refuted by code; final owner-requested re-review fixed 4 more).
**Plan:** `docs/development/plans/2026-07-05-conduit-1d-receive-plan.md` (READ FIRST at
Execute — 25 TDD tasks, dependency graph, Clarify log C1–C26 closes EVERY fork; do NOT
re-open closed forks; Gemini plan-review 2026-07-05: 4 findings — F1/F4 fixed in the plan,
F2 → C26 owner-surfaced, F3 refuted).

### Checklist (1d)
- [x] Design · commit `53d6f8e6`
- [x] Plan · commit `624fc1f8`
- [x] Execute · commits `b6900e18` … `e5a8d574` (25 TDD tasks) + `014204a5` (audit cleanups)
- [ ] Post-work

### LOCKED (owner 2026-07-04/05 Clarify session — do NOT re-litigate; the why is in design §2)
- **Lab no-show AUTO-CLOSES the stage** (supersedes archive D5 «signal stays open»): 🔴 + the
  bare lab fact (the lab knows no reason); the manager's reasoned close turns it the standard
  ❌; a reschedule after it = a plain `send_to_lab` retake (stage is CLOSED) with the no-show
  history carried in the accordion.
- **Deviations are CARD-ONLY** (🟢 accordion; «✅ Отклонений не обнаружено…» when clean); idle
  success stays **✅** (never 🟢); the ONE idle exception: `lab_no_show` close → `💤 🔴 🧪`.
- **Expandable = a brain-composed fact-sheet**: program short-form first line + lab + one line
  per material fact; re-composed WHOLE on every event; no-show/refusal ALWAYS kept; on 🟢 the
  deviations block REPLACES it.
- **💬 unread is read THROUGH the brain** + `mark_messages_seen` MCP (static render rejected);
  code hint on the dialog entry screen; the tab row stays ONE row (`[💎 💬N]`).
- **Identity confrontation**: standard `[✅ Подтверждаю][✏️ Исправить][◀ Отмена]` ALWAYS; the
  matched card's passport PHOTO via the `[[PHOTO:]]` marker (code-whitelisted file ids); ALL her
  phones listed, the match **bold**; ✏️+«подожди» → confirm → `⚠️ жду ответа: та же ли девушка`
  card line; ladder passport-first, phone-only still asks (re-issued-passport-after-marriage
  case); a refuted pair is never re-asked.
- **Age gates in CODE**: surrogate > 40 refuses in the write tools + card AGE_STOP mode (ONLY
  Архив alive — no Передать); donor > 31 unchanged; the Врач-2 red button (exists in code) now
  feeds from passport DOB via `display_age`.
- **File auto-classification at CAPTURE** (owner overruled the deferral).
- **Lab-engine scope**: `brain_dialog` covers the lab's TEXT dialogs (Q&A composer) only; the
  file-intake pipeline is NOT migrated (owner approved the narrowing of the earlier
  «input feed = the intake queue» wording).

### EXECUTE SUMMARY (2026-07-05) — all 25 tasks shipped
Full `pytest tests/` = **5711 passed, 1 xfailed** (`others/pytest-1d-final.txt`); ruff +
mypy (530 files) CLEAN. One commit per green task (`b6900e18` … `e5a8d574`) + audit
cleanups `014204a5`. NOT deployed / NOT pushed (big-bang §17). Full step ledger:
`docs/development/ledger.md`. Process-observations appended this session: **2** (pipe-masked
pytest exit code; `/code-review low` level overridden by the launcher to `high`).

**EXECUTE DEVIATIONS (all amended INTO the plan's Clarify log before coding):**
- **C-Exec-3** — Task 7 sink tests live INSIDE the mirror `test_send_service.py` (the clock
  drift-lock `test_clock_freeze_drift.py` needs the freeze marker in the EXACT mirror file).
- **C-Exec-4** — the 5 lab test containers need an explicit `LabSinkProvider()` (+ later
  `ClassifierProvider` in `test_conduit_providers`): `get_all_providers()` is PER-PACKAGE, so
  the sink/classifier factory is absent from a lab-only container → `GraphMissingFactoryError`.
- **C-Exec-5** — came-today wording is the absolute-date `🔵 🧪 {DD месяц} сдаёт анализы`
  (`ReceiveTemplates.taking_analyses()`); «сегодня»/«bugun» trips the DL-S14-9 no-relative-date
  drift-lock.
- **C-Exec-6** — the lab ✅ commit is PURE CODE (`await sink.lab_message()` directly): this
  surface has NO MCP tools, so there is no CONFIRMED model turn / `confirm_turn`.
- **C-Exec-7** — the lab dialog handles TEXT only (board router wins first-match on files);
  `file_ids=[]` in 1г.

**NOT DONE (honest — carry into Post-work):**
- **`/code-review low` (dev-execute §6) never completed.** First workflow run: 5/7 agents hit
  the session limit («resets 4pm UTC»); only angle-B produced ONE unverified candidate and both
  verifiers never ran → the "0 findings" result is NOT trustworthy. The resume was owner-stopped;
  the owner then directed «do NOT run code-review» — so it is deliberately skipped, Post-work's
  `review-pr` chain covers this gap. **First thing to verify at Post-work review:** the deleted
  `TrackBSubAction.WAITING_*` members/handlers (Task 21) — angle-B flagged that buttons on
  already-rendered waiting sub-cards become dead no-ops. Almost certainly a non-issue (undeployed,
  big-bang §17 → no live stale keyboards exist; the stale-flow catch-all covers a re-render), but
  confirm it.

### SCOPE of next step (1d · Post-work — fresh session, `dev-post-work`)
Run the strict sequential quality gate 0→8 over the phase diff (`cecc5e40..HEAD`). Entry suite
is green (5711✓/1xf). Specific must-dos this phase: (a) the `review-pr` step MUST cover the
NOT-DONE code-review gap above (start with the WAITING_* candidate); (b) `/db-audit` over the 3
new migrations (`potential/003`, `call_bot/020`, `conduit/005`) + the new JSONB payloads;
(c) `/mock-sync` — check every new `bot.*` call is served (deliver posts `send_message` into
topics — likely already served, verify); (d) delete the now-orphan on-disk docs at Post-work per
lifecycle: the **1c producer design** (`2026-07-04-conduit-1c-producer-design.md` — kept only
until this lab migration shipped; it has), the **1d design + plan**, and this phase's backlog
row; `git log` is the archive. Big-bang §17 — NO deploy, NO push.

### READ-FIRST (1d Post-work session)
1. `.claude/rules/process.md` + `dev-post-work` skill + `CLAUDE.md`.
2. `docs/development/ledger.md` — the Execute step ledger + its NOT DONE section (the
   code-review gap is the one real carry-over).
3. `docs/development/plans/2026-07-05-conduit-1d-receive-plan.md` — the plan (coverage map +
   Clarify log C1–C26 + C-Exec-3..7) for the gate's spec re-verify.
4. The GOTCHAS blocks below (1d Execute + Plan + 1c) — still live.

### GOTCHAS (from the 1d Execute session — 2026-07-05)
- **`/code-review low` gap** (see NOT DONE above) — the one honest carry-over; Post-work owns it.
- **A real full-suite flake exists** — `tests/apps/potential/scenarios/test_producer_dialog_e2e.py::test_producer_happy_path_sends_to_lab` (name CAPTURED this time in `others/flake-notes-1d.txt`): the SENT_TO_LAB row is not yet visible when the test queries it after `click_button(✅)` under xdist load; 2 non-consecutive occurrences across the phase, always green on re-run. Root-cause hypothesis: the ✅ confirm turn's tool write races the test's post-click DB read (the drain returns before the confirm task commits). Fix candidate for Post-work `/test-quality` or a follow-up.
- **The E2E tool-bridge is order-robust** — `test_receive_loop_e2e.py::_tool()` does clear-then-reload of the MCP registry (another test clears the module-global `all_tools()`; a bare `next(...)` raised `StopIteration` under xdist). Mirror the pattern if you add a tool-bridge E2E.
- **Pathspec-scoped `git add` throughout** (owner runs parallel sessions) — never `-A`; stage + commit in SEPARATE Bash calls (the require-selfverify hook blocks a combined `add && commit` touching plan docs).
- **applied-sync (rule-mandated, CLAUDE.md standing exception):** `.claude/rules/timezone.md`
  gained ONE registry row this phase (committed `d87a4e72`): `| Receive renders (wait-days, idle
  dates) | Asia/Tashkent | business_today() in track_b_analyses_line/idle_line | manager-facing
  day arithmetic |`. Listed here for after-the-fact owner review per the standing exception.

### GOTCHAS (from the 1d Plan session — 2026-07-05)

### GOTCHAS (from the 1d Plan session — 2026-07-05)
- **Plan asks the owner NOTHING at Execute** — C1–C26 close every fork; if a NEW fork
  appears, amend the plan's Clarify log BEFORE coding (the 1c C-Exec precedent).
- **Design staleness already corrected — do not "fix back":** `FileCategory` keeps
  `CONCLUSION` (+ adds only `SCREENSHOT`, C1); no `lab/005` DDL (C2); engine
  `dialog_key` is INT — lab: send_id / -lab_id (C4, design's `f"lab:{…}"` string is
  stale); the sink provider is deliberately APP-scoped (Gemini F1 note in Task 6).
- **RED-fixture evidence is in the plan** — the probe-proven behaviours (accordion
  gate, idle ❌→🔴, missing fields) are the failing-test anchors; don't re-probe.
- **One flagged verify-hook:** Task 12's manager-name reader — resolve the exact symbol
  by grepping how transfer renders `to_manager_name` BEFORE writing the tool.
- **`ContentFilterMiddleware.register` is idempotent on identical rules only**
  (`content_filter.py:57-71`) — the lab dialog re-registers BrainDialogSG rules through
  the NEW shared `register_content_rules` helper (Task 15/F4); building a
  differently-worded rule lab-side crashes startup with ValueError.
- **Task 21's deletion blast list (38 files) was grepped THIS session** — it is
  authoritative; re-run the grep gates in its Step 4, not a fresh discovery pass.
- Process-observations appended this session: **1** (stale `general-board.md` registry
  section — 1c knowledge-sync gap; fix folded into plan Task 25).

### GOTCHAS (from the 1d Design session)
- Reschedule of an ACTIVE send = `reschedule_send` (cancel old + create new send); reschedule
  AFTER a `lab_no_show` close = plain `send_to_lab` retake (seatbelt ① passes on CLOSED). Do
  not conflate the two paths.
- `ACTION_CANCELLED(no_show)` must ALSO be accepted by the fold after a `lab_no_show` close
  (the chain was reset) — design §4.2 anchors it via `supersedes_send_id`.
- `deliver_to_topic` RECORDS the posted topic `message_id` in its event payload — the lab's
  native reply resolves Q↔A through it (design §4.7).
- The unseen partial index lives in the POTENTIAL migration namespace, NOT conduit.
- `FileRef.size` drop = the in-memory vision dataclass field, NOT the `files.size_bytes` column.
- timezone.md registry row (receive wait-days arithmetic via `business_today()`) = the
  rule-mandated applied-sync edit at Execute — list it in this block as «applied-sync: …» when
  applied (design §4.19).
- Process-observations appended this session: **0** (stated honestly — nothing broken/stale
  noticed; the Gemini reviewer + dev-design ran clean).

### GOTCHAS (Design + Plan sessions — do not lose)
- **Design staleness found at Plan (do NOT re-do):** `read_file` ALREADY carries
  `Surface.MANAGER_ANALYSES` (C1 — pin-test only); `format_full_text_block` ALREADY
  routes through `md_to_telegram_html` (C2 — Task 1 adds links only); `run_seed` does
  NOT exist (C4 — seeding = documented INSERT recipe).
- **Blast counts are BIGGER than the design said:** 4 `test_program_choice*` files (not
  3) + `test_analyses_picker` + bilingual/budget/register_all/flow-screen tests (plan
  C13); 17 lab-registry test files (not 9) incl. the MCP suite + trainee access-roles
  (plan C14). The plan enumerates every file — follow it, don't re-grep from scratch.
- `advisor_context.py` + `report/{event_query,detailed_rows}.py` MUST learn
  `SENT_TO_LAB` (Task 8) or the brain can't see its own dispatch and the funnel
  undercounts.
- ✅-turn seatbelt verifies the DB OUTCOME (3-value snapshot, plan C7), not
  `ToolSignals`; on a transport error after ✅ run `outcome_ok()` FIRST — a tool may
  have committed before the stream died (no false banner after a real dispatch).
- `ToolContext.file_id` is CODE-supplied (dialog FSM `last_file_id`) — NEVER a model arg.
- Engine confirm detection = last non-empty line exactly `[[CONFIRM]]` (C5) — never
  regex free text; the marker contract lives in `ai/common/rules/dialog-output.md`
  (Task 15) and MUST match the engine constant.
- `build_normalizer_config` must FORWARD `common=` into the manager ctor (the 1b lesson:
  a dropped ctor forward is invisible to greps — Task 15 pins the RESOLVED prompt).
- mig 019 DELETEs `role='laboratory'` manager rows (dev/LAB only; prod has none); the
  `managers.lab_id` COLUMN stays dead until a post-big-bang cleanup migration
  (database.md §19).
- Spike artifacts on LAB: `others/spike_passport_vision.py` + results jsonl
  (git-ignored) — real passport msg ids 747060/758716/746827 in
  `others/harvest/data/files/` for fixtures/acceptance (cross-phase LAB acceptance).

### GOTCHAS discovered at Execute (keep for 1d)
- **Owner works in parallel sessions**: use pathspec-scoped `git add`/`git commit` — a
  foreign staged rename rode into `e742448c` (harmless 100% rename of the archive plan,
  content unchanged). Also the plan file itself received owner edits mid-Execute (retro
  gates, E2E pytestmark without xdist_group) — re-diff before assuming your copy is current.
- Potential router's ManagerAccessMiddleware uses `data_key="trainee"` — handler params must
  be named `trainee`, not `manager` (the plan's "verified" claim was wrong).
- `tests/mock_server/e2e_harness.py` now includes LAB providers + a mocked
  `FileCaptureService` (the producer E2E needs the real SendService → mock board); new
  external boundaries must be added THERE, not per-test.
- `contacts_trash`: `id` = the ORIGINAL contact number (non-unique, mig 012); the phones FK
  points at the surrogate `trash_id` — identity-search trash hits carry the original id.
- The engine (`libs/flows/brain_dialog.py`) is consumed by the 1d lab migration through its
  six seams — `DialogTarget.thread_id` is carried but unused until then; `run_once` itself
  has no thread_id (1d must extend it for group/topic placeholders).
- The `-m vision` bank tests remain STALE (owner-proposal #9, unchanged by 1c).

### NEXT
`NEXT:` **Conveyor-1d · Post-work** (fresh session, `process.md` → `dev-post-work`) — scope
per «SCOPE of next step (1d · Post-work)» above; the strict gate 0→8 over `cecc5e40..HEAD`,
with the NOT-DONE code-review gap covered by `review-pr` (start at the WAITING_* candidate),
then delete the orphan on-disk docs (1c producer design + 1d design/plan + backlog row).

**⚠️ Owner — proposals (from 1d Plan, 2026-07-05):**
- **[DECIDED — owner accepted 2026-07-05] General-topic Q&A is DELIVER-ONLY in 1г
  (plan C26, Gemini F2).** Design §4.6/§4.7 imply a `LAB_MESSAGE` event for
  general-topic messages, but `candidate_events.contact_id` is `NOT NULL` — a girl-less
  message has no event home. 1г ships: manager general question → posted to the lab's
  «❓ Общие вопросы» topic; the lab's composed reply → posted INTO the topic (clean UZ)
  but NO event, NO 💬 badge; girl-topic Q&A gets the full loop. The full general route
  (partner messages without a girl: storage + manager routing + read-markers) is now a
  REQUIRED DESIGN INPUT of Conveyor-2 — built ONCE for doctor AND lab (recorded in the
  backlog Конвейер-2 row). Escape hatch (owner-agreed): if LAB acceptance shows general
  questions are frequent, pull it forward as a small standalone phase before the doctor.
- **[reminder] timezone.md applied-sync row** lands at Execute (plan Task 25) and will
  be listed here as «applied-sync: …» per the CLAUDE.md standing exception.

**⚠️ Owner — proposals (from 1c Post-work; owner triaged 2026-07-04, same day):**
- **[DONE — owner-decided 2026-07-04] ✅ toast reworked to brain-pre-composed instant flash.**
  Owner rejected extra messages; a post-outcome toast is physically impossible (Telegram's
  answer window dies during the model turn). Shipped: the brain adds one `[[TOAST: <text>]]`
  line on EVERY confirm (dialog-output.md contract; present-tense action, sender's language);
  the engine strips + stashes it (`confirm_toast`, stale-overwrite) and `on_confirm` answers
  the press INSTANTLY with it (`cb.answer` + deferred answer disabled); code fallback
  `FlowPrompts.brain_doing()` («⏳ Выполняю…»). The redrawn card = the "all done" signal.
  `toast_sent`/`toast_saved` deleted. NOTE for 1d's content cross-check: the toast is
  model-worded pre-outcome INTENT — it never claims completion.
- **[DONE — owner-authorized 2026-07-04] `build_detail_rows` radon F(62) → A(3).** Rewritten
  as `_ChainBuilder` with per-event-type / per-kind / per-reason handler registries
  (behaviour byte-identical, 61 report tests green). A new event type = one method + one
  registry line.
- **[DECLINED by owner 2026-07-04] Execute-end lint point.** Post-work already lints — no
  double gate. (The process-observation stays recorded for the retro with the decision.)
- **[DONE — owner-authorized 2026-07-04] Unfrozen-clock drift-lock shipped:**
  `tests/libs/core/test_clock_freeze_drift.py` — ratchet: every `apps/`/`libs/` module calling
  `business_today()`/`now_tashkent()`/`now_kyiv()` whose MIRROR test exists must freeze the
  clock; 13 legacy offenders allowlisted shrink-only (a fixed entry left in the allowlist
  fails the lock).

**Owner-proposals from the Plan session (unchanged):**
- **[MED → FIXED owner-authorized 2026-07-04, commit `4b2065cb`] Gemini reviewer failed
  on plan-sized input.** Root cause CONFIRMED from the ledger: thinking tokens count
  against `max_output_tokens`; on the ~50k-token plan payload thinking ate ~15.7k of the
  16384 cap → JSON truncated (`finish_reason=MAX_TOKENS`) on all 3 billed runs (≈$0.79),
  and the FIXED seed made both retries byte-identical re-bills. Fix (4 parts):
  cap→65536 (documented model ceiling) · attempt-aware retry (seed+attempt shift +
  bare-JSON nudge — identical-retry determinism removed) · `finish_reason` logged ·
  `GeminiTruncatedError` guard (MAX_TOKENS never retried). Suite 55✓, mypy clean.
  Proof: the plan review then ran CLEAN ($0.39, thinking alone 23.5k > the old cap) and
  returned 4 confirmed findings — all fixed in the plan (`yield` registry provider ·
  `on_success` async closure · CANCEL keeps the entry anchor · `confidence` tool arg);
  the plan's GEMINI-REVIEW gate line is now a real `ran`, not a skip.
- **[LOW] timezone.md sync row (rule-mandated, rules owner-governed).** Task 7 adds
  `libs/models/age.py::display_age` defaulting from `business_today()` — timezone.md's
  own «keep in sync» section requires a table row («Displayed age | Asia/Tashkent |
  `display_age` via `business_today()` | manager-facing age from DOB»). One-line edit —
  owner's go needed (plan C11).
- **[LOW] CLAUDE.md budget note (design §4.13).** «Producer adds Opus turns per send —
  check Usage 'Agent SDK' after the big-bang deploy» — CLAUDE.md is owner-governed;
  add at your convenience (plan C12).

**Standing 1a owner-proposals** (in "## ⚠️ Owner — proposals" below) remain for 1d/pre-deploy: #1
vision infra-error escalation (MUST before big-bang), #3 `FileRef.size`, #4 `DocumentFacts.unreadable()`
factory, #9 stale `-m vision` bank tests. CLOSED owner-authorized 2026-07-04 (same-day session): #7
PyCharm leg removed from the gates ENTIRELY + `/lint` moved to Post-work-only (dev-execute per-task
lint removed); #10 all stale `libs/services/…` doc paths fixed (25 refs, 10 docs); #11 `handlers.md
§40` trimmed to `full_ru`/`full_uz` (short_* marked LEGACY read-fallback-only). Earlier same day:
the `memory: bool` redundancy — CLOSED (`43342e95`).

## NOT DONE / residual (mandatory)
- See «Residual (for 1d — honest boundaries)» in the 1c section above + the standing 1a
  owner-proposals (#1 vision escalation — 1d MUST, #3 FileRef.size, #4 unreadable() factory,
  #9 stale `-m vision` bank tests) — tracked there. Section added at the 2026-07-05 format
  migration; refresh at every stage end (hook-enforced).
