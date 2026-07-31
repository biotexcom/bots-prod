# vision-speed — implementation plan

**Goal:** the manager never waits on the eye — passport/manager-surface reads move
Claude→Gemini and start at CAPTURE time, the two proven staged-send defects (compose-blind
Seatbelt 2, turn-limit amnesia) are repaired, and anti-fraud leaves the producer contract.

**Architecture:** three independent seams, one surface. (1) VISION: the route table flips two
rules to Gemini, the eye gets a fixed per-type PERCEPTION contract (verbatim-not-interpret,
`temperature=0`), and a new APP-scoped `VisionPrefetchService` starts the read the moment the
file is captured — `read_file` then awaits a task that is already running. (2) PRODUCER TOOLS:
`contact_passports` gains `expiry_date`; passport dates never block (stale → a note on the
staged reply, expired → a brain warning); Seatbelt 2 learns to see a `link_by_passport` staged
on the SAME compose turn. (3) ENGINE: a turn-limit error is no longer misread as a broken
resume, the producer surface fails-and-clears instead of retrying bare, and the first-turn
preamble decision moves from an FSM write-ahead flag to the session pointer itself.

**Tech Stack:** Python 3.13 · aiogram 3 · Dishka · asyncpg/Postgres · Redis ·
`claude-agent-sdk` 0.2.95 (CLI subprocess) · `google-genai` 2.10.0 (Vertex) · stamina · pytest
+ pytest-asyncio (auto mode) + xdist.

**Design:** `docs/development/plans/2026-07-31-vision-speed-design.md` (owner-approved
2026-07-31). Read it in full before Task 1.

---

## Context briefing

### Read FIRST (in this order, in full)
1. `docs/development/plans/2026-07-31-vision-speed-design.md` — the approved decisions.
2. `.claude/rules/process.md` · `.claude/rules/selfheal.md` — the cycle + the door contract.
3. `.claude/rules/dependency-injection.md` (§6 libs providers are MANUAL, §15 LLM surfaces) ·
   `.claude/rules/handlers.md` (§2 max 5 DI deps, §13 fire-and-forget) ·
   `.claude/rules/handlers-potential.md` · `.claude/rules/error-handling.md` (§2 matrix, §4
   retry, §7 supervised tasks) · `.claude/rules/logging.md` (§4 100 % capture, §13 pairing) ·
   `.claude/rules/database.md` (§15–19 migrations) · `.claude/rules/testing.md` (§1 the ONE
   command, Mock parity) · `.claude/rules/templates.md` (§14 banners) ·
   `.claude/rules/timezone.md` (no new clock is added by this phase — see Clarify C7).
4. The `dry` skill: `.claude/skills/dry/SKILL.md` + every `cards-*.md` shard.

### Architecture facts a zero-context executor needs
- **The eye.** `DocumentReaderService.read()` (`libs/llm/engine/document_reader.py:177`)
  resolves the `files` row by the CODE-supplied `file_id`, calls
  `route_vision_read(mime, category, surface)` and runs primary→fallback. Both adapters
  (`GeminiVisionReader`, `ClaudeVisionReader`) satisfy the `VisionReader` port
  (`libs/vision/reader.py:42`) and return `DocumentFacts`.
- **The tools.** Every producer write tool runs its validation ladder, then hits its STAGE
  POINT: `_stage_or_refuse(ctx, tool, args)` (`apps/potential/mcp_producer_tools.py:306`) —
  on the compose turn it PARKS the action in `ctx.staging` and answers `staged: …`; on the ✅
  press (`ctx.confirmed=True`, `ctx.staging=None`) it returns None and the tool commits.
  The press executes the parked list in `PRESS_PRECEDENCE` order (`link_by_passport`=0 …
  `send_to_lab`=2), in CODE, with no model turn.
- **The engine.** `ClaudeProcessManager.send()`
  (`libs/llm/engine/claude_process_manager.py:475`) spawns one CLI subprocess per question.
  Memory = a Redis pointer (`RedisSessionStore.get_pointer/set_pointer`) → `options.resume`.
  ANY failure of a resumed attempt currently triggers ONE silent fresh retry.
- **The dialog.** `producer_dialog.py::on_dialog_input` captures the file (C20), composes the
  prompt (first turn = labelled HISTORY/STATE/LABS/CALENDAR blocks, later turns = bare
  `INPUT:`) and hands off to `libs/flows/brain_dialog.py::feed_input`, which runs the turn
  fire-and-forget and renders the reply.

### Global constraints (exact values — copy them, do not re-derive)
- `PASSPORT_FRESH_DAYS = 60` (`apps/potential/common/constants.py:14`) — STAYS; it now drives
  a NOTE and the STATE verdict, never a refusal.
- Producer `max_turns`: 3 → **10**. The vision manager's own `max_turns=3` is UNTOUCHED.
- Gemini model: `settings.gemini_model` (`gemini-3.1-pro-preview`); `temperature=0`;
  `GEMINI_VISION_SEMAPHORE = asyncio.Semaphore(2)` unchanged.
- Prefetch: `_PREFETCH_TTL_S = 900`, registry cap **256** entries, evicted oldest-DONE-first;
  a RUNNING task is never cancelled by eviction.
- Telegram: album 2–10 items; caption ≤1024 chars and it rides the **LAST** album item;
  albums carry **no** `reply_markup` (the keyboard rides its own trailing message).
- Migration namespace `conduit` is at `010_delivered_refs.sql` → this phase adds **011**.
- `tests/libs/test_migrate_fresh_db.py:77` asserts `applied == 54` → becomes **55**.
- Line width ≤ 88 columns (ruff) in every snippet below.
- Every dev-cycle artefact is English (CLAUDE.md). RU/UZ text only inside `_t(ru, uz)` and
  the brain files' quoted manager-facing examples.

### Test command (the ONE canonical command — `testing.md` §1)
`pytest tests/` — full suite, ~30 s on 16 cores. Per-task loops may narrow to the named
file; every "done/green" claim in this plan runs the full suite.
Prerequisite (once per box): `docker compose -f deployment/dev/compose.test.yaml up -d`.

### Skill audit trail (dev-plan §2)
| Skill | read / skip | why |
|---|---|---|
| `python-idioms` | READ | every task writes Python; guard clauses, `StrEnum`/`Literal`, walrus, EAFP. |
| `error-handling-patterns` | READ | new failure paths: prefetch crash, unparseable expiry, turn-limit, download retry. |
| `structured-logging` | READ | 6 new events across prefetch + engine; `logging.md` §4/§13. |
| `python-testing-strategies` | READ | TDD for every task; fakeredis/AsyncMock boundaries. |
| `async-python-patterns` | READ | Task 9 spawns a supervised background task and `asyncio.shield`s it. |
| `postgres-patterns` | READ | Task 3 ships migration 011 + repo columns. |
| `telegram-features` | READ | Task 10 albums (homogeneity, ≤10, caption position, no markup). |
| `python-design-patterns` | READ | Task 9 adds ONE new service class behind a narrow surface. |
| `python-layered-architecture` | READ | new libs modules (`libs/vision/prefetch.py`, `libs/telegram/download.py`) + the `StagingStore` Protocol widening. |
| `redis-patterns` | READ | Task 12 reads the session pointer on the handler path. |
| `mock-telegram-server` | READ | Task 10 asserts album sends through `MockTelegramBot`. |
| `test-quality` | READ | Tasks 5/11 carry branch-level business logic worth mutation-thinking. |
| `dry` | READ (SKILL + all 11 `cards-*.md`) | catalog check — see the REUSE-CATALOG ledger below. |
| `harden-skill` | READ (templates only) | Task 13 syncs specs via `spec-template.md`. |
| `context7` | USED | see the External-API ledger (SDK + genai verified against the INSTALLED packages, which is stronger than doc text). |
| `fastapi-patterns` | SKIP | no `api/` route changes — `grep -rn "APIRouter" ` over the touched files: 0 hits. |
| `python-performance` | SKIP | no hot loop / data-structure choice; the latency win is I/O placement, measured end-to-end. |
| `docker-patterns` / `docker-networking-images` | SKIP | no deployment/compose change. |
| `tighten-types` / `try-except` | SKIP at Plan | they are EXECUTE-time audit skills (dev-plan §2) — run them on the code you write. |

### REUSE-CATALOG ledger (dev-plan §3)
- Cards read IN FULL: `cards-doctor.md` · `cards-lab.md` · `cards-libs.md` ·
  `cards-libs-flows.md` · `cards-libs-flows-confirm.md` · `cards-libs-llm.md` ·
  `cards-libs-models.md` · `cards-libs-repositories.md` · `cards-libs-telegram.md` ·
  `cards-potential.md` + `SKILL.md`.
- Symbol shards grepped (never read whole): `docs/system/dry-symbols/libs.md` and
  `potential.md` for `prefetch`, `perception`, `expiry`, `download`, `album`, `staged`.
- Probe re-run at Plan (design's probe + this one agree):
  `uv run python -m tooling.dry.probe.reuse_probe "vision prefetch at capture; per-type
  perception prompt; passport expiry date column; multi photo album marker; staged action
  check in seatbelt; session resume max_turns error policy; telegram download file bytes
  helper" --area libs/vision --area libs/telegram --area apps/potential`
  → `families in your area: 0` · nearest symbol hits are enums/i18n · nearest features are
  logging registries. No neighbour for any of the four new concepts.
- **Reused, not rebuilt:** `libs.vision.prompt` (extended beside `NEUTRAL_VISION_PROMPT` —
  the card names the vocabulary as its extension point) · `libs.telegram.media_albums`
  (`input_media_for`, `partition_for_albums`, ≤10 chunking) · the `post_group_confirm`
  album SHAPE (caption on the last item, keyboard as its own trailing message) ·
  `libs.files.capture.FileCaptureService` · `libs.core.passport_dates` ·
  `FsmStagingStore` / `DocumentReaderService` / `SurfaceConfig` (all extended in place).
- **Built new, with the reason:** `libs/vision/prefetch.py` (no catalog neighbour — nothing
  in the estate does capture-time speculative reads) · `libs/telegram/download.py` (rule of
  three already FIRED — the open `### dry` backlog row of 2026-07-30 names the three
  hand-rolled sites; this phase adds the 4th).
- **Deliberately NOT merged (wrong-abstraction tripwire, recorded in the new card):** the lab
  intake's `_download` keeps its local-Bot-API on-disk branch — absorbing it would put a
  per-consumer branch inside the shared helper. Only its retry CONSTANTS move.

### External-API verification ledger (dev-plan §3 — every line proven against the INSTALLED package)
| Dep | Line | Proof |
|---|---|---|
| `claude-agent-sdk` 0.2.95 | version | `uv run python -c "import claude_agent_sdk; print(claude_agent_sdk.__version__)"` → `0.2.95`. |
| " | `ResultMessage` fields we read: `subtype: str`, `is_error: bool`, `session_id: str`, `result: str \| None`, `api_error_status: int \| None` | `.venv/.../claude_agent_sdk/types.py:1145-1167` (read). |
| " | the `error_max_turns` subtype literal | `.venv/.../claude_agent_sdk/_internal/query.py:335` (a comment naming it beside `error_during_execution`). **Weak canary — honest limit:** the string is emitted by the CLI, not by the Python SDK, so the grep-drift test (Task 11 step 7) can only prove the SDK still *documents* it. The STRONG guard is that the subtype is logged on EVERY error result, so an upstream rename is visible in prod logs the first time it happens. |
| " | the error result REACHES our stream before the trailing `ProcessError` | `_internal/query.py:297-322` — the result message is `await self._message_send.send(message)`-ed, then the exception path replaces the ProcessError text. Our `send()` therefore sees `ResultMessage(is_error=True, subtype=…)` and can branch on it. Live-probed: see RED-4 below. |
| " | `ClaudeAgentOptions.max_turns: int \| None` → CLI `--max-turns` | `types.py:1653` + `_internal/transport/subprocess_cli.py:259-260`. |
| " | no native retry to reuse for the turn-limit case | the SDK retries only API-level 408/429/5xx via `SystemMessage(subtype="api_retry")`, already surfaced as `StreamEvent(kind="retry")`. A turn cap is not retryable. |
| `google-genai` 2.10.0 | `GenerateContentConfig.temperature: Optional[float]` | `uv run python -c "from google.genai import types; print(types.GenerateContentConfig.model_fields['temperature'].annotation)"` → `typing.Optional[float]`. |
| " | native retry already wired; do NOT stack stamina | `libs/llm/gemini/client.py` carries `retry_options` (pinned by `_EXTERNAL_RETRY_REGISTRY`, `tests/test_rule_guards_drift.py:262`). |
| " | video: audio track read natively, 1 FPS default sampling | design §4.2 (ai.google.dev video-understanding, verified at Design). No code contract of ours depends on the number — it shapes prompt WORDING only. |
| `aiogram` 3 | `bot.get_file` / `bot.download(file, destination=…)`; `send_media_group(media=[InputMediaPhoto…])` returns `list[Message]` | in live use at `producer_dialog.py:421-422`, `libs/telegram/media_albums.py:80-83`. `bot.download` is NOT covered by the session-level transient-retry middleware (it is not an `__api_method__` call) — which is exactly why the three sites hand-roll stamina (`cards-libs-telegram.md` → `libs.telegram.transient_retry`, "Lab intake's `_download_with_retries` overlap is benign"). |
| `stamina` | `retry_context(on=…, attempts=…, timeout=…)` | in live use at `apps/lab/services/lab_intake_service.py:719-727`; disabled in tests by the autouse `stamina.set_testing(active=True)` fixture. |

Nothing is deferred to an Execute-time "verify hook".

### Out of scope (do NOT drift into these)
- The identity-merge scheme (owner: not now).
- Doctor/lab dialog runners' own `first_turn_done` logic and any `fail_and_clear` adoption
  there — same engine class of risk, a future phase.
- Gemini `media_resolution` / FPS tuning; a third eye; any lab/doctor read-prompt change
  beyond `temperature=0`.
- Retiring `NEUTRAL_VISION_PROMPT` (it stays the lab/doctor contract).
- Restoring anti-fraud/MRZ behaviour behind a flag — dropped, not parked.
- A repo-wide `apps/potential` logging enumeration drift-lock. Task 13 discharges
  `logging.md` §13 for the PRODUCER surface this phase owns; the rest of the project's flows
  stay owed (owner report row).

---

## Norms & Safeguards

- **Naming** (dry §3 glossary): map value→value = `<x>_for_<y>` (`perception_prompt_for`);
  service verbs = `start` / `claim`; renderers = `build_*`.
- **Typing:** no `Any` in new signatures; a closed string set is a `Literal`
  (`resume_fallback: Literal["retry_bare", "fail_and_clear"]`); constant collections are
  `frozenset`/`tuple` behind `Final`; new in-process shapes are frozen dataclasses with
  `slots=True`; new services carry `__slots__`. `mypy --strict` clean on first run.
- **Errors:** narrow catches only. A prefetch crash pages (`logger.error`) and degrades to a
  live read; an unparseable expiry saves NULL + WARNING and NEVER refuses; a turn-limit error
  yields the surface's standard banner; a download failure keeps each call site's EXISTING
  degrade policy (lab raises, `passport_photo_source` returns None, the producer tool returns
  None).
- **Logging:** every new path emits INFO start/complete pairs with `flow_run_id`/`file_id`;
  `*_started`/`*_completed` names come in PAIRS (`tests/test_rule_guards_drift.py::
  test_flow_log_events_are_paired_started_completed` is repo-wide).
- **Never break:** the ✅ press stays model-free; `contact_id`/`file_id` stay CODE-supplied
  (never model args); the `[[PHOTO:]]` whitelist still gates every posted id; a refusal text
  names only manager-visible facts (case-bank C37 — no `ветка`/topic/session/DB words).
- **Migrations:** additive only, backwards-read safe (`database.md` §19); never edit an
  applied file.
- **Commits:** one per task, `<type>(vision-speed): T<N> <what>`. Pre-authorized by
  `process.md` (Execute checkpoints).

---

## Clarify log (every ambiguity found at Plan, and its resolution — nothing left open)

| # | Ambiguity | Resolution (evidence) |
|---|---|---|
| C1 | Design §4.4 names the migration `conduit/006_passport_expiry.sql`. | **WRONG — 006 is taken.** `ls db/migrations/conduit/` → `001…010`, `006_brain_dialogs.sql` exists. The migration is **`011_passport_expiry.sql`**. |
| C2 | Design §4.7 names `apps/potential/services/passport_photo_source.py`. | **WRONG PATH.** The module is `apps/lab/services/passport_photo_source.py` (verified by `find`). Task 7 uses the real path. |
| C3 | Design §4.7 reasons about the video ContentRule's lab blast radius via router priority. | The conclusion (no lab impact) holds, but for a STRONGER reason: `ContentFilterMiddleware.__call__` returns early for any non-private chat (`libs/middleware/dialog/content_filter.py:88`). The rule therefore applies to DM surfaces ONLY — the producer dialog is the single DM consumer of `BrainDialogSG`. **There is no lab or doctor effect at all, and no "latent unblock" either.** Grill G7 is a non-risk; Task 8 pins this with a test. |
| C4 | Design §4.3 puts the `link_by_passport` description rewrite in the anti-fraud task; §4.4 changes the same tool for expiry. | Two tasks editing one string invites a merge conflict with itself. The FINAL description text lands ONCE, in **Task 3** (the task that adds expiry). Task 6 does not touch it. |
| C5 | `read_file` must pick the video vs image perception prompt, but it holds no mime. | It holds `ctx.file_kind` (CODE-supplied: `photo`/`document`/`video`). Task 2 derives `mime = "video/mp4" if ctx.file_kind == "video" else "image/jpeg"` — only the video/non-video split changes the prompt, so a coarse mapping is exact for this decision. `perception_prompt_for(mime)` keeps ONE signature for both callers (prefetch has the real mime). |
| C6 | Which `on_dialog_input` DI cap applies after adding the prefetcher? | ~~`handlers.md` §2 allows 5. Current `FromDishka` count = 4; +1 = 5, at the cap, legal. No `ProducerIntakeDeps` bundle is needed.~~ **WRONG — corrected at Execute (T9).** The §2 count was right, but it is not the only budget: ruff's `PLR0913` counts EVERY parameter, and the handler also carries four framework ones (`msg`, `state`, `trainee`, `dishka_container`). The 5th DI dep made it 9 > 8 and went red. Adding a `# noqa: PLR0913` would have broken the plan's own "no NEW noqa" ratchet, so the design's own escape hatch fired after all: `ProducerIntakeDeps` bundles `capture` + `prefetcher` (they always travel together — a capture nobody reads, or a read with no `gs://` object, are both nonsense), on the `ProducerConfirmDeps` precedent. Both provider-graph tests gained the two libs stubs it needs. |
| C7 | Does the phase owe a `timezone.md` table row? | No. `expiry_date` is a plain `date` (no clock); the stale note renders `read_date`, already `TASHKENT`-converted at `mcp_producer_tools.py:536`. No new clock, no new layer → no rule edit. |
| C8 | Does the phase owe a `.claude/rules/*` edit (which would trigger the rules-gate + the zero-context wording reader)? | No — verified against every rule the design touches. The only wording that changes lives in `ai/**` (Task 6) and in code/docs. **No rule file and no root `CLAUDE.md` is edited in this phase.** |
| C9 | `ai/**` is `door_brain` = propose-only today. May Task 6 ship the brain deltas? | YES — the design records the owner's in-phase authorization: "the enumerated `ai/**` brain deltas ship IN this phase (design approval = the owner's button for exactly those edits)" (design header + §4.3). Task 6 ships EXACTLY the enumerated deltas and nothing else. |
| C10 | Deleting `ai/common/rules/passport-authenticity.md` could dangle a brain citation. | Verified safe: no brain cites its headings. `grep -rhoP "«[^»]{3,80}»(?=\s*(?:rule\|rules\|section\|§))" ai/` → 21 distinct citations, none of them «Passport authenticity …»; the file itself contains no citations, so `test_cited_section_titles_resolve_to_real_headings`'s `checked >= 20` floor survives (58 citation occurrences remain). |
| C11 | Mock-server parity for photo albums (design §4.8 left it to Plan to verify). | Already covered: `tests/mock_server/server.py:177` routes `sendMediaGroup`; `tests/mock_server/tests/test_mock_server.py:167` exercises a **3-photo** album. **No new mock work is required** — Task 10 only asserts through the existing route. |
| C12 | Does the phase add an external client owing an `_EXTERNAL_RETRY_REGISTRY` row? | The new `libs/telegram/download.py` becomes the ONE home of a `bot.download` retry. Task 7 adds its row so a later refactor cannot silently drop the retry. |
| C13 | Design §4.10 says the producer's `first_turn_done` sites are "lines 190/461/482". | Verified exactly (`producer_dialog.py:190,461,482`) plus the test at `tests/…/track_b/test_producer_dialog.py:330`. The doctor (`apps/doctor/features/dialog/runner.py:176,252,278`) and lab (`apps/lab/features/dialog/runner.py:142,382,417`) copies are OUT of scope and stay. |
| C14 | Does `_run_send_to_lab` still hold a non-None passport row after the staged-link branch? | On the PRESS path yes (staging is None at press, so a row-less send is refused before the stage point; and the press runs `link_by_passport` at precedence 0 first). Task 5 narrows with `assert row is not None` after the stage-point return, matching the house `# narrowed by …` idiom. |

