# vision-speed — design

Owner contract 2026-07-31 (backlog row = the seed, all six items owner-approved same day).
Evidence base: bench session baad5c46 (3 rounds, 9 real clinic documents) · live blocker
reproduction 2026-07-31 14:36–14:45 (`contact_passports` 0 rows after two photo reads) ·
case-bank C36/C37 (incl. the live «ветка» violation) · owner ruling in THIS design session:
the enumerated `ai/**` brain deltas ship IN this phase (design approval = the owner's button
for exactly those edits).

## 1. Problem

**Context.** The manager's photo turn in the 🧪 analyses dialog takes ~26 s: the eye is
Claude (Opus) at 10.7–13.1 s per passport read, the read starts only when the brain calls
`read_file` mid-turn, and the turn budget (`max_turns=3`) is burned by the tool ladder.
Two proven production-class defects ride the same surface: (a) a NEW girl cannot be staged
for the lab — `send_to_lab`'s Seatbelt 2 reads `contact_passports` at COMPOSE time and is
blind to the `link_by_passport` staged the same turn (live repro 2026-07-31); (b) when a
turn hits the budget, the engine misclassifies `error_max_turns` on a resumed attempt as a
broken resume → silent fresh retry with the bare `INPUT:` (no HISTORY/STATE/LABS) → pointer
overwritten → the brain that read the passport is abandoned and the manager gets «Фото до
меня не дошло» confabulations.

**Decision drivers.** 1) The manager never waits on the eye (owner). 2) Passport dates
never block — the manager decides (owner). 3) All anti-fraud dropped from prompts (owner).
4) Blast radius: the lab/doctor conveyor mid-acceptance must stay untouched where possible.
5) C37 wording principles: refusal/warning texts name only manager-visible facts.
6) Shared Max-20x rate limit: moving vision off Claude frees subscription headroom.

**Success criteria.** Photo turn ~26 s → ~12–15 s on dev (measured); the live-repro
scenario (new girl: photo → link staged → send staged → ✅) passes end-to-end; a turn-limit
error no longer produces a fresh-session confabulation (regression test); an identity
confrontation with N candidates shows N photos in one album; expiry lands in
`contact_passports.expiry_date` and is voiced as a warning only.

**Out of scope.** Identity-merge scheme (owner: not now — future phase on his word);
doctor/lab dialog first-turn amnesia analogues (their runners keep their own logic — noted
for a future phase); Gemini `media_resolution` tuning (bench latency already meets target);
any change to the lab/doctor NEUTRAL-prompt read path beyond `temperature=0`.

## 2. Decision

**Sub-decision A — prefetch placement.** Options: (A1) a new small APP-scoped
`VisionPrefetchService` registry (file_id → supervised task), fired by the producer dialog
at capture, claimed by `read_file`; (A2) a cache inside `DocumentReaderService`; (A3) a
Redis-persisted facts cache. **Chosen: A1.** A2 gives the ONE shared service a second
responsibility and silently shares the cache with lab/doctor surfaces (driver 4); A3
persists PII for no gain — a restart miss simply degrades to today's live read, exactly the
lossy-cache class `architecture.md` permits. Matrix skipped: one dominant criterion
(blast radius), §7 rule.

**Sub-decision B — the amnesia policy.** Options: (B1) subtype-aware engine (turn-limit ≠
resume failure) + per-surface `fail_and_clear` resume policy + pointer-oracle preamble;
(B2) auto-continue the session on `error_max_turns`; (B3) only raise `max_turns`.
**Chosen: B1.** B2 hides a cost loop (each continue can re-hit the cap) and papers over the
misclassification; B3 leaves the whole confabulation class alive for any future limit hit.
B1 is the only option where EVERY path ends with either the same healthy session resumed or
a rebuilt full preamble — never a bare-INPUT fresh session. Matrix skipped: correctness
dominates.

**Reuse verdict:** extend `libs.vision.prompt` (per-type perception constants beside
`NEUTRAL_VISION_PROMPT` — the card names the vocabulary as the extension point) + compose
`libs.telegram.media_albums` (`input_media_for`, ≤10 chunking) with the proven
`libs.flows.group_confirm` album shape (caption on LAST item, keyboard as its own trailing
message) + extend `FsmStagingStore` / `DocumentReaderService` / `SurfaceConfig`; build new
`libs/vision/prefetch.py` (no catalog neighbour — the probe's closest hits are enums/i18n,
nothing in the estate does capture-time speculative reads) + build new
`libs/telegram/download.py` (not speculative: the rule of three already fired — `### dry`
backlog row 2026-07-30 names the three hand-rolled download sites; this phase adds the 4th).