---

## Task graph

```
T1  route flip                     ──┐
T2  perception contract + keys      ─┼─ vision seam
T3  expiry_date column              ─┐
T4  stale guard → note              ─┤
T5  stage-aware Seatbelt 2          ─┼─ producer-tools seam (T3→T4→T5, same file)
T6  anti-fraud removal (ai/** )     ─┘
T7  shared download helper          ─┐
T8  video into the dialog           ─┤   (T7→T8→T9)
T9  vision prefetch                 ─┘
T10 [[PHOTO:]] albums               ─── independent  [P]
T11 engine: turn-limit + policy     ─┐
T12 pointer-oracle preamble         ─┘   (T11→T12)
T13 knowledge sync + locks          ─── last (reads every earlier task's outcome)
```
`[P]` — T10 is the only truly independent task; run it whenever. T1/T2 may run in parallel
with T3–T6 (different files) but the suite is fast enough that sequential is simpler.

---

### Task 1: Vision route flips to Gemini for passports and the manager surface

**Files:**
- Modify: `libs/vision/route.py:1-21` (docstring), `:81-86` (rules 2 and 4)
- Test: `tests/libs/vision/test_route.py:27-41` (rule-2 rows), `:78-92` (rule-4 rows)
- Test: `tests/libs/llm/engine/test_document_reader.py:388,401,429,442,469` — see the
  Execute amendment below.

> **AMENDED AT EXECUTE (2026-07-31).** The Files list above was INCOMPLETE and the
> self-verify BLAST-GREP missed it: five tests in `tests/libs/llm/engine/test_document_reader.py`
> are built on a CLAUDE-primary route. Three go red on the flip
> (`test_known_passport_label_reads_claude_first`,
> `test_manager_surface_unclassified_reads_claude_first`,
> `test_degradation_page_names_actual_primary_claude`) and two keep passing while their
> premise dies (`test_claude_primary_falls_back_to_gemini` — after the flip its "primary"
> succeeds, so no fallback is exercised at all; and
> `test_double_page_invariant_holds_for_claude_primary_order`).
>
> Root cause, and why it matters beyond renaming: with rules 2 and 4 flipped, **every**
> `RouteRule` returns `LlmProvider.GEMINI`, so `route_vision_read` can no longer produce a
> Claude-primary route at all. `DocumentReaderService`'s role-swap branches
> (`document_reader.py:222-226` reader order, `:282-285` the cause axis) become unreachable
> through the live route table. The design KEEPS that machinery on purpose ("a future
> per-rule flip needs no new vocabulary", §4.1) — so it must stay GUARDED; leaving it
> untested would convert a working branch into a naked promise (`selfheal.md` ruler §3).
>
> Step 1 therefore also does, in the SAME commit:
> - re-aim the two routing-outcome tests to the new truth (`…_reads_gemini_first`, with
>   `claude.read.assert_not_awaited()`);
> - re-aim `test_claude_primary_falls_back_to_gemini` to the real fallback direction — a
>   passport whose GEMINI primary comes back unreadable is read by the CLAUDE fallback;
> - keep the two role-swap branches guarded by patching
>   `libs.llm.engine.document_reader.route_vision_read` to a Claude-primary route, with a
>   comment stating that no live rule produces one today and why the branch survives.
> Nothing in `libs/` changes beyond the two rule lines and the docstring — the amendment is
> test-side only.

**Interfaces:**
- Consumes: nothing.
- Produces: `route_vision_read(mime=…, category=…, surface=…) -> VisionRoute` — unchanged
  signature; `VisionRoute.primary` becomes `LlmProvider.GEMINI` for
  `RouteRule.KNOWN_PASSPORT` and `RouteRule.MANAGER_SURFACE`. `RouteRule` members are
  UNCHANGED (the rule name rides every `document_read_started` event).

- [ ] **Step 1: Write the failing test** — replace the four rule-2/rule-4 expectation rows in
  `tests/libs/vision/test_route.py` (keep every other row):

```python
        # rule 2: a KNOWN passport label → Gemini on ANY surface (vision-speed:
        # the frontier-vision-for-MRZ rationale died with the MRZ contract)
        (
            "image/jpeg",
            FileCategory.PASSPORT,
            Surface.LAB_OPERATOR,
            LlmProvider.GEMINI,
            RouteRule.KNOWN_PASSPORT,
        ),
        (
            "application/pdf",
            FileCategory.PASSPORT,
            Surface.DOCTOR_OPERATOR,
            LlmProvider.GEMINI,
            RouteRule.KNOWN_PASSPORT,
        ),
        # rule 4: no usable label, manager dialog → Gemini (the classifier race)
        (
            "image/jpeg",
            FileCategory.UNCLASSIFIED,
            Surface.MANAGER_ANALYSES,
            LlmProvider.GEMINI,
            RouteRule.MANAGER_SURFACE,
        ),
        (
            "image/jpeg",
            FileCategory.OTHER,
            Surface.MANAGER_ANALYSES,
            LlmProvider.GEMINI,
            RouteRule.MANAGER_SURFACE,
        ),
```
  and add one guard that the Claude eye stays the automatic fallback:

```python
def test_claude_is_the_fallback_for_the_flipped_rules() -> None:
    # vision-speed: both eyes still exist — Gemini leads, Claude catches.
    route = route_vision_read(
        mime="image/jpeg",
        category=FileCategory.PASSPORT,
        surface=Surface.MANAGER_ANALYSES,
    )
    assert route.primary is LlmProvider.GEMINI
    assert route.fallback is LlmProvider.CLAUDE
```

- [ ] **Step 2: Run it and watch it fail**

Run: `pytest tests/libs/vision/test_route.py -q`
Expected: FAIL — 5 failures asserting `<LlmProvider.CLAUDE: 'claude'> is
<LlmProvider.GEMINI: 'gemini'>`.
(RED proven live at Plan: `route_vision_read(mime="image/jpeg",
category=FileCategory.PASSPORT, surface=Surface.MANAGER_ANALYSES)` → `claude known_passport`.)

- [ ] **Step 3: Flip the two rules**

```python
    if category is FileCategory.PASSPORT:
        return VisionRoute(primary=LlmProvider.GEMINI, rule=RouteRule.KNOWN_PASSPORT)
    if category in _FORM_LIKE:
        return VisionRoute(primary=LlmProvider.GEMINI, rule=RouteRule.KNOWN_FORM_LIKE)
    if surface is Surface.MANAGER_ANALYSES:
        return VisionRoute(primary=LlmProvider.GEMINI, rule=RouteRule.MANAGER_SURFACE)
```

- [ ] **Step 4: Rewrite the module docstring's precedence list** (lines 11-21) so it states
  the new truth and keeps the rules DISTINCT:

```
Precedence (top wins) — one `RouteRule` member each:
1. VIDEO — video mime → Gemini (only Gemini reads video natively; Claude keeps
   the ffmpeg-montage fallback);
2. KNOWN_PASSPORT — a passport label → Gemini (vision-speed: ~3.4 s median at
   100 % field accuracy on the 2026-07-31 bench, and the MRZ contract that once
   argued for frontier vision is gone);
3. KNOWN_FORM_LIKE — a form-like label → Gemini (cheap bulk vision);
4. MANAGER_SURFACE — no usable label, manager dialog → Gemini (passports arrive
   there, and the manager waits on this read);
5. DEFAULT_SURFACE — no usable label, any other surface → Gemini.
The rules stay DISTINCT members even where they now answer the same eye: the
rule name rides every `document_read_started` event, so a read stays
reconstructable, and a future per-rule flip needs no new vocabulary.
```

- [ ] **Step 5: Run the test to verify it passes**

Run: `pytest tests/libs/vision/test_route.py -q`
Expected: PASS (13 parametrized rows + 3 named tests).

- [ ] **Step 6: Commit**

```bash
git add libs/vision/route.py tests/libs/vision/test_route.py
git commit -m "feat(vision-speed): T1 passports and the manager surface read on Gemini"
```

**Definition of Done:** `route_vision_read` returns GEMINI for every
`(PASSPORT, any surface)` and every `(unlabelled, MANAGER_ANALYSES)` input; `.fallback` is
CLAUDE; `test_route_total_over_category_and_surface` still passes (no member falls through).

**Risk / rollback:** a bad Gemini read now degrades through the existing
`DocumentReaderService` fallback to Claude — no new failure mode. Rollback = revert the
commit (one file, one test).

---

### Task 2: Per-type perception contract, `temperature=0`, fixed passport keys

**Files:**
- Modify: `libs/vision/prompt.py` (add constants + selector + the fixed-key tuple)
- Modify: `libs/vision/gemini_reader.py:126-132` (`temperature=0`)
- Modify: `libs/core/passport_dates.py:28` (`_BIRTH_KEYS` gains `"dob"`)
- Modify: `libs/llm/mcp/tools/read_file.py:98-152` (MANAGER_ANALYSES uses the perception prompt)
- Test: `tests/libs/vision/test_doc_type_vocabulary.py` (extend), `tests/libs/vision/test_gemini_reader.py` (temperature), `tests/libs/core/test_passport_dates.py` (fixed keys), NEW `tests/libs/vision/test_perception_contract.py` (the 3-consumer drift-lock)

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `libs.vision.prompt.PERCEPTION_PROMPT_IMAGE: str`
  - `libs.vision.prompt.PERCEPTION_PROMPT_VIDEO: str`
  - `libs.vision.prompt.PASSPORT_FIELDS: Final[tuple[str, ...]]` =
    `("surname", "given_name", "patronymic", "dob", "passport_no", "expiry_date",
    "doc_type_detail")`
  - `libs.vision.prompt.perception_prompt_for(mime: str) -> str` — VIDEO prompt iff
    `mime.startswith("video/")`, else IMAGE.
  Tasks 3, 9 and 13 consume these exact names.

- [ ] **Step 1: Write the failing drift-lock** — NEW
  `tests/libs/vision/test_perception_contract.py`:

```python
"""The perception contract's passport keys have ONE home and THREE consumers
(grill G1): the prompt that asks for them, the link tool that saves them, and
the date module that reads them. A rename in one place must go red here."""

from __future__ import annotations

from libs.core.passport_dates import _BIRTH_KEYS, _EXPIRY_KEYS
from libs.vision.prompt import (
    PASSPORT_FIELDS,
    PERCEPTION_PROMPT_IMAGE,
    PERCEPTION_PROMPT_VIDEO,
    perception_prompt_for,
)


def test_every_passport_field_is_asked_for_by_name() -> None:
    for field in PASSPORT_FIELDS:
        assert f'"{field}"' in PERCEPTION_PROMPT_IMAGE, field


def test_the_link_tool_accepts_every_saved_passport_field() -> None:
    from apps.potential.mcp_producer_tools import _LINK_SCHEMA

    props = set(_LINK_SCHEMA["properties"])
    # doc_type_detail is the eye's booklet/id_card observation; the tool takes it
    # under its own closed-set name `doc_type`.
    saved = set(PASSPORT_FIELDS) - {"doc_type_detail"}
    assert saved <= props, sorted(saved - props)
    assert "doc_type" in props


def test_the_date_module_matches_the_asked_key_names() -> None:
    # `passport_dates._printed` matches a key by SUBSTRING, case-folded.
    assert any(k in "dob" for k in _BIRTH_KEYS), _BIRTH_KEYS
    assert any(k in "expiry_date" for k in _EXPIRY_KEYS), _EXPIRY_KEYS


def test_the_prompts_forbid_every_anti_fraud_word() -> None:
    # owner 2026-07-31: the eye TRANSCRIBES; it never judges a document.
    for prompt in (PERCEPTION_PROMPT_IMAGE, PERCEPTION_PROMPT_VIDEO):
        low = prompt.lower()
        for banned in ("mrz", "authentic", "forged", "check digit", "altered"):
            assert banned not in low, banned


def test_the_selector_splits_video_from_everything_else() -> None:
    assert perception_prompt_for("video/mp4") is PERCEPTION_PROMPT_VIDEO
    assert perception_prompt_for("image/jpeg") is PERCEPTION_PROMPT_IMAGE
    assert perception_prompt_for("application/pdf") is PERCEPTION_PROMPT_IMAGE
```

- [ ] **Step 2: Run it and watch it fail**

Run: `pytest tests/libs/vision/test_perception_contract.py -q`
Expected: FAIL — `ImportError: cannot import name 'PASSPORT_FIELDS' from
'libs.vision.prompt'`.

- [ ] **Step 3: Add the perception constants** to `libs/vision/prompt.py` (below
  `NEUTRAL_VISION_PROMPT`, which STAYS for lab/doctor):

```python
# The manager surface's PERCEPTION layer (vision-speed §4.2). The eye
# TRANSCRIBES — it never interprets, never judges a document and never checks a
# strip: the brain interprets, the CODE does the arithmetic. Passport fields are
# a FIXED key set so three consumers (this prompt · the link tool's schema ·
# libs.core.passport_dates) can be drift-locked against one another.
PASSPORT_FIELDS: Final[tuple[str, ...]] = (
    "surname",
    "given_name",
    "patronymic",
    "dob",
    "passport_no",
    "expiry_date",
    "doc_type_detail",
)

PERCEPTION_PROMPT_IMAGE = (
    "You are a reading eye. Transcribe EXACTLY what is on the attached image. "
    "Never interpret, diagnose, judge or add anything that is not printed or "
    "shown. Dates are ISO YYYY-MM-DD; every other value is copied AS PRINTED. "
    "Reply with a single JSON object.\n"
    "If it is a passport or ID card: "
    '{"doc_type": "passport", "fields": {"surname": "", "given_name": "", '
    '"patronymic": "", "dob": "", "passport_no": "", "expiry_date": "", '
    '"doc_type_detail": "booklet|id_card"}} — an unreadable field is an empty '
    "string, never a guess.\n"
    "If it is a medical document: "
    '{"doc_type": "<analysis_form|conclusion|ultrasound_video|receipt|'
    'screenshot|document|other>", "fields": {"patient": "", "date": ""}, '
    '"structured": {…}} — put the whole reading in `structured`: every analysis '
    "table row as printed with its units and reference range, ultrasound sizes "
    "plus the conclusion word for word, a questionnaire's filled fields "
    "including handwriting.\n"
    "If it is not a document: "
    '{"doc_type": "<selfie|screenshot|other>", "fields": {"description": ""}, '
    '"structured": {"visible_text": ""}} — a short description plus ALL text '
    "visible in the picture, verbatim.\n"
    'If you cannot read it: {"doc_type": "unreadable", "fields": {}}.'
)

PERCEPTION_PROMPT_VIDEO = (
    "You are a watching eye. Describe EXACTLY what happens in the attached "
    "video in two or three sentences — who is on screen, what they do, whether "
    "a live person is present or the camera only shows objects, and any "
    "document that is shown. Then write down what is SAID, verbatim, in the "
    "language it is spoken. Never interpret, diagnose or judge. Reply with a "
    "single JSON object: "
    '{"doc_type": "<ultrasound_video|other|unreadable>", '
    '"fields": {"description": "", "speech": ""}}. '
    'If you cannot read it: {"doc_type": "unreadable", "fields": {}}.'
)


def perception_prompt_for(mime: str) -> str:
    """The perception prompt for a file's mime — the ONLY branch that matters is
    video vs everything else (a PDF scan is read as a picture)."""
    return PERCEPTION_PROMPT_VIDEO if mime.startswith("video/") else PERCEPTION_PROMPT_IMAGE
```
  (add `from typing import Final` at the top; keep the line width ≤88 — split the
  `perception_prompt_for` return across two lines if ruff complains.)

- [ ] **Step 4: Teach `passport_dates` the fixed birth key**

```python
_BIRTH_KEYS = (
    "дата рождения",
    "tug'ilgan",
    "tugilgan",
    "date of birth",
    "birth",
    "dob",  # vision-speed: the perception contract's FIXED key
)
```

- [ ] **Step 5: Run the drift-lock**

Run: `pytest tests/libs/vision/test_perception_contract.py -q`
Expected: PASS (5 tests). `test_the_link_tool_accepts_every_saved_passport_field` still
fails on `expiry_date` — that is Task 3's job, so mark it now:

```python
@pytest.mark.xfail(
    strict=True,
    reason="expiry_date joins _LINK_SCHEMA in T3 — this xfail must be deleted there",
)
def test_the_link_tool_accepts_every_saved_passport_field() -> None:
```
  (`strict=True` per `testing.md` §22 — the test goes RED the moment T3 lands, forcing the
  marker's removal.)

- [ ] **Step 6: Add a date-facts test proving the fixed keys are read**

In `tests/libs/core/test_passport_dates.py`:

```python
def test_perception_contract_keys_produce_full_date_facts() -> None:
    # vision-speed: the eye now returns FIXED keys — age must not silently
    # vanish because the key list only knew human labels.
    checks = passport_date_checks(
        {
            "surname": "KARIMOVA",
            "given_name": "AZIZA",
            "dob": "1998-04-12",
            "passport_no": "AB1234567",
            "expiry_date": "2029-01-15",
        },
        today=date(2026, 7, 31),
    )
    assert checks is not None
    assert checks.age == 28
    assert checks.expired is False
```

Run: `pytest tests/libs/core/test_passport_dates.py -q`
Expected before step 4: FAIL with `assert None == 28` (RED proven live at Plan:
`passport_date_checks({... "dob": "1998-04-12" ...})` → `age=None`). After step 4: PASS.

- [ ] **Step 7: Pin `temperature=0` on the Gemini eye**

`libs/vision/gemini_reader.py`:

```python
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            # vision-speed: extraction is verbatim by definition — a sampled
            # temperature only invents variants of a printed value.
            temperature=0,
            safety_settings=[
                types.SafetySetting(category=c, threshold="OFF")
                for c in _OFF_CATEGORIES
            ],
        )
```
  and the test in `tests/libs/vision/test_gemini_reader.py` (add beside the existing
  config assertions):

```python
async def test_extraction_runs_at_temperature_zero() -> None:
    reader, calls = _reader_capturing_config()
    await reader.read(
        ref=FileRef(gs_uri="gs://b/o", mime="image/jpeg"),
        prompt="p",
        telegram_id=1,
        contact_id=None,
        surface=Surface.MANAGER_ANALYSES,
    )
    assert calls[-1]["config"].temperature == 0
```
  (reuse whatever capture helper the file already has for `generate_content` kwargs; if it
  has none, patch `reader._client.aio.models.generate_content` with an `AsyncMock` and read
  `call.kwargs["config"]`.)

- [ ] **Step 8: Route the MANAGER_ANALYSES read through the perception prompt**

`libs/llm/mcp/tools/read_file.py` — add above `_run`:

```python
def _perception_mime(file_kind: str | None) -> str:
    """The mime the perception selector needs. Only the video/non-video split
    changes the prompt, and `ctx.file_kind` is CODE-supplied, so this coarse
    mapping is exact for that decision."""
    return "video/mp4" if file_kind == "video" else "image/jpeg"
```
  and inside `_run`, replace the single `service.read(...)` call with:

```python
    service = await ctx.container.get(DocumentReaderService)
    surface = ctx.surface or Surface.DOCUMENT_READER
    # vision-speed §4.2: on the manager surface the EYE's contract is fixed by
    # code (verbatim perception, per-type JSON). The model-supplied `prompt`
    # stays in the schema and in the logs, but it no longer shapes the read —
    # lab/doctor keep the neutral preamble + their caller prompt untouched.
    model_prompt = str(args.get("prompt", ""))
    read_prompt = (
        perception_prompt_for(_perception_mime(ctx.file_kind))
        if surface is Surface.MANAGER_ANALYSES
        else model_prompt
    )
    if surface is Surface.MANAGER_ANALYSES:
        logger.info(
            "read_file_perception_prompt",
            telegram_id=ctx.telegram_id,
            file_kind=ctx.file_kind,
            model_prompt=model_prompt,
        )
    facts = await service.read(
        telegram_id=ctx.telegram_id,
        prompt=read_prompt,
        file_id=ctx.file_id,
        surface=surface,
    )
```
  (import `perception_prompt_for` from `libs.vision.prompt`; the MRZ re-read branch below
  keeps `read_prompt + _REREAD_SUFFIX.format(...)` — it self-silences because the perception
  prompt never asks for a strip, so `mrz_candidate_line` returns None and
  `mrz["present"] is False`.)

- [ ] **Step 9: Prove the surface split with a test** — NEW
  `test_read_file_perception.py`. *(Landed at `tests/libs/llm/mcp/`, NOT the
  `tools/` subdir the plan first named: `test_read_file_tool.py` already lives
  there with the `make_tool_context` fixture, and splitting one tool's tests
  across two directories helps nobody. The fixture gained a `file_kind=`
  override.)*

```python
async def test_manager_surface_reads_with_the_perception_prompt() -> None:
    service = AsyncMock(spec=DocumentReaderService)
    service.read.return_value = DocumentFacts(doc_type="passport", parse_ok=True)
    ctx = _ctx(service, surface=Surface.MANAGER_ANALYSES, file_kind="photo")
    await _read_file_tool().run({"prompt": "read her passport"}, ctx)
    assert service.read.await_args.kwargs["prompt"] is PERCEPTION_PROMPT_IMAGE


async def test_lab_surface_keeps_the_caller_prompt() -> None:
    service = AsyncMock(spec=DocumentReaderService)
    service.read.return_value = DocumentFacts(doc_type="analysis_form", parse_ok=True)
    ctx = _ctx(service, surface=Surface.LAB_OPERATOR, file_kind="document")
    await _read_file_tool().run({"prompt": "read the form"}, ctx)
    assert service.read.await_args.kwargs["prompt"] == "read the form"


async def test_a_video_on_the_manager_surface_gets_the_video_prompt() -> None:
    service = AsyncMock(spec=DocumentReaderService)
    service.read.return_value = DocumentFacts(doc_type="other", parse_ok=True)
    ctx = _ctx(service, surface=Surface.MANAGER_ANALYSES, file_kind="video")
    await _read_file_tool().run({"prompt": "what is on it"}, ctx)
    assert service.read.await_args.kwargs["prompt"] is PERCEPTION_PROMPT_VIDEO
```
  `_ctx` builds a `ToolContext` whose `container` is a Dishka container providing the mocked
  `DocumentReaderService` (mirror `tests/apps/potential/test_mcp_producer_tools.py::_Deps`);
  `_read_file_tool()` reloads `libs.llm.mcp.tools.read_file` after `clear_registry()` and
  returns the registered tool, exactly as `tools()` does there.

- [ ] **Step 10: Extend the vocabulary drift-lock**

`tests/libs/vision/test_doc_type_vocabulary.py` — add:

```python
def test_perception_prompts_stay_inside_the_canonical_vocabulary() -> None:
    # A doc_type the eye can emit but nothing downstream knows is a silent
    # mis-route; the perception prompts may only name canonical tokens.
    from libs.vision.prompt import PERCEPTION_PROMPT_IMAGE, PERCEPTION_PROMPT_VIDEO

    canonical = set(CANON.split("|"))
    for prompt in (PERCEPTION_PROMPT_IMAGE, PERCEPTION_PROMPT_VIDEO):
        for token in re.findall(r'"doc_type":\s*"([^"]+)"', prompt):
            for member in token.strip("<>").split("|"):
                assert member in canonical, member
```
  (add `import re` at the top.)

- [ ] **Step 11: Run everything touched**

Run: `pytest tests/libs/vision/ tests/libs/core/test_passport_dates.py
tests/libs/llm/mcp/ -q`
Expected: PASS, with exactly ONE xfail (`test_the_link_tool_accepts_every_saved_passport_field`).

- [ ] **Step 12: Commit**

```bash
git add libs/vision/prompt.py libs/vision/gemini_reader.py libs/core/passport_dates.py \
        libs/llm/mcp/tools/read_file.py tests/libs/vision/ tests/libs/core/ tests/libs/llm/
git commit -m "feat(vision-speed): T2 the eye becomes a fixed per-type perception layer"
```

**Definition of Done:** a MANAGER_ANALYSES `read_file` call passes
`PERCEPTION_PROMPT_IMAGE` (or `…_VIDEO`) to `DocumentReaderService.read`; LAB_OPERATOR /
DOCTOR_OPERATOR pass the caller's prompt byte-identically; `passport_date_checks` on
`{"dob": "1998-04-12", "expiry_date": "2029-01-15"}` returns `age=28, expired=False`;
`GenerateContentConfig.temperature == 0`; no prompt contains the word `mrz`.

**Risk / rollback:** the model-supplied `prompt` no longer shapes the manager read — if the
brain ever needed a targeted question there, it is now logged (`read_file_perception_prompt`)
but ignored. Accepted by design (§4.2). Rollback = revert; nothing persists.

---

### Task 3: `contact_passports.expiry_date` — column, save path, STATE line

**Files:**
- Create: `db/migrations/conduit/011_passport_expiry.sql`
- Modify: `apps/potential/repositories/passport_repo.py:21-24,27-41,71-117`
- Modify: `apps/potential/services/passport_service.py:43-139`
- Modify: `apps/potential/mcp_producer_tools.py:118-147` (`_LINK_SCHEMA`), `:728-846`
  (`_run_link_by_passport`), `:2109-2122` (the tool description)
- Modify: `apps/potential/services/advisor_context.py:352-369` (`_passport_part`)
- Modify: `tests/libs/test_migrate_fresh_db.py:77` (54 → 55)
- Modify: `tests/libs/vision/test_perception_contract.py` (delete the xfail marker)
- Test: `tests/apps/potential/test_mcp_producer_tools.py`,
  `tests/apps/potential/services/test_advisor_context.py`,
  `tests/apps/potential/repositories/` (passport repo tests — real DB)

**Interfaces:**
- Consumes: `PASSPORT_FIELDS` (T2) — `expiry_date` is one of them.
- Produces:
  - `PassportRecord.expiry_date: date | None`
  - `PassportRepository.insert(..., expiry_date: date | None, ...)`
  - `PassportApplyService.apply(..., expiry_date: date | None, ...) -> tuple[int, bool | None]`
  Task 4 and Task 13 read these names.

- [ ] **Step 1: Write the migration**

`db/migrations/conduit/011_passport_expiry.sql`:

```sql
-- vision-speed §4.4: the passport's own expiry date, read by the eye.
-- Additive and nullable on purpose: every existing row means "unknown", and an
-- expired passport WARNS the manager — it never blocks a send (owner
-- 2026-07-31). Backwards-read safe (database.md §19): the deployed code
-- ignores an unknown column.
ALTER TABLE call_bot.contact_passports
    ADD COLUMN IF NOT EXISTS expiry_date date;
```

- [ ] **Step 2: Bump the fresh-DB migration count and run it**

`tests/libs/test_migrate_fresh_db.py:77`:

```python
    assert applied == 55  # 24 call_bot + 6 potential + 11 lab + 11 conduit + 3 doctor
```

Run: `pytest tests/libs/test_migrate_fresh_db.py -q`
Expected: PASS (the runner applies 011 against a fresh template DB).

- [ ] **Step 3: Write the failing repo/service tests**

In the passport-repo test module (real Postgres, `cleanup_pg`):

```python
async def test_insert_and_read_back_the_expiry_date(pg_pool) -> None:
    repo = PassportRepository(pg_pool)
    pid = await repo.insert(
        contact_id=CONTACT_ID,
        surname="Karimova",
        given_name="Aziza",
        patronymic=None,
        dob=date(1998, 4, 12),
        passport_no="AB1234567",
        doc_type="international",
        mrz=None,
        telegram_file_id="tg-1",
        file_row_id=None,
        created_by=777,
        expiry_date=date(2029, 1, 15),
    )
    row = await repo.get(pid)
    assert row is not None and row.expiry_date == date(2029, 1, 15)


async def test_a_reused_row_backfills_a_missing_expiry(pg_pool) -> None:
    # F-B7 reuse branch: the same passport re-read later, this time with an
    # expiry the first read could not see — fill it in, never lose it.
    repo = PassportRepository(pg_pool)
    service = PassportApplyService(pg_pool, repo)
    first, _ = await service.apply(**_apply_kwargs(expiry_date=None))
    second, _ = await service.apply(**_apply_kwargs(expiry_date=date(2029, 1, 15)))
    assert second == first  # same row reused
    row = await repo.get(first)
    assert row is not None and row.expiry_date == date(2029, 1, 15)
```

Run: `pytest tests/apps/potential/repositories -q -k expiry`
Expected: FAIL — `TypeError: insert() got an unexpected keyword argument 'expiry_date'`.

- [ ] **Step 4: Add the column to the repo**

```python
_COLUMNS = (
    "id, contact_id, surname, given_name, patronymic, dob, passport_no, "
    "doc_type, mrz, telegram_file_id, expiry_date, created_at"
)
```
  `PassportRecord` gains `expiry_date: date | None = None` (BEFORE `created_at`, which keeps
  its default), `_record_from_row` gains `expiry_date=row["expiry_date"]`, and `insert`
  gains the keyword-only `expiry_date: date | None` written into the INSERT column list
  (`… telegram_file_id, expiry_date, file_id, created_by, original_contact_id)` with
  `$10` … renumbered — count the placeholders twice).

- [ ] **Step 5: Persist it in the apply service**

`PassportApplyService.apply` gains `expiry_date: date | None` (keyword-only, after `mrz`),
forwards it to `insert`, and on the REUSE branch backfills:

```python
            if reuse:
                assert latest is not None  # narrowed by `reuse`
                passport_id = latest.id
                if latest.expiry_date is None and expiry_date is not None:
                    # A later read saw what the first could not — fill the gap,
                    # never overwrite a value we already hold.
                    await conn.execute(
                        """
                        UPDATE call_bot.contact_passports
                        SET expiry_date = $1
                        WHERE id = $2 AND expiry_date IS NULL
                        """,
                        expiry_date,
                        passport_id,
                    )
                logger.info(
                    "passport_row_reused",
                    contact_id=contact_id,
                    passport_id=passport_id,
                    expiry_backfilled=latest.expiry_date is None
                    and expiry_date is not None,
                )
```
  and `passport_applied` gains `expiry=str(expiry_date) if expiry_date else None`.

- [ ] **Step 6: Run the repo/service tests**

Run: `pytest tests/apps/potential/repositories -q -k expiry`
Expected: PASS.

- [ ] **Step 7: Write the failing tool tests**

In `tests/apps/potential/test_mcp_producer_tools.py`:

```python
async def test_link_by_passport_saves_the_expiry_date(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    await tools["link_by_passport"].run(
        _link_args(expiry_date="2029-01-15"), _ctx(container, file_id="tg-passport-1")
    )
    assert mocks.apply.apply.await_args.kwargs["expiry_date"] == date(2029, 1, 15)


async def test_link_by_passport_never_refuses_an_unreadable_expiry(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # owner 2026-07-31: passport dates NEVER block. An unparseable expiry saves
    # NULL and warns the developers — a refusal here would burn a whole turn.
    with structlog.testing.capture_logs() as logs:
        out = await tools["link_by_passport"].run(
            _link_args(expiry_date="15.01.29"),
            _ctx(container, file_id="tg-passport-1"),
        )
    assert not out.get("is_error")
    assert mocks.apply.apply.await_args.kwargs["expiry_date"] is None
    assert any(log["event"] == "producer_link_expiry_unparsed" for log in logs)
```
  (`_link_args` gains `**over` passthrough if it does not have one already.)

Run: `pytest tests/apps/potential/test_mcp_producer_tools.py -q -k expiry`
Expected: FAIL — `apply` is awaited without an `expiry_date` kwarg.

- [ ] **Step 8: Teach the tool the expiry argument**

`_LINK_SCHEMA["properties"]` gains (after `dob`):

```python
        "expiry_date": {
            "type": "string",
            "description": "when the passport expires, ISO YYYY-MM-DD",
        },
```
  and `_run_link_by_passport`, right after the `dob` parse:

```python
    expiry_date = _parse_date(args.get("expiry_date"))
    if args.get("expiry_date") and expiry_date is None:
        # Contrast dob (which gates age and REFUSES): an expiry never blocks
        # anything, so an unreadable one is saved as NULL and reported to the
        # developers — never relayed to the manager, never a burnt turn.
        logger.warning(
            "producer_link_expiry_unparsed",
            manager_id=ctx.telegram_id,
            contact_id=contact_id,
            raw=str(args.get("expiry_date")),
        )
```
  and the `apply_service.apply(...)` call gains `expiry_date=expiry_date,`.

- [ ] **Step 9: Rewrite the tool description ONCE (Clarify C4 — this is its only edit)**

```python
        AssistantTool(
            name="link_by_passport",
            description=(
                "Save the read passport for this girl: inserts the passport row, "
                "updates her name + date of birth and stores the expiry date. "
                "Pass linked_contact_id (+ matched_on, confidence, "
                "confirmed_same_name) when the identity ladder found the same "
                "person. Stage it on the compose turn, BEFORE send_to_lab — the "
                "✅ press commits both in order."
            ),
```

- [ ] **Step 10: Put the expiry fact on the STATE line**

`apps/potential/services/advisor_context.py::_passport_part` — extend the returned line:

```python
def _expiry_note(expiry: date | None, *, today: date) -> str:
    """The passport's own expiry, as a FACT for the brain to voice once. It is a
    warning, never a gate — the manager decides (owner 2026-07-31)."""
    if expiry is None:
        return ""
    if expiry < today:
        return f", expired {expiry.isoformat()}"
    return f", expires {expiry.isoformat()}"
```
  and inside `_passport_part`, append `_expiry_note(passport.expiry_date,
  today=business_today())` to BOTH return shapes (the read-date-less one and the full one).

- [ ] **Step 11: Test the STATE line**

`tests/apps/potential/services/test_advisor_context.py`:

```python
def test_passport_line_states_an_expiry_as_a_fact() -> None:
    line = _passport_part(_passport(expiry_date=date(2029, 1, 15)))
    assert "expires 2029-01-15" in line


def test_passport_line_names_an_expired_document(frozen_now) -> None:
    line = _passport_part(_passport(expiry_date=date(2026, 5, 1)))
    assert "expired 2026-05-01" in line
    assert "refus" not in line.lower()  # a fact, never a gate
```

- [ ] **Step 12: Delete the T2 xfail marker** (it must now go red if left):

```python
def test_the_link_tool_accepts_every_saved_passport_field() -> None:
```

- [ ] **Step 13: Run everything touched**

Run: `pytest tests/apps/potential tests/libs/vision/test_perception_contract.py
tests/libs/test_migrate_fresh_db.py -q`
Expected: PASS, 0 xfail.

- [ ] **Step 14: Commit**

```bash
git add db/migrations/conduit/011_passport_expiry.sql apps/potential tests/apps/potential \
        tests/libs/test_migrate_fresh_db.py tests/libs/vision/test_perception_contract.py
git commit -m "feat(vision-speed): T3 contact_passports.expiry_date — read, stored, stated"
```

**Definition of Done:** a `link_by_passport` carrying `expiry_date="2029-01-15"` writes that
date; carrying `"15.01.29"` writes NULL, logs `producer_link_expiry_unparsed` and still
succeeds; a re-read of the same passport backfills a previously-NULL expiry; the advisor
STATE passport line reads
`passport: № AB1234567 (dob 1998-04-12, read 2026-07-31 — fresh, reusable, expires
2029-01-15)`. **No tool anywhere blocks on expiry** — `grep -rn "expiry" apps/potential |
grep -i "refus"` returns nothing.

**Risk / rollback:** the migration is additive; the deployed code ignores the new column
(`database.md` §19), so a revert of the Python is safe on its own. Rollback = revert the
commit; leave the column (an unused nullable column is inert).

---

### Task 4: the stale-read guard becomes a stage-time note

**Files:**
- Modify: `apps/potential/mcp_producer_tools.py:528-552` (Seatbelt 2's freshness branch)
- Modify: `apps/potential/mcp_producer_messages.py:54-59` (`send_passport_stale` →
  `passport_stale_note`)
- Test: `tests/apps/potential/test_mcp_producer_tools.py`

**Interfaces:**
- Consumes: `PASSPORT_FRESH_DAYS`, `_stage_or_refuse` (existing).
- Produces: `ProducerMsg.passport_stale_note(read_date) -> str` and a private
  `_with_note(result: ToolResult, note: str | None) -> ToolResult` in the tools module
  (Task 5 reuses `_with_note`).

- [ ] **Step 1: Write the failing tests**

```python
async def test_a_stale_passport_no_longer_refuses_the_send(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # owner 2026-07-31: passport dates never block — the manager decides.
    mocks.passports.latest_for_contact.return_value = _passport_row(
        dob=date(2000, 1, 2),
        created_at=datetime(2026, 1, 5, 12, 0, tzinfo=TASHKENT),
    )
    with _frozen_age_clock():
        out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert out["content"][0]["text"] == "sent: send_id=9"
    mocks.dispatcher.create_send.assert_awaited_once()


async def test_a_stale_passport_rides_the_staged_reply_as_one_note(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # The note is CODE-guaranteed on the COMPOSE turn (grill G4) and names only
    # facts the manager can see: a read date, an offer (case-bank C37).
    mocks.passports.latest_for_contact.return_value = _passport_row(
        dob=date(2000, 1, 2),
        created_at=datetime(2026, 1, 5, 12, 0, tzinfo=TASHKENT),
    )
    staging = _Staging()
    with _frozen_age_clock():
        out = await tools["send_to_lab"].run(
            _send_args(), _ctx(container, confirmed=False, staging=staging)
        )
    text = out["content"][0]["text"]
    assert text.startswith("staged: send_to_lab")
    assert "2026-01-05" in text
    assert "fresh photo" in text
    assert len(staging.items) == 1


async def test_the_press_path_adds_no_stale_note(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # Post-commit noise: the send already happened, the note would teach nothing.
    mocks.passports.latest_for_contact.return_value = _passport_row(
        dob=date(2000, 1, 2),
        created_at=datetime(2026, 1, 5, 12, 0, tzinfo=TASHKENT),
    )
    with _frozen_age_clock():
        out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert "fresh photo" not in out["content"][0]["text"]
```

Run: `pytest tests/apps/potential/test_mcp_producer_tools.py -q -k stale`
Expected: FAIL — the first test gets `refused: passport read on 2026-01-05 is older than 2
months — ask for a fresh photo`.

- [ ] **Step 2: Reword the message**

`apps/potential/mcp_producer_messages.py` — replace `send_passport_stale`:

```python
    @staticmethod
    def passport_stale_note(read_date: object) -> str:
        """vision-speed §4.5: a NOTE the brain relays as its one extra caveat
        sentence — never a refusal. It names only what the manager can see (a
        read date and an offer), never a record, a table or a session
        (case-bank C37)."""
        return (
            f"; note: the passport was read on {read_date}, more than 2 months "
            "ago — you may offer a fresh photo; the send proceeds"
        )
```

- [ ] **Step 3: Replace the refusal with the note**

`apps/potential/mcp_producer_tools.py` — add the helper beside `_text`:

```python
def _with_note(result: ToolResult, note: str | None) -> ToolResult:
    """Append a code-guaranteed note to a tool's own answer, without restating
    the answer's text at the call site."""
    if note is None:
        return result
    content = result.get("content") or [{"type": "text", "text": ""}]
    text = f"{content[0].get('text', '')}{note}"
    return {"content": [{"type": "text", "text": text}]}
```
  and in `_run_send_to_lab`, replace the freshness refusal block with:

```python
        read_date = (
            row.created_at.astimezone(TASHKENT).date()
            if row.created_at is not None
            else None
        )
        stale_note = (
            ProducerMsg.passport_stale_note(read_date)
            if read_date is not None
            and (business_today() - read_date).days > PASSPORT_FRESH_DAYS
            else None
        )
```
  and at the STAGE POINT:

```python
        if (staged := await _stage_or_refuse(ctx, "send_to_lab", args)) is not None:
            # The note rides the STAGED reply only — after the press it is
            # post-commit noise.
            return _with_note(staged, stale_note)
```

- [ ] **Step 4: Run the tests**

Run: `pytest tests/apps/potential/test_mcp_producer_tools.py -q`
Expected: PASS. The pre-existing `test_send_to_lab_passport_exactly_60_days_is_fresh` still
passes (it asserts a successful send). Delete any test that asserted the REFUSAL text and
replace it with the three above — search: `grep -n "older than 2 months"
tests/apps/potential/test_mcp_producer_tools.py`.

- [ ] **Step 5: Commit**

```bash
git add apps/potential/mcp_producer_tools.py apps/potential/mcp_producer_messages.py \
        tests/apps/potential/test_mcp_producer_tools.py
git commit -m "fix(vision-speed): T4 a stale passport warns on the confirm, never refuses"
```

**Definition of Done:** `grep -rn "send_passport_stale" apps/ tests/` returns nothing; a send
with a 6-month-old passport reaches `dispatcher.create_send`; the compose turn's answer is
`staged: send_to_lab — will commit on ✅; note: the passport was read on 2026-01-05, …`;
`PASSPORT_FRESH_DAYS` still drives the advisor STATE verdict (`_passport_part` untouched by
this task).

**Risk / rollback:** a genuinely ancient passport can now reach the lab. That is the owner's
explicit ruling; the note + the STATE verdict are the two places the manager hears about it.
Rollback = revert the commit.

---

### Task 5: stage-aware Seatbelt 2 — a NEW girl can be staged for the lab

**Files:**
- Modify: `libs/llm/mcp/registry.py:101-114` (`StagingStore` Protocol)
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py:261-283`
  (`FsmStagingStore`)
- Modify: `apps/potential/mcp_producer_tools.py:528-552` (Seatbelt 2)
- Modify: `apps/potential/mcp_producer_messages.py:46` (`SEND_NO_PASSPORT` hint)
- Test: `tests/apps/potential/test_mcp_producer_tools.py`,
  `tests/apps/potential/features/potential_pipeline/handlers/track_b/test_producer_dialog.py`

**Interfaces:**
- Consumes: `_with_note` (T4), `_parse_date` (existing).
- Produces: `StagingStore.staged_args(tool: str) -> dict[str, Any] | None` — THIS turn's
  latest staged args for that tool, or None. Implemented by `FsmStagingStore` and by the
  test double `_Staging`.

- [ ] **Step 1: Write the failing tests**

```python
async def test_a_new_girl_stages_a_send_behind_a_staged_link(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # THE fix-3 blocker, reproduced live 2026-07-31: the passport is being read
    # on THIS very turn, so `contact_passports` is still empty at compose time.
    mocks.passports.latest_for_contact.return_value = None
    staging = _Staging()
    ctx = _ctx(container, confirmed=False, staging=staging, file_id="tg-passport-1")
    await tools["link_by_passport"].run(_link_args(dob="2000-01-02"), ctx)
    out = await tools["send_to_lab"].run(_send_args(), ctx)
    assert out["content"][0]["text"].startswith("staged: send_to_lab")
    assert [i["tool"] for i in staging.items] == ["link_by_passport", "send_to_lab"]


async def test_the_staged_dob_still_gates_the_donor_program(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # grill G6: the gate must read the STAGED dob through the SAME parser the
    # link tool uses, or an over-age girl slips through to the press.
    mocks.passports.latest_for_contact.return_value = None
    staging = _Staging()
    ctx = _ctx(container, confirmed=False, staging=staging, file_id="tg-passport-1")
    await tools["link_by_passport"].run(_link_args(dob="1980-01-02"), ctx)
    out = await tools["send_to_lab"].run(_send_args(program="donor"), ctx)
    assert out["content"][0]["text"].startswith("refused:")
    assert [i["tool"] for i in staging.items] == ["link_by_passport"]


async def test_no_passport_and_no_staged_link_still_refuses_with_the_way_out(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.passports.latest_for_contact.return_value = None
    out = await tools["send_to_lab"].run(
        _send_args(), _ctx(container, confirmed=False, staging=_Staging())
    )
    text = out["content"][0]["text"]
    assert text.startswith("refused:")
    assert "link_by_passport" in text  # a wrong-ordered brain self-corrects


async def test_the_press_path_is_unchanged_without_a_row(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # At the press there IS no staging (link ran first at precedence 0). A
    # missing row there means the link crashed — refuse exactly as before.
    mocks.passports.latest_for_contact.return_value = None
    out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert out["content"][0]["text"].startswith("refused:")
    mocks.dispatcher.create_send.assert_not_awaited()
```
  `_Staging` gains the new Protocol method:

```python
    async def append(self, tool: str, args: dict[str, Any]) -> None:
        self.items.append({"tool": tool, "args": args})

    def staged_args(self, tool: str) -> dict[str, Any] | None:
        for item in reversed(self.items):
            if item["tool"] == tool:
                return dict(item["args"])
        return None
```

Run: `pytest tests/apps/potential/test_mcp_producer_tools.py -q -k staged`
Expected: FAIL — the first test gets `refused: no passport on file — ask for a passport
photo` (the live 2026-07-31 blocker).

- [ ] **Step 2: Widen the Protocol**

`libs/llm/mcp/registry.py`:

```python
class StagingStore(Protocol):
    """…(existing docstring)…"""

    async def append(self, tool: str, args: dict[str, Any]) -> None:
        """Park one `{tool, args}` action for the coming press."""
        ...

    def staged_args(self, tool: str) -> dict[str, Any] | None:
        """THIS turn's latest staged args for `tool`, or None. A seatbelt that
        must see what the SAME compose turn already parked reads them here —
        the concrete store stays in the consuming app (layering intact)."""
        ...
```

- [ ] **Step 3: Implement it on `FsmStagingStore`**

```python
    def staged_args(self, tool: str) -> dict[str, Any] | None:
        """The latest args parked for `tool` on THIS turn (None before the first
        append of the turn — the previous turn's list is dead by contract)."""
        for item in reversed(self._turn or []):
            if item["tool"] == tool:
                return dict(item["args"])
        return None
```

- [ ] **Step 4: Make Seatbelt 2 stage-aware**

`apps/potential/mcp_producer_tools.py`, replacing the `row is None` refusal:

```python
        passports = await req.get(PassportRepository)
        row = await passports.latest_for_contact(contact_id)
        # fix-3 blocker (live 2026-07-31): on a NEW girl the passport is being
        # read on THIS very turn, so the table is still empty at COMPOSE time.
        # A link staged on the same turn IS the passport — the press executes it
        # first (PRESS_PRECEDENCE 0) and the row exists by the time the send runs.
        staged_link = (
            ctx.staging.staged_args("link_by_passport")
            if ctx.staging is not None
            else None
        )
        if row is None and staged_link is None:
            return _refuse(
                ctx, "send_to_lab", contact_id, ProducerMsg.SEND_NO_PASSPORT
            )
        # The donor/age gate runs on the STAGED dob through the SAME parser the
        # link tool used, so the two can never disagree about a format (G6).
        dob = row.dob if row is not None else _parse_date(staged_link.get("dob"))
        block = _program_gate(program, dob, card.contact.age, card.events)
```
  (`staged_link` is not None in the else-branch by construction; add
  `assert staged_link is not None` before the `_parse_date` line if mypy asks.)
  The freshness note (T4) computes only when `row is not None` — a passport read on THIS
  turn is fresh by definition. After the stage-point return, narrow:

```python
        assert row is not None  # narrowed: the press path always has the row
        dispatcher = await req.get(LabDispatcher)
```

- [ ] **Step 5: Extend the refusal hint** (`mcp_producer_messages.py`):

```python
    SEND_NO_PASSPORT = (
        "no passport on file — ask for a passport photo (or, if you have just "
        "read one, stage link_by_passport first on this compose turn)"
    )
```

- [ ] **Step 6: Pin the FSM store's new method**

In `tests/…/track_b/test_producer_dialog.py`:

```python
async def test_staging_store_answers_what_this_turn_parked(state: FSMContext) -> None:
    store = FsmStagingStore(state)
    assert store.staged_args("link_by_passport") is None
    await store.append("link_by_passport", {"dob": "2000-01-02"})
    await store.append("send_to_lab", {"lab_id": 1})
    assert store.staged_args("link_by_passport") == {"dob": "2000-01-02"}
    assert store.staged_args("close_send") is None
```

- [ ] **Step 7: Run the tests**

Run: `pytest tests/apps/potential -q`
Expected: PASS.

- [ ] **Step 8: Commit**

```bash
git add libs/llm/mcp/registry.py apps/potential tests/apps/potential
git commit -m "fix(vision-speed): T5 Seatbelt 2 sees the link staged on the same turn"
```

**Definition of Done:** the live repro passes end-to-end in unit form — photo → `read_file` →
`link_by_passport` staged → `send_to_lab` staged → the press commits both in precedence
order; an over-age STAGED dob still refuses a donor send; a compose turn with neither a row
nor a staged link refuses AND names the way out; the press path is byte-identical to today.

**Risk / rollback:** the compose turn now trusts a staged link that the press could still
refuse (a crashed link drifts the press exactly as today — non-transactional by design,
already logged at `producer_press_refused`). Rollback = revert the commit.

---

### Task 6: anti-fraud leaves the producer contract (the enumerated `ai/**` deltas)

> **Door note:** `ai/**` is `door_brain` (propose-only by default). The owner authorized
> EXACTLY these deltas — the five in the design (header + §4.3) PLUS the sixth added by his
> ruling «убирай» (chat, 2026-07-31, in answer to the Plan's 🟡 finding): the C36 clause
> leaves `CLAUDE.md` Voice rule 5 as well, not only the producer's screen B. Ship these six
> and nothing else; any further brain wording is a proposal, not an edit.

**Files:**
- Modify: `ai/surfaces/potential-normalizer/CLAUDE.md` (Voice rule 3 · Voice rule 5 · the 2nd
  `<example>`)
- Modify: `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` (§Reading a
  passport · §The target set item 2 · §Identity confrontation — screen B)
- Delete: `ai/common/rules/passport-authenticity.md`
- Modify: `apps/potential/providers/normalizer.py:68-69` (drop the bundle line)
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py:98-102`
  (`THINK_HARD_LINE`)
- Test: `tests/apps/potential/providers/test_normalizer_brain.py:129-142`,
  `tests/apps/potential/features/potential_pipeline/handlers/track_b/test_think_hard.py`

**Interfaces:** none (text + one bundle line).

- [ ] **Step 1: Write the failing tests first**

`tests/apps/potential/providers/test_normalizer_brain.py` — shrink the expected tuple:

```python
        NormalizerProcessManager: [
            "conductor.md",
            "dialog-output.md",
            "uzbek-latin.md",
            "refusal-tone.md",
        ],
```
  and add a corpus-level guard in the same file:

```python
def test_the_producer_brain_no_longer_judges_a_document() -> None:
    # owner 2026-07-31: all anti-fraud dropped. The eye transcribes, the code
    # computes the dates, the brain states them.
    text = _producer_rules()
    for banned in ("authenticity", "forged", "altered", "MRZ", "check digit"):
        assert banned not in text, banned


def test_the_producer_brain_voices_an_expiry_as_a_warning() -> None:
    assert "never blocks a send" in _producer_rules()


def test_no_brain_offers_to_name_the_previous_manager() -> None:
    # case-bank C36 + C37 principle 2 (owner «не надо писать какой менеджер
    # работал», extended to the Voice rule by his «убирай», 2026-07-31): the
    # permission lived in TWO homes — the producer's screen B and the surface's
    # own Voice rule. The scan is TREE-WIDE on purpose: a third home would be
    # the same defect, and a reading cannot promise it does not exist.
    from pathlib import Path

    offenders = [
        str(p)
        for p in Path("ai").rglob("*.md")
        if "who worked with her" in p.read_text(encoding="utf-8")
    ]
    assert offenders == [], offenders
```

`tests/…/track_b/test_think_hard.py`:

```python
def test_the_heavy_turn_line_no_longer_asks_for_an_authenticity_check() -> None:
    low = THINK_HARD_LINE.lower()
    assert "authenticity" not in low
    assert "identity ladder" in low
```

Run: `pytest tests/apps/potential/providers/test_normalizer_brain.py
tests/apps/potential/features/potential_pipeline/handlers/track_b/test_think_hard.py -q`
Expected: FAIL — the bundle equality fails on the extra `passport-authenticity.md`, the
corpus guard fails on `authenticity`, the think-hard guard fails on `authenticity`.

- [ ] **Step 2: `CLAUDE.md` — Voice rule 3**, replace:

> `3. A technical detail is spoken only when it IS the reason: expired → the expiry date;
> forged → what does not match, in one sentence.`

with:

> `3. A technical detail is spoken only when it IS the reason: expired → the expiry date,
> in one sentence.`

- [ ] **Step 2b: `CLAUDE.md` — Voice rule 5** (the owner's «убирай», 2026-07-31), replace:

> `5. Say only what you actually know, and only what the manager needs. A base match is a
> human fact: she was here before; who worked with her — when you truly know it.`

with:

> `5. Say only what you actually know, and only what the manager needs. A base match is a
> human fact: she was here before. Who worked with her, since when, and card numbers are
> internal kitchen — never spoken.`

(The owner's own wording, verbatim. It restates rule 4's card-numbers clause; that
redundancy is deliberate and approved — do not "tidy" it away.)

- [ ] **Step 3: `CLAUDE.md` — the second `<example>`**, replace:

> `The document is expired. The reply says so and gives the expiry date — that date IS the
> reason — then says she cannot be sent with it. Nothing else.`

with:

> `The document is expired. The reply says so, gives the expiry date and offers to ask for a
> fresh photo — then continues with the send if the manager says to go on. Nothing else.`

- [ ] **Step 4: `8-producer.md` — §Reading a passport**, replace the sentence:

> `The document's authenticity and its dates are the shared passport-authenticity rule: the
> `date_checks` block arrives computed in the read_file result — state the facts from there
> and do no date arithmetic of your own.`

with:

> `The document's dates are code-computed facts: the `date_checks` block arrives in the
> read_file result — state the facts from there and do no date arithmetic of your own. An
> expired passport is a warning you voice once, with the expiry date — it never blocks a
> send; the manager decides.`

- [ ] **Step 5: `8-producer.md` — §The target set, item 2**, replace:

> `fresh → reuse it and ask only for what is still missing; stale or "none on file" → ask
> for a passport photo, plainly (she simply hasn't sent it yet — no system-speak about
> readings or records).`

with:

> `on file → reuse it and ask only for what is still missing; when it is stale (read more
> than 2 months ago) say so in one short sentence — the manager may ask for a fresh photo,
> and the send proceeds either way; none on file → ask for a passport photo, plainly (she
> simply hasn't sent it yet — no system-speak about readings or records).`

- [ ] **Step 6: `8-producer.md` — §Identity confrontation — screen B**, replace:

> `the matched card's passport photo via `[[PHOTO: <file_id>]]` when the result carries one,
> then ONE plain sentence naming what matched and what differs (the date of birth, the
> passport, the name spelling) and who worked with her before, when you truly know it.`

with:

> `the matched cards' passport photos via `[[PHOTO: <file_id>, <file_id>, …]]` — every photo
> the results carry, one album — then ONE plain sentence naming what matched and what
> differs (the date of birth, the passport, the name spelling).`

(the C36 clause «and who worked with her before, when you truly know it» is dropped here —
and its twin in `CLAUDE.md` Voice rule 5 goes with it in step 2b, so the permission has no
surviving home.)

- [ ] **Step 7: Delete the shared rule and its bundle line**

```bash
git rm ai/common/rules/passport-authenticity.md
```
  and remove these two lines from `apps/potential/providers/normalizer.py`:

```python
                # passport forgery check — analyses surface reads passports; the
                # treatment surface deliberately does NOT include it (no passports).
                str(settings.ai_root / "common/rules/passport-authenticity.md"),
```

- [ ] **Step 8: Reword `THINK_HARD_LINE`**

```python
THINK_HARD_LINE = (
    "Think hard about this turn: it carries a file — read it carefully and "
    "walk the identity ladder before you answer."
)
```

- [ ] **Step 9: Run the brain-corpus locks**

Run: `pytest tests/libs/llm/engine/test_brain_corpus_integrity.py
tests/apps/potential/providers/test_normalizer_brain.py
tests/apps/potential/features/potential_pipeline/handlers/track_b/test_think_hard.py -q`
Expected: PASS. Specifically `test_no_common_rule_is_a_dead_letter` (the deleted file leaves
no orphan), `test_brains_cite_section_titles_never_filenames` (the reworded sentence names no
file) and `test_cited_section_titles_resolve_to_real_headings` (verified at Plan: nothing
cites this rule's headings — Clarify C10).

- [ ] **Step 10: Commit**

```bash
git add -A ai/ apps/potential/providers/normalizer.py \
        apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py \
        tests/apps/potential
git commit -m "feat(vision-speed): T6 the producer brain stops judging documents (owner)"
```

> **AMENDED AT EXECUTE (2026-07-31) — the DoD below was unachievable as written.**
> It demanded `MRZ` gone from `ai/`, but none of the six authorized deltas touches the
> SEVENTH site that carries it: `8-producer.md` §The confirm still offers «an MRZ warning»
> as an example of a material caveat the manager just gave. With MRZ silent from this phase
> on (the perception prompt never asks for a strip → `mrz_checks` is always
> `{"present": false}`), that warning can never reach the brain again — a LIE-class dead
> instruction (`selfheal.md` ruler §1), not a judging one.
> **Not shipped**, because the owner's authorization is exactly six deltas and «any further
> brain wording is a proposal, not an edit». Instead: the judging-vocabulary guard drops
> `MRZ` from its banned list, and a NEW pin
> (`test_the_one_surviving_mrz_mention_is_the_known_residual`) holds the count at exactly 1
> so it cannot multiply while it waits. It is a 🟡 row in the owner report; the pin is
> deleted together with the fix.

**Definition of Done:** `grep -rin "authenticity\|forged" ai/` returns nothing;
`grep -rn "who worked with her" ai/` returns nothing (C36 has no surviving home);
`ai/common/rules/passport-authenticity.md` is gone and no provider names it; the analyses
bundle is exactly `conductor · dialog-output · uzbek-latin · refusal-tone`; the MRZ machinery
in `libs/core/mrz.py` + `read_file`'s `mrz_checks` block STAYS (it goes silent because the
perception prompt never asks for a strip — owner: keep the code).

**Risk / rollback:** the brain loses its forgery vocabulary. This is the owner's decision, and
the MRZ code path stays intact for a future phase. Rollback = `git revert` (the rule file
comes back with it).

---

### Task 7: one shared Telegram download helper (the `### dry` rule-of-three row)

**Files:**
- Create: `libs/telegram/download.py`
- Modify: `apps/lab/services/lab_intake_service.py:125-126,719-723` (constants only — see
  the tripwire note)
- Modify: `apps/lab/services/passport_photo_source.py:34-37,64-86`
- Modify: `apps/potential/mcp_producer_tools.py:690-705`
- Modify: `apps/lab/repositories/lab_repo.py:55` + `apps/lab/features/board/handlers.py:38`
  + `apps/lab/features/board/intake_batch.py:42` (the `FileKind` twin alias)
- Modify: `tests/test_rule_guards_drift.py:260-265` (registry row)
- Test: NEW `tests/libs/telegram/test_download.py`

**Interfaces:**
- Produces:
  - `libs.telegram.download.DOWNLOAD_RETRY_ATTEMPTS: Final[int] = 3`
  - `libs.telegram.download.DOWNLOAD_RETRY_TIMEOUT_S: Final[float] = 10.0`
  - `async download_file_bytes(bot: Bot, file_id: str) -> bytes`
  - `async download_file_to_path(bot: Bot, file_id: str, dest: Path) -> None`
  Task 8 consumes `download_file_to_path`.

- [ ] **Step 1: Write the failing test** — NEW `tests/libs/telegram/test_download.py`:

```python
"""The ONE `bot.download` retry home (the 2026-07-30 `### dry` row). The
session-level transient-retry middleware does NOT cover `bot.download` (it is
not an api-method call), which is why this wrap exists at all."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramNetworkError

from libs.telegram.download import (
    DOWNLOAD_RETRY_ATTEMPTS,
    download_file_bytes,
    download_file_to_path,
)


def _bot(*, payload: bytes = b"abc") -> MagicMock:
    bot = MagicMock()
    bot.get_file = AsyncMock(return_value=MagicMock(file_path="x/y.jpg"))

    async def _download(_file: object, *, destination: object) -> None:
        if isinstance(destination, BytesIO):
            destination.write(payload)
        else:
            Path(str(destination)).write_bytes(payload)

    bot.download = AsyncMock(side_effect=_download)
    return bot


async def test_bytes_come_back_whole() -> None:
    assert await download_file_bytes(_bot(payload=b"hello"), "fid") == b"hello"


async def test_a_path_download_writes_the_file(tmp_path: Path) -> None:
    dest = tmp_path / "f.bin"
    await download_file_to_path(_bot(payload=b"hi"), "fid", dest)
    assert dest.read_bytes() == b"hi"


async def test_a_transient_blip_is_retried_then_raises(monkeypatch) -> None:
    # stamina is disabled in tests (autouse set_testing) — assert the CONTRACT:
    # the exception type propagates so each call site keeps its own degrade.
    bot = _bot()
    bot.download = AsyncMock(side_effect=TelegramNetworkError(method=None, message="x"))
    with pytest.raises(TelegramNetworkError):
        await download_file_bytes(bot, "fid")
    assert DOWNLOAD_RETRY_ATTEMPTS == 3
```

Run: `pytest tests/libs/telegram/test_download.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'libs.telegram.download'`.

- [ ] **Step 2: Write the module**

```python
"""The ONE `bot.download` retry home (the 2026-07-30 `### dry` rule-of-three row).

`bot.get_file` rides the session-level transient-retry middleware
(`libs.telegram.transient_retry`), but `bot.download` does NOT — it streams a
file rather than calling an api method — so every download site used to
hand-roll the same stamina wrap with its own copy of the constants. Three sites
collapsed here; a fourth (the producer dialog's capture) was born on it.

NOT absorbed on purpose (wrong-abstraction tripwire): the lab intake's own
`_download` branches on the local Bot API server (a video comes back as an
absolute on-disk path, never bytes). Pulling that in would put a per-consumer
branch inside this helper — it keeps its own body and reuses only the constants.

The helper RAISES; every call site keeps its own degrade policy (the lab lets
the poller re-due, the card sources return None and post a document instead).
"""

from __future__ import annotations

from io import BytesIO
from typing import TYPE_CHECKING, Final

import stamina
from aiogram.exceptions import TelegramNetworkError

if TYPE_CHECKING:
    from pathlib import Path

    from aiogram import Bot

DOWNLOAD_RETRY_ATTEMPTS: Final[int] = 3
DOWNLOAD_RETRY_TIMEOUT_S: Final[float] = 10.0


async def download_file_bytes(bot: Bot, file_id: str) -> bytes:
    """The file's raw bytes, retried through a transient network blip."""
    buf = BytesIO()
    async for attempt in stamina.retry_context(
        on=TelegramNetworkError,
        attempts=DOWNLOAD_RETRY_ATTEMPTS,
        timeout=DOWNLOAD_RETRY_TIMEOUT_S,
    ):
        with attempt:
            buf = BytesIO()  # a retry must not append to a half-written buffer
            file = await bot.get_file(file_id)
            await bot.download(file, destination=buf)
    return buf.getvalue()


async def download_file_to_path(bot: Bot, file_id: str, dest: Path) -> None:
    """Stream the file to `dest`, retried through a transient network blip."""
    async for attempt in stamina.retry_context(
        on=TelegramNetworkError,
        attempts=DOWNLOAD_RETRY_ATTEMPTS,
        timeout=DOWNLOAD_RETRY_TIMEOUT_S,
    ):
        with attempt:
            file = await bot.get_file(file_id)
            await bot.download(file, destination=str(dest))
```

- [ ] **Step 3: Run the new test**

Run: `pytest tests/libs/telegram/test_download.py -q` → PASS.

- [ ] **Step 4: Repoint `passport_photo_source.fetch_bytes`**

```python
from libs.telegram.download import download_file_bytes

    async def fetch_bytes(self, file_id: str) -> bytes | None:
        """The file's raw bytes, straight from Telegram — the same route the
        save-time passport normalize takes. None when Telegram will not give
        them up; the caller then posts the document instead."""
        try:
            return await download_file_bytes(self._bot, file_id)
        except _FETCH_DEGRADE as exc:
            logger.warning(
                "lab_passport_bytes_unavailable", file_id=file_id, reason=str(exc)
            )
            return None
```
  and delete the local `DOWNLOAD_RETRY_ATTEMPTS` / `DOWNLOAD_RETRY_TIMEOUT_S` constants and
  the now-unused `stamina` / `BytesIO` imports.

- [ ] **Step 5: Repoint `_reupload_document_as_photo`**

```python
    try:
        assert ctx.file_id is not None
        data = await download_file_bytes(ctx.bot, ctx.file_id)
    except (TelegramBadRequest, TelegramNetworkError) as e:
        logger.warning("passport_photo_normalize_failed", reason=str(e), **log_extra)
        return None
```
  (delete the inline `buf = BytesIO()` / `stamina.retry_context` block and the
  `data = buf.getvalue()` line; keep everything from `if is_pdf(mime):` onward.)

- [ ] **Step 6: Point the lab's constants at the shared home**

`apps/lab/services/lab_intake_service.py` — replace the two module constants with:

```python
from libs.telegram.download import DOWNLOAD_RETRY_ATTEMPTS, DOWNLOAD_RETRY_TIMEOUT_S
```
  (`_download_with_retries` keeps its body — see the tripwire note in the new module's
  docstring.) Update `apps/lab/services/passport_photo_source.py`'s pointer comment, which
  now points at the real home.

- [ ] **Step 7: Unify the `FileKind` twin alias**

`apps/lab/repositories/lab_repo.py` — delete `type FileKind = Literal[…]` and
`from libs.models.enums import FileKind` instead; re-export nothing. Update the two importers
to `from libs.models.enums import FileKind`:
`apps/lab/features/board/handlers.py:38` and `apps/lab/features/board/intake_batch.py:42`.

- [ ] **Step 8: Add the retry-registry row**

`tests/test_rule_guards_drift.py`:

```python
_EXTERNAL_RETRY_REGISTRY: tuple[tuple[str, str], ...] = (
    ("apps/call_bot/services/unitalk_service.py", "@stamina.retry"),
    ("libs/llm/gemini/client.py", "retry_options"),
    ("libs/storage/gcs.py", "retry=DEFAULT_RETRY"),
    ("libs/telegram/transient_retry.py", "stamina.retry_context"),
    ("libs/telegram/download.py", "stamina.retry_context"),
)
```

- [ ] **Step 9: Run the lab + libs suites**

Run: `pytest tests/libs/telegram tests/apps/lab tests/apps/potential tests/test_rule_guards_drift.py -q`
Expected: PASS with no behaviour change (an extract-verbatim move).

- [ ] **Step 10: Commit**

```bash
git add libs/telegram/download.py apps/lab apps/potential/mcp_producer_tools.py \
        tests/libs/telegram/test_download.py tests/test_rule_guards_drift.py
git commit -m "refactor(vision-speed): T7 one home for the bot.download retry (dry row)"
```

**Definition of Done:** `grep -rn "stamina.retry_context" apps/ libs/` shows the DOWNLOAD
sites collapsed — `libs/telegram/download.py` (the new home, twice) plus
`libs/telegram/transient_retry.py` and the lab intake's local-server-aware
`_download_with_retries`; no module re-declares the retry constants;
`grep -rn "type FileKind" apps/ libs/` shows `libs/models/enums.py:9` and the port alias.

> **AMENDED AT EXECUTE (2026-07-31)** — the DoD's two counts were both wrong, and both are
> pre-existing facts the plan simply did not survey:
> - **A FOURTH `stamina.retry_context`** lives at `apps/call_bot/features/trainee/render_card.py:354`.
>   It retries an `edit_message` RENDER, not a download — nothing to do with this row, and out
>   of scope. "Exactly three" would have been a false claim.
> - **A THIRD `type FileKind`** lives at `libs/lab_link/__init__.py:13` and STAYS. That port
>   imports stdlib/typing ONLY and is drift-locked to it (`test_port_boundary`), so importing
>   `libs.models.enums` there would break a guard; `Literal` types are structural, so mypy
>   already treats it as the same type. Its own comment says exactly this. Only the
>   `apps/lab/repositories/lab_repo.py` twin was a real duplicate, and it is gone.
> Also unnamed by the plan: `apps/lab/services/intake_queue_poller.py` imported `FileKind`
> from `lab_repo` too (a 3rd importer, not 2) — repointed in the same commit.

**Risk / rollback:** a pure move — every existing test is the regression suite. Rollback =
revert.

---

### Task 8: video reaches the analyses dialog

**Files:**
- Modify: `libs/flows/brain_dialog.py:232-235` (`open_rule.allowed`)
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py:409-453`
  (the file branch)
- Test: `tests/libs/flows/test_brain_dialog.py`,
  `tests/…/track_b/test_producer_dialog.py`

**Interfaces:**
- Consumes: `download_file_to_path` (T7).
- Produces: `on_dialog_input` sets `last_file_kind="video"` and captures
  `mime = msg.video.mime_type or "video/mp4"`. Task 9 keys its prefetch on the same values.

- [ ] **Step 1: Write the failing tests**

`tests/libs/flows/test_brain_dialog.py`:

```python
def test_the_open_dialog_accepts_a_video() -> None:
    # vision-speed §4.7: Gemini reads a gs:// clip natively (audio included), so
    # the dialog no longer has to refuse one.
    mw = ContentFilterMiddleware(default_msg=lambda: "x")
    register_content_rules(mw)
    rule = mw._rules[BrainDialogSG.in_dialog.state]
    assert rule.allowed == frozenset({"text", "photo", "document", "video"})


def test_the_content_rule_is_a_private_chat_concern_only() -> None:
    # Clarify C3: the middleware returns early for every non-private chat, so
    # widening this rule cannot touch the lab or doctor group dialogs.
    src = Path("libs/middleware/dialog/content_filter.py").read_text(encoding="utf-8")
    assert 'if event.chat.type != "private":' in src
```

`tests/…/track_b/test_producer_dialog.py`:

```python
async def test_a_video_is_captured_and_fed_like_any_other_file(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    await _seed_entry(state, AsyncMock())
    video = MagicMock()
    video.file_id = "tg-video-3"
    video.mime_type = "video/mp4"
    msg = _msg(text=None, video=video)
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        with patch(f"{_MODULE}.feed_input", AsyncMock()) as feed:
            await handler(
                msg, state=state, trainee=_manager_row(), dishka_container=req
            )
    assert mocks.capture.capture.await_args.kwargs["mime"] == "video/mp4"
    assert mocks.capture.capture.await_args.kwargs["file_id"] == "tg-video-3"
    assert "[файл получен: video]" in feed.await_args.kwargs["prompt"]
    data = await state.get_data()
    assert data["last_file_kind"] == "video"
```
  (`_msg` gains a `video=None` keyword that sets `msg.video`; keep `msg.photo`/`msg.document`
  None in this test.)

Run: `pytest tests/libs/flows/test_brain_dialog.py tests/…/track_b/test_producer_dialog.py -q -k video`
Expected: FAIL — the rule is `{"text","photo","document"}`; the handler treats a video-only
message as `input_text = msg.text or ""` and never captures.

- [ ] **Step 2: Widen the rule**

```python
    open_rule = ContentRule(
        # vision-speed §4.7: a video is a file the eye can read (Gemini reads a
        # gs:// clip natively, audio included). DM surfaces only — the
        # middleware returns early for group chats.
        allowed=frozenset({"text", "photo", "document", "video"}),
        error_msg=FlowPrompts.brain_send_file_or_text,
    )
```

- [ ] **Step 3: Teach the handler the video branch**

Replace the file-detection head of `on_dialog_input`:

```python
        if msg.photo or msg.document or msg.video:
            if msg.photo:
                file_id, kind = msg.photo[-1].file_id, "photo"
                mime = "image/jpeg"
            elif msg.video is not None:
                file_id, kind = msg.video.file_id, "video"
                mime = msg.video.mime_type or "video/mp4"
            else:
                assert msg.document is not None
                file_id, kind = msg.document.file_id, "document"
                mime = msg.document.mime_type or "application/octet-stream"
            scratch = _scratch_path(file_id)
            try:
                # C20: total capture BEFORE the model — download through the ONE
                # retrying helper (libs.telegram.download), then files row + GCS.
                await download_file_to_path(msg.bot, file_id, scratch)
                await capture.capture(...)
```
  and update the THINK_HARD call site to include video:

```python
        prompt = _with_think_hard(
            prompt, has_file=bool(msg.photo or msg.document or msg.video)
        )
```

- [ ] **Step 4: Update the think-hard drift-lock regex**

`tests/…/track_b/test_think_hard.py`:

```python
    assert re.search(
        r"_with_think_hard\(\s*\n?\s*prompt,\s*has_file=bool\(\s*\n?\s*"
        r"msg\.photo or msg\.document or msg\.video\s*\n?\s*\)",
        src,
    )
```

- [ ] **Step 5: Run the tests**

Run: `pytest tests/libs/flows tests/apps/potential -q`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add libs/flows/brain_dialog.py apps/potential tests/libs/flows tests/apps/potential
git commit -m "feat(vision-speed): T8 a video is a readable file in the analyses dialog"
```

**Definition of Done:** dropping an `.mp4` into the 🧪 dialog captures it (files row + GCS)
and feeds `[файл получен: video]` to the brain; the content filter no longer blocks it;
`>20 MB` works wherever the local Bot API serves the file from disk (prod + LAB — plain-cloud
dev stays capped at 20 MB, accepted).

**Risk / rollback:** a long clip's capture (hash + GCS upload) runs inline in the handler and
can exceed the 500 ms UI budget. It already does for large documents today, and the brain
turn behind it dominates; if it hurts in live acceptance, the capture moves behind the same
supervised task the prefetch uses. Rollback = revert.

---

### Task 9: the eye starts reading at CAPTURE time

**Files:**
- Create: `libs/vision/prefetch.py`
- Modify: `libs/providers/vision.py` (one `@provide`)
- Modify: `libs/llm/mcp/tools/read_file.py` (claim before reading)
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py`
  (fire `start` after capture, before `feed_input`)
- Test: NEW `tests/libs/vision/test_prefetch.py`, plus additions to
  `tests/libs/llm/mcp/tools/test_read_file_perception.py` and
  `tests/…/track_b/test_producer_dialog.py`

**Interfaces:**
- Consumes: `perception_prompt_for` (T2), `DocumentReaderService`.
- Produces:
  - `libs.vision.prefetch.VisionPrefetchService`
    - `def start(self, *, file_id: str, mime: str, telegram_id: int, contact_id: int | None) -> None`
    - `async def claim(self, file_id: str) -> DocumentFacts | None`
    - `async def drain(self) -> None` (tests/shutdown flush — `testing.md` §21)
  - `_PREFETCH_TTL_S: Final[float] = 900.0`, `_MAX_ENTRIES: Final[int] = 256`

- [ ] **Step 1: Write the failing tests** — NEW `tests/libs/vision/test_prefetch.py`:

```python
"""The capture-time speculative read (vision-speed §4.6). Process-local by
design: a restart miss degrades to today's live read, byte for byte."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import pytest
import structlog.testing

from libs.llm.engine.document_reader import DocumentFacts, DocumentReaderService
from libs.models.enums import Surface
from libs.vision.prefetch import VisionPrefetchService


def _service(facts: DocumentFacts | None = None) -> AsyncMock:
    reader = AsyncMock(spec=DocumentReaderService)
    reader.read.return_value = facts or DocumentFacts(doc_type="passport", parse_ok=True)
    return reader


async def test_a_claim_returns_the_prefetched_facts_without_a_second_read() -> None:
    reader = _service()
    svc = VisionPrefetchService(reader)
    svc.start(file_id="f1", mime="image/jpeg", telegram_id=7, contact_id=1)
    facts = await svc.claim("f1")
    assert facts is not None and facts.doc_type == "passport"
    reader.read.assert_awaited_once()
    assert reader.read.await_args.kwargs["surface"] is Surface.MANAGER_ANALYSES


async def test_start_is_idempotent_per_file() -> None:
    reader = _service()
    svc = VisionPrefetchService(reader)
    svc.start(file_id="f1", mime="image/jpeg", telegram_id=7, contact_id=1)
    svc.start(file_id="f1", mime="image/jpeg", telegram_id=7, contact_id=1)
    await svc.claim("f1")
    reader.read.assert_awaited_once()


async def test_an_unknown_file_claims_nothing() -> None:
    assert await VisionPrefetchService(_service()).claim("never-started") is None


async def test_a_crashed_prefetch_pages_and_claims_none() -> None:
    reader = AsyncMock(spec=DocumentReaderService)
    reader.read.side_effect = RuntimeError("vertex down")
    svc = VisionPrefetchService(reader)
    with structlog.testing.capture_logs() as logs:
        svc.start(file_id="f1", mime="image/jpeg", telegram_id=7, contact_id=1)
        assert await svc.claim("f1") is None
        await svc.drain()
    assert any(log["event"] == "vision_prefetch_crashed" for log in logs)


async def test_a_cancelled_claimer_does_not_kill_the_shared_read() -> None:
    started = asyncio.Event()
    release = asyncio.Event()

    async def _slow(**_: object) -> DocumentFacts:
        started.set()
        await release.wait()
        return DocumentFacts(doc_type="passport", parse_ok=True)

    reader = AsyncMock(spec=DocumentReaderService)
    reader.read.side_effect = _slow
    svc = VisionPrefetchService(reader)
    svc.start(file_id="f1", mime="image/jpeg", telegram_id=7, contact_id=1)
    await started.wait()
    first = asyncio.create_task(svc.claim("f1"))
    await asyncio.sleep(0)
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first
    release.set()
    assert (await svc.claim("f1")) is not None  # the read survived the cancel


async def test_the_video_prompt_is_chosen_by_mime() -> None:
    from libs.vision.prompt import PERCEPTION_PROMPT_VIDEO

    reader = _service()
    svc = VisionPrefetchService(reader)
    svc.start(file_id="v1", mime="video/mp4", telegram_id=7, contact_id=1)
    await svc.claim("v1")
    assert reader.read.await_args.kwargs["prompt"] is PERCEPTION_PROMPT_VIDEO
```

Run: `pytest tests/libs/vision/test_prefetch.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'libs.vision.prefetch'`.

- [ ] **Step 2: Write the service**

```python
"""VisionPrefetchService — the eye starts reading when the file LANDS, not when
the brain asks (vision-speed §4.6).

The manager's photo turn used to pay the whole read inside the model turn: the
brain called `read_file`, and only then did the eye start. Here CODE fires the
read the moment the file is captured, in parallel with the brain's first
thought; `read_file` then awaits a task that is usually already finished.

Process-local BY DESIGN (`architecture.md`'s lossy-cache class): a restart, an
eviction or a miss degrades to exactly today's live read — never a wrong answer,
only a slower one. Nothing here is persisted, so no PII leaves the process.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import structlog

from libs.models.enums import Surface
from libs.vision.prompt import perception_prompt_for

if TYPE_CHECKING:
    from libs.llm.engine.document_reader import DocumentFacts, DocumentReaderService

logger = structlog.get_logger(__name__)

# A dialog that has not claimed its read within 15 minutes is over.
_PREFETCH_TTL_S: Final[float] = 900.0
# A hard ceiling on the registry: an unclaimed entry is ~one DocumentFacts.
_MAX_ENTRIES: Final[int] = 256


@dataclass(slots=True)
class _Entry:
    task: asyncio.Task[DocumentFacts]
    started_at: float


class VisionPrefetchService:
    """One APP-scope registry of in-flight/finished reads, keyed by file_id."""

    __slots__ = ("_entries", "_reader")

    def __init__(self, reader: DocumentReaderService) -> None:
        self._reader = reader
        self._entries: dict[str, _Entry] = {}

    def start(
        self, *, file_id: str, mime: str, telegram_id: int, contact_id: int | None
    ) -> None:
        """Fire the read for a freshly captured file. Idempotent per file_id:
        a second call while the first is live (or done) is a no-op."""
        self._evict()
        if file_id in self._entries:
            return
        task = asyncio.create_task(
            self._read(
                file_id=file_id,
                mime=mime,
                telegram_id=telegram_id,
                contact_id=contact_id,
            ),
            name=f"vision-prefetch-{file_id}",
        )
        self._entries[file_id] = _Entry(task=task, started_at=time.monotonic())
        task.add_done_callback(lambda t: self._on_done(file_id, t))

    async def claim(self, file_id: str) -> DocumentFacts | None:
        """The prefetched facts, or None when there is nothing to claim (the
        caller then reads live). A CANCELLED claimer must not kill the shared
        read — the brain turn can be cancelled at any moment."""
        entry = self._entries.get(file_id)
        if entry is None:
            logger.info("vision_prefetch_claim_miss", file_id=file_id)
            return None
        try:
            facts = await asyncio.shield(entry.task)
        except Exception:
            # The done-callback already paged it; the caller falls back.
            logger.info("vision_prefetch_claim_miss", file_id=file_id, crashed=True)
            return None
        logger.info(
            "vision_prefetch_claim_hit", file_id=file_id, doc_type=facts.doc_type
        )
        return facts

    async def drain(self) -> None:
        """Await every live prefetch — the tests' and shutdown's flush."""
        tasks = [e.task for e in self._entries.values() if not e.task.done()]
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _read(
        self, *, file_id: str, mime: str, telegram_id: int, contact_id: int | None
    ) -> DocumentFacts:
        started = time.monotonic()
        logger.info(
            "vision_prefetch_started",
            file_id=file_id,
            mime=mime,
            contact_id=contact_id,
        )
        facts = await self._reader.read(
            telegram_id=telegram_id,
            prompt=perception_prompt_for(mime),
            file_id=file_id,
            surface=Surface.MANAGER_ANALYSES,
        )
        logger.info(
            "vision_prefetch_completed",
            file_id=file_id,
            doc_type=facts.doc_type,
            parse_ok=facts.parse_ok,
            elapsed_ms=int((time.monotonic() - started) * 1000),
        )
        return facts

    def _on_done(self, file_id: str, task: asyncio.Task[DocumentFacts]) -> None:
        if task.cancelled():
            self._entries.pop(file_id, None)
            return
        if (exc := task.exception()) is not None:
            # A speculative read that dies is invisible to the manager (the
            # tool falls back to a live read) — it must page, or the whole
            # prefetch could rot silently.
            logger.error("vision_prefetch_crashed", file_id=file_id, exc_info=exc)

    def _evict(self) -> None:
        """Drop finished entries older than the TTL, then the oldest DONE ones
        until the registry fits. A RUNNING task is never evicted."""
        now = time.monotonic()
        for fid, entry in list(self._entries.items()):
            if entry.task.done() and now - entry.started_at > _PREFETCH_TTL_S:
                del self._entries[fid]
        if len(self._entries) <= _MAX_ENTRIES:
            return
        done = sorted(
            ((fid, e) for fid, e in self._entries.items() if e.task.done()),
            key=lambda pair: pair[1].started_at,
        )
        for fid, _entry in done[: len(self._entries) - _MAX_ENTRIES]:
            del self._entries[fid]
```

- [ ] **Step 3: Run the prefetch tests**

Run: `pytest tests/libs/vision/test_prefetch.py -q` → PASS (6 tests).

- [ ] **Step 4: Provide it (DI §6 — `libs/providers/` is a MANUAL list, already wired)**

`libs/providers/vision.py`, inside `VisionProvider`:

```python
    @provide(scope=Scope.APP)
    def vision_prefetch(self, reader: DocumentReaderService) -> VisionPrefetchService:
        """The capture-time speculative read registry (vision-speed §4.6). APP
        scope: one registry per process, shared by the dialog that starts a read
        and the tool that claims it. `VisionProvider` is already listed in
        `get_libs_providers()` — no new registration line is needed."""
        return VisionPrefetchService(reader)
```

- [ ] **Step 5: Claim it in `read_file`**

```python
    if surface is Surface.MANAGER_ANALYSES and ctx.file_id is not None:
        prefetcher = await ctx.container.get(VisionPrefetchService)
        facts = await prefetcher.claim(ctx.file_id)
        if facts is None:
            facts = await service.read(
                telegram_id=ctx.telegram_id,
                prompt=read_prompt,
                file_id=ctx.file_id,
                surface=surface,
            )
    else:
        facts = await service.read(
            telegram_id=ctx.telegram_id,
            prompt=read_prompt,
            file_id=ctx.file_id,
            surface=surface,
        )
```

- [ ] **Step 6: Test the claim path**

Add to `tests/libs/llm/mcp/tools/test_read_file_perception.py`:

```python
async def test_the_manager_read_claims_the_prefetch_instead_of_reading() -> None:
    service = AsyncMock(spec=DocumentReaderService)
    prefetcher = AsyncMock(spec=VisionPrefetchService)
    prefetcher.claim.return_value = DocumentFacts(doc_type="passport", parse_ok=True)
    ctx = _ctx(service, prefetcher, surface=Surface.MANAGER_ANALYSES, file_kind="photo")
    out = await _read_file_tool().run({"prompt": "read it"}, ctx)
    prefetcher.claim.assert_awaited_once_with("tg-1")
    service.read.assert_not_awaited()
    assert json.loads(out["content"][0]["text"])["doc_type"] == "passport"


async def test_a_prefetch_miss_falls_back_to_a_live_read() -> None:
    service = AsyncMock(spec=DocumentReaderService)
    service.read.return_value = DocumentFacts(doc_type="passport", parse_ok=True)
    prefetcher = AsyncMock(spec=VisionPrefetchService)
    prefetcher.claim.return_value = None
    ctx = _ctx(service, prefetcher, surface=Surface.MANAGER_ANALYSES, file_kind="photo")
    await _read_file_tool().run({"prompt": "read it"}, ctx)
    service.read.assert_awaited_once()
```

- [ ] **Step 7: Fire it from the dialog**

`producer_dialog.py::on_dialog_input` gains the 5th (and last legal — Clarify C6) DI dep:

```python
        prefetcher: FromDishka[VisionPrefetchService],
```
  and, immediately after a SUCCESSFUL `capture.capture(...)` (the files row and the gs:// URI
  must exist before the eye can read it) and BEFORE `feed_input`:

```python
            # vision-speed §4.6: the eye starts NOW, in parallel with the brain's
            # first thought — `read_file` then awaits a task already in flight.
            prefetcher.start(
                file_id=file_id,
                mime=mime,
                telegram_id=tid,
                contact_id=contact_id or None,
            )
```

- [ ] **Step 8: Test the wiring**

`tests/…/track_b/test_producer_dialog.py`:

```python
async def test_the_prefetch_starts_after_capture_and_before_the_brain(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    await _seed_entry(state, AsyncMock())
    order: list[str] = []
    mocks.capture.capture.side_effect = lambda **kw: order.append("capture")
    mocks.prefetcher.start.side_effect = lambda **kw: order.append("prefetch")
    photo_size = MagicMock()
    photo_size.file_id = "tg-photo-9"
    msg = _msg(text=None, photo=[photo_size])
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        with patch(f"{_MODULE}.feed_input", AsyncMock(side_effect=lambda *a, **k: order.append("feed"))):
            await handler(
                msg, state=state, trainee=_manager_row(), dishka_container=req
            )
    assert order == ["capture", "prefetch", "feed"]
    assert mocks.prefetcher.start.call_args.kwargs["mime"] == "image/jpeg"


async def test_a_failed_capture_starts_no_prefetch(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    # A file with no files row / gs:// URI is unreadable — a speculative read
    # would only burn a Gemini call to answer `unreadable`.
    await _seed_entry(state, AsyncMock())
    mocks.capture.capture.side_effect = RuntimeError("gcs down")
    photo_size = MagicMock()
    photo_size.file_id = "tg-photo-9"
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        await handler(
            _msg(text=None, photo=[photo_size]),
            state=state,
            trainee=_manager_row(),
            dishka_container=req,
        )
    mocks.prefetcher.start.assert_not_called()
```
  (`_Mocks` gains `self.prefetcher = MagicMock(spec=VisionPrefetchService)` and the test
  provider a `@provide(scope=Scope.APP) def prefetcher(self) -> VisionPrefetchService`.)

- [ ] **Step 9: Add the drain to the test flush list** (`testing.md` §21) — in
  `tests/mock_server/client.py::_drain_all_renders`, add the prefetch drain beside the other
  fire-and-forget drains, resolving the APP-scope service from the test container if one is
  wired; if the harness has no container handle there, instead call
  `await prefetcher.drain()` in the fixtures that construct it (`tests/libs/vision/
  test_prefetch.py` already does).

- [ ] **Step 10: Run everything touched**

Run: `pytest tests/libs tests/apps/potential -q` → PASS.

- [ ] **Step 11: Commit**

```bash
git add libs/vision/prefetch.py libs/providers/vision.py libs/llm/mcp/tools/read_file.py \
        apps/potential tests/libs tests/apps/potential
git commit -m "feat(vision-speed): T9 the eye starts reading at capture time"
```

**Definition of Done:** a photo turn calls `DocumentReaderService.read` exactly ONCE, started
before `feed_input`; `read_file` on MANAGER_ANALYSES awaits the prefetched task
(`vision_prefetch_claim_hit`); a miss/crash falls back to a live read with no visible
difference; every prefetched read still lands its `llm_usage` row (the recorder lives inside
`GeminiVisionReader` and is untouched).

**Risk / rollback:** a prefetched read the brain never asks for is a wasted Gemini call
(grill G9 — ACCEPTED; the cost is visible in `llm_usage`, and
`GEMINI_VISION_SEMAPHORE` is the named knob if queueing shows up in
`vision_prefetch_completed` timings). Rollback = revert; `read_file` returns to the live read.

---

### Task 10: `[[PHOTO:]]` carries an album  [P]

**Files:**
- Modify: `libs/flows/brain_markers.py:109-111,137-169,203-223`
- Modify: `libs/flows/brain_dialog.py:321-364,651-663,759`
- Create: `libs/flows/brain_reply_send.py` — see the Execute amendment below.

> **AMENDED AT EXECUTE (2026-07-31).** `libs/flows/brain_dialog.py` was at 998 of
> the 1000-line cap (`tests/tooling/dry/test_size_ratchets.py`, a fresh violator is a
> hard red — the allowlist is shrink-only). T8's 3-line comment already grazed it, and
> T10's album dispatch adds ~60 more, so the ratchet forced the split it exists to force.
> The SENDING half moved out verbatim into **`libs/flows/brain_reply_send.py`**
> (`send_reply` · `send_photo` · `send_album` · `CAPTION_MAX` · `ALBUM_MAX`): the engine
> decides WHAT to say, the new module only puts it on the wire. `BrainTurnDeps` is
> imported there under `TYPE_CHECKING` only, so the runtime import stays one-way.
> Three registries follow the code to its new home — `test_file_send_guard`'s allowlist,
> `test_brain_text_boundary`'s converter sites, and a new dry card in
> `cards-libs-flows.md`. brain_dialog ends at 919 lines, the new module at 187.
- Test: `tests/libs/flows/test_brain_markers.py`,
  `tests/libs/flows/test_brain_markers_properties.py:70`,
  `tests/libs/flows/test_brain_markers_reply.py`, `tests/libs/flows/test_brain_dialog.py`

**Interfaces:**
- Produces: `split_photo_line(text) -> tuple[str, tuple[str, ...]]` and
  `ParsedReply.photo_ids: tuple[str, ...]` (replacing `photo_id: str | None`). Every consumer
  is enumerated in the Files list above — `grep -rn "photo_id" libs/ apps/ tests/` after the
  change must show no reader of the old name.

- [ ] **Step 1: Write the failing marker tests**

`tests/libs/flows/test_brain_markers.py`:

```python
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("a1", ("a1",)),
        ("a1, b2, c3", ("a1", "b2", "c3")),
        ("a1 b2", ("a1", "b2")),
        ("a1,,b2", ("a1", "b2")),
        ("", ()),
    ],
)
def test_the_photo_marker_carries_one_or_many_ids(value, expected) -> None:
    # C37 principle 3: N candidates → N photos in ONE album, one message.
    assert split_photo_line(f"body\n[[PHOTO: {value}]]") == ("body", expected)


def test_a_reply_without_the_marker_carries_no_ids() -> None:
    assert parse_reply_markers("just words").photo_ids == ()
```

Run: `pytest tests/libs/flows/test_brain_markers.py -q -k photo`
Expected: FAIL — RED proven live at Plan: `split_photo_line("body\n[[PHOTO: a1, b2, c3]]")`
returns `('body', 'a1, b2, c3')` (ONE string).

- [ ] **Step 2: Parse the ids**

```python
def split_photo_line(text: str) -> tuple[str, tuple[str, ...]]:
    """Strip the FIRST whole `[[PHOTO: <id>[, <id>…]]]` line; return
    (text, ids). Comma- or whitespace-separated inside the ONE marker line —
    the identity confrontation shows every candidate's face in one album
    (case-bank C37 principle 3)."""
    body, value = _split_marker_line(text, PHOTO_PREFIX)
    if value is None:
        return body, ()
    return body, tuple(part for part in value.replace(",", " ").split() if part)
```
  `ParsedReply.photo_id: str | None` → `photo_ids: tuple[str, ...]`; `parse_reply_markers`
  assigns `photo_ids=photo_ids`.

- [ ] **Step 3: Filter the whitelist per id**

`libs/flows/brain_dialog.py`:

```python
async def _resolve_photo_markers(
    deps: BrainTurnDeps, photo_ids: tuple[str, ...], log_extra: dict[str, Any]
) -> tuple[str, ...]:
    """Enforce the identity-photo whitelist per id (C13): a non-whitelisted id is
    NEVER posted — it is dropped, and the rest of the album still goes out."""
    if not photo_ids:
        return ()
    data = await deps.state.get_data()
    allowed = {str(i) for i in data.get("identity_photo_ids", [])}
    kept = tuple(pid for pid in photo_ids if pid in allowed)
    for pid in photo_ids:
        if pid not in allowed:
            logger.warning("brain_dialog_photo_rejected", file_id=pid, **log_extra)
    return kept
```
  and the call site becomes
  `photo_ids = await _resolve_photo_markers(deps, parsed.photo_ids, log_extra)`.

- [ ] **Step 4: Dispatch 0 / 1 / 2+ in `_send_reply`**

```python
async def _send_reply(
    deps: BrainTurnDeps,
    body: str,
    keyboard: InlineKeyboardMarkup | None,
    photo_ids: tuple[str, ...],
    reply_parameters: ReplyParameters | None = None,
) -> list[int]:
    """Send the turn's reply. 0 photos → text. 1 photo → today's captioned
    photo (the keyboard rides it). 2+ → albums of ≤10 with the body as the
    caption of the LAST item (F2-55: Telegram renders it under the pack) and the
    keyboard on its OWN trailing message — an album accepts no reply_markup
    (the `post_group_confirm` shape, reused rather than re-derived)."""
    if not photo_ids:
        …unchanged text branch…
    if len(photo_ids) == 1:
        …unchanged single-photo branch, photo_ids[0]…
    caption = md_to_telegram_html(body)
    caption_fits = len(caption) <= _CAPTION_MAX
    ids: list[int] = []
    chunks = [
        photo_ids[i : i + _ALBUM_MAX] for i in range(0, len(photo_ids), _ALBUM_MAX)
    ]
    for ci, chunk in enumerate(chunks):
        last_album = ci == len(chunks) - 1
        media = [
            input_media_for(
                "photo",
                fid,
                caption if (last_album and caption_fits and i == len(chunk) - 1) else None,
            )
            for i, fid in enumerate(chunk)
        ]
        msgs = await _send_album(deps, media, reply_parameters if ci == 0 else None)
        ids.extend(m.message_id for m in msgs)
    carrier = FlowPrompts.confirm_question() if caption_fits else body
    msgs = await send_llm_text(
        deps.bot,
        deps.target.chat_id,
        carrier,
        reply_markup=keyboard,
        message_thread_id=deps.target.thread_id,
        sender=deps.group_sender,
    )
    return [*ids, *(m.message_id for m in msgs)]
```
  with a small transport dispatch beside `_send_photo`:

```python
async def _send_album(
    deps: BrainTurnDeps,
    media: list[MediaUnion],
    reply_parameters: ReplyParameters | None,
) -> list[Message]:
    """One album out — the paced gateway for GROUP traffic, raw `bot` on DM."""
    if deps.group_sender is not None:
        assert deps.target.thread_id is not None
        return await deps.group_sender.send_media_group(
            deps.target.chat_id,
            media,
            message_thread_id=deps.target.thread_id,
            reply_parameters=reply_parameters,
        )
    return await deps.bot.send_media_group(
        chat_id=deps.target.chat_id,
        media=media,
        message_thread_id=deps.target.thread_id,
        reply_parameters=reply_parameters,
    )
```
  (import `input_media_for` from `libs.telegram.media_albums`; `_ALBUM_MAX = 10` as a
  module constant beside `_CAPTION_MAX`, with a comment pointing at
  `media_albums._ALBUM_MAX` as the same Telegram limit.)

- [ ] **Step 5: Write the engine tests**

`tests/libs/flows/test_brain_dialog.py`:

```python
async def test_two_whitelisted_photos_ride_one_album(engine_deps, bot) -> None:
    await engine_deps.state.update_data(identity_photo_ids=["p1", "p2"])
    await _run_turn(engine_deps, "who is she?\n[[PHOTO: p1, p2]]")
    album = bot.requests_by_method("sendMediaGroup")
    assert len(album) == 1
    media = album[0]["media"]
    assert [m["media"] for m in media] == ["p1", "p2"]
    assert media[-1]["caption"]  # the caption rides the LAST item (F2-55)
    assert media[0].get("caption") in (None, "")


async def test_the_album_keyboard_rides_its_own_trailing_message(engine_deps, bot) -> None:
    await engine_deps.state.update_data(identity_photo_ids=["p1", "p2"])
    await _run_turn(engine_deps, "same girl?\n[[PHOTO: p1, p2]]")
    last = bot.requests_by_method("sendMessage")[-1]
    assert last["reply_markup"] is not None  # albums accept no reply_markup


async def test_a_hallucinated_id_is_dropped_and_the_rest_still_posts(
    engine_deps, bot
) -> None:
    await engine_deps.state.update_data(identity_photo_ids=["p1"])
    await _run_turn(engine_deps, "look\n[[PHOTO: p1, INVENTED]]")
    # one whitelisted id survives → the SINGLE-photo path, never an album
    assert bot.requests_by_method("sendMediaGroup") == []
    assert bot.requests_by_method("sendPhoto")[0]["photo"] == "p1"


async def test_one_photo_still_takes_the_captioned_single_send(engine_deps, bot) -> None:
    await engine_deps.state.update_data(identity_photo_ids=["p1"])
    await _run_turn(engine_deps, "her card\n[[PHOTO: p1]]")
    assert bot.requests_by_method("sendMediaGroup") == []
    assert bot.requests_by_method("sendPhoto")[0]["caption"]
```
  (`_run_turn` is the file's existing helper that drives `_turn_task_body` with a canned
  brain reply; `bot` is `MockTelegramBot` — `sendMediaGroup` is already routed,
  Clarify C11.)

- [ ] **Step 6: Repoint the two property/reply marker tests**

`tests/libs/flows/test_brain_markers_properties.py:70` → `assert parsed.photo_ids ==
(photo.strip(),)`; `tests/libs/flows/test_brain_dialog.py:1149` → `assert parsed.photo_ids ==
("abc123",)`. Grep for any other reader: `grep -rn "\.photo_id\b" libs/ apps/ tests/`.

- [ ] **Step 7: Run the flows suite**

Run: `pytest tests/libs/flows tests/mock_server -q` → PASS.

- [ ] **Step 8: Commit**

```bash
git add libs/flows tests/libs/flows
git commit -m "feat(vision-speed): T10 the identity confrontation shows every face at once"
```

**Definition of Done:** `[[PHOTO: a, b, c]]` posts ONE `sendMediaGroup` of 3 photos with the
body captioning the last item and the ◀ keyboard on a trailing message; `[[PHOTO: a]]` is
byte-identical to today; a non-whitelisted id is dropped with
`brain_dialog_photo_rejected` and never posted; >10 candidates chunk into successive albums.

**Risk / rollback:** if the trailing keyboard message fails to send, the turn has no ◀ (grill
G5 — ACCEPTED: typed input is always open (F2-37) and the next input re-arms; identical to
today's photo-path failure story). Rollback = revert.

---

### Task 11: a turn-limit error is not a broken resume

**Files:**
- Modify: `libs/llm/engine/claude_process_manager.py:49-73` (constants),
  `:236-306` (ctor), `:591-671` (the result/retry branches)
- Modify: `libs/llm/engine/normalizer_surface.py:36-63,146-171` (`SurfaceConfig` +
  the normalizer builder)
- Modify: `apps/potential/providers/normalizer.py:77-88` (pass the two new fields)
- Test: `tests/libs/llm/engine/test_claude_process_manager.py`,
  `tests/libs/llm/engine/test_normalizer_surface.py`,
  `tests/apps/potential/providers/test_normalizer_provider.py`, NEW
  `tests/libs/llm/engine/test_sdk_error_subtypes.py`

**Interfaces:**
- Produces:
  - `TURN_ERROR_SUBTYPES: Final[frozenset[str]] = frozenset({"error_max_turns"})`
  - `ClaudeProcessManager(..., resume_fallback: Literal["retry_bare", "fail_and_clear"] = "retry_bare")`
  - `SurfaceConfig.max_turns: int | None = 3` and
    `SurfaceConfig.resume_fallback: Literal["retry_bare", "fail_and_clear"] = "retry_bare"`
  Task 12 relies on `manager.session_store.get_pointer` (already public) and on the fact
  that a failed turn never writes the pointer.

- [ ] **Step 1: Write the failing tests**

`tests/libs/llm/engine/test_claude_process_manager.py`:

```python
async def test_a_turn_limit_on_a_resumed_session_never_retries_bare() -> None:
    # THE live amnesia (2026-07-31): a healthy session that burns its turn
    # budget was read as a broken resume — the engine silently re-asked with the
    # bare INPUT (no HISTORY/STATE/LABS) and OVERWROTE the pointer, so the brain
    # that had just read the passport was abandoned mid-dialog.
    store = _store()
    await store.set_pointer(1, "sid-healthy")
    calls: list[Any] = []

    async def fake(*, prompt: str, options: Any) -> AsyncGenerator[Any]:
        calls.append(options)
        yield _result(
            sid="sid-healthy", is_error=True, result=None, subtype="error_max_turns"
        )

    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with (
        patch("libs.llm.engine.claude_process_manager.query", fake),
        structlog.testing.capture_logs() as logs,
    ):
        events = await _collect(mgr)
    assert len(calls) == 1  # no second, bare attempt
    assert events[-1].kind == "error"
    assert await store.get_pointer(1) == "sid-healthy"  # the session SURVIVES
    assert any(log["event"] == "claude_turn_limit" for log in logs)


async def test_a_real_resume_failure_still_retries_bare_by_default() -> None:
    # The conservative half: `error_during_execution` CAN be a corrupt-resume
    # crash, so it keeps the existing silent fresh retry.
    store = _store()
    await store.set_pointer(1, "sid-bad")
    calls: list[Any] = []

    async def fake(*, prompt: str, options: Any) -> AsyncGenerator[Any]:
        calls.append(options)
        if options.resume is not None:
            yield _result(sid="x", is_error=True, subtype="error_during_execution")
            return
        yield _result(sid="sid-fresh", result="recovered")

    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert [c.resume for c in calls] == ["sid-bad", None]
    assert events[-1] == StreamEvent(kind="end", text="recovered")


async def test_fail_and_clear_drops_the_dead_session_instead_of_asking_bare() -> None:
    store = _store()
    await store.set_pointer(1, "sid-bad")
    calls: list[Any] = []

    async def fake(*, prompt: str, options: Any) -> AsyncGenerator[Any]:
        calls.append(options)
        yield _result(sid="x", is_error=True, subtype="error_during_execution")

    mgr = ClaudeProcessManager(
        cwd="/x", session_store=store, resume_fallback="fail_and_clear"
    )
    with (
        patch("libs.llm.engine.claude_process_manager.query", fake),
        structlog.testing.capture_logs() as logs,
    ):
        events = await _collect(mgr)
    assert len(calls) == 1
    assert events[-1].kind == "error"
    assert await store.get_pointer(1) is None  # cleared → next turn rebuilds
    assert any(log["event"] == "claude_session_lost" for log in logs)
```

Run: `pytest tests/libs/llm/engine/test_claude_process_manager.py -q -k "turn_limit or fail_and_clear"`
Expected: FAIL. RED proven live at Plan — the probe run against the current engine produced
`query calls: [('sid-healthy', 'INPUT: …'), (None, 'INPUT: …')]`,
`events: [StreamEvent(kind='end', text='FRESH ANSWER (amnesia)')]`, `pointer after: sid-fresh`.

- [ ] **Step 2: Add the subtype set and the constructor knob**

```python
# A CLI error result whose subtype names a TURN problem, not a session one. A
# turn cap is the brain running out of steps — the session behind it is healthy
# and MUST NOT be thrown away (the 2026-07-31 amnesia: the engine re-asked with
# the bare INPUT and the manager was told «Фото до меня не дошло»). Deliberately
# conservative: `error_during_execution` can be a corrupt-resume crash and stays
# in the retry class.
TURN_ERROR_SUBTYPES: Final[frozenset[str]] = frozenset({"error_max_turns"})

type ResumeFallback = Literal["retry_bare", "fail_and_clear"]
```
  ctor: `resume_fallback: ResumeFallback = "retry_bare"` → `self._resume_fallback`, plus
  `"_resume_fallback"` in `__slots__`.

- [ ] **Step 3: Branch on the subtype in the result handler**

```python
                                    case ResultMessage() as result:
                                        if result.is_error:
                                            err = (
                                                result.result
                                                or result.subtype
                                                or "Unknown error"
                                            )
                                            subtype = result.subtype
                                            if subtype in TURN_ERROR_SUBTYPES:
                                                # A healthy session that ran out
                                                # of turns: no retry, no pointer
                                                # write — the manager's next
                                                # message resumes THIS session
                                                # with its full memory.
                                                logger.warning(
                                                    "claude_turn_limit",
                                                    tid=telegram_id,
                                                    sid=attempt_resume,
                                                    subtype=subtype,
                                                    max_turns=self._max_turns,
                                                )
                                                _capture_error_turn(
                                                    handle,
                                                    automint=automint,
                                                    error=err,
                                                )
                                                yield StreamEvent(
                                                    kind="error", text=err
                                                )
                                                return
                                            if attempt_resume is not None:
                                                retry_fresh_error = err
                                                break
                                            logger.warning(
                                                "claude_process_stream_error",
                                                tid=telegram_id,
                                                error=err,
                                                subtype=subtype,
                                                api_error_status=result.api_error_status,
                                            )
```
  (the `subtype=` field on `claude_process_stream_error` is the STRONG half of grill G2:
  an upstream rename becomes visible in prod logs immediately.)

- [ ] **Step 4: Implement the resume policy**

Replace the `if retry_fresh_error is not None:` block:

```python
                    if retry_fresh_error is not None:
                        logger.warning(
                            "claude_session_resume_failed",
                            tid=telegram_id,
                            sid=attempt_resume,
                            error=retry_fresh_error,
                        )
                        if self._resume_fallback == "fail_and_clear":
                            # The dead session's pointer + mirror are useless;
                            # dropping them makes the NEXT message rebuild a full
                            # preamble instead of asking a bare question of a
                            # brain with no memory (vision-speed §4.10).
                            if self._store is not None:
                                await self._store.clear(telegram_id)
                            logger.warning(
                                "claude_session_lost",
                                tid=telegram_id,
                                sid=attempt_resume,
                            )
                            _capture_error_turn(
                                handle, automint=automint, error=retry_fresh_error
                            )
                            yield StreamEvent(kind="error", text=retry_fresh_error)
                            return
                        attempt_resume = None
                        continue
```

- [ ] **Step 5: Carry the two knobs on `SurfaceConfig`**

```python
    # The CLI turn cap for this surface. None drops the cap entirely (the QA
    # assistant's Skills flow). A rich producer compose turn is read_file +
    # search_identity + record_identity_answer + link_by_passport +
    # set_switch_program + send_to_lab + the reply — about 8 assistant turns.
    max_turns: int | None = 3
    # What to do when a RESUMED attempt truly failed. "retry_bare" (the status
    # quo) silently re-asks the same question on a fresh session — fine for a
    # one-shot surface, amnesia for a stateful dialog. "fail_and_clear" drops
    # the dead session and shows the surface's banner instead.
    resume_fallback: ResumeFallback = "retry_bare"
```
  and in `build_normalizer_config`:

```python
    return SurfaceConfig(
        surface=surface,
        …,
        # vision-speed §4.10: only the ANALYSES dialog raises its ceiling and
        # refuses the bare-retry — TREATMENT is a short one-shot flow and keeps
        # the defaults.
        max_turns=10 if surface is Surface.MANAGER_ANALYSES else 3,
        resume_fallback=(
            "fail_and_clear" if surface is Surface.MANAGER_ANALYSES else "retry_bare"
        ),
    )
```

- [ ] **Step 6: Forward them from the provider**

`apps/potential/providers/normalizer.py`, in the `NormalizerProcessManager(...)`
construction:

```python
            max_turns=cfg.max_turns,
            resume_fallback=cfg.resume_fallback,
```
  (add the same two lines to `TreatmentNormalizerProcessManager` — the builder gives it the
  defaults, so behaviour is unchanged, and a future flip is one config edit.)

- [ ] **Step 7: Write the SDK-literal drift test** — NEW
  `tests/libs/llm/engine/test_sdk_error_subtypes.py`:

```python
"""Grill G2 canary: our turn-limit branch keys on a CLI subtype STRING. The SDK
sources still name it; if an upgrade renames it this goes red early. Honest
limit: the string is emitted by the CLI, not by the Python SDK, so this only
proves the SDK still documents it — the real backstop is that every error
result logs its `subtype`, so a rename is visible in prod on its first hit."""

from __future__ import annotations

from pathlib import Path

import pytest

from libs.llm.engine.claude_process_manager import TURN_ERROR_SUBTYPES


def _sdk_root() -> Path:
    import claude_agent_sdk

    assert claude_agent_sdk.__file__ is not None
    return Path(claude_agent_sdk.__file__).parent


def test_the_sdk_still_names_every_turn_error_subtype() -> None:
    root = _sdk_root()
    if not root.exists():  # pragma: no cover — wheel-only install
        pytest.skip("claude_agent_sdk sources unavailable")
    corpus = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore") for p in root.rglob("*.py")
    )
    for subtype in TURN_ERROR_SUBTYPES:
        assert subtype in corpus, (
            f"the SDK no longer names {subtype!r} — re-read the CLI's error "
            "subtypes before trusting the turn-limit branch"
        )
```

- [ ] **Step 8: Pin the surface config**

`tests/libs/llm/engine/test_normalizer_surface.py`:

```python
def test_the_analyses_surface_gets_room_and_refuses_the_bare_retry() -> None:
    cfg = build_normalizer_config(
        surface=Surface.MANAGER_ANALYSES, brain_dir="/b", claude_pool=DEFAULT_POOL
    )
    assert cfg.max_turns == 10
    assert cfg.resume_fallback == "fail_and_clear"


def test_the_treatment_surface_keeps_the_defaults() -> None:
    cfg = build_normalizer_config(
        surface=Surface.TREATMENT, brain_dir="/b", claude_pool=DEFAULT_POOL
    )
    assert cfg.max_turns == 3
    assert cfg.resume_fallback == "retry_bare"
```
  and in `tests/apps/potential/providers/test_normalizer_provider.py` (or the brain test,
  wherever the resolved manager is asserted):

```python
    assert mgr._max_turns == 10
    assert mgr._resume_fallback == "fail_and_clear"
```

- [ ] **Step 9: Run the engine suite**

Run: `pytest tests/libs/llm tests/apps/potential/providers -q` → PASS.

- [ ] **Step 10: Commit**

```bash
git add libs/llm/engine apps/potential/providers/normalizer.py tests/libs/llm \
        tests/apps/potential/providers
git commit -m "fix(vision-speed): T11 a burnt turn budget no longer erases the session"
```

**Definition of Done:** the live amnesia probe now yields ONE `query()` call, an `error`
event and an UNCHANGED pointer; `error_during_execution` on a resumed attempt still retries
fresh on the default policy and fails-and-clears on the producer surface; the producer runs
with `--max-turns 10`; the vision manager's `max_turns=3` is untouched
(`grep -n "max_turns" libs/providers/vision.py` → no hit; it takes the class default).

**Risk / rollback:** `fail_and_clear` can fire on a transient CLI crash mid-resume, costing
the next turn a full preamble rebuild (grill G10 — ACCEPTED: a slower-but-correct turn beats
a fast confabulation, and every occurrence logs `claude_session_lost`). Rollback = revert;
the engine returns to the single silent retry.

---

### Task 12: the session pointer, not an FSM flag, decides the preamble

**Files:**
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py:190,461,482`
- Test: `tests/…/track_b/test_producer_dialog.py:330` + new regression

**Interfaces:**
- Consumes: `NormalizerProcessManager.session_store` (existing property) and T11's rule that
  a FAILED turn never writes the pointer.
- Produces: nothing new; `first_turn_done` disappears from the producer's FSM data.

- [ ] **Step 1: Write the failing regression**

```python
async def test_a_failed_first_turn_still_gets_the_full_preamble_next_message(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    # The second live confabulation (2026-07-31): the first turn errored, the
    # write-ahead flag was ALREADY True, and the manager's next message went out
    # as a bare INPUT — so the brain answered «списка не вижу» about labs it had
    # never been shown.
    await _seed_entry(state, AsyncMock())
    mocks.process_manager.session_store.get_pointer = AsyncMock(return_value=None)
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        with patch(f"{_MODULE}.feed_input", AsyncMock()) as feed:
            await handler(
                _msg(text="привет"),
                state=state,
                trainee=_manager_row(),
                dishka_container=req,
            )
            first = feed.await_args.kwargs["prompt"]
            # the turn FAILED — no pointer was written
            await handler(
                _msg(text="а список лабораторий?"),
                state=state,
                trainee=_manager_row(),
                dishka_container=req,
            )
            second = feed.await_args.kwargs["prompt"]
    for block in ("ROLE:", "HISTORY:", "STATE:", "LABS:"):
        assert block in first, block
        assert block in second, block


async def test_a_successful_turn_makes_the_next_message_bare(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    await _seed_entry(state, AsyncMock())
    mocks.process_manager.session_store.get_pointer = AsyncMock(return_value="sid-1")
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        with patch(f"{_MODULE}.feed_input", AsyncMock()) as feed:
            await handler(
                _msg(text="лучше в четверг"),
                state=state,
                trainee=_manager_row(),
                dishka_container=req,
            )
    assert feed.await_args.kwargs["prompt"] == "INPUT: лучше в четверг"
```

Run: `pytest tests/…/track_b/test_producer_dialog.py -q -k preamble`
Expected: FAIL — the second prompt is `INPUT: а список лабораторий?` (the flag was written
ahead of the turn).

- [ ] **Step 2: Replace the flag with the pointer oracle**

Delete `"first_turn_done": False,` from `enter_producer_dialog`'s `set_data`, and in
`on_dialog_input`:

```python
        # vision-speed §4.10: the SESSION POINTER is the oracle, not a
        # write-ahead FSM flag. The pointer exists iff SOME turn of this dialog
        # SUCCEEDED (`set_pointer` fires only on success; entry's
        # `leave_claude_surface` clears it), so every failure path — a first-turn
        # error, a turn-limit banner, a lost session — converges on «no session
        # ⇒ full preamble next message». That is what kills the bare-INPUT
        # confabulations at the root.
        store = process_manager.session_store
        has_session = store is not None and await store.get_pointer(tid) is not None
        if not has_session:
            …the existing first-turn block, WITHOUT `state.update_data(first_turn_done=True)`…
        else:
            prompt = f"INPUT: {input_text}"
```

- [ ] **Step 3: Repoint the existing second-turn test** (line 330):

```python
    mocks.process_manager.session_store.get_pointer = AsyncMock(return_value="sid-1")
```
  (replacing `await state.update_data(first_turn_done=True)`), and make sure the `_Mocks`
  process-manager double exposes a `session_store` whose `get_pointer` defaults to
  `AsyncMock(return_value=None)`.

- [ ] **Step 4: Prove the flag is gone**

```python
def test_the_producer_no_longer_writes_a_first_turn_flag() -> None:
    src = Path(
        "apps/potential/features/potential_pipeline/handlers/track_b/"
        "producer_dialog.py"
    ).read_text(encoding="utf-8")
    assert "first_turn_done" not in src
```

- [ ] **Step 5: Run the suite**

Run: `pytest tests/apps/potential -q` → PASS. The doctor/lab runners keep their own
`first_turn_done` (out of scope) — `pytest tests/apps/doctor tests/apps/lab -q` must stay
green untouched.

- [ ] **Step 6: Commit**

```bash
git add apps/potential tests/apps/potential
git commit -m "fix(vision-speed): T12 the session pointer decides the preamble, not a flag"
```

**Definition of Done:** `grep -n "first_turn_done"
apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py` returns
nothing; a first turn that errored is followed by a FULL HISTORY/STATE/LABS/CALENDAR prompt;
a successful turn is followed by a bare `INPUT:`.

**Risk / rollback:** a Redis blip at `get_pointer` raises into the handler — caught by
`feed_input`'s outer net, which shows the bilingual fallback and pages (grill G3 — ACCEPTED:
Redis-down ≈ bot-down). Rollback = revert.

---

### Task 13: knowledge sync — specs, cards, registries, case bank

**Files:**
- Modify: `docs/system/libs/vision/vision-capture.md` (route flip · the perception layer ·
  prefetch + its events · `temperature=0` · the expiry flow)
- Modify: `docs/system/libs/llm/mcp/tools/read-file-service.md` (claim path · fixed passport
  keys · the silent MRZ block)
- Modify: `docs/system/libs/llm/engine/surfaces.md` (`SurfaceConfig.max_turns` /
  `resume_fallback` · the producer's values · the shrunk common bundle)
- Modify: `docs/system/apps/potential/producer-dialog.md` (video · prefetch · the pointer
  oracle · the stale note · expiry · albums)
- Modify: `docs/system/apps/potential/logging-events.md` (the new events)
- Modify: `.claude/skills/dry/cards-libs.md` (new `libs.vision.prefetch` card; a line on the
  perception constants in the `libs.vision.prompt` card)
- Modify: `.claude/skills/dry/cards-libs-telegram.md` (new `libs.telegram.download` card)
- Modify: `docs/development/conveyor-5-brain-case-bank.md` (C37's enabling CODE change is
  shipped)
- Modify: `docs/development/backlog.md` (close the `### dry` download row)
- Test: NEW `tests/apps/potential/test_logging_events.py`

- [ ] **Step 1: Write the logging drift-lock first** (discharges `logging.md` §13 for the
  producer surface) — NEW `tests/apps/potential/test_logging_events.py`:

```python
"""Drift-locks for the producer flow: every flow emits both *_started AND
*_completed, and every event this phase added is documented (logging.md §13).
Scope note: the potential project's OTHER flows still owe their own enumeration
— this file covers the surface vision-speed owns."""

from __future__ import annotations

from pathlib import Path

import pytest

_TOOLS = Path("apps/potential/mcp_producer_tools.py")
_DIALOG = Path(
    "apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py"
)
_PREFETCH = Path("libs/vision/prefetch.py")
_DOC = Path("docs/system/apps/potential/logging-events.md")


@pytest.mark.parametrize(
    "flow",
    [
        "producer_tool_send_to_lab",
        "producer_tool_link_by_passport",
        "producer_tool_set_switch_program",
        "producer_tool_reschedule_send",
        "producer_tool_close_send",
        "producer_tool_search_identity",
        "producer_tool_record_identity_answer",
    ],
)
def test_every_producer_tool_flow_has_start_and_complete(flow: str) -> None:
    src = _TOOLS.read_text(encoding="utf-8")
    assert f"{flow}_started" in src, flow
    assert f"{flow}_completed" in src, flow


def test_the_press_flow_has_start_and_complete() -> None:
    src = _DIALOG.read_text(encoding="utf-8")
    assert "producer_press_started" in src
    assert "producer_press_completed" in src


def test_the_prefetch_flow_has_start_and_complete() -> None:
    src = _PREFETCH.read_text(encoding="utf-8")
    assert "vision_prefetch_started" in src
    assert "vision_prefetch_completed" in src


@pytest.mark.parametrize(
    "event",
    [
        "vision_prefetch_started",
        "vision_prefetch_completed",
        "vision_prefetch_claim_hit",
        "vision_prefetch_claim_miss",
        "vision_prefetch_crashed",
        "claude_turn_limit",
        "claude_session_lost",
        "producer_link_expiry_unparsed",
        "read_file_perception_prompt",
    ],
)
def test_every_new_event_is_documented(event: str) -> None:
    assert event in _DOC.read_text(encoding="utf-8"), event
```

Run: `pytest tests/apps/potential/test_logging_events.py -q`
Expected: FAIL on the documentation parametrize (9 undocumented events).

- [ ] **Step 2: Document the events** in
  `docs/system/apps/potential/logging-events.md` — add a `## Vision prefetch (vision-speed)`
  table and extend the Normalizer table:

```markdown
## Vision prefetch (vision-speed §4.6)

| Event | Level | Emitted by | Keys |
|---|---|---|---|
| `vision_prefetch_started` | INFO | `libs.vision.prefetch` | `file_id`, `mime`, `contact_id` — the eye started reading at CAPTURE time, in parallel with the brain turn |
| `vision_prefetch_completed` | INFO | `libs.vision.prefetch` | `file_id`, `doc_type`, `parse_ok`, `elapsed_ms` — the read finished (this is the timing to watch for semaphore queueing) |
| `vision_prefetch_claim_hit` | INFO | `libs.vision.prefetch` | `file_id`, `doc_type` — `read_file` got a read that was already running/done |
| `vision_prefetch_claim_miss` | INFO | `libs.vision.prefetch` | `file_id`, `crashed` (bool, absent when simply unknown) — the tool falls back to a live read |
| `vision_prefetch_crashed` | ERROR | `libs.vision.prefetch` | `file_id` + traceback — a speculative read died; invisible to the manager, so it PAGES |
| `read_file_perception_prompt` | INFO | `libs.llm.mcp.tools.read_file` | `telegram_id`, `file_kind`, `model_prompt` — the manager surface reads with the CODE contract; the model's own prompt is captured, not used |
```
  and, in the Normalizer table:

```markdown
| `claude_turn_limit` | WARNING | `libs.llm.engine.claude_process_manager` | `tid`, `sid`, `subtype`, `max_turns` — the brain ran out of turns; the SESSION is healthy and is kept, the surface shows its banner |
| `claude_session_lost` | WARNING | `libs.llm.engine.claude_process_manager` | `tid`, `sid` — a TRUE resume failure on a `fail_and_clear` surface: the dead pointer+mirror are dropped so the next message rebuilds a full preamble |
| `producer_link_expiry_unparsed` | WARNING | `potential.mcp_producer_tools` | `manager_id`, `contact_id`, `raw` — the eye returned an expiry the parser could not read; saved as NULL, never refused |
```

- [ ] **Step 3: Sync the four system specs** — read each in full, then update via the
  `harden-skill` templates:
  - `docs/system/libs/vision/vision-capture.md` — via `spec-template.md`: the route table's
    two flipped rules, the PERCEPTION layer (per-type contract, `temperature=0`, the fixed
    passport keys and their 3-consumer drift-lock), the prefetch seam (start at capture,
    claim in `read_file`, process-local by design, TTL/cap), and the expiry field's journey.
  - `docs/system/libs/llm/mcp/tools/read-file-service.md` — via `spec-template.md`: the
    claim-then-read path, the surface split (perception on MANAGER_ANALYSES, caller prompt
    elsewhere), and the now-silent `mrz_checks` block (`{"present": false}` because the
    prompt never asks for a strip).
  - `docs/system/libs/llm/engine/surfaces.md` — via `spec-template.md`: the two new
    `SurfaceConfig` fields, the producer's `max_turns=10` / `fail_and_clear`, and the shrunk
    analyses common bundle (line 65 currently names `passport-authenticity.md`).
  - `docs/system/apps/potential/producer-dialog.md` — via `spec-template.md`: video input,
    the capture-time prefetch, the pointer-oracle preamble, the stale note, expiry as a
    warning, and the multi-photo confrontation album (line 34 currently names
    `passport-authenticity.md`).
  Run each template's own self-review gate before saving.

- [ ] **Step 4: Write the two dry cards**

`.claude/skills/dry/cards-libs.md` — add `libs.vision.prefetch` to `## Contents` and the card
(Use when · Extension points · NOT for · Example), plus one line in the
`libs.vision.prompt` card naming `PERCEPTION_PROMPT_IMAGE` / `…_VIDEO` /
`perception_prompt_for` / `PASSPORT_FIELDS` as its new extension surface. Re-stamp both
`**Card scope:** … · verified <sha>` lines.

`.claude/skills/dry/cards-libs-telegram.md` — add `libs.telegram.download` to `## Contents`
and the card, whose **NOT for** field records the lab-intake tripwire verbatim ("its
`_download` branches on the local Bot API server — absorbing it would put a per-consumer
branch inside the shared helper").

Both shards must stay ≤250 lines (`tests/test_skill_size_drift.py`) — check with `wc -l`.

- [ ] **Step 5: Close the backlog rows and the case bank**

- `docs/development/backlog.md` `### dry` section — DELETE the download row (its work
  shipped in T7); leave the other two rows untouched.
- `docs/development/conveyor-5-brain-case-bank.md` — on C37, mark the enabling CODE change
  shipped: the `[[PHOTO:]]` marker now carries N ids and the dialog posts them as one album
  (T10), so principle 3 is executable.

- [ ] **Step 6: Run the whole suite**

Run: `pytest tests/`
Expected: PASS — the full suite, ~30 s. Then `/lint` (ruff + mypy on the changed files) and
fix every finding.

- [ ] **Step 7: Commit**

```bash
git add docs .claude/skills/dry tests/apps/potential/test_logging_events.py
git commit -m "docs(vision-speed): T13 sync specs, cards, event registry and the case bank"
```

**Definition of Done:** every behavioural change of T1–T12 is described in the matching
system spec; the two new components have dry cards; every new log event has a registry row
and a drift-lock; the `### dry` download row is gone; `pytest tests/` and `/lint` are green.

**Risk / rollback:** documentation only — no runtime risk. Rollback = revert.

---

## Spec-coverage map (design → task)

| Design item | Task(s) |
|---|---|
| §3 №1 route flip | T1 |
| §3 №2 perception contract · `temperature=0` · fixed passport keys · vocabulary + 3-consumer drift-locks | T2 |
| §3 №3 anti-fraud removal (brain deltas · bundle · THINK_HARD) | T6 (+ the tool description in T3, Clarify C4) |
| §3 №4 `expiry_date` column · STATE line · link arg | T3 |
| §3 №5 stale-read guard → stage-time note | T4 |
| §3 №6 vision prefetch at capture, claimed by `read_file` | T9 |
| §3 №7 video into the dialog + shared download helper | T7 (helper) · T8 (video) |
| §3 №8 `[[PHOTO:]]` multi-id albums | T10 |
| §3 №9 stage-aware Seatbelt 2 (+ staged-dob program gate) | T5 |
| §3 №10 engine: turn-limit ≠ resume failure · `fail_and_clear` · pointer oracle · `max_turns` 3→10 | T11 (engine + config) · T12 (pointer oracle) |
| §3 №11 tool wording → stage-on-compose | T3 step 9 (§On-✅ verified consistent at Design — no brain edit) |
| §3 №12 knowledge sync | T13 |
| Owner ruling «убирай» (2026-07-31, post-Plan): the C36 clause leaves `CLAUDE.md` Voice rule 5 too | T6 step 2b (+ its guard in step 1) |
| §5 G1 passport-key drift | T2 step 1 |
| §5 G2 SDK subtype rename | T11 steps 3 + 7 |
| §5 G4 the stale warning goes unvoiced | T4 (code-guaranteed note) |
| §5 G6 staged-dob parse divergence | T5 step 1 (the over-age staged-dob test) |
| §5 G3/G5/G7/G8/G9/G10 (ACCEPTs) | recorded in the Risk line of T12 / T10 / T8 (+ Clarify C3) / T2 / T9 / T11 |
| Success criterion "photo turn ~26 s → ~12–15 s (measured)" | T9's DoD is structural; the MEASUREMENT is a Post-work/live-acceptance step — see the owner report |

No orphan design item; no orphan task.

---

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design decision §3 №1–12 maps to a task in the coverage map
  above; terminology matches the code (`STAGE POINT`, `PRESS_PRECEDENCE`, `SurfaceConfig`,
  `DocumentFacts`, `FsmStagingStore`) and the design's own words.
- [x] COMPLETENESS: PASS — coverage map has no orphans in either direction; each task names
  its failure paths (prefetch crash, unparseable expiry, staged-link absent, turn-limit,
  download blip, non-whitelisted photo id) and a test for each.
- [x] GRANULARITY: PASS — 13 tasks, each with its own RED→GREEN→commit cycle and an
  independently rejectable deliverable; no step spans two files' logic; no placeholder text
  (scanned for TBD / "handle errors" / "similar to Task N").
- [x] DEPENDENCY: PASS — the graph is topological: T7→T8→T9 (helper→video→prefetch),
  T3→T4→T5 (same file, ordered), T11→T12 (policy→oracle), T2 before T9 (prompt selector),
  T13 last. T10 is the only `[P]`; it shares no file with any other task.
- [x] TESTABILITY: PASS — every task states the exact test file, the run command and the
  expected output, including the expected FAILURE text.
- [x] FRESH-EXECUTOR: PASS — the briefing names the four architectural seams, every path is
  absolute-from-repo-root, every constant is copied verbatim, and each snippet is complete
  enough to paste.
- [x] SAFETY: PASS — the one irreversible step (deleting `passport-authenticity.md`) is
  git-tracked and revertible; the migration is additive and nullable; every task's Risk line
  names its rollback. No data job, no deploy, no push.
- [x] RELOCATIONS: PASS — one deletion (`ai/common/rules/passport-authenticity.md`) grepped
  repo-wide: `providers/normalizer.py:69` (T6 step 7), `test_normalizer_brain.py:122,134`
  (T6 step 1), `8-producer.md:52` (T6 step 4), `surfaces.md:65` + `producer-dialog.md:34`
  (T13 step 3), and the 2026-07-06 design doc (historical archive text — left alone). One
  rename (`send_passport_stale` → `passport_stale_note`) has exactly one call site
  (`mcp_producer_tools.py:548`) + its tests. One alias unification (`FileKind`) has two
  importers, both listed in T7 step 7.
- [x] OBSERVABILITY: PASS — 9 new events, each with level, emitter and keys, each documented
  and drift-locked (T13 step 1); the prefetch pair carries `elapsed_ms` so the latency claim
  is measurable on prod; every error result now logs its `subtype`.
- [x] ERROR-SURFACING: PASS — `vision_prefetch_crashed` is ERROR (pages the topic);
  `claude_turn_limit` / `claude_session_lost` are WARNING but the manager always sees the
  surface's bilingual banner via `classify_error(...).banner_or(...)`; the unparseable
  expiry warns and never reaches the manager (it is not her problem); no new silent path.
- [x] GROUND-TRUTH: PASS — the External-API ledger is filled for `claude-agent-sdk` 0.2.95
  (version, `ResultMessage` fields, the subtype literal + its honest limit, `max_turns` →
  CLI flag, no native retry to reuse), `google-genai` 2.10.0 (`temperature`, native retry not
  to be stacked), aiogram (`get_file`/`download`/`send_media_group`, and the proof that
  `bot.download` is outside the session retry) and stamina — each proven against the
  INSTALLED package, not from memory. Internal facts a task depends on carry file:line
  (routes at `route.py:81-86`, staging at `mcp_producer_tools.py:306`, the pointer write at
  `claude_process_manager.py:612-622`, the content filter's private-chat gate at
  `content_filter.py:88`, migration count at `test_migrate_fresh_db.py:77`). No deferral.
- [x] CROSS-REFS: PASS — grepped the finished document for `Task N` / `T<N>` / `C<N>` / `§`
  pointers after the final numbering; every reference resolves (T2→T3 xfail hand-off,
  T7→T8 helper, T2→T9 selector, T11→T12 pointer rule, Clarify C1–C14 all cited where used).
- [x] RED-FIXTURES: PASS — every non-trivial "this will fail" claim was RUN against the live
  code at Plan time: route → `claude known_passport` / `claude manager_surface`;
  `passport_date_checks` with the fixed keys → `age=None`; `split_photo_line("…a1, b2, c3")`
  → `('body', 'a1, b2, c3')`; and the engine amnesia probe → two `query()` calls, a fresh
  answer and an OVERWRITTEN pointer. The remaining fixtures are new-module ImportErrors
  (T7, T9) or exercise a branch that provably does not exist yet (T5's staged-link path is
  `row is None → refuse` at `mcp_producer_tools.py:533-534`).
- [x] PATH-PIN: PASS — every cited path was `ls`/`grep`-verified. Two design paths were
  WRONG and are corrected here: the migration number (Clarify C1) and
  `passport_photo_source.py`'s home (Clarify C2). Files created by a task are marked
  "Create:" in that task's Files block.
- [x] BLAST-GREP: PASS — (a) the one new DI key (`VisionPrefetchService`) is provided by the
  already-registered `VisionProvider`, so no `make_async_container` call site changes;
  container test fixtures that build `VisionProvider` resolve it automatically, and the
  producer-dialog test provider gains its own stub (T9 step 8). (b) hardcoded inventories:
  `test_migrate_fresh_db.py:77` `applied == 54` → 55 (T3 step 2); the brain-bundle EQUALITY
  list in `test_normalizer_brain.py:129-142` (T6 step 1). (c) apply order: migration 011 adds
  a column to a table in its OWN namespace (`conduit`) — no cross-namespace FK. (d)
  ratchets: no NEW `# noqa` is introduced (the touched functions already carry theirs;
  `_run_send_to_lab` keeps `C901, PLR0912`, `on_dialog_input` keeps `PLR0915`) and no new
  `container.get` in business code (the prefetch claim uses the existing
  `ctx.container.get` seam inside an MCP tool, the same line class `read_file` already has).
  (e) boundary guards: `tests/libs/llm/mcp/test_no_project_import.py` (registry imports only
  libs — the `StagingStore` widening adds no import), `test_brain_corpus_integrity.py` (T6
  step 9), `tests/libs/telegram/test_file_send_guard.py` (T10 sends album media, not a
  single stored id through a hardcoded method — verify it stays green),
  `tests/libs/middleware/test_content_filter_drift.py` (walks `waiting_*` states only —
  `BrainDialogSG` is outside its scope, confirmed by reading its `EXPECTED_WAITING_STATE_COUNT`
  docstring), and `tests/tooling/dry/test_dry_skill.py` (card-shard shape, T13 step 4).
- [x] REUSE-CATALOG: PASS — the ledger above names the 11 card shards read in full, the
  symbol-shard greps, the re-run probe with its output, what is reused, what is new and WHY,
  and the one deliberate non-merge with its tripwire reason.
</content>
</invoke>