## New components/concepts

Probe run (`uv run python -m tooling.dry.probe.reuse_probe "vision prefetch at capture;
per-type perception prompt contract; passport expiry date column; multi photo album marker
send_media_group; staged action check in seatbelt; session resume max_turns error policy;
video intake download in producer dialog" --area libs/vision --area libs/flows --area
apps/potential --area libs/telegram`):

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols ==
  [registry] `libs.core.i18n` — Bilingual i18n helpers …
  [symbols] `BloodType` · `City` · `ContactStatus` · `Disposition` · `FileCategory` · `FileSource`
  showing 7 of 2232 raw matches
== similar FEATURES ==
  [features] `Advisor history scoping (MED0 D5)` · `Enum Display Values` · `Error Reporting`
  · `General board` · `Log Module Tag` · logging-event registries
  showing 7 of 64 raw matches
== duplicate families in your area ==
families in your area: 0 (repo total: 22)
```

Reading: no symbol/feature neighbour for the prefetch seam, the perception contract, or the
album grammar — the real neighbours were found in the dry cards by hand (`libs.vision.prompt`,
`libs.telegram.media_albums`, `libs.flows.group_confirm`, `libs.telegram.file_send`) and are
cited in the Reuse verdict above. New names follow the glossary shapes: `claim`/`start`
(service verbs), `perception_prompt_for` (map value→value `<x>_for_<y>`).

## 3. Changes — overview

| № | What changes | Files |
|---|---|---|
| 1 | Vision route: passports + manager surface → Gemini | `libs/vision/route.py`, route tests |
| 2 | Per-type perception contract + `temperature=0` + fixed passport keys | `libs/vision/prompt.py`, `libs/vision/gemini_reader.py`, `libs/core/passport_dates.py`, `libs/llm/mcp/tools/read_file.py`, vocabulary drift-lock |
| 3 | Anti-fraud removal (brain deltas + code wording; MRZ machinery goes silent) | `ai/surfaces/potential-normalizer/CLAUDE.md`, `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md`, `ai/common/rules/passport-authenticity.md` (DELETE), `apps/potential/providers/normalizer.py`, `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py` (THINK_HARD), `apps/potential/mcp_producer_tools.py` (link description), tests |
| 4 | `contact_passports.expiry_date` column + STATE line + link arg | `db/migrations/conduit/006_passport_expiry.sql`, `apps/potential/repositories/passport_repo.py`, `apps/potential/services/passport_service.py`, `apps/potential/mcp_producer_tools.py`, `apps/potential/services/advisor_context.py`, tests |
| 5 | Stale-read guard → stage-time warning note | `apps/potential/mcp_producer_tools.py`, `apps/potential/mcp_producer_messages.py`, brain delta (in №3 files), tests |
| 6 | Vision prefetch at capture, claimed by `read_file` | NEW `libs/vision/prefetch.py`, `libs/providers/vision.py`, `libs/llm/mcp/tools/read_file.py`, `apps/potential/.../track_b/producer_dialog.py`, tests |
| 7 | Video into the analyses dialog + shared download helper | `libs/flows/brain_dialog.py` (ContentRule), `producer_dialog.py`, NEW `libs/telegram/download.py`, repoint `apps/lab/services/lab_intake_service.py` · `apps/potential/services/passport_photo_source.py` · `mcp_producer_tools._reupload_document_as_photo`, tests |
| 8 | `[[PHOTO:]]` multi-id → DM/group albums | `libs/flows/brain_markers.py`, `libs/flows/brain_dialog.py`, brain delta (8-producer §confrontation), mock-parity check, tests |
| 9 | Stage-aware Seatbelt 2 (staged link + staged-dob program gate) | `apps/potential/mcp_producer_tools.py`, `producer_dialog.py` (FsmStagingStore), `libs/llm/mcp/registry.py` (staging Protocol), tests |
| 10 | Engine: turn-limit ≠ resume failure · `fail_and_clear` policy · pointer-oracle preamble · producer `max_turns` 3→10 | `libs/llm/engine/claude_process_manager.py`, `libs/llm/engine/normalizer_surface.py`, `apps/potential/providers/normalizer.py`, `producer_dialog.py`, tests |
| 11 | Tool wording → stage-on-compose | `apps/potential/mcp_producer_tools.py` (merged into №3 link rewording), `8-producer.md` §On-✅ verified consistent — no edit |
| 12 | Knowledge sync (specs · logging registry · dry cards · case bank) | `docs/system/libs/vision/vision-capture.md`, `docs/system/libs/llm/mcp/tools/read-file-service.md`, `docs/system/libs/llm/engine/surfaces.md`, `docs/system/apps/potential/producer-dialog.md`, `docs/system/apps/potential/logging-events.md`, `.claude/skills/dry/cards-libs.md` + `cards-libs-telegram.md`, `docs/development/conveyor-5-brain-case-bank.md` (C37 enabler note) |

## 4. Detail

### 4.1 Route flip (№1)

`route_vision_read` rules 2 (`KNOWN_PASSPORT`) and 4 (`MANAGER_SURFACE`) return
`LlmProvider.GEMINI`. The `RouteRule` members stay distinct (the rule name rides every
`document_read_started` event — reconstruction unchanged). `_OTHER_EYE` already makes
Claude the automatic fallback. Model stays `settings`-driven `gemini-3.1-pro-preview`
(bench: ~3.4 s median on passports, 100 % field accuracy incl. a sideways booklet and real
handwriting; 2.5-flash REJECTED — mangles handwriting: surname, «90/160» for АД 90/60).
Docstring rewritten: rule 2's rationale «frontier vision for MRZ» dies with the MRZ
contract. Route tests updated to the new expectations.

### 4.2 Per-type perception contract (№2)

The eye becomes a fixed PERCEPTION layer — verbatim-not-interpret, per-type JSON,
`unreadable` escape; the brain interprets. Two new constants in `libs/vision/prompt.py`
beside `NEUTRAL_VISION_PROMPT` (the card's named extension point):
- `PERCEPTION_PROMPT_IMAGE` — one prompt, per-type output branches: **passport** →
  `{"doc_type": "passport", "fields": {"surname", "given_name", "patronymic", "dob",
  "passport_no", "expiry_date", "doc_type_detail": "booklet|id_card"}}` — dates ISO,
  values AS PRINTED, **no MRZ, no check digits, no zone comparison, no authenticity
  wording anywhere in the prompt**; **medical document** → doc_type + patient + date +
  verbatim extraction (analysis table rows as printed / UZI sizes + conclusion word-for-word
  / anketa filled fields incl. handwriting) in `fields`+`structured`; **non-document
  photo** → type (selfie/screenshot/other) + short description + ALL visible text verbatim.
- `PERCEPTION_PROMPT_VIDEO` — what happens in 2–3 sentences (who/what/action, any document
  shown, live person vs off-screen) + what is SAID (Gemini processes the audio track
  natively; 1 FPS default sampling — both verified: ai.google.dev video-understanding docs).
- `perception_prompt_for(mime: str) -> str` picks video vs image by mime.
Scope: the perception prompts drive ALL `MANAGER_ANALYSES` reads (prefetch + `read_file`
live path — the model-supplied `prompt` arg stays in the tool schema but no longer shapes
the extraction on this surface; it is captured in logs only). LAB/DOCTOR surfaces keep
`NEUTRAL_VISION_PROMPT` + caller prompt — zero conveyor drift (driver 4).
`GeminiVisionReader` config gains `temperature=0` (eye-wide: extraction is verbatim by
definition; python-genai `GenerateContentConfig.temperature` verified).
`libs/core/passport_dates.py`: `_BIRTH_KEYS` gains `"dob"` (the fixed key would otherwise
miss the birth-date match; `"expiry_date"` already substring-matches `"expiry"`; ISO format
already in `_PRINTED_FORMATS`). `read_file` behaviour with the new contract: no MRZ line →
`mrz_checks {"present": False}` → no re-read → no `mrz_ok` noise; `date_checks` computed
from the printed fixed keys (age + expired). Vocabulary drift-lock
(`tests/libs/vision/test_doc_type_vocabulary.py`) extended to the new constants. A NEW
drift-lock pins the passport fixed-key set in ONE place against its three consumers
(perception prompt ↔ `_LINK_SCHEMA` args ↔ `passport_dates` key lists) — grill G1.

### 4.3 Anti-fraud removal (№3) — the enumerated `ai/**` deltas

Owner-authorized in this design session (option «Править в этой фазе»). Verbatim deltas:
- **`ai/surfaces/potential-normalizer/CLAUDE.md`**, «Voice with the manager» rule 3 —
  replace «A technical detail is spoken only when it IS the reason: expired → the expiry
  date; forged → what does not match, in one sentence.» with: «A technical detail is
  spoken only when it IS the reason: expired → the expiry date, in one sentence.»
- **Same file**, second `<example>` — replace «The document is expired. The reply says so
  and gives the expiry date — that date IS the reason — then says she cannot be sent with
  it. Nothing else.» with: «The document is expired. The reply says so, gives the expiry
  date and offers to ask for a fresh photo — then continues with the send if the manager
  says to go on. Nothing else.»
- **`8-producer.md` §Reading a passport** — replace the sentence «The document's
  authenticity and its dates are the shared passport-authenticity rule: the `date_checks`
  block arrives computed in the read_file result — state the facts from there and do no
  date arithmetic of your own.» with: «The document's dates are code-computed facts: the
  `date_checks` block arrives in the read_file result — state the facts from there and do
  no date arithmetic of your own. An expired passport is a warning you voice once, with
  the expiry date — it never blocks a send; the manager decides.»
- **`8-producer.md` §The target set, item 2** — replace «fresh → reuse it and ask only for
  what is still missing; stale or "none on file" → ask for a passport photo, plainly (she
  simply hasn't sent it yet — no system-speak about readings or records).» with: «on
  file → reuse it and ask only for what is still missing; when it is stale (read more than
  2 months ago) say so in one short sentence — the manager may ask for a fresh photo, and
  the send proceeds either way; none on file → ask for a passport photo, plainly (she
  simply hasn't sent it yet — no system-speak about readings or records).»
- **`8-producer.md` §Identity confrontation — screen B** — replace «the matched card's
  passport photo via `[[PHOTO: <file_id>]]` when the result carries one» with: «the
  matched cards' passport photos via `[[PHOTO: <file_id>, <file_id>, …]]` — every photo
  the results carry, one album (C37 principle 3)». Also apply the C36 clause removal
  recorded in the bank: drop «and who worked with her before, when you truly know it».
- **`ai/common/rules/passport-authenticity.md` — DELETE.** Reference sites (repo grep,
  design-time): `apps/potential/providers/normalizer.py:69` (bundle line — dies with it);
  `tests/apps/potential/providers/test_normalizer_brain.py:122,134` (bundle drift-lock —
  updated to the shrunk list); `8-producer.md:52` (reworded above);
  `docs/system/libs/llm/engine/surfaces.md:65` + `docs/system/apps/potential/producer-dialog.md:34`
  (spec sync, №12); `docs/development/plans/2026-07-06-conveyor-1-fix-design.md` (historical
  «already done» record of its CREATION — stays as archive text, not an instruction).
Code wording (not `ai/**`): `THINK_HARD_LINE` (`producer_dialog.py:98`) → «Think hard
about this turn: it carries a file — read it carefully and walk the identity ladder before
you answer.» (`test_think_hard.py` updated). `link_by_passport` tool description → «Save
the read passport for this girl: inserts the passport row, updates her name + date of
birth and stores the expiry date. Pass linked_contact_id (+ matched_on, confidence,
confirmed_same_name) when the identity ladder found the same person. Stage it on the
compose turn, BEFORE send_to_lab — the ✅ press commits both in order.» (also №11).
MRZ machinery (`libs/core/mrz.py`, `mrz_candidate_line`, `_REREAD_SUFFIX`, the `mrz` arg
in `_LINK_SCHEMA`, `PassportApplyService` verify path) STAYS and goes silent — `mrz`
arrives null (owner: keep the code). No deletion, so no further reference enumeration.

### 4.4 `expiry_date` column (№4)

Migration `db/migrations/conduit/006_passport_expiry.sql`:
`ALTER TABLE call_bot.contact_passports ADD COLUMN IF NOT EXISTS expiry_date date;`
(additive; old rows NULL = unknown; backwards-read safe, `database.md` §19).
`PassportRecord` + `PassportRepository.insert` gain `expiry_date`;
`PassportApplyService.apply(expiry_date: date | None)` persists it; on the F-B7 reuse
branch (same passport re-read) a NULL-expiry row is backfilled when the new read carries
one (single UPDATE). `_run_link_by_passport` parses `args.get("expiry_date")` via
`_parse_date`; present-but-unparseable → save NULL + `producer_link_expiry_unparsed`
WARNING (never a refusal — expiry never blocks, and a refusal would burn a turn; contrast
dob, which gates age and keeps its refusal). `advisor_context._passport_part` gains the
expiry fact: `passport: № … (dob …, read … — fresh, reusable, expires 2027-01-15)` /
`… — expired 2026-05-01`. The brain voices the warning per the 4.3 deltas; NO tool blocks
on expiry anywhere.

### 4.5 Stale-read guard → warning (№5)

`_run_send_to_lab`: the `PASSPORT_FRESH_DAYS` refusal branch is REMOVED. The stale fact is
computed in the same place and, on the STAGE path only, appended to the staged reply:
`ProducerMsg.staged("send_to_lab") + "; note: the passport was read on {date}, more than
2 months ago — you may offer a fresh photo; the send proceeds"`. The brain relays it as
the ONE extra caveat sentence its confirm rule already allows (C37: a manager-visible
fact — a read date — never plumbing). The press path adds no note (post-commit noise).
`ProducerMsg.send_passport_stale` is renamed/reworded to `passport_stale_note` (reference
sites: `mcp_producer_tools.py:548` — dies with the refusal; tool tests updated).
`PASSPORT_FRESH_DAYS` stays — it still drives the STATE-line fresh/stale verdict.

### 4.6 Vision prefetch (№6)

NEW `libs/vision/prefetch.py::VisionPrefetchService` (APP scope; provided from the
existing `libs/providers/vision.py` — manual libs registration already covered, DI §6):
- `start(*, file_id: str, mime: str, telegram_id: int, contact_id: int | None) -> None` —
  idempotent (a live/done entry for the id → no-op); spawns a supervised named task
  (`vision-prefetch-{id}`, strong-ref registry, done-callback → `vision_prefetch_crashed`
  ERROR — pages) that calls `DocumentReaderService.read(telegram_id, prompt=
  perception_prompt_for(mime), file_id=file_id, surface=Surface.MANAGER_ANALYSES)`.
- `claim(file_id: str) -> DocumentFacts | None` — entry present → `await asyncio.shield
  (entry.task)` (a cancelled brain turn must not kill the shared read); crashed/absent →
  None (caller falls back to a live read). Entries are KEPT after claim (a same-file
  re-read inside one dialog reuses the finished task) and lazily evicted on `start`/`claim`
  (done + older than `_PREFETCH_TTL_S = 900`, registry cap 256 oldest-done-first; a RUNNING
  task is never cancelled by eviction).
- Restart/miss story: process-local by design — `architecture.md`'s lossy-cache class; a
  miss is byte-identical to today's live read.
- Events: `vision_prefetch_started`/`vision_prefetch_completed` (in-task pair, INFO, carry
  `file_id` + `doc_type` + elapsed) · `vision_prefetch_claim_hit`/`vision_prefetch_claim_miss`.
  Gemini usage recording is untouched — every prefetched read lands its `llm_usage` row
  through the existing recorder.
Wiring: `producer_dialog.on_dialog_input` fires `start(...)` immediately after a successful
`capture.capture(...)` (the files row + gs_uri must exist first), BEFORE `feed_input` — the
read runs in parallel with the brain turn. `read_file._run`: when
`ctx.surface is Surface.MANAGER_ANALYSES` → `facts = await prefetcher.claim(ctx.file_id)`;
miss → `service.read(prompt=perception_prompt_for(...), …)`. The mrz/date_checks
post-processing in `read_file` is unchanged (and self-silencing, 4.2). Handler DI note:
`on_dialog_input` reaches 5 injected deps — at the cap; if Plan needs one more, bundle
capture+prefetcher into a small `ProducerIntakeDeps` (the fix-2 T19 `ProducerConfirmDeps`
precedent). Expected effect (bench + current logs): photo turn ~26 s → ~12–15 s.

### 4.7 Video into the analyses dialog + shared download helper (№7)

`register_content_rules` `open_rule.allowed` gains `"video"`. Blast radius verified at
design time: the rule is shared with the lab dialog states, but media in lab topics are
consumed by the higher-priority board router (`F.photo | F.document | F.video`,
C-Exec-7 «board router wins first») — the lab dialog handler never sees them; the only lab
effect is that a video during a live girl-topic dialog now PASSES the filter to the intake
it was always meant for. `on_dialog_input` file branch gains `msg.video` (`file_id`,
`kind="video"`, `mime = msg.video.mime_type or "video/mp4"`); capture + prefetch identical
(Gemini reads the gs:// video natively — audio incl.; the Claude fallback keeps its ffmpeg
montage). >20 MB works wherever the local Bot API serves the file from disk (prod + LAB;
plain-cloud dev stays capped at 20 MB — dev-only, accepted). The download itself goes
through the NEW shared helper `libs/telegram/download.py` (`download_file_to_path(bot,
file_id, dest)` + `download_file_bytes(bot, file_id)` with the stamina mini-retry) — the
`### dry` rule-of-three row (2026-07-30): repoint `lab_intake_service._download_with_retries`,
`passport_photo_source.fetch_bytes`, `mcp_producer_tools._reupload_document_as_photo`, and
this new 4th site; the row's `FileKind` twin-alias unification rides the same sweep. Move
discipline: extract-verbatim, one commit, existing tests stay green.

### 4.8 `[[PHOTO:]]` multi-id albums (№8)

`brain_markers.split_photo_line` value parses into `photo_ids: tuple[str, ...]` (comma or
whitespace separated inside the ONE whole-line marker; `ParsedReply.photo_id` becomes
`photo_ids` — consumers enumerated: `brain_dialog._resolve_photo_marker` + engine call
sites + `tests/libs/flows/test_brain_dialog.py` / `test_brain_markers_properties.py` /
`test_brain_markers_reply.py`). The identity whitelist filters per id (the whitelist
already accumulates a LIST of candidate photos — multi-candidate ids are already there).
`_send_reply` dispatch: 0 → text (unchanged); 1 → today's captioned-photo path (keyboard
on the photo); 2+ → `input_media_for("photo", …)` chunks of ≤10, body as caption on the
LAST item of the last album when ≤1024 (F2-55 live-proven: renders under the pack), else
bare albums + the text message; the keyboard ALWAYS rides its own trailing message for 2+
(albums carry no reply_markup — the `post_group_confirm` shape, reused not re-derived).
DM sends via `bot.send_media_group`, group surfaces via `group_sender.send_media_group`
(2–10 native, already paced). Mock parity: `tests/mock_server/methods/media.py` already
routes `sendMediaGroup`; Plan verifies photo-album coverage + adds a mock-feature test if
photos are not yet exercised (testing.md Mock parity clause). Case-bank C37 «enabling CODE
change» note gains «shipped at vision-speed» (№12).

### 4.9 Stage-aware Seatbelt 2 (№9 — fix-3 blocker, half а)

`FsmStagingStore` gains `staged_args(tool: str) -> dict | None` (this turn's latest staged
args; the staging Protocol in `libs/llm/mcp/registry.py` gains the method — the concrete
store stays in `apps/potential`, layering intact). `_run_send_to_lab` Seatbelt 2, COMPOSE
path (`ctx.confirmed is False`): `row is None` → if `ctx.staging` carries a staged
`link_by_passport`, PASS — the freshness check is skipped (the passport is being read this
very turn) and the donor/age program gate runs on the STAGED dob (`_parse_date` of the
staged args' `dob` — grill G6: parsed through the same helper as the link tool itself, so
the two can never disagree on format), instead of `row.dob`. Neither DB row nor staged
link → the refusal stays, with the hint extended: `no passport on file — ask for a
passport photo (or stage link_by_passport first on this compose turn)` so a wrong-ordered
brain self-corrects within the turn. PRESS path (`confirmed=True`) is UNCHANGED — the press
executes `link_by_passport` at `PRESS_PRECEDENCE` 0 before `send_to_lab` at 2, so the row
exists; a refused/crashed link drifts the press exactly as today (non-transactional by
design). Cross-turn note: staging REPLACES the list each turn (existing contract), so the
seatbelt honours only THIS turn's staged link — consistent with the brain rule «stage the
full set each compose turn» (§On-✅, already worded so).

### 4.10 Engine repair (№10 — fix-3 blocker, half б)

Three composed changes, each small:
- **Turn-limit ≠ resume failure.** `claude_process_manager.send()`, the
  `ResultMessage.is_error` branch: a subtype in `TURN_ERROR_SUBTYPES: Final[frozenset[str]]
  = frozenset({"error_max_turns"})` is a TURN error even on a resumed attempt — no silent
  fresh retry, no pointer overwrite (a failed turn never `set_pointer`s); log
  `claude_turn_limit` WARNING, capture the error turn, yield `error` (the surface's
  standard «could not…» fallback banner via `classify_error` → `unknown`). The manager's
  next message resumes the SAME healthy session with full memory. Conservative set on
  purpose: `error_during_execution` can legitimately be a corrupt-resume crash and stays in
  the retry class. Verified against installed claude-agent-sdk 0.2.95
  (`_internal/query.py:335` names the subtype); grill G2 pins it with a drift test that
  greps the installed SDK for the literal (skip when sources unavailable) + the subtype is
  logged on every error result so an upstream rename is visible in logs.
- **Per-surface resume policy.** Constructor knob `resume_fallback: Literal["retry_bare",
  "fail_and_clear"] = "retry_bare"` (default = status quo for QA/lab/doctor/vision). On a
  TRUE resume failure with `fail_and_clear`: `await self._store.clear(telegram_id)` (the
  dead session's pointer+mirror are useless), log `claude_session_lost` WARNING, yield
  `error` — never the bare-question fresh retry. `SurfaceConfig` gains `max_turns: int |
  None = 3` and `resume_fallback` (surface = data); `build_normalizer_config` sets
  `max_turns=10, resume_fallback="fail_and_clear"` for `Surface.MANAGER_ANALYSES` only
  (TREATMENT keeps defaults); the normalizer provider passes both through.
- **Pointer-oracle preamble.** `producer_dialog` retires the write-ahead FSM flag
  `first_turn_done` (sites: lines 190/461/482 + `test_producer_dialog.py`; the doctor/lab
  runners' own `first_turn_done` logic is theirs and out of scope): the preamble decision
  becomes `await process_manager.session_store.get_pointer(tid) is None → compose
  HISTORY/STATE/LABS/CALENDAR first-turn prompt`. The pointer exists iff SOME turn of this
  dialog succeeded (entry `leave_claude_surface` clears memory; `set_pointer` fires only on
  success), so EVERY path — first-turn error, turn-limit banner, session lost — converges
  on «no session ⇒ full preamble next message». This kills both live confabulation cases
  («Фото до меня не дошло», «списка не вижу») at the root.
- **`max_turns=10` rationale:** a rich compose turn = read_file + search_identity +
  record_identity_answer + link_by_passport + set_switch_program + send_to_lab + ask —
  ~8 assistant turns; 10 bounds a runaway while never truncating a legal ladder. The
  vision manager's own `max_turns=3` is untouched (owner 2026-07-09 «не подымаем» —
  scoped to the document-reader). Rate-limit note: the turn ceiling rises, but the photo
  turn's Claude work DROPS (vision moves to Gemini) — net subscription headroom improves.

### 4.11 Tool wording (№11)

`link_by_passport` description rewording is in 4.3; `8-producer.md` §On-✅ was READ at
design time and is already stage-on-compose («Stage in the executing order: link_by_passport
first, send_to_lab second») — no brain edit needed here. `send_to_lab` description
unchanged (it never mentioned ✅ ordering).

### 4.12 Knowledge sync (№12)

Per the process knowledge-sync gate, updated in the SAME phase: `vision-capture.md` (route
flip, perception layer, prefetch, temperature, expiry flow), `read-file-service.md` (claim
path + fixed passport keys), `surfaces.md` (SurfaceConfig fields, producer max_turns/policy,
the shrunk common bundle), `producer-dialog.md` (video, prefetch, pointer oracle, stale
warn, expiry, albums), `logging-events.md` (the №6/№10 events), dry cards
(`cards-libs.md`: prefetch card + `libs.vision.prompt` card note; `cards-libs-telegram.md`:
download-helper card), case-bank C37 enabler note, and the `### dry` backlog row closes.
Every behavioural change lands its test in the same task (route tests, perception key
drift-lock, seatbelt staged-link tests, engine subtype/policy tests, pointer-oracle
regression — «first-turn error → second message carries HISTORY/STATE/LABS», album shapes,
ContentRule drift-lock, migration smoke).

## 5. Grill results

| # | Failure imagined (3 months later) | Verdict |
|---|---|---|
| G1 | Passport key drift: someone renames a fixed key in the perception prompt; `link` args / `passport_dates` stop matching → silent age/expiry loss | MITIGATE — the three-consumer drift-lock (4.2) |
| G2 | SDK upgrade renames `error_max_turns` → the subtype check silently stops matching → amnesia returns green | MITIGATE — SDK-source drift test + subtype logged on every error result (4.10) |
| G3 | Pointer-oracle mishap: Redis blip at `get_pointer` crashes the handler | ACCEPT — `feed_input`'s catch shows the bilingual fallback; Redis-down ≈ bot-down; regression test pins the oracle happy paths |
| G4 | Stale warn becomes invisible (brain stops voicing it) | MITIGATE — code-guaranteed stage-note (4.5) + C37 judge grade; the note text names only manager-visible facts |
| G5 | Album keyboard carrier fails to send → a turn with no ◀ | ACCEPT — typed input is always open (F2-37), the next input re-arms; failure path = today's photo-path failure story |
| G6 | Seatbelt staged-dob parse diverges from the link tool's parse → donor gate slips to press | MITIGATE — one shared `_parse_date` + a test staging an over-age dob (4.9) |
| G7 | Lab-side surprise from the video ContentRule widening | MITIGATE(analysed) — board router wins for media in topics; net lab effect is a latent unblock; stated in 4.7 |
| G8 | `temperature=0` subtly shifts lab form reads | ACCEPT — verbatim extraction wants determinism; Конвейер-5 polygon re-judges all brains before deploy |
| G9 | Prefetch burns Gemini reads for files the brain never reads; semaphore(2) contention with the classifier | ACCEPT — cost visible in `llm_usage`; semaphore is the named knob (`GEMINI_VISION_SEMAPHORE`) if queueing shows up in `vision_prefetch_completed` timings |
| G10 | `fail_and_clear` fires on a transient CLI crash mid-resume → pointer cleared, next turn pays a full preamble rebuild | ACCEPT — a slower-but-correct turn beats a fast confabulation; WARNING logged each time |

Red-team extras: shipping brain and code out of sync — closed by the owner's in-phase
ruling; prerequisite feasibility — no owner-side setup exists (Gemini/Vertex live, GCS
live, local Bot API live in prod); inversion — the one guaranteed-failure move would be
keying prefetch on anything but the C20-captured `file_id`, which 4.6 pins.

## 6. Self-review

Checked: no section contradicts another (stale guard: refusal removed in 4.5, STATE
verdict kept in 4.4/4.5 consistently; §On-✅ consistency verified in 4.11); scope is one
coherent surface (producer + its vision path) — big but not splittable without shipping a
brain that contradicts its tools; every №1–12 row has a §4 section; deletion completeness
enumerated for `passport-authenticity.md`, `first_turn_done`, `send_passport_stale`, the
stale-refusal branch; relocation completeness for the download-helper extraction names all
four call sites; unproven assumptions carried into tests (G1/G2/G6 drift-locks) rather than
into prose. Fixed inline during review: the expiry-backfill-on-reuse branch (4.4) and the
staged-dob program gate (4.9) were added after the first pass caught the gaps.

## 7. Out of scope

- Identity-merge scheme (owner 2026-07-31: not now; seeds a future phase on his word).
- Doctor/lab dialog runners' own `first_turn_done` logic and any `fail_and_clear` adoption
  there (same engine class of risk — flagged for a future phase, not this one).
- Gemini `media_resolution` / FPS tuning; a third vision eye; any change to the lab/doctor
  read prompts beyond `temperature=0`.
- The old `NEUTRAL_VISION_PROMPT` retirement — it stays the lab/doctor contract until the
  conveyor's own phase revisits it.
- Restoring any anti-fraud/MRZ behaviour behind a flag — dropped, not parked (owner).
