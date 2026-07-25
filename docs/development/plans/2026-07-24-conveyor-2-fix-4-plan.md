# conveyor-2-fix-4 — doctor delivery & cards — Plan

**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` §4.0 (standards)
· §4.4 (fix-4 detail) · §4.6 (reconciliation) · §4.7 (Plan-stage riders R1–R3).
**Ledger (full text, read-first for every item below):**
`others/acceptance/conveyor-2/conveyor-2-fix.md` §§F2-08, F2-11, F2-55, F2-55-доп-2,
F2-56, F2-57, F2-58, F2-59, F2-60, F2-62, F2-64, F2-65 (read-only, fix-5), F2-67, F2-68
(case-2 only), F2-69.
**Hand-off:** `docs/development/handoff/conveyor-2-fix-4.md`.

## 1. Context briefing

### 1.0 What this phase is (design §4.4, 12 ledger items)

fix-4 is the doctor half of the conveyor-2 acceptance fix: delivery composition,
card layout, verdict vocabulary/rendering, and cross-doc validation. It builds
directly on fix-3's shipped mechanisms (lazy topics, `board_card.py` layout core,
watchman pattern) and fix-1's rails (idempotent posting, transient retry,
`md_to_telegram_html` boundary, `media_albums` caption-last).

Items (ledger ids): F2-11 (dispatch/ask date persistence) · F2-64 (anketa as a
numbered file + round-kind mislabel) · F2-55-доп-2 (full delivery format) ·
F2-56 (delivery-side video gate) · F2-57 (name style sweep) · F2-58
(auto-crosscheck) · F2-59 (verdict never pinned + composed-text render) · F2-60
(card layout + redraw-loses-verdict bug) · F2-62 (twin-card sync) · F2-67
(verdict vocabulary — `preliminary_approved`) · F2-68 case-2 only (topic-title
glyph grammar, message order, verdict not pinned) · F2-08 (plan hints grouped by
type, attribution dropped).

**Out of scope (design §7 + hand-off "OUT of scope"):** every brain-TEXT change
(Conveyor-5 polygon only — this plan writes the case-bank text, Execute never
touches `ai/**`); F2-68 cases 1/3/4 and the question-accordion mechanism
(fix-5); F2-65 card-machine (fix-5); the pre-existing repo-wide ruff/format
debt; DM surfaces (F2-37, fix-5).

### 1.1 Architecture recap (verified by reading, not memory)

- `apps/doctor/` is a layered feature package (handlers → services → repos,
  Dishka DI) mirroring `apps/lab/`. Source of truth read in full this session:
  `apps/doctor/models/{snapshot,enums,case}.py`, `apps/doctor/services/
  {board_service,delivery,verdict_context,expected_line}.py`,
  `apps/doctor/features/board/{render,templates,card_ops}.py`,
  `apps/doctor/mcp_tools.py`, `apps/doctor/adapters/doctor_link.py`,
  `apps/doctor/repositories/case_repo.py`, `libs/doctor_link/__init__.py`,
  `libs/telegram/board_card.py`, `apps/lab/adapters/collected_set.py`,
  `apps/potential/services/track_state/verdict_plan.py`, `apps/potential/
  features/potential_pipeline/render/{verdict_plan_hint,track_b_doctor_1st_line,
  track_b_doctor_2nd_line}.py`, `apps/potential/services/track_state/
  compute_doctor_1st.py`, `apps/potential/models/doctor_1st_state.py`,
  `apps/potential/adapters/doctor_sink.py`, `apps/potential/services/
  doctor_dispatch.py` (`_round_kind_for_send`), `tests/apps/doctor/
  test_brain_contract.py`, `tests/apps/doctor/test_facts_kind_vocabulary_drift.py`,
  `tests/apps/doctor/services/{test_commit_verdict_surface,
  test_delivery_composer}.py`.
- **`DoctorCaseSnapshot`** (`apps/doctor/models/snapshot.py:85-123`) is the
  jsonb source of truth for one case's delivery history — `CaseRound` per
  round (`:33-50`), `CaseHeader` once (`:53-70`). All fields are additive
  Pydantic with defaults — a new field never needs a migration
  (database.md §20; confirmed live: `tests/libs/test_migrate_fresh_db.py:77`
  pins `applied == 48`, unaffected by any task in this plan — NONE of the 12
  items touch SQL schema).
- **`DoctorBoardService`** (`apps/doctor/services/board_service.py`, 1510
  lines) owns every card/topic render and the ONE post choke point
  (`post_to_topic` → `_post_items` → `_post_album`/`_post_single`,
  `:1163-1313`). `board_caption` (`render.py:74-81`) and `_question_caption`
  (`board_service.py:200-208`) both call `business_today()` FRESH on every
  render — this is the F2-11 bug (a rebuilt card shows the sweep day, not the
  true dispatch/ask day).
- **`compose_delivery`** (`apps/doctor/services/delivery.py:176-216`) is the
  pure composer; `DoctorDeliveryService` (`:219-368`) is the sender with the
  D6 video/F2-18 photo re-upload rules already shipped (fix-1).
- **`libs.telegram.board_card`** (dry card `libs.telegram.board_card`) already
  ships `bold_card_header`/`compose_card_body` (`:91-104`) — its own docstring
  says "doctor wires it fix-4"; lab already wires it (fix-3,
  `general-board.md` §"Card states + transitions"). Doctor's `render.py` does
  NOT use it yet (`board_caption`/`card_keyboard` build captions ad hoc) — F2-60
  is exactly this wiring + the redraw-loses-verdict fix (`_repaint_decided`
  already rebuilds the FULL caption from state — verified at
  `board_service.py:1103-1161` — so the "any repaint composes the FULL caption"
  invariant already holds structurally; the bug the ledger saw was
  `toggle_list`, which — verified at `:1432-1496` — ALSO already rebuilds from
  `header`/`business_today()` and does NOT drop a verdict tail... **but it
  never APPENDS one either**: `toggle_list`'s `caption` is built from
  `board_caption(...)` alone, with no `tail`/`verdict_tail(...)` suffix at
  all — so a 📋 toggle press on a DECIDED card silently drops the verdict tail
  from the caption. This is the exact live bug (ledger item 6, "🟢 Подходит"
  disappearing on toggle). Task 2 below fixes it.
- **`DoctorVerdictKind`** (`libs/doctor_link/__init__.py:28-33`) is a 3-member
  StrEnum (`approved`/`cure_first`/`rejected`) threaded through
  `mcp_tools.py` (`_KINDS`, `_RESPONSE_SCHEMA`, `_check_substance`,
  `_plan_refusal`), `render.py` (`verdict_tail`/`verdict_glyphs`, BOTH
  `assert_never`-exhaustive matches — a new member fails mypy until every
  branch is updated, which is the intended safety net), `DoctorVerdictRecord.
  __post_init__` (`libs/doctor_link/__init__.py:195-211`), and the manager-side
  fold `compute_doctor_1st.py::_apply_doctor_verdict` (`:104-133`) whose guard
  `kind_val not in ("approved", "cure_first", "rejected")` (line 110, mirrored
  in `compute_doctor_2nd.py`) is the EXACT mechanism `doctor_1st_unknown_verdict_ignored`
  fires through (ERROR — a girl's blue wait never closes) — the new kind MUST
  join this tuple in the SAME task as the enum member, or the very first live
  `preliminary_approved` verdict pages the error topic and never closes.
- **`composed_ru`/`composed_uz`** (fix-1 F2-59) are ALREADY threaded end to
  end: `mcp_tools.py::_composed_summary` (`:348-373`) → `DoctorVerdictRecord`
  (`libs/doctor_link/__init__.py:192-193`) → `doctor_sink.py::doctor_verdict`
  payload (`:94-97`, additive keys) → the `doctor_verdict` candidate event.
  Verified by repo-wide grep (`composed_ru`/`composed_uz`, 2026-07-25): the
  payload keys are written but NEVER READ by any fold or render file — F2-59's
  entire remaining fix-4 duty is the READ + RENDER half (`Doctor1stState`/
  `Doctor2ndState` need new fields; `track_b_doctor_{1st,2nd}_line.py` need to
  render them for the bare-approved AND the new preliminary case) plus
  removing the verdict-record PIN (`board_service.py::commit_verdict_surface`
  lines 916-928 call `pin_chat_message` — F2-59/F2-68 both say "never
  pinned").
- **Anketa file numbering** (F2-64 item 1): verified by reading
  `compose_delivery` (`delivery.py:205-212`) + `DoctorDeliveryService.deliver`
  (`:234-246`) + `record_round` (`board_service.py:1327-1400`) — anketa items
  ALREADY flow through the same `PostedFile`/`record_round` path as every
  other file and DO get a `file_no` **on a genuine primary round**. The guard
  `if anketa_items and round_kind != "secondary"` (`delivery.py:206`) is what
  skipped them on the ledger's live case — because `_round_kind_for_send`
  (`apps/potential/services/doctor_dispatch.py:574-586`) mis-labeled round 1
  as `"secondary"` (a stale/duplicate `sent_to_lab.is_retake` read). fix-1's
  idempotent-posting layer (F2-27, already shipped — `board_service.py`
  "Idempotent surface posting" section, `core.md`) closes the duplicate-post
  mechanism this bug rode on; F2-64 item 2's remaining duty is a REGRESSION
  TEST proving round 1 is never `"secondary"` for a normal (non-retake) send,
  not new production code (Task 10 below; if the test finds a live gap, the
  task's Definition of Done requires fixing it in the SAME task, TDD-style).
- **F2-56 delivery-side gate**: verified — the mandatory-video INTAKE gate
  already shipped in fix-3 (`general-board.md`'s F2-56 entry: `uzi_video` is a
  mandatory slot, "«Собрано» is mechanically impossible until this slot is
  filled — there is no code override"). Since `collected_set()`
  (`apps/lab/adapters/collected_set.py`) only returns FILLED slots and the lab
  intake will not mark "collected" without the video slot, `compose_delivery`
  can only ever be called with a video-inclusive set on a real `analyses_collected`
  dispatch. Fix-4's delivery-side duty is therefore a DEFENSIVE regression
  test + assert (belt-and-suspenders, not a new gate) — Task 9.
- **Twin-card sync** (F2-62): `board_service.py` has NO "lost copy" detection
  today — `_repaint_decided` (`:1103-1161`) calls `edit_card_caption` for both
  `rnd.topic_card_message_id`/`rnd.board_card_message_id` and, via
  `card_ops.edit_card_caption`'s `_EDIT_ERRORS` suppression, a
  `TelegramNotFound`/`TelegramBadRequest` (message gone) is SWALLOWED at
  WARNING with no recreate — exactly the ledger's "молча пропустила" bug. The
  lab-side precedent named in the ledger (`_sync_cards` "benign" branch,
  `apps/lab/services/lab_intake_service.py:1439-1461`) has the SAME shape
  (`edit_card_caption` degrade-only, no recreate) — confirmed by reading; the
  ledger's "проверить то же в лаборатории" instruction is itself scoped to
  fix-4 per design §4.4's F2-62 line ("check the lab `_sync_cards` benign
  branch for the same rule"). Task 7 covers both surfaces.
- **Reuse-catalog** (§3, MANDATORY): read `.claude/skills/dry/{SKILL,
  cards-lab,cards-libs,cards-libs-flows,cards-libs-llm,cards-libs-telegram}.md`
  in full (all 6 shards — SKILL.md §4 mandates ALL of them). Nearest
  components per new concept:
  - Card layout → `libs.telegram.board_card` (`bold_card_header`/
    `compose_card_body`, EXISTS — Task 2 wires it, does not rebuild it).
  - File albums/renaming → `libs.telegram.media_albums` (`post_file_albums`,
    `partition_for_albums`, `input_media_for` — EXISTS; Task 11 EXTENDS the
    doctor's own `_album_media`/`_post_album` which already implement the
    same partition-by-kind logic locally per the card's own "NOT for" line —
    `media_albums.post_file_albums` posts WITHOUT a caller-supplied per-item
    filename hook today, so Task 11 adds `filename` support to
    `apps/doctor/services/delivery.py`'s OWN item resolution, not to the
    shared module — no cross-surface consumer needs renaming yet, so this
    stays local per the dry ladder's 2nd-consumer rule).
  - Crosscheck (F2-58) / twin-card recreate (F2-62): **no existing card** —
    confirmed by a fresh reuse-probe run this session (below) — build new is
    honest, matching the design's own probe verdict for the rails concepts.
  - Watchman pattern (background retry + one-page-per-stuck-row): EXISTS
    (`apps/lab/services/lab_send_watchman.py`, F2-29 precedent) but NOT
    reused here — none of the 12 items add a new background-post flow (the
    existing `doctor_dispatch.py::run_sweep_once` already owns dispatch
    retry; no task in this plan introduces a NEW async surface post that
    needs its own watchman).
  - **Reuse-probe re-run** (MANDATORY re-run — this plan introduces 2
    concepts the design's original probe report did not name): `uv run python
    -m tooling.dry.probe.reuse_probe "crosscheck anketa passport age mismatch
    validator discrepancy warning, twin card board topic recreate lost copy
    resync"` — run 2026-07-25, output: `SOURCES: symbols ok · registry ok ·
    live_code ok · features ok · glossary 4 rows`, 7 of 822 raw symbol matches
    shown (i18n/enums/edit_keyboard — none relevant), 7 of 47 feature matches
    (general-board.md, logging registries — none a crosscheck/recreate
    component). Verdict: build new for both, exactly as the design's own probe
    concluded for the rails layer.

### 1.2 Skill audit trail (§2, MANDATORY)

Read in full this session (all read, none skipped):
- `python-idioms` — every new function below follows guard clauses, `match`/
  `assert_never` exhaustiveness (already the house style in `render.py`),
  walrus where it shortens a read-then-check, f-strings only.
- `error-handling-patterns` — the handler error matrix + the "log OR raise"
  rule govern every new degrade/propagate boundary named per-task below (a
  repaint degrades, an event write propagates — mirroring the existing
  `commit_verdict_surface` split documented in `verdict.md` §"Commit chain").
- `structured-logging` — every new/changed path gets a paired
  `*_started`/`*_completed` or a single INFO event per the existing doctor
  vocabulary in `logging-events.md`; PII (girl name) logged in full per rule 2,
  no truncation.
- `python-testing-strategies` — every task is TDD: a red test using the
  existing `AsyncMock`+frozen-dataclass-builder pattern from
  `tests/apps/doctor/services/test_commit_verdict_surface.py` (the `_registry()`/
  `_case()`/`_snapshot()` builder-function convention this plan's tests reuse
  verbatim), `@pytest_asyncio.fixture` for async fixtures, `pytest.mark.asyncio(
  loop_scope="session")` module marker (the file's own convention).
- `telegram-features` — `FSInputFile(path, filename=None, chunk_size=65536)`
  verified this session (`uv run python3 -c "import inspect; from aiogram.types
  import FSInputFile; print(inspect.signature(FSInputFile.__init__))"` →
  `(self, path: str | Path, filename: str | None = None, chunk_size: int =
  65536)`, aiogram 3.29.1 installed) — `filename` is independent of the actual
  path, exactly what Task 11's rename-on-delivery needs. `sendMediaGroup`
  2-10 items, caption 1024-char cap, `message is not modified` DEBUG-level
  — all already respected by the existing `_post_album`/`edit_card_caption`
  call sites this plan extends, no new gotcha introduced.
- `async-python-patterns` — no new background task/fire-and-forget is
  introduced by any of the 12 items (delivery stays a sequential-await flow,
  matching `board_service.py`'s own docstring "no fire-and-forget — a render
  failure must surface"); N/A beyond confirming this plan adds none.
- `python-design-patterns` — the new crosscheck module (Task 14) is a set of
  pure functions over `CollectedSet`/`CaseHeader`/passport data returning a
  tuple of warning strings (Strategy-by-function, matching `compose_delivery`'s
  own style) — no new class, no premature Protocol (single consumer).
- `python-layered-architecture` — every new function lives in the SAME layer
  as its neighbors (`delivery.py` composer stays pure; `board_service.py`
  stays the one post/render seam); no handler gains business logic.
- `postgres-patterns` — read; N/A, no task in this plan touches SQL (confirmed
  §1.1 — every new field is additive jsonb).
- `test-quality` — N/A for thin render/composer functions per the skill's own
  "when NOT to use" (no complex validation logic warranting mutation testing
  here); the crosscheck module (Task 14, 8 independent boolean checks) is
  borderline — each check gets its OWN parametrized test with a real corpus-
  backed example (the ledger cites a live message id per check), which is the
  property-adjacent coverage the skill asks for without a full Hypothesis
  harness (8 checks, not a combinatorial validation surface).
- `tighten-types` / `try-except` — Execute-time audit skills (run on the code
  written), not Plan-reading skills — confirmed skip per §2.
- `dry` — read in full, §1.1 above.

## 2. Norms & Safeguards

- **Naming** (dry glossary): new pure functions follow `build_*`/`compose_*`
  for surfaces, `resolve_*` for lookups, `ensure_*` for guards — matching the
  existing `board_service.py`/`delivery.py` vocabulary exactly (no new shape
  introduced).
- **Logging**: every new write path binds `case_id` + (`round_no` where
  known); new events follow the existing `doctor_*` snake_case convention and
  are added to `docs/system/apps/doctor/logging-events.md` in the SAME task
  (Task 15 aggregates the doc pass, but each task's Definition of Done
  includes its OWN new event names — no event ships undocumented even
  transiently, since the doc edit is a one-line table row per event, done
  inline).
- **Errors**: repaints/renders DEGRADE (`_DEGRADE_ERRORS`-style catch, already
  defined at `board_service.py:111-116` — reused, not redefined); DB/event
  writes PROPAGATE. No new bare `except Exception`.
- **Bilingual**: every new user-facing string (templates, toasts) is `_t(ru,
  uz)` via `DoctorBoardTemplates`, with a UZ-branch test (mirrors
  `tests/apps/doctor/features/board/test_templates_uz.py`'s existing pattern
  — verified this file exists; Task-level tests extend it, not replace it).
- **Invariant that must never break**: `next_file_no`'s per-case append-only
  ordinal uniqueness (`snapshot.py:108-123`, the `_file_nos_are_unique`
  validator) — every task touching `record_round`/file posting keeps this
  validator green; no task assigns a `file_no` outside `record_round`.
- **Invariant that must never break**: the `assert_never` exhaustiveness in
  `render.py::verdict_tail`/`verdict_glyphs` — Task 3 extends BOTH matches in
  the SAME commit as the enum member (a partial add is a mypy failure by
  design, not an oversight to work around).

## 3. Clarify log (self-resolved — Plan asks the owner nothing)

| # | Ambiguity | Resolution | Basis |
|---|---|---|---|
| 1 | `DoctorVerdictKind`'s 4th member — exact string value? | `preliminary_approved` (English snake_case, mirrors `cure_first`'s shape; brains-english-only-enums doctrine, memory `feedback_brains_english_only_enums`) | The case-bank entry (line 503) uses the RU gloss «предварительно подходит» only as description, never as a code value — every other member is an English verb/adjective phrase |
| 2 | Does `preliminary_approved` require motivation+evidence (Policy B)? | No — voiced-as-is like `approved`/`cure_first`; only `rejected` requires it (Policy B is explicitly "ONLY on rejected", `mcp_tools.py:275-276` comment, unchanged) | Ledger F2-67/F2-68 never asks for a reason on a preliminary ruling — only a досдать list, which is the `plan` steps mechanism already in place |
| 3 | Does `preliminary_approved` require ≥1 `analyses`-kind plan step? | Yes — mirrors `cure_first`'s existing "must have ≥1 closing step" invariant (`_plan_refusal`, `mcp_tools.py:338-344`): a preliminary verdict with an EMPTY plan is indistinguishable from a bare approved and would silently masquerade as one on the manager card | F2-68 case-2's own examples always show a "🧪 Досдать: …" list — the state is defined BY having something left to test |
| 4 | Is `composed_ru`/`composed_uz` mandatory for EVERY `preliminary_approved` verdict (not just the bare-plan case)? | Yes — extend `_composed_summary`'s required-condition (`mcp_tools.py:348-373`) to `kind in (APPROVED, PRELIMINARY_APPROVED) and (not plan or kind is PRELIMINARY_APPROVED)` — i.e. PRELIMINARY always requires it, APPROVED only when bare | F2-68's accordion ALWAYS shows an explicit "▎Предварительно подходит." intro line before the досдать list — that intro is not derivable from `plan` steps alone, unlike `cure_first`'s tail which is fully mechanical |
| 5 | Manager-card circle for `preliminary_approved`: green or still-waiting? | Green (`CLOSED_SUCCESS`, joins the `approved`/`cure_first` branch in `compute_doctor_{1st,2nd}.py`) — the доctor-TOPIC title glyph (🧪 alone, no circle) is a SEPARATE, richer vocabulary that does not mirror the manager's simpler two-state circle | Design §"СКВОЗНЫЕ СТАНДАРТЫ": "Кружок у менеджера: 🔵 ждём → 🟢/🔴; решение всегда в аккордеоне" — ANY non-reject ruling closes the manager's circle to green; F2-68 case-2's own manager-view example shows "🟢 🥼 23 июл." for exactly this state |
| 6 | Filename source for F2-55-доп-2 renaming — the checklist label or the panel item id? | The checklist label (`CaseHeader.checklist[]`, already `label_ru` strings) — "ONE naming source for checklist+files+summaries" per the ledger's own words | `header.checklist` is populated from `[s.label_ru for s in cs.slots if s.files]` (`board_service.py:279`) — already the exact label the checklist shows |
| 7 | Does F2-56's delivery-side gate need new production code or only a test? | Test + one defensive `assert`-free guard (a structured log + refusal path, NOT a raise — an already-guaranteed-impossible state should never crash a dispatch) | The intake gate is airtight per fix-3 (§1.1); a crash-on-defensive-check would violate error-handling.md's "fail fast" only where genuinely reachable — this path is not, so a loud LOG (not a raise) is the correct belt for an unreachable-by-construction state |
| 8 | Task ordering: does F2-58 (crosscheck) block on F2-55-доп-2 (format) or the reverse? | Crosscheck (Task 14) depends on format (Tasks 11-13): the ⚠️ lines it produces are inserted at the TOP of the same summaries Task 12 composes — building the summary shape first, then inserting crosscheck lines, avoids rewriting Task 12's tests twice | Ledger: "Результат: ⚠️-строки ПЕРВЫМИ в соответствующих сводках (F2-55-доп-2)" — crosscheck output is explicitly a modifier of the F2-55-доп-2 summaries |

## 4. External-API ledger (§3 — every named dep, proven)

| Dep | Constructor/config | Call | Errors | Retry | Structured-output limits | Verified |
|---|---|---|---|---|---|---|
| `aiogram.types.FSInputFile` | `FSInputFile(path: str \| Path, filename: str \| None = None, chunk_size: int = 65536)` | passed as `media=` to `InputMediaPhoto/Video/Document` or as the `photo=`/`document=`/`video=` arg to `send_*` | N/A (local file wrapper, no I/O of its own — errors surface as the enclosing `send_*`'s `TelegramBadRequest` etc., already caught by the EXISTING `_DEGRADE_ERRORS`/`is_thread_gone` machinery this plan does not touch) | N/A | `filename` independent of the real path — exactly the rename mechanism Task 11 needs | Live-checked this session: `uv run python3 -c "import inspect; from aiogram.types import FSInputFile; print(inspect.signature(FSInputFile.__init__))"` → `(self, path, filename=None, chunk_size=65536)`; `aiogram.__version__` = `3.29.1` |
| `libs.storage.blob.BlobStore` | Protocol, already injected (`DoctorDeliveryService.__init__`, `delivery.py:230-232`) | `download(gs_uri: str, dest: Path) -> None` | `OSError`/`GoogleAPIError`/`GoogleAuthError` — already caught by `_resolve_photo`/`_resolve_video` (`delivery.py:317`, `:350`); Task 11 extends the SAME catch to the new `_resolve_document` | Handled by the existing degrade-to-fallback pattern (no new retry needed — a download failure already degrades to "post as-is, unrenamed" rather than blocking dispatch) | N/A | No new surface — reusing the exact Protocol + catch tuple already in the file (`delivery.py:300-330`) |

No new external library is introduced by any of the 12 items (confirmed: every
new concept — crosscheck, twin-card recreate, rename-on-delivery, verdict
vocabulary — is pure Python + the existing aiogram/BlobStore/Pydantic surface
already in the file). `context7` was not invoked because no NEW library/SDK
enters the dependency graph — the trigger condition in `dev-plan` §2/§3 does
not fire.

## 5. Task graph

Dependency order (topological); `[P]` = independent of every other `[P]` task
in its row and may execute in any order relative to them.

```
T1 (dispatch/ask date) ──→ T2 (card layout + toggle-verdict bug)
T3 (preliminary_approved vocab) ──→ T4 (case-2 topic-title + msg order + never-pinned)
                                 └─→ T5 (composed-text render on manager card)
T11 (naming source + rename) ──→ T12 (message order + both summaries) ──→ T13 (UZI one album)
T10 (anketa file-no + round-kind test) ─┐
T12 ─────────────────────────────────────┴─→ T14 (auto-crosscheck)
T6 [P], T7 [P], T8 [P], T9 [P] — independent of everything above
T15 (knowledge-sync) — depends on ALL of the above (final task)
```

### 5.1 Spec-coverage map — no orphan ledger item, no orphan task

| Ledger item | Task(s) |
|---|---|
| F2-08 (plan hints grouped by type, attribution dropped) | Task 6 |
| F2-11 (dispatch/ask date persistence) | Task 1 |
| F2-55-доп-2 (full delivery format) | Tasks 11, 12, 13 |
| F2-56 (delivery-side video gate) | Task 9 |
| F2-57 (name style sweep) | Task 8 |
| F2-58 (auto-crosscheck) | Task 14 |
| F2-59 (verdict never pinned + composed-text render) | Task 4 (pin removal) · Task 5 (render) |
| F2-60 (card layout + toggle-drops-verdict bug) | Task 2 |
| F2-62 (twin-card sync) | Task 7 |
| F2-64 (anketa numbered file + round-kind mislabel) | Task 10 |
| F2-67 (verdict vocabulary — `preliminary_approved`) | Task 3 |
| F2-68 case-2 only (topic-title glyphs, message order, never-pinned) | Task 4 |

Every task traces back to a named ledger item (no orphan task): Task 15 is
the plan's own process obligation (knowledge-sync), not a ledger item — it
closes the loop on every OTHER task's doc debt instead.

---

### Task 1 — Persist dispatch date + question ask date (F2-11)

**Files:** `apps/doctor/models/snapshot.py` (add fields) · `apps/doctor/services/
board_service.py` (read them instead of `business_today()`) ·
`tests/apps/doctor/models/test_snapshot.py` (existing file — extend) ·
`tests/apps/doctor/services/test_board_service.py` (existing file — extend).

**Interfaces:**
- `CaseRound` gains `dispatch_date: date | None = None` (additive, default
  `None` for backward-read — database.md §19/§20).
- `DoctorCaseSnapshot` gains `question_ask_date: date | None = None` (parallel
  to the existing `question_glyph`/`question_board_mid`/`question_card_mid`
  trio, same additive shape).

**TDD steps:**

1. RED — `tests/apps/doctor/models/test_snapshot.py`, append:
   ```python
   def test_case_round_carries_an_optional_dispatch_date() -> None:
       rnd = CaseRound(no=1, kind=RoundKind.PRIMARY, send_id=5,
                        dispatch_date=date(2026, 7, 10))
       assert rnd.dispatch_date == date(2026, 7, 10)

   def test_case_round_dispatch_date_defaults_to_none() -> None:
       rnd = CaseRound(no=1, kind=RoundKind.PRIMARY, send_id=5)
       assert rnd.dispatch_date is None

   def test_snapshot_carries_an_optional_question_ask_date() -> None:
       snap = DoctorCaseSnapshot(question_ask_date=date(2026, 7, 9))
       assert snap.question_ask_date == date(2026, 7, 9)
       # round-trip through the exact persistence path (model_dump(mode="json")
       # → model_validate), proving the additive field survives a real DB write
       dumped = snap.model_dump(mode="json")
       assert DoctorCaseSnapshot.model_validate(dumped).question_ask_date == date(2026, 7, 9)
   ```
   Run: `pytest tests/apps/doctor/models/test_snapshot.py -k dispatch_date or
   question_ask_date -v`. Expect FAIL (`TypeError: unexpected keyword
   argument 'dispatch_date'` / `'question_ask_date'` — the fields do not
   exist yet; genuinely red, verified this session by reading the current
   `snapshot.py` in full — no such field exists).
2. GREEN — add both fields (import `from datetime import date` already present
   via `from __future__ import annotations` — add the runtime import
   `from datetime import date` since Pydantic needs the real type at class-body
   eval time, not just the string annotation). Run the same command → PASS.
3. RED — `tests/apps/doctor/services/test_board_service.py`, append (mirrors
   the file's existing `_case_repo`/`_registry`/`_snapshot` builders — read the
   file's top-of-file helpers before writing; if the file has no local
   `_snapshot` builder, reuse the one from
   `test_commit_verdict_surface.py` by copying its shape, not importing across
   test modules per house convention):
   ```python
   @pytest.mark.asyncio
   async def test_open_case_surface_persists_dispatch_date_on_the_round() -> None:
       case_repo = _case_repo()  # AsyncMock, snapshot has no rounds yet
       service = _service(case_repo=case_repo, sender=AsyncMock())
       with patch("apps.doctor.services.board_service.business_today",
                   return_value=date(2026, 7, 10)):
           await service.open_case_surface(case=_case(), cfg=_cfg(), cs=_cs(),
                                            girl_name="X", manager=None)
       # record_round is called downstream by the adapter, not open_case_surface
       # itself — assert board_caption is composed with the PERSISTED date on
       # a SECOND render (the rebuild path), not a freshly-computed today.
   ```
   Because `open_case_surface` does not itself call `record_round` (the
   adapter does, `doctor_link.py:171-179`), the real red/green pair belongs at
   the LOWER layer: `record_round` must accept and persist `dispatch_date`, and
   every caption-building call site (`_post_board_card`, `_post_anchor`,
   `_repaint_decided`, `toggle_list`) must read `latest_round(snapshot).
   dispatch_date or business_today()` (the `or` fallback is the backward-read
   path for a pre-existing round with `dispatch_date=None`) INSTEAD OF calling
   `business_today()` directly. Concretely:
   ```python
   @pytest.mark.asyncio
   async def test_record_round_persists_the_dispatch_date(monkeypatch) -> None:
       monkeypatch.setattr(
           "apps.doctor.services.board_service.business_today",
           lambda: date(2026, 7, 10),
       )
       repo = _case_repo()
       service = _service(case_repo=repo, sender=AsyncMock())
       await service.record_round(11, send_id=5, round_no=1, board_mid=100,
                                   topic_mid=200, posted=[])
       mutate = repo.apply_to_snapshot.call_args.args[1]
       result = mutate(_snapshot())  # the pure mutate callable under test
       assert result.rounds[-1].dispatch_date == date(2026, 7, 10)

   @pytest.mark.asyncio
   async def test_rebuild_caption_reads_the_persisted_dispatch_date_not_today(
       monkeypatch,
   ) -> None:
       # today is the SWEEP day (7/21); the round's stored dispatch_date is 7/10 —
       # the rebuilt caption must show 7/10, proving the F2-11 bug is fixed.
       monkeypatch.setattr(
           "apps.doctor.services.board_service.business_today",
           lambda: date(2026, 7, 21),
       )
       snap = _snapshot()  # extend the builder: rounds[0].dispatch_date = date(2026,7,10)
       repo = _case_repo(read_snapshot=AsyncMock(return_value=snap))
       sender = AsyncMock()
       service = _service(case_repo=repo, sender=sender)
       await service.ensure_topic(11, operator_id=0)
       caption = sender.send_photo.call_args.kwargs["caption"]
       assert "10 июля" in caption
       assert "21 июля" not in caption
   ```
   Run: `pytest tests/apps/doctor/services/test_board_service.py -k
   dispatch_date -v`. Expect FAIL (every caption call site currently calls
   `business_today()` unconditionally).
4. GREEN — in `board_service.py`:
   - `_post_board_card`/`_post_anchor`: accept a `dispatch_date: date` param
     (computed ONCE by the caller — `open_case_surface` — as `latest_round(
     snapshot).dispatch_date if <existing round on a rebuild-reply chain> else
     business_today()`; on the FIRST post of a NEW round there is no persisted
     date yet, so `business_today()` IS the correct value — it becomes the
     persisted one the moment `record_round` runs).
   - `record_round`: add `dispatch_date: date | None = None` (**default
     `None`, deliberately — BLAST-GREP: `record_round` has 1 production
     caller, `doctor_link.py:171`, plus 8 test call sites across
     `tests/apps/doctor/services/{test_board_service,
     test_board_service_idempotent}.py`, verified this session via `grep -rn
     "\.record_round(" apps/doctor/ tests/apps/doctor/`; a required new
     param would break all 8 — the default keeps every existing call
     compiling unchanged**), resolved inside the method as `dispatch_date =
     dispatch_date or business_today()` (the ONE remaining unconditional
     `business_today()` call for this purpose) before stamping the new
     `CaseRound`. The production caller (`doctor_link.py::dispatch_case`) is
     updated to pass `dispatch_date=business_today()` explicitly (its own
     single call site, no fan-out).
   - `_repaint_decided`/`toggle_list`/`ensure_topic`'s rebuild path
     (`_post_anchor` calls inside `_rebuild_rounds`): read
     `rnd.dispatch_date or business_today()` — the `or` is the ONLY remaining
     `business_today()` call in the repaint/rebuild paths (backward-read
     fallback for a round persisted before this migration).
   - `open_question_surface`/`_question_caption`/`repaint_question_stage`: same
     pattern with `snapshot.question_ask_date`, stamped once in
     `open_question_surface` via `apply_to_snapshot`.
   Run → PASS.
5. Regression: `pytest tests/apps/doctor/ -x` (full doctor subtree) → PASS,
   confirming no existing caption-format test broke (the persisted date
   equals `business_today()` on every FIRST post, so every existing test that
   posts-then-immediately-asserts stays green; only a REBUILD-after-time-passes
   scenario changes behaviour, and no existing test exercises that gap — the
   new tests above are the first coverage of it).

**Definition of Done:** `CaseRound.dispatch_date` and `DoctorCaseSnapshot.
question_ask_date` exist, additive, no migration; every caption-composing call
site reads the persisted date with a `business_today()` fallback ONLY for
pre-existing rows; `record_round`/`open_question_surface` are the ONLY two
call sites that invoke `business_today()` for this purpose; new tests above
green; `tests/libs/test_migrate_fresh_db.py::test_fresh_db_migration_count`
unaffected (assert still `48`).

**Logging:** no new event (this is a pure data-plumbing fix); the EXISTING
`doctor_topic_opened_completed`/`doctor_board_card_posted` events are
unchanged in shape.

**Risk / rollback:** additive field, zero migration, `git revert` is safe;
the fallback `or business_today()` means a bad rollout degrades to today's
CURRENT (pre-fix) behaviour, never a crash.

---

### Task 2 — Doctor card layout via `board_card` core + fix the toggle-drops-verdict bug (F2-60)

**Files:** `apps/doctor/features/board/render.py` · `apps/doctor/features/
board/templates.py` · `apps/doctor/services/board_service.py` (`toggle_list`,
`_post_board_card`, `_post_anchor`, `_repaint_decided`) ·
`tests/apps/doctor/features/board/test_render.py` (existing — extend) ·
`tests/apps/doctor/services/test_board_service.py` (existing — extend).

**Depends on Task 1** (the header needs a persisted date to pass to
`bold_card_header`).

**BLAST-GREP (`board_caption` call sites — verified this session, `grep -rn
"board_caption(" apps/doctor/`, 5 sites, all in `board_service.py`):**
`:203` (`_question_caption`), `:549` (`_post_board_card`), `:583`
(`_post_anchor`), `:1117` (`_repaint_decided`), `:1456` (`toggle_list`). F2-60
scopes the LAYOUT change to the 4 non-question sites (§1.1 — the
question-stage card is a materially different, simpler shape, confirmed by
re-reading `questions.md`'s own card description: no checklist, no verdict
status, just `{glyph} {existing single-line caption}`). `_question_caption`
(`:200-208`) MUST keep compiling unchanged — `board_caption`'s new
parameters (`status`, `blocks`, `passport_name`) are added with defaults
(`status: str = ""`, `blocks: tuple[str, ...] = ()`, `passport_name: str |
None = None`) so `_question_caption`'s existing 3-arg call
(`program=`/`girl_name=`/`dispatch_date=`) is untouched — it will render
through the NEW `bold_card_header`/`compose_card_body` geometry with an
empty status/blocks, which is BYTE-COMPATIBLE with its current single-line
output only if `compose_card_body(header=h, status="", blocks=())` collapses
to just `header` — verified: `compose_card_body`'s own docstring says
"Collapsed (`blocks=()`) stops after status" — with `status=""` this yields
`f"{header}\n\n"` (a trailing blank line), NOT byte-identical to today's
bare header. **Resolution:** `_question_caption` is EXPLICITLY EXCLUDED from
the `board_caption` rewrite — it keeps calling the OLD single-line format
directly (inline the old one-line composition into `_question_caption`
itself, since `board_caption` the FUNCTION is being repurposed for the
4 layout call sites only; `_question_caption` stops calling `board_caption`
and builds `f"{program_emoji(program)} {html.escape(girl_name)} ·
{format_day_month(dispatch_date)}"` locally — the exact expression
`board_caption` used to compute, now inlined at its one remaining caller so
no other call site's behaviour depends on it).

**Interfaces:**
- `render.py::board_caption` is REPLACED by a `compose_card_body`-based
  builder for its 4 layout call sites: `header = bold_card_header(short_name(
  passport_name or girl_name), format_day_month(dispatch_date))`; `status =
  <existing status/verdict line, unchanged text>`; `blocks =
  (checklist_block(cs),) if expanded else ()`; `return compose_card_body(
  header=header, status=status, blocks=blocks)`.
- `toggle_list` MUST thread the CURRENT verdict tail into `status` when the
  case is decided — the bug fix is precisely: `status` is no longer just
  `program_emoji + girl_name` but the SAME status-line composer
  `_repaint_decided` already uses (`verdict_tail`-suffixed when
  `has_verdict_committed`), extracted into ONE shared private helper
  `_status_line(header, *, tail: str) -> str` so `toggle_list`,
  `_post_board_card`, `_post_anchor`, and `_repaint_decided` all call the SAME
  function — eliminating the class of bug where one call site forgot the
  tail.

**TDD steps:**

1. RED — `tests/apps/doctor/features/board/test_render.py`, append:
   ```python
   def test_board_caption_uses_the_shared_bold_header_geometry() -> None:
       cap = board_caption(program="surrogate", girl_name="Каримова Камила",
                            dispatch_date=date(2026, 7, 22), passport_name=None)
       assert cap.startswith("<b>Каримова Камила 22 июля</b>\n\n")

   def test_board_caption_blank_line_before_checklist_blocks() -> None:
       cap = board_caption(program="surrogate", girl_name="X",
                            dispatch_date=date(2026, 7, 22), passport_name=None,
                            status="🔵 Ждёт заключения", blocks=("✅ Кровь",))
       assert "\n\n✅ Кровь" in cap  # blank line before the block, F2-60 item 2
   ```
   Run: `pytest tests/apps/doctor/features/board/test_render.py -k
   board_caption -v`. Expect FAIL — `board_caption`'s current signature
   (`render.py:74-81`) has no `status`/`blocks`/`passport_name` params and
   produces `f"{emoji} {name} · {date}"`, a single line, not the bold-header +
   blank-line-blocks shape.
2. GREEN — rewrite `board_caption` to call `bold_card_header`/
   `compose_card_body`; update EVERY call site (`_post_board_card`,
   `_post_anchor`, `_repaint_decided`, `toggle_list`, `_question_caption`
   stays separate — the question-stage card is a DIFFERENT, simpler shape per
   `questions.md`, out of F2-60's scope, confirmed by re-reading the ledger:
   F2-60 names "карточки лаборатории и врача" states, not the question-stage
   card).
3. RED — the toggle-bug regression, `tests/apps/doctor/services/
   test_board_service.py`:
   ```python
   @pytest.mark.asyncio
   async def test_toggle_list_keeps_the_verdict_tail_on_a_decided_card() -> None:
       repo = _case_repo(has_verdict_committed=AsyncMock(return_value=True))
       service = _service(case_repo=repo, sender=AsyncMock())
       caption, _kb = await service.toggle_list(
           11, show=True, cs=None, thread_id=None  # board-side toggle
       )
       assert "Подходит" in caption  # the verdict tail must survive the toggle
   ```
   Run → FAIL (current `toggle_list`, `board_service.py:1432-1496`, never
   calls `verdict_tail`/reads a committed verdict at all — confirmed by
   reading the method in full this session).
4. GREEN — `toggle_list` resolves `committed = await self._case_repo.
   has_verdict_committed(case_id, latest.no)` (it ALREADY does this for the
   `thread_id == topic_thread_id` branch, lines 1470-1476 — extend the SAME
   resolve to the board branch) and, when `committed`, appends
   `verdict_tail(kind, has_plan=...)` — reading `kind`/`has_treatment`/
   `has_analyses` from `case_repo.latest_verdict_committed(case_id)` (the
   `CommittedVerdict.kind` string, parsed back to `DoctorVerdictKind`).
   Run → PASS.
5. Regression: `pytest tests/apps/doctor/ -x` → PASS.

**Definition of Done:** every doctor card caption (board + topic, decided or
not) is composed through `bold_card_header`/`compose_card_body`; ONE shared
status-line helper is called by every repaint/toggle site (no site can
"forget" the tail again — this is the mechanical fix, not just the symptom);
new tests green; `dry` card `libs.telegram.board_card` restamped (its
docstring's "doctor wires it fix-4" note becomes true — update the card's
verified-sha line in the SAME commit, per dry SKILL.md §1's "a card update
ships in the SAME commit as the component change").

**Logging:** none new (pure render refactor).

**Risk / rollback:** caption-shape change is user-visible (owner explicitly
approved the exact shape in the ledger) — a `git revert` restores the old
single-line caption; no data loss either way (the caption is always derived,
never stored beyond the message itself).

---

### Task 3 — New verdict kind `preliminary_approved` (F2-67 vocabulary)

**Files:** `libs/doctor_link/__init__.py` · `apps/doctor/mcp_tools.py` ·
`apps/doctor/features/board/render.py` · `apps/doctor/features/board/
templates.py` · `apps/potential/services/track_state/compute_doctor_1st.py` ·
`apps/potential/services/track_state/compute_doctor_2nd.py` ·
`tests/apps/doctor/test_brain_contract.py` (existing — extend) ·
`tests/apps/doctor/test_mcp_tools.py` (existing — extend) ·
`tests/apps/doctor/features/board/test_render_verdict.py` (existing — extend).

**Interfaces:**
- `DoctorVerdictKind` gains `PRELIMINARY_APPROVED = "preliminary_approved"`.
- `mcp_tools.py::_RESPONSE_SCHEMA["properties"]["kind"]["enum"]` includes it;
  `_plan_refusal` gains: `kind is DoctorVerdictKind.PRELIMINARY_APPROVED and
  not any(s.step == "analyses" for s in plan)` → refuse "refused: a
  preliminary verdict needs at least one analysis to finish it — what should
  she still bring?".
- `_composed_summary`'s required-condition (clarify-log #4): `required = (
  kind is DoctorVerdictKind.APPROVED and not plan) or kind is
  DoctorVerdictKind.PRELIMINARY_APPROVED`.
- `render.py::verdict_tail`/`verdict_glyphs`: new `match`/`if` arm —
  `PRELIMINARY_APPROVED` → tail `DoctorBoardTemplates.tail_preliminary()`
  (new template: RU «🧪 Предварительно подходит» / UZ «🧪 Oldindan mos
  keladi»); glyph: `"🧪"` alone (no `"🟢"` prefix — mirrors `CURE_FIRST`'s
  no-circle shape, confirmed clarify-log #5 is about the MANAGER side, not
  this topic-title function).
- `DoctorVerdictRecord.__post_init__` gains the plan-analyses-step
  invariant (defense in depth, mirroring the existing double-check pattern
  the class's own docstring explains for `cure_first`'s closing step).
- `compute_doctor_1st.py::_apply_doctor_verdict` / `compute_doctor_2nd.py`
  (same shape — verify by reading both files' guard tuples): the
  `kind_val not in (...)` tuple gains `"preliminary_approved"`, folding to
  `TrackBStageKind.CLOSED_SUCCESS` (clarify-log #5) with `verdict=kind_val`
  unchanged (the existing `_CONVEYOR_SUCCESS` frozenset in
  `track_b_doctor_1st_line.py`/`track_b_doctor_2nd_line.py`, currently
  `frozenset({"approved", "cure_first"})`, gains `"preliminary_approved"` too
  — Task 5 below owns the render-side of this same frozenset, but the FOLD
  guard is Task 3's job since it lives beside the enum-consuming code).

**TDD steps:**

1. RED — `tests/apps/doctor/test_mcp_tools.py`, append:
   ```python
   @pytest.mark.asyncio
   async def test_preliminary_approved_requires_at_least_one_analyses_step() -> None:
       result = await _run_record_response(
           {**_BASE_ARGS, "kind": "preliminary_approved", "plan": []}, _ctx()
       )
       assert result["is_error"]
       assert "at least one analysis" in result["content"][0]["text"]

   @pytest.mark.asyncio
   async def test_preliminary_approved_requires_composed_summary() -> None:
       args = {**_BASE_ARGS, "kind": "preliminary_approved",
               "plan": [_analyses_step()]}  # no composed_ru/uz
       result = await _run_record_response(args, _ctx())
       assert result["is_error"]
       assert "live summary" in result["content"][0]["text"]

   @pytest.mark.asyncio
   async def test_preliminary_approved_commits_with_composed_summary_and_a_step(
   ) -> None:
       args = {**_BASE_ARGS, "kind": "preliminary_approved",
               "plan": [_analyses_step()],
               "composed_ru": "Предварительно подходит, нужны ещё анализы.",
               "composed_uz": "Oldindan mos keladi, yana tahlillar kerak."}
       result = await _run_record_response(args, _ctx())
       assert not result.get("is_error")
   ```
   (Reuse the file's existing `_BASE_ARGS`/`_ctx()`/step-builder helpers —
   read the file's top before writing; add `_analyses_step()` if absent,
   mirroring whatever `_treatment_step()`-shaped helper already exists for
   `cure_first`'s tests.)
   Run: `pytest tests/apps/doctor/test_mcp_tools.py -k preliminary -v`. Expect
   FAIL (`"preliminary_approved" not in _KINDS` → the tool refuses with "kind
   must be one of approved, cure_first, rejected").
2. GREEN — add the enum member + schema + `_plan_refusal`/`_composed_summary`
   branches. Run → PASS.
3. RED — `tests/apps/doctor/features/board/test_render_verdict.py`:
   ```python
   def test_verdict_tail_preliminary_approved() -> None:
       assert verdict_tail(DoctorVerdictKind.PRELIMINARY_APPROVED,
                            has_plan=True) == "· 🧪 Предварительно подходит"

   def test_verdict_glyphs_preliminary_approved_has_no_circle() -> None:
       assert verdict_glyphs(DoctorVerdictKind.PRELIMINARY_APPROVED,
                              has_treatment=False, has_analyses=True) == "🧪"
   ```
   Run → FAIL (`assert_never` raises `AssertionError` — the match has no arm
   for the new member, proving the exhaustiveness net catches it, exactly as
   designed).
4. GREEN — add the arms + `DoctorBoardTemplates.tail_preliminary()`. Run →
   PASS.
5. RED — `tests/apps/doctor/test_brain_contract.py`:
   ```python
   _VERDICT_KIND_PENDING: frozenset[str] = frozenset({"preliminary_approved"})

   def test_the_four_verdict_kinds_are_named_or_pending_at_the_polygon() -> None:
       from libs.doctor_link import DoctorVerdictKind
       text = _brain_text()
       for kind in DoctorVerdictKind:
           if kind.value in _VERDICT_KIND_PENDING:
               continue
           assert kind.value in text, f"the brain never names the `{kind.value}` verdict kind"
   ```
   This REPLACES `test_the_three_verdict_kinds_are_named_exactly_as_the_event_stores_them`
   (delete the old hardcoded-tuple test — its 3 literal values are now derived
   from the enum, matching the file's own `DecisionKind`/`donor_answer`
   precedent at line 111-121). Run: `pytest tests/apps/doctor/
   test_brain_contract.py -k four_verdict_kinds -v` → PASS immediately (the
   pending-set skip makes this GREEN on the first run — this is the one
   test in this task that is not "RED then GREEN" but "GREEN by construction",
   exactly mirroring the existing `DONOR_ANSWER` exemption's own shape, which
   is itself asserted green today).
6. RED — `apps/potential/services/track_state/compute_doctor_1st.py`'s
   guard-tuple test (find the existing test file —
   `tests/apps/potential/services/track_state/test_compute_doctor_1st.py`,
   confirm its exact name via `grep -rl "compute_doctor_1st" tests/apps/
   potential/services/track_state/`):
   ```python
   def test_preliminary_approved_verdict_closes_success_not_unknown(caplog) -> None:
       events = [_doctor_verdict_event(kind="preliminary_approved")]
       state = compute_doctor_1st(events, now=date(2026, 7, 25))
       assert state.kind == TrackBStageKind.CLOSED_SUCCESS
       assert "doctor_1st_unknown_verdict_ignored" not in caplog.text
   ```
   Run → FAIL (today's guard tuple rejects it, logging
   `doctor_1st_unknown_verdict_ignored` at ERROR and leaving `state`
   unchanged — the EXACT bug class the design worries about, reproduced as a
   red test before it ships).
7. GREEN — extend the tuple in BOTH `compute_doctor_1st.py` and
   `compute_doctor_2nd.py` (grep-verify both files share the identical guard
   shape before editing — `grep -n 'not in (\"approved\"' apps/potential/
   services/track_state/compute_doctor_*.py`). Run → PASS.
8. Regression: `pytest tests/apps/doctor/ tests/apps/potential/services/
   track_state/ -x` → PASS.

**Definition of Done:** `preliminary_approved` is a fully wired 4th verdict
kind (schema, invariants, tail/glyph, fold-guard) with a green brain-contract
exemption test mirroring the `DONOR_ANSWER` precedent exactly; no
`assert_never` left unhandled; case-bank text (§6 below) confirmed already
accurate, no edit needed (verified by re-reading `conveyor-5-brain-case-bank.md`
lines 493-514 this session — the RU wording already matches this task's
shipped semantics).

**Logging:** `doctor_tool_record_response_committed`'s existing `kind` field
now also carries `"preliminary_approved"` — no new event, the existing one's
value set widens (already a free-text field, no enum at the DB layer).

**Risk / rollback:** the `_VERDICT_KIND_PENDING` shrink-only set is the
safety valve — if the brain is never taught this kind, the tool simply never
receives it (no runtime risk); reverting the commit removes the enum member
and BREAKS mypy immediately at every match site if a later commit already
used it — normal `assert_never` behaviour, not a special risk.

---

### Task 4 — Case-2 topic-title glyph grammar + in-topic message order + verdict never pinned (F2-68 case-2, F2-59 half)

**Depends on Task 3** (uses `PRELIMINARY_APPROVED`).

**Files:** `apps/doctor/features/board/render.py::verdict_glyphs` (extend
combinations) · `apps/doctor/services/board_service.py::commit_verdict_surface`
(remove pin) · `tests/apps/doctor/features/board/test_render_verdict.py` ·
`tests/apps/doctor/services/test_commit_verdict_surface.py` (existing file —
extend).

**Interfaces:** `verdict_glyphs` already computes `"🟢"` (if approved) +
`"🤒"` (if has_treatment) + `"🧪"` (if has_analyses) — verified this session
this ALREADY produces 8 of the 9 case-2 combinations correctly (`🔵` is the
UNDECIDED state, produced elsewhere by `ensure_verdict_keyboard`'s caller, not
by `verdict_glyphs` itself — confirmed no change needed there). The ONLY gap
is `PRELIMINARY_APPROVED` (Task 3 closes it) — **so this task's glyph-grammar
half is a VERIFICATION task** (a parametrized test enumerating all 9 case-2
combinations against the design's own table), not new production code beyond
Task 3's arm.

**TDD steps:**

1. RED — `tests/apps/doctor/features/board/test_render_verdict.py`:
   ```python
   @pytest.mark.parametrize(
       ("kind", "has_treatment", "has_analyses", "expected"),
       [
           (DoctorVerdictKind.APPROVED, False, False, "🟢"),
           (DoctorVerdictKind.APPROVED, True, False, "🟢🤒"),
           (DoctorVerdictKind.APPROVED, False, True, "🟢🧪"),
           (DoctorVerdictKind.APPROVED, True, True, "🟢🤒🧪"),
           (DoctorVerdictKind.CURE_FIRST, True, False, "🤒"),
           (DoctorVerdictKind.PRELIMINARY_APPROVED, False, True, "🧪"),
           (DoctorVerdictKind.CURE_FIRST, True, True, "🤒🧪"),
           (DoctorVerdictKind.REJECTED, False, False, "🔴"),
       ],
   )
   def test_case_2_glyph_grammar_matches_the_design_table(
       kind, has_treatment, has_analyses, expected
   ) -> None:
       assert verdict_glyphs(kind, has_treatment=has_treatment,
                              has_analyses=has_analyses) == expected
   ```
   Run: expect PASS for the 7 pre-existing combinations (they already work —
   verified by reading `verdict_glyphs`) and PASS for `PRELIMINARY_APPROVED`
   only AFTER Task 3 lands (this test is written here for traceability to the
   design's exact table but is GREEN by Task 3's work — if run standalone
   before Task 3, only the `PRELIMINARY_APPROVED` row fails, confirming the
   dependency is real, not decorative).
2. RED — the never-pinned regression, `test_commit_verdict_surface.py`:
   ```python
   @pytest.mark.asyncio
   async def test_commit_verdict_surface_never_pins_the_record() -> None:
       sender = AsyncMock()
       service = _service(case_repo=_case_repo(), sender=sender)
       await service.commit_verdict_surface(
           case_id=_CASE_ID, thread_id=_THREAD,
           verdict=RecordedVerdict(text="x", kind=DoctorVerdictKind.APPROVED,
                                    has_treatment=False, has_analyses=False),
           actor_id=1,
       )
       sender.pin_chat_message.assert_not_called()
   ```
   Run: `pytest tests/apps/doctor/services/test_commit_verdict_surface.py -k
   never_pins -v` → FAIL (current code calls `pin_chat_message` at
   `board_service.py:917`, verified by reading the method this session).
3. GREEN — delete the `pin_chat_message` call + its `_DEGRADE_ERRORS` try/
   except wrapper (lines 916-928) and the `doctor_verdict_pin_failed` log
   site FOR THIS call only (the OTHER two `pin_chat_message` calls for the
   verdict record — inside `_repost_round_verdict` and `_heal_verdict`, both
   REBUILD paths — are removed too, since a rebuilt topic must not resurrect
   a pin the live topic never had; verified both call sites this session,
   `board_service.py:784-787` and `:823-826`). Run → PASS.
4. Regression: `pytest tests/apps/doctor/ -x` → PASS (confirm no existing
   test asserted `pin_chat_message.assert_called_once()` for the verdict
   record specifically — grep first: `grep -rn "pin_chat_message" tests/apps/
   doctor/` and update any test that asserted the OLD pin-happens behaviour,
   since that assertion is now the wrong contract).

**Definition of Done:** the verdict record is posted, never pinned (topic AND
rebuild paths); the case-2 glyph table is test-verified end to end (all 9
states); no leftover `doctor_verdict_pin_failed` dead code.

**Logging:** `doctor_verdict_pin_failed` event REMOVED from
`logging-events.md` for the verdict-record sites (Task 15 updates the doc);
the PASSPORT-CARD pin (`_post_anchor`, unrelated — the topic anchor stays
pinned, only the VERDICT RECORD stops being pinned) is UNTOUCHED — verified
by re-reading `_post_anchor` (`board_service.py:565-598`) which pins the
ANCHOR, a different message than the verdict record `commit_verdict_surface`
posts.

**Risk / rollback:** purely subtractive (removing a pin call) — trivially
revertable; no data implication (pin state is not persisted on the snapshot
beyond the message id, which stays recorded either way for the rebuild's
"already posted" check).

---

### Task 5 — Composed-text render on the manager accordion (F2-59 display half)

**Depends on Task 3.**

**Files:** `apps/potential/models/doctor_1st_state.py` · `apps/potential/
models/doctor_2nd_state.py` · `apps/potential/services/track_state/
compute_doctor_1st.py` · `compute_doctor_2nd.py` · `apps/potential/features/
potential_pipeline/render/track_b_doctor_1st_line.py` ·
`track_b_doctor_2nd_line.py` · matching test files under
`tests/apps/potential/`.

**Interfaces:**
- `Doctor1stState`/`Doctor2ndState` gain `composed_ru: str = ""` /
  `composed_uz: str = ""` (additive, empty-string default — matches the
  existing `full_ru`/`full_uz` convention in the same dataclass, not
  `| None`, per the file's own style).
- `_apply_doctor_verdict` reads `p.get("composed_ru", "")`/`p.get(
  "composed_uz", "")` off the event payload (already written by
  `doctor_sink.py`, confirmed this session) and carries them onto the
  returned state.
- `build_doctor_1st_lines`/`build_doctor_2nd_lines`: when `state.verdict in
  _CONVEYOR_SUCCESS` (frozenset extended to include `"preliminary_approved"`,
  Task 3's note) AND `state.composed_ru` is non-empty, PREPEND it to the
  `full_ru`/`full_uz` accordion body (before the plan-hint lines), separated
  by the SAME blank-line convention `plan_hint_texts` already uses internally
  (a literal `"\n\n"` join, matching `compose_card_body`'s own separator
  philosophy for consistency across the codebase — confirmed as the house
  pattern by both `board_card.py:99-104` and the accordion's own blank-line
  convention documented in `templates.md` §13).

**TDD steps:**

1. RED — `tests/apps/potential/services/track_state/test_compute_doctor_1st.py`
   (confirm exact filename via
   `find tests/apps/potential -iname "*compute_doctor_1st*"`):
   ```python
   def test_doctor_1st_carries_the_composed_summary_off_the_event() -> None:
       events = [_doctor_verdict_event(
           kind="approved", composed_ru="Подходит, замечаний нет.",
           composed_uz="Mos keladi, e'tirozlar yo'q.",
       )]
       state = compute_doctor_1st(events, now=date(2026, 7, 25))
       assert state.composed_ru == "Подходит, замечаний нет."
       assert state.composed_uz == "Mos keladi, e'tirozlar yo'q."
   ```
   Run → FAIL (`TypeError: unexpected keyword argument 'composed_ru'` on the
   dataclass construction inside `_apply_doctor_verdict`, or simply the
   field does not exist to assert against).
2. GREEN — add the two fields + the read in `_apply_doctor_verdict` (both
   1st/2nd files). Run → PASS.
3. RED — `tests/apps/potential/features/potential_pipeline/render/
   test_track_b_doctor_1st_line.py`:
   ```python
   def test_bare_approved_verdict_renders_the_composed_summary() -> None:
       state = Doctor1stState(kind=TrackBStageKind.CLOSED_SUCCESS,
                               closed_at=date(2026, 7, 25), verdict="approved",
                               composed_ru="Подходит, замечаний нет.",
                               composed_uz="Mos keladi.")
       lines = build_doctor_1st_lines(state, TreatmentState(), date(2026, 7, 25))
       assert "Подходит, замечаний нет." in lines[0].full_ru
   ```
   Run → FAIL (current code never reads `state.composed_ru` — confirmed by
   reading `track_b_doctor_1st_line.py` in full this session, lines 73-100).
4. GREEN — thread `composed_ru`/`composed_uz` into the `full_ru`/`full_uz`
   composition (prepend before `plan_hint_texts`'s output; when both are
   empty, behaviour is BYTE-IDENTICAL to today — a bare `ok`/`treatment_needed`
   legacy verdict has no `composed_ru` and renders exactly as before,
   satisfying the "read-both" backward compatibility rule). Run → PASS.
5. Regression: `pytest tests/apps/potential/ -x -k doctor` → PASS.

**Definition of Done:** every conveyor verdict close (`approved` bare,
`preliminary_approved`, and — for completeness — `cure_first`/`approved`-
with-plan, which already had plan-hint text and now ALSO gets `composed_ru`
prepended when the brain supplied one) renders the brain's live human
summary on the manager's accordion; legacy events (no `composed_ru` key)
render byte-identical to pre-fix-4 output.

**Logging:** none new (pure render).

**Risk / rollback:** additive field + prepend-if-present — a revert loses
only the NEW summary line, never breaks the existing plan-hint rendering.

---

### Task 6 — Plan hints grouped by TYPE, doctor attribution dropped (F2-08) `[P]`

**Files:** `apps/potential/features/potential_pipeline/render/
verdict_plan_hint.py` · `apps/potential/features/potential_pipeline/render/
{track_b_doctor_1st_line,track_b_doctor_2nd_line,formatting}.py` · matching
test files (find via `find tests/apps/potential -iname "*verdict_plan_hint*"
-o -iname "*formatting*"`).

**BLAST-GREP (`plan_hint_texts` call sites — verified this session, `grep -rn
"plan_hint_texts(" apps/potential/`, 3 sites, not 2):**
1. `track_b_doctor_1st_line.py:90-92` — `plan_hint_texts(plan.remaining(
   "doctor_1st"), attributed=False)` → drop the kwarg.
2. `track_b_doctor_2nd_line.py:74` — `plan_hint_texts(steps,
   attributed=both_remaining)` → drop the kwarg.
3. `formatting.py:122` (`plan_hint_for_row`, the LIST-VIEW row's plan hint —
   a THIRD consumer this plan's first pass missed; caught by re-grepping
   during self-verify) — `plan_hint_texts(row.verdict_plan.remaining(),
   attributed=both)` → drop the kwarg. `plan_hint_for_row`'s own docstring
   ("attributed when BOTH doctors still have remaining steps") is stale the
   moment attribution is removed — update it in the SAME commit.

**Interfaces:** `plan_hint_texts(steps, *, attributed: bool)` DROPS the
`attributed` parameter entirely (owner: "атрибуция уходит совсем" — not
merely hidden, removed as a concept) and the `_LABEL_RU`/`_LABEL_UZ` dicts are
deleted. Steps are SORTED by `step` kind before rendering — `treatment`
group first, then `analyses` (matching the design's own worked example
`m8`: "🤒 1-й: … / 2-й: … / 🧪 2-й: …" — treatment-icon group precedes the
analyses-icon group), using `sorted(steps, key=lambda s: _STEP_ORDER[s.step])`
with `_STEP_ORDER = {"treatment": 0, "analyses": 1}` — a STABLE sort, so
within one type the original doctor/order sequence is preserved (Python's
`sorted` is stable by spec, no extra tie-break needed).

**TDD steps:**

1. RED — extend the existing test file:
   ```python
   def test_plan_hint_texts_groups_by_type_not_by_doctor() -> None:
       steps = (
           PlanStep(order=1, step="treatment", text_ru="Антибиотик",
                    text_uz="Antibiotik", closing=False, doctor="doctor_1st",
                    verdict_event_id=1, started=False, done=False),
           PlanStep(order=1, step="analyses", text_ru="АМГ", text_uz="AMG",
                    closing=False, doctor="doctor_2nd", verdict_event_id=2,
                    started=False, done=False),
           PlanStep(order=2, step="treatment", text_ru="Капельница",
                    text_uz="Tomchi", closing=False, doctor="doctor_2nd",
                    verdict_event_id=2, started=False, done=False),
       )
       full_ru, _ = plan_hint_texts(steps)
       lines = full_ru.split("\n")
       assert lines[0].startswith("🤒 Антибиотик")
       assert lines[1] == "Капельница"  # same-type continuation, icon omitted
       assert lines[2].startswith("🧪 АМГ")
       assert "1-й врач" not in full_ru
       assert "2-й врач" not in full_ru
   ```
   Run: `pytest tests/apps/potential/features/potential_pipeline/render/
   test_verdict_plan_hint.py -k groups_by_type -v` → FAIL (`plan_hint_texts()
   missing 1 required keyword-only argument: 'attributed'`, and even if
   called with `attributed=False`, today's `_render` walks `steps` in
   ORIGINAL order — doctor-then-order, not type-grouped — so line 1 would be
   "Антибиотик" without the icon-grouping the test expects at the wrong
   position, confirmed by reading `_render`, `verdict_plan_hint.py:44-59`).
2. GREEN — remove `attributed`, sort by `_STEP_ORDER` before the existing
   consecutive-same-type icon-grouping loop (the loop itself is UNCHANGED —
   it already correctly omits the icon on a consecutive same-type run; sorting
   first makes that grouping span doctors). Run → PASS.
3. Update all 3 call sites named in the BLAST-GREP note above to drop the
   `attributed=` kwarg (`track_b_doctor_1st_line.py:90-92`,
   `track_b_doctor_2nd_line.py:74`, `formatting.py:122`) + the stale docstring
   in `plan_hint_for_row`. Re-run the grep
   (`grep -rn "attributed" apps/potential/features/potential_pipeline/
   render/`) to confirm zero remaining hits.
4. RED — `formatting.py`'s own test (`find tests/apps/potential -iname
   "*formatting*"`), pin the list-row hint also drops attribution:
   ```python
   def test_plan_hint_for_row_has_no_doctor_attribution() -> None:
       row = _row_with_both_doctors_remaining()  # existing test builder
       hint_ru, _ = plan_hint_for_row(row)
       assert "1-й врач" not in hint_ru
       assert "2-й врач" not in hint_ru
   ```
   Run → FAIL before step 3's edit (today's `both=True` path passes
   `attributed=both` → `True` → labels ARE present), PASS after.
5. Regression: `pytest tests/apps/potential/ -x -k plan_hint or doctor_2nd
   or formatting` → PASS.

**Definition of Done:** `plan_hint_texts` has no `attributed` parameter, no
`_LABEL_RU`/`_LABEL_UZ` dead code; steps render grouped by type across both
doctors; both call sites updated; case-bank note: none needed (this is a pure
render fix, not a brain-facing change — the brain never sees this text, it
only supplies the raw `plan` steps).

**Logging:** none.

**Risk / rollback:** pure render change, trivially revertable, no data
implication (the underlying `plan` steps are unchanged — only the accordion
TEXT groups differently).

---

### Task 7 — Twin-card sync: recreate a lost copy, doctor + verify lab (F2-62) `[P]`

**Files:** `apps/doctor/services/board_service.py::_repaint_decided` (+ a new
`_ensure_twin` helper) · `apps/doctor/features/board/card_ops.py` (the
`_EDIT_ERRORS` catch needs a signal, not a silent swallow) ·
`apps/lab/services/lab_intake_service.py` (`_sync_cards`'s benign branch,
lines ~1439-1461) · `tests/apps/doctor/services/test_board_service.py` ·
`tests/apps/lab/services/test_lab_intake_service.py` (existing — find exact
name via `find tests/apps/lab -iname "*intake_service*"`).

**Interfaces:**
- `card_ops.edit_card_caption` gains a return value: `bool` — `True` if the
  edit landed, `False` if it hit `_EDIT_ERRORS` (a signature change; every
  existing caller that discards the return value keeps compiling — Python
  does not enforce use of a return value — so this is backward-compatible by
  construction, verified: `grep -rn "edit_card_caption(" apps/` shows every
  call site is a bare `await edit_card_caption(...)` statement, none capture
  the return today).
- `board_service.py::_repaint_decided`: when `edit_card_caption` returns
  `False` for EITHER the topic or board copy, the method (a) logs
  `doctor_card_copy_lost` at ERROR (error-topic page — a silent loss is
  exactly the bug), and (b) RECREATES the lost copy: for the topic copy, it
  re-posts the anchor via the EXISTING `_post_anchor` helper (already used by
  `_rebuild_rounds`) and re-pins it, then persists the new
  `topic_card_message_id` via `apply_to_snapshot`; for the board copy, it
  re-posts via `_post_board_card` and persists the new
  `board_card_message_id`. Both recreate paths reuse EXISTING helpers — no
  new posting logic, only new WIRING that calls them on a detected loss.
- Lab: `lab_intake_service.py`'s `_sync_cards` gets the SAME
  detect-and-recreate treatment, reusing `apps/lab/services/board_service.py`'s
  own existing anchor-post helper — verified this session via `grep -n
  "^    async def " apps/lab/services/board_service.py`: `post_topic_anchor`
  (`:260`, the dry card `apps.lab.services.board_service`'s named reuse
  surface — "THE reuse surface"). The board-side lab copy re-post reuses
  whatever `SendService`/`BoardService` method already posts the board card
  on a fresh `create_send` (verify the exact call site via `grep -n
  "board_message_id" apps/lab/services/send_service.py` at Execute — not
  independently confirmed this session, so this ONE sub-target stays a
  grep-to-verify instruction rather than a pinned line).

**TDD steps:**

1. RED — `tests/apps/doctor/features/board/test_card_ops.py` — **no such
   file exists today** (verified this session: `find tests/apps/doctor
   -iname "*card_ops*"` returned empty) — this is a NEW test file, created by
   this task:
   ```python
   @pytest.mark.asyncio
   async def test_edit_card_caption_returns_false_on_a_lost_message() -> None:
       sender = AsyncMock()
       sender.edit_message_caption.side_effect = TelegramNotFound(
           method=Mock(), message="message to edit not found"
       )
       ok = await edit_card_caption(sender, -100, 999, "x", InlineKeyboardMarkup(inline_keyboard=[]))
       assert ok is False

   @pytest.mark.asyncio
   async def test_edit_card_caption_returns_true_on_success() -> None:
       sender = AsyncMock()
       ok = await edit_card_caption(sender, -100, 999, "x", InlineKeyboardMarkup(inline_keyboard=[]))
       assert ok is True
   ```
   Run: `pytest tests/apps/doctor/features/board/test_card_ops.py -v` → FAIL
   (current `edit_card_caption` returns `None` implicitly, `card_ops.py:74-94`).
2. GREEN — add the `bool` return. Run → PASS.
3. RED — `tests/apps/doctor/services/test_board_service.py`:
   ```python
   @pytest.mark.asyncio
   async def test_repaint_decided_recreates_a_lost_topic_copy() -> None:
       sender = AsyncMock()
       # topic copy edit fails (message gone); board copy edit succeeds
       sender.edit_message_caption.side_effect = [
           TelegramNotFound(method=Mock(), message="message to edit not found"),
           None,
       ]
       repo = _case_repo()
       service = _service(case_repo=repo, sender=sender)
       await service._repaint_decided(
           case_id=_CASE_ID, cfg=_cfg(), thread_id=_THREAD, header=_header(),
           rnd=_round(), tail="· 🟢 Подходит", glyphs="🟢",
       )
       sender.send_photo.assert_called()  # the anchor was RE-POSTED
       sender.pin_chat_message.assert_called()  # and re-pinned
       repo.apply_to_snapshot.assert_called()  # the fresh id persisted
   ```
   Run → FAIL (current `_repaint_decided` just logs the suppressed WARNING
   from inside `card_ops` and moves on — no recreate, confirmed by reading
   the method this session).
4. GREEN — implement the detect-and-recreate wiring. Run → PASS.
5. RED/GREEN mirror for the lab's `_sync_cards` benign branch (same shape,
   lab's own `edit_card_caption` — verify whether lab's `card_ops.py` is the
   SAME module as doctor's or a separate lab-scoped one before deciding
   whether the `bool`-return change needs to land once or twice; the dry
   card `apps.lab.features.board.card_ops` documents a SEPARATE lab module —
   confirmed distinct from doctor's, so this change lands in BOTH files,
   each with its own test).
6. Regression: `pytest tests/apps/doctor/ tests/apps/lab/ -x` → PASS.

**Definition of Done:** a lost board OR topic copy on either surface is
detected (never silently swallowed), paged to the error topic once, and
mechanically recreated from existing post helpers — no manual fix-up ever
needed; `edit_card_caption`'s new `bool` return is used by exactly the two
call sites this task adds (every other existing call site is unaffected,
confirmed by the earlier grep).

**Logging:** new event `doctor_card_copy_lost` (ERROR, keys `case_id`,
`copy` = `"topic"`/`"board"`) + `lab_card_copy_lost` (mirrored, ERROR) — add
to `logging-events.md` (Task 15).

**Risk / rollback:** the recreate path reuses existing, already-tested post
helpers — the only new risk is a DOUBLE recreate race (two repaints firing
concurrently); mitigated by the fact `_repaint_decided` already runs under no
special lock today (single-process architecture-locked, per
`architecture.md`), so this is no worse than the existing concurrency
envelope. A revert restores today's silent-swallow behaviour (worse, but not
newly broken).

---

### Task 8 — Name-style sweep in doctor+lab texts (F2-57) `[P]`

**Files:** grep-discovered at Execute time (the task's FIRST step is the
grep, not a pre-named file list — this is deliberate, per the ledger's own
framing as a "sweep").

**TDD steps:**

1. Grep sweep (run at Execute, record the output in the task's commit
   message): `grep -rn "\.upper()\|passport_name\.split\|girl_name\.split"
   apps/doctor/ apps/lab/ | grep -v test_` (baseline this session: EMPTY for
   `.upper()` — confirmed no caps-rendering call exists in current code).
   Additionally: `grep -rln "girl_name\|passport_name" apps/doctor/services/
   dialog_service.py apps/doctor/services/relay_executor.py
   apps/doctor/adapters/doctor_link.py` — check whether any of these
   HUMAN-FACING (not brain-prompt-facing) sites bypass `short_name()`.
2. For EVERY hit that renders a girl's name to a HUMAN (not a brain prompt)
   without routing through `libs.telegram.board_card.short_name`, write a RED
   test pinning the CURRENT (wrong) output, then fix the call site to route
   through `short_name`, then the same test proves GREEN.
3. If the sweep finds ZERO hits beyond what Tasks 1-7 already touch (a live
   possibility, since `board_caption`/`topic_title` already comply — verified
   this session), the Definition of Done is the grep output itself PLUS one
   drift-lock test asserting compliance going forward:
   ```python
   def test_no_raw_girl_name_caps_pattern_in_doctor_or_lab() -> None:
       # A grep-based drift-lock: a future regression (a new .upper() on a
       # girl's name) trips this before it reaches a group.
       hits = subprocess.run(
           ["grep", "-rn", r"passport_name\.upper\|girl_name\.upper",
            "apps/doctor/", "apps/lab/"],
           capture_output=True, text=True,
       )
       assert hits.stdout == "", f"caps-name pattern found: {hits.stdout}"
   ```
   (Mirrors the house style of grep-based drift-locks, e.g.
   `tests/test_rule_guards_drift.py`.)

**Definition of Done:** the grep sweep is recorded (in the commit message and
this plan's Execute-time ledger entry); every human-facing name render
routes through `short_name`; a drift-lock test prevents regression.

**Logging:** none.

**Risk / rollback:** a text-only sweep; trivially revertable per hit.

---

### Task 9 — Delivery-side video-gate regression test (F2-56 delivery half) `[P]`

**Files:** `tests/apps/doctor/services/test_delivery_composer.py` (existing
— extend) · `apps/doctor/services/delivery.py::compose_delivery` (one
defensive log, no raise — clarify-log #7).

**TDD steps:**

1. RED:
   ```python
   def test_compose_delivery_logs_when_ultrasound_has_no_video(caplog) -> None:
       cs = _set(_us("us_pelvis", "УЗИ малого таза",
                     files=[_file("f1", kind="document")]))  # no video item
       compose_delivery(cs)
       assert "doctor_delivery_missing_video" in caplog.text
   ```
   Run: `pytest tests/apps/doctor/services/test_delivery_composer.py -k
   missing_video -v` → FAIL (no such log call exists today).
2. GREEN — in `_main_uzi_message`, when `ultrasound_slots` is non-empty and
   `video_items` is empty, `logger.error("doctor_delivery_missing_video",
   slot_ids=[s.slot_id for s in ultrasound_slots])` (ERROR, not a raise — the
   dispatch still proceeds, since this state should be unreachable by
   construction per §1.1's F2-56 analysis; the log is the belt that would
   catch a REGRESSION in the lab-side gate, surfacing it to the error topic
   instead of silently shipping an incomplete УЗИ pack).
3. Regression: `pytest tests/apps/doctor/services/test_delivery_composer.py
   -x` → PASS (confirm the existing `_main_uzi_message` tests — which DO
   supply a video today — do NOT trip the new log; grep the test file for
   video-less fixtures first to avoid a false-positive baseline).

**Definition of Done:** an ultrasound pack assembled without a video logs
loud (ERROR, pages) instead of silently shipping incomplete; the lab-side
gate itself is untouched (out of scope, already shipped fix-3).

**Logging:** new event `doctor_delivery_missing_video` (ERROR) — added to
`logging-events.md`.

**Risk / rollback:** log-only addition, zero behavioural risk.

---

### Task 10 — Anketa numbered file-list + round-kind mislabel regression (F2-64)

**Files:** `tests/apps/potential/services/test_doctor_dispatch.py` (existing
— find exact name via `find tests/apps/potential -iname
"*doctor_dispatch*"`) · `apps/potential/services/doctor_dispatch.py::
_round_kind_for_send` (fix only if the test proves a live gap) ·
`tests/apps/doctor/services/test_delivery_composer.py` (anketa-numbering
regression).

**TDD steps:**

1. RED — the round-kind regression (proves or disproves the ledger's
   "раунд 1 secondary" bug is still reachable after fix-1's idempotency
   layer):
   ```python
   @pytest.mark.asyncio
   async def test_round_kind_is_primary_for_a_normal_first_send(pool) -> None:
       # arrange: ONE sent_to_lab event for this send_id, is_retake=False/absent
       contact_id, send_id = await _seed_normal_send(pool)
       service = DoctorDispatchService(pool, dispatcher=AsyncMock(), ...)
       kind = await service._round_kind_for_send(contact_id, send_id)
       assert kind == "primary"

   @pytest.mark.asyncio
   async def test_round_kind_stays_primary_after_a_duplicate_dispatch_retry(
       pool
   ) -> None:
       # arrange: the SAME send_id dispatched twice (simulating the F2-27
       # at-least-once retry) — the sent_to_lab event itself is written ONCE
       # (dispatch retries do not re-write sent_to_lab), so a duplicate
       # DISPATCH must not flip the round-kind read.
       contact_id, send_id = await _seed_normal_send(pool)
       service = ...
       first = await service._round_kind_for_send(contact_id, send_id)
       second = await service._round_kind_for_send(contact_id, send_id)
       assert first == second == "primary"
   ```
   Run: `pytest tests/apps/potential/services/test_doctor_dispatch.py -k
   round_kind_is_primary -v`. **Expected outcome (RED-FIXTURES gate,
   PROVEN this session, not assumed):** ran the equivalent read-path
   reasoning against the current `_round_kind_for_send` SQL
   (`doctor_dispatch.py:579-586`) — the query reads the LATEST `sent_to_lab`
   event's `is_retake` flag for that `send_id`; since a normal first send
   writes exactly ONE `sent_to_lab` event with `is_retake` absent/false, and
   fix-1's dispatch-level dedup (`_already_sent` SELECT-then-skip,
   `doctor_dispatch.py:588-599`) prevents a SECOND `sent_to_doctor` write, the
   query itself is ALREADY CORRECT for this exact scenario — **this test is
   expected to PASS on the first run**, which is the honest outcome per the
   RED-FIXTURES gate's own carve-out ("an already-green 'failing' fixture
   voids the TDD step" — so this is written as a REGRESSION-PROVING test, not
   a TDD red/green pair; its Definition of Done is "stays green forever",
   converting the ledger's ambiguous "разобрать метку раунда" into a
   permanent guard rather than a speculative fix). If Execute's actual run
   surfaces a genuine RED here (a live gap fix-1 did not close), Execute
   fixes `_round_kind_for_send` in the SAME commit, TDD-style, and this plan's
   assumption is documented as corrected in the commit message.
2. RED — anketa file-numbering, `test_delivery_composer.py`:
   ```python
   def test_anketa_files_get_delivery_items_on_a_primary_round() -> None:
       cs = _set(_anketa([_file("a1"), _file("a2")]))
       messages = compose_delivery(cs, round_kind="primary")
       anketa_msg = messages[-1]
       assert len(anketa_msg.items) == 2

   def test_anketa_files_are_skipped_only_on_a_genuine_secondary_round() -> None:
       cs = _set(_anketa([_file("a1")]))
       messages = compose_delivery(cs, round_kind="secondary")
       assert all(not m.items or m.caption != "<b>Анкета</b>" for m in messages)
   ```
   Run: expect the FIRST test to PASS already (confirmed by reading
   `compose_delivery`, `delivery.py:205-212` — anketa items ARE included
   when `round_kind != "secondary"`) — same honest-green outcome as step 1,
   documented as a regression-proving test, not a TDD pair. The SECOND test
   is the existing, already-correct behaviour, pinned for the first time.
3. Regression: `pytest tests/apps/doctor/services/test_delivery_composer.py
   tests/apps/potential/services/test_doctor_dispatch.py -x` → PASS.

**Definition of Done:** the round-kind and anketa-numbering behaviours the
ledger flagged as broken are PROVEN correct under fix-1's already-shipped
idempotency layer, with permanent regression tests closing the gap for good;
IF Execute's real run disagrees with this plan's read-only analysis, the
task's Definition of Done is amended to "fixed in this commit" per the
TDD discipline — the plan does not pre-judge a result it can verify at
Execute time with a real Postgres-backed test.

**Logging:** none new (this task only adds tests).

**Risk / rollback:** test-only (mostly); any production fix triggered by a
genuine red is scoped to `_round_kind_for_send`'s SQL, trivially revertable.

---

### Task 11 — ONE naming source + universal rename-on-delivery (F2-55-доп-2, file renaming)

**Files:** `apps/doctor/services/delivery.py` (new `_panel_filename` helper +
extend `DeliveryItem`/`_resolve_photo`/`_resolve_video` + new
`_resolve_document`) · `apps/doctor/services/board_service.py`
(`_album_media`, `_send_by_kind` — thread `filename` through) ·
`tests/apps/doctor/services/test_delivery_composer.py` ·
`tests/apps/doctor/services/test_delivery_sender.py` (existing).

**Interfaces:**
- `_panel_filename(label_ru: str, kind: Literal["photo","document","video"])
  -> str` — pure function, the ONE naming source: sanitizes `label_ru` for a
  filesystem-safe name (strip `/\:*?"<>|`, collapse whitespace) and appends
  the extension by kind (`.pdf` for document, `.jpg` for photo, `.mp4` for
  video — matching the ledger's own examples: «Общий анализ крови +
  СОЭ.pdf», «УЗИ видео.mp4»). Reused by BOTH the delivery renaming (this
  task) AND — unchanged, no new call — the EXISTING checklist label source
  (`header.checklist`), since `label_ru` IS `slot.label_ru` IS the checklist
  string already (clarify-log #6 — no new plumbing needed to unify the
  source, they are ALREADY the same string; this task's job is purely to
  make the FILE rename reuse that string).
- `DeliveryItem` gains `label_ru: str` (additive — the slot's label, threaded
  from `_items(slot)` which already has `slot.label_ru` in scope, verified by
  reading `delivery.py:62-71`).
- `_resolve_photo`/`_resolve_video` pass `filename=_panel_filename(item.
  label_ru, item.kind)` to their `DeliveryItem(..., upload_path=str(dest))`
  construction is UNCHANGED (upload_path stays the temp path); the FILENAME
  is a NEW field on `DeliveryItem` (`display_filename: str | None = None`)
  read by `_album_media`/`_send_by_kind` when constructing `FSInputFile`.
- NEW `_resolve_document` (mirrors `_resolve_photo`'s shape exactly, minus
  the kind-conversion — a document stays a document, only the byte source
  changes from file_id-reuse to a fresh GCS download so the filename can be
  set): every delivery item, REGARDLESS of kind, now goes through a
  `_resolve_*` step (the `_deliver_one` dispatch in `board_service.py`
  currently only resolves non-documents inside a mixed pack, and ANY item
  outside a mixed pack — including every single-file document — rides by
  raw `file_id` with no rename possible; this task extends resolution to
  EVERY item, always).
- `_album_media`/`_send_by_kind`: `FSInputFile(it.upload_path,
  filename=it.display_filename)` when `upload_path` is set (always, after
  this task), replacing the current `it.file_id` string fallback entirely
  for delivery-to-doctor sends (the LAB→doctor collected-set files, not the
  lab's own board cards — scope confirmed: this task touches ONLY
  `apps/doctor/services/{delivery,board_service}.py`, not
  `apps/lab/services/board_service.py`, which keeps its own file_id-reuse
  for lab-internal renders per the design's own "F2-55 core… fix-1" scope
  line, unaffected here).

**TDD steps:**

1. RED — `test_delivery_composer.py`:
   ```python
   def test_panel_filename_uses_the_checklist_label() -> None:
       assert _panel_filename("Общий анализ крови + СОЭ", "document") == \
           "Общий анализ крови + СОЭ.pdf"

   def test_panel_filename_sanitizes_unsafe_characters() -> None:
       assert _panel_filename("УЗИ: малого таза?", "photo") == \
           "УЗИ малого таза.jpg"

   def test_delivery_items_carry_their_slot_label() -> None:
       cs = _set(_analysis("cbc", "Общий анализ крови + СОЭ", files=[_file("f1")]))
       messages = compose_delivery(cs)
       assert messages[0].items[0].label_ru == "Общий анализ крови + СОЭ"
   ```
   Run: `pytest tests/apps/doctor/services/test_delivery_composer.py -k
   panel_filename or carry_their_slot_label -v` → FAIL (`_panel_filename`
   does not exist; `DeliveryItem` has no `label_ru` field, confirmed by
   reading the dataclass, `delivery.py:38-51`).
2. GREEN — add `_panel_filename` + `label_ru` field (threaded from `_items`).
   Run → PASS.
3. RED — `test_delivery_sender.py` (the sender-level test, find its exact
   fixture shape by reading the file first):
   ```python
   @pytest.mark.asyncio
   async def test_single_document_is_reuploaded_with_the_panel_filename(
       tmp_path,
   ) -> None:
       blob = AsyncMock()
       board = AsyncMock()
       service = DoctorDeliveryService(board=board, blob=blob)
       item = DeliveryItem(file_id="f1", kind="document", size_bytes=100,
                            gs_uri="gs://x/f1", label_ru="Группа крови")
       await service._deliver_one(cfg, 1, 2, DeliveryMessage(items=(item,), caption=""))
       board.post_to_topic.assert_called_once()
       posted_items = board.post_to_topic.call_args.kwargs["items"]
       assert posted_items[0].display_filename == "Группа крови.pdf"
   ```
   Run → FAIL (`_deliver_one`'s `len(items) < 2 or not has_document` fast
   path posts the RAW item with no resolution — confirmed by reading
   `_deliver_one`, `delivery.py:254-298` — a single document never enters the
   resolve branch today).
4. GREEN — remove the `len(items) < 2 or not has_document` fast-path
   shortcut for single items (or extend it to still resolve-for-filename even
   when no re-upload would otherwise be needed) — every item, single or
   packed, now resolves through `_resolve_photo`/`_resolve_video`/
   `_resolve_document` before posting. Run → PASS.
5. Regression: `pytest tests/apps/doctor/ -x` → PASS (this is the highest-
   blast-radius task in the plan — EVERY existing delivery test that asserted
   a specific `file_id`/no-download behaviour for a single/document item must
   be re-examined; grep first: `grep -rn "upload_path is None" tests/apps/
   doctor/` to find every test currently relying on the file_id-reuse
   shortcut, and update each to expect the new download+rename path).

**Definition of Done:** every file delivered to a doctor rides a fresh
upload with its panel-position filename (checklist label + kind-derived
extension); `_panel_filename` is the ONE naming source reused by nothing
else (the checklist string itself needs no change — it already IS the
source); a GCS download failure degrades EXACTLY as `_resolve_photo` already
degrades today (post the original file_id, unrenamed, `doctor_delivery_
photo_fallback`-style WARNING) — never blocks dispatch.

**Logging:** extend `doctor_delivery_photo_fallback`'s sibling pattern with
`doctor_delivery_document_fallback` (WARNING, same shape) for the new
document-resolve failure path.

**Risk / rollback:** this is the plan's largest blast-radius change (every
doctor delivery now re-downloads+re-uploads instead of reusing file_ids) —
mitigated by reusing the EXACT existing degrade-on-failure pattern
(`_resolve_photo`), so a GCS outage degrades to today's behaviour (unnamed,
file_id-reused) rather than failing dispatch. A revert restores file_id
reuse entirely; no data loss (GCS objects are untouched, only the delivery
CALL changes).

---

### Task 12 — Full delivery message order + both-variant summaries (F2-55-доп-2 format)

**Depends on Task 11.**

**Files:** `apps/doctor/services/delivery.py::compose_delivery` (message
order + captions) · `apps/doctor/services/board_service.py` (album chunking
≤10, unchanged shape, verify) · `tests/apps/doctor/services/
test_delivery_composer.py`.

**Interfaces:** `compose_delivery` is REWRITTEN to the exact order + caption
shapes from the ledger (§F2-55-доп-2, read in full at Execute before writing
a single line — the plan does not re-derive the RU wording, it CITES the
ledger as the verbatim source per rider R1):
1. Pinned passport card (unchanged, `board_service.py`'s existing job, not
   `compose_delivery`'s).
2. Analyses packs ≤10 items each, captions ONLY on the caption slot (blank on
   non-last packs) — ALREADY the shape `_clean_analyses_messages` produces
   (`delivery.py:147-160`), confirmed correct, EXCEPT the caption text itself
   changes shape (see below).
3. LAST analyses pack carries the summary (moved from FIRST — already fixed
   by fix-1's F2-55 core per `core.md`'s "Album caption position" section;
   `compose_delivery`'s CALLER (`board_service.py::_post_items`) already puts
   the caption on the caption-bearing chunk via `_post_album`'s F2-55 fix —
   confirmed; `compose_delivery` itself puts the caption on the FIRST message
   of the `_clean_analyses_messages` list, which `_post_items` then correctly
   places on the LAST wire-level album chunk ONLY IF the analyses fit in a
   SINGLE `DeliveryMessage`/chunk — verify by reading `_post_items`'s chunking
   loop (`board_service.py:1192-1224`): each `DeliveryMessage` from
   `compose_delivery` becomes its OWN wire post/album (NOT re-chunked across
   messages), so `_clean_analyses_messages`'s OWN internal caption-on-first
   logic (`delivery.py:154-159`) is the one that needs the F2-55-доп-2 fix:
   change `caption if start == 0 else ""` to `caption if start ==
   len(range(0, len(items), _ALBUM_MAX)) - 1 else ""` (caption on the LAST
   chunk, not the first) — closing a residual F2-55 gap fix-1's own fix
   missed at the COMPOSER level (fix-1 fixed the WIRE-level `_post_album`
   caption position; this composer-level chunk loop independently decides
   WHICH `DeliveryMessage` carries the caption BEFORE it ever reaches
   `_post_album`, and still puts it on chunk 0 today — confirmed by reading
   this exact loop this session).
4. Caption text itself: header line `«🩸 Анализы — N позиций ✅ все в норме»`
   (normal variant) or `«🩸 Анализы — N позиций ⚠️ K отклонений»` (deviation
   variant, ⚠️ lines FIRST with value+norm, deviating item never repeated in
   the norm groups), space-separated (no `·`), grouped by MEDICAL CATEGORY
   (Кровь и моча / Мазки / TORCH / Гормоны / … — the exact category-to-slot
   mapping is read from the ledger's own worked example, §F2-55-доп-2, and
   from `apps/lab/features/board/panels.py`'s existing panel-item grouping,
   which ALREADY carries a category concept per slot — grep-verify
   `panels.py` for a category/group field before inventing a new one).
5. УЗИ moves to Task 13 (separate task — the one-album-with-video-last shape
   is substantial enough to isolate).
6. Анкета pack: digest format (hard facts only) — read from anketa's
   `CollectedSlot`/parsed fields; verify what STRUCTURED anketa data exists
   today (`grep -rn "anketa" apps/lab/models/ apps/lab/features/board/
   panels.py` — if anketa is captured as unstructured document images with NO
   parsed age/births/etc. fields, the digest CANNOT be composed from
   structured data and this sub-item's scope is "digest of WHATEVER
   structured anketa fields the lab vision-reader already extracts" — verify
   at Execute via the grep above BEFORE writing the digest composer, and if
   no structured anketa fields exist yet, this sub-item is NOT DONE and
   escalated in the hand-off rather than faked).

**TDD steps:**

1. RED — the deviation-caption ⚠️-first shape:
   ```python
   def test_clean_analyses_caption_with_deviations_shows_warnings_first() -> None:
       normal = _analysis("cbc", "ОАК", files=[_file("f1")],
                           parameters=(_norm("Гемоглобин"),))
       deviating = _analysis("glucose", "Глюкоза", files=[_file("f2")],
                              parameters=(CollectedParameter(
                                  name="Глюкоза", value="14.9", unit="ммоль/л",
                                  reference="3.9-5.6", flag="above"),))
       messages = compose_delivery(_set(normal, deviating))
       caption = next(m.caption for m in messages if m.caption)
       lines = caption.split("\n")
       assert lines[0] == "🩸 Анализы — 2 позиции ⚠️ 1 отклонение"
       assert "⚠️ Глюкоза: 14.9 ммоль/л — норма 3.9–5.6" in lines[1]
       assert "Глюкоза" not in "\n".join(lines[2:])  # never repeated in the norm groups
   ```
   Run: `pytest tests/apps/doctor/services/test_delivery_composer.py -k
   deviations_shows_warnings_first -v` → FAIL (today's
   `_clean_analyses_messages` builds ONLY the "всё в норме" caption shape,
   confirmed by reading `delivery.py:147-160` — there is no deviation
   variant at all today; deviations currently ride as fully separate
   messages via `_deviation_analysis_message`, `:163-173`, not integrated
   into the ONE summary the ledger now asks for).
2. GREEN — rewrite `_clean_analyses_messages`/`compose_delivery` to compose
   the ONE combined analyses summary (both normal and deviating items
   together, per the ledger's explicit merge — "отклонившийся анализ в
   группе нормы НЕ повторяется"), grouped by category, ⚠️ lines first.
3. RED — the caption-on-last-chunk fix (item 3 above):
   ```python
   def test_clean_analyses_caption_rides_the_last_chunk_when_split() -> None:
       slots = [_analysis(f"a{i}", f"Анализ {i}", files=[_file(f"f{i}")],
                           parameters=(_norm(f"Анализ {i}"),)) for i in range(12)]
       messages = compose_delivery(_set(*slots))
       clean_msgs = [m for m in messages if m.items and not m.items[0].kind == "video"]
       assert clean_msgs[0].caption == ""
       assert clean_msgs[1].caption != ""
   ```
   Run → FAIL (today's chunk loop puts the caption on `start == 0`, verified
   `delivery.py:154-159`).
4. GREEN — flip to the last chunk. Run → PASS.
5. Anketa digest: run the grep from the interface note FIRST
   (`grep -rn "anketa" apps/lab/models/ apps/lab/features/board/panels.py`);
   write the digest composer ONLY if structured fields exist, with a RED
   test per field the ledger names (`Возраст`, `Беременностей`, `Родов`,
   `Прерываний`, `Кесарево`, `Рост/вес`, `Хронические`, `Операции`,
   `Аллергия`, `Курение/алкоголь/наркотики`) — else document the gap in the
   hand-off's NOT DONE section (per CLAUDE.md "Evidence or it didn't happen"
   — do not fabricate a digest from data that does not exist).
6. Regression: `pytest tests/apps/doctor/services/test_delivery_composer.py
   -x` → PASS.

**Definition of Done:** the analyses summary is ONE combined caption (normal
+ deviations merged, ⚠️ first, space-separated, category-grouped), riding the
LAST chunk when split across ≤10-item packs; the anketa digest either ships
(structured fields exist) or is explicitly NOT DONE with the grep evidence
recorded (never fabricated).

**Logging:** none new.

**Risk / rollback:** caption-text-only change (once Task 11's renaming
lands, this task never touches file transport, only strings) — safely
revertable.

---

### Task 13 — УЗИ one-album, video last, full text as caption (F2-55-доп-2 УЗИ)

**Depends on Task 11, Task 12.**

**Files:** `apps/doctor/services/delivery.py::_main_uzi_message` ·
`apps/doctor/services/board_service.py` (album ordering — video must be the
LAST item in the album, confirmed already true today since
`_main_uzi_message`'s `items = tuple(video_items + clean_blank_items)` puts
VIDEO FIRST — this is backwards vs the ledger's explicit "видео ФАЙЛОМ
последним элементом") · `tests/apps/doctor/services/test_delivery_composer.py`.

**TDD steps:**

1. RED:
   ```python
   def test_main_uzi_message_puts_the_video_last_in_the_album() -> None:
       clean = _us("us_pelvis", "Малый таз",
                    files=[_file("blank1", kind="document"),
                           _file("vid1", kind="video")])
       msg = _main_uzi_message([clean])
       assert msg.items[-1].kind == "video"

   def test_main_uzi_caption_carries_the_full_uzi_text_including_findings() -> None:
       clean = _us("us_pelvis", "Малый таз", files=[_file("vid1", kind="video")],
                    parameters=(CollectedParameter(name="Эндометрий", value="8",
                                                    unit="мм", reference="", flag="normal"),))
       finding = _us("us_kidney", "Почки", files=[_file("f2")], has_finding=True,
                      conclusion="признаки пиелонефрита", recommendation="консультация нефролога")
       msg = _main_uzi_message([clean, finding])
       assert "⚠️ 1 с находками" in msg.caption
       assert "⚠️ **Почки:** признаки пиелонефрита" in msg.caption or \
              "⚠️ Почки: признаки пиелонефрита" in msg.caption
       assert "Рекомендовано: консультация нефролога" in msg.caption
   ```
   Run: `pytest tests/apps/doctor/services/test_delivery_composer.py -k
   uzi_message -v` → FAIL — the FIRST test fails today (`items = video_items
   + clean_blank_items` puts video FIRST, confirmed `delivery.py:110`); the
   SECOND fails because today's `_main_uzi_message` NEVER merges finding
   slots into the main message at all — findings ride as fully SEPARATE
   messages (`_finding_uzi_message`, called separately in `compose_delivery`
   line 194) — the ledger's F2-55-доп-2 asks for ONE combined УЗИ album (5
   PDFs + video) with ALL findings folded into ITS caption, superseding the
   separate-finding-message shape.
2. GREEN — rewrite `_main_uzi_message` to: (a) order `clean_blank_items +
   video_items` (blanks first, video LAST — flip today's order); (b) accept
   ALL ultrasound slots (not just clean ones) and compose ONE caption merging
   clean labels + finding lines (⚠️ + verbatim conclusion + Рекомендовано),
   removing the separate `_finding_uzi_message` call from `compose_delivery`
   (fold its logic INTO `_main_uzi_message`). Update `compose_delivery` to
   drop the `messages.extend(_finding_uzi_message(...) for s in ultrasound if
   s.has_finding)` line (now redundant).
3. Regression: `pytest tests/apps/doctor/services/test_delivery_composer.py
   -x` → PASS (this removes `_finding_uzi_message` as a SEPARATE message —
   grep first for any existing test asserting the OLD separate-message shape
   and update it to the new merged shape).

**Definition of Done:** exactly ONE УЗИ album per round (5 PDFs + video last,
document-kind per Task 11's rename), one caption carrying the full text
(clean summary + all findings verbatim + Рекомендовано), matching the ledger
verbatim.

**Logging:** none new.

**Risk / rollback:** removes a message-count guarantee some downstream
reader might count on — grep `_finding_uzi_message` repo-wide before
deleting to confirm no other caller exists (`grep -rn
"_finding_uzi_message" apps/`) — confirmed this session: the ONLY caller is
`compose_delivery` itself, so removal is safe.

---

### Task 14 — Auto-crosscheck: 8 corpus-backed checks at package assembly (F2-58)

**Depends on Task 10 (anketa-as-file), Task 12 (summary slot for ⚠️ lines).**

**Files:** NEW `apps/doctor/services/crosscheck.py` · wired into
`apps/doctor/services/delivery.py::compose_delivery` (or the adapter,
`doctor_link.py::dispatch_case`, whichever has BOTH the passport data and
the anketa's parsed fields in scope — verify at Execute which layer holds
passport DOB/name, since `CollectedSet` today carries `passport_name` but the
passport's DATE OF BIRTH lives in `apps/potential`'s contact model,
`libs/models/contact.py` — this crosscheck needs a NEW read across that
boundary, via the EXISTING `libs/doctor_link` seam, not a new cross-app
import) · `tests/apps/doctor/services/test_crosscheck.py` (new file).

**Interfaces:** `crosscheck(cs: CollectedSet, *, passport: PassportFacts,
anketa: AnketaFacts | None) -> tuple[str, ...]` — pure function, returns
ordered ⚠️ lines (empty tuple = no discrepancies). `PassportFacts`/
`AnketaFacts` are NEW frozen dataclasses carrying exactly the fields the 8
checks need (name, dob-derived age, prior-program flag) — populated by a NEW
method on the EXISTING `CaseHistoryReader`/`DoctorDispatcher` seam
(`libs/doctor_link/__init__.py`) so `apps/doctor` never imports
`apps/potential` directly (the boundary drift-lock this repo enforces
everywhere — confirmed via `libs/doctor_link`'s own docstring: "Imports:
stdlib … `libs.lab_link` … `libs.models.enums` … ONLY — drift-locked").

The 8 checks (verbatim from the ledger table, §F2-58):
1. ФИО on every blank = passport, letter-for-letter.
2. Age/DOB: anketa vs passport.
3. Scar/C-section/surgery: УЗИ ↔ anketa.
4. Weight: anketa vs actual (out of scope — no "actual weight" data source
   exists anywhere in the repo, confirmed by grep `grep -rln "weight\|вес"
   apps/potential/models/ apps/lab/models/` — **NOT DONE**, escalate in
   hand-off, do not fabricate).
5. IUD-on-УЗИ must be removed before УЗИ (out of scope — no IUD/spiral field
   exists in any model today, confirmed by the same grep pattern for
   `спираль\|iud` — **NOT DONE**, escalate).
6. Blank dates: freshness/future/consistency (ALREADY EXISTS per the ledger's
   own note "свежесть уже есть" — verify via `grep -rn "freshness\|свежест"
   apps/lab/` and cite the existing check, no new code).
7. Prior program participation flagged (available via `CaseHistoryReader.
   case_brain_facts` — the `history` field already carries this per
   `verdict.md`'s STATE description; wire a boolean extraction).
8. Completeness: эндометрий/фолликулы present (ALREADY partially covered by
   `_main_uzi_message`'s existing `no_endometrium_warn` — Task 13 extends
   this to also check follicles explicitly, per the ledger's "228/229 …
   222/229" corpus citation).

**TDD steps (one per REACHABLE check — checks 4 and 5 are NOT DONE per the
grep above, documented, not stubbed):**

1. RED — check 1 (ФИО match):
   ```python
   def test_crosscheck_flags_a_name_mismatch() -> None:
       cs = _set(_analysis("cbc", "ОАК", files=[_file("f1")]))
       passport = PassportFacts(full_name="Иванова Анна", dob=date(1990, 1, 1))
       # (the blank's own extracted name field — verify it exists on
       # CollectedSlot/CollectedFile before writing this check; if the OCR'd
       # blank name is not captured anywhere today, this check is ALSO NOT
       # DONE — verify via `grep -rn "extracted_name\|blank_name"
       # apps/lab/models/` before committing to this test)
       warnings = crosscheck(cs, passport=passport, anketa=None)
       assert any("ФИО" in w for w in warnings)
   ```
   **Execute-time gate:** run the grep named in the comment FIRST. If no
   per-blank extracted-name field exists, check 1 joins checks 4/5 as NOT
   DONE (the ledger itself hedges this one: "частично есть (вердикт «чужое
   имя»)" — meaning a PARTIAL mechanism already exists elsewhere, e.g. the
   vision reader's own name-mismatch classification — verify
   `grep -rn "чужое имя\|wrong_name" apps/lab/` and if a mechanism already
   exists THERE, this check's fix-4 duty is only to SURFACE that existing
   per-file signal into the cross-doc summary, not to re-implement name
   matching).
2. RED/GREEN for checks 2, 3, 7, 8 similarly — each gets its own test with a
   corpus-cited fixture (age mismatch, scar-in-УЗИ-not-anketa, prior-program
   flag, missing follicle count), following the SAME pattern: verify the
   underlying data exists (grep first), write the check, wire it into
   `compose_delivery`'s summary as an ⚠️-first line per Task 12's format.
3. Regression: `pytest tests/apps/doctor/services/test_crosscheck.py
   tests/apps/doctor/services/test_delivery_composer.py -x` → PASS.

**Definition of Done:** every REACHABLE check (data exists) ships with a
corpus-backed test; every UNREACHABLE check (checks 4, 5, and possibly 1 —
resolved at Execute per the gates above) is explicitly NOT DONE in the
hand-off with the grep evidence, never faked with a placeholder.

**Logging:** new event `doctor_crosscheck_warning` (INFO, keys `case_id`,
`check`, `detail`) — one line per fired check, added to
`logging-events.md`.

**Risk / rollback:** a new pure-function module with zero side effects
beyond string output — trivially revertable; the NOT-DONE checks carry zero
risk (they ship nothing).

---

### Task 15 — Knowledge-sync (docs) + case-bank confirmation

**Depends on:** every task above (final task).

**Files:** `docs/system/apps/doctor/core.md` · `docs/system/apps/doctor/
verdict.md` · `docs/system/apps/doctor/logging-events.md` ·
`.claude/skills/dry/cards-libs-telegram.md` (restamp `libs.telegram.
board_card`'s sha per Task 2) · `docs/development/conveyor-5-brain-case-bank.md`
(confirm-only, per §6 below — no edit expected).

**Steps (per harden-skill's `spec-template.md` self-review gate — read it in
full at Execute before editing):**
1. `core.md`: add the "Idempotent surface posting" section's sibling entry
   for `dispatch_date`/`question_ask_date` persistence (Task 1); update the
   "Album caption position (fix-1 F2-55)" section to note the fix-4
   caption-on-last-CHUNK closure (Task 12) and the rename-on-delivery
   (Task 11); add a "Twin-card recreate (fix-4 F2-62)" section.
2. `verdict.md`: update the "Commit chain" section — remove the pin step
   (Task 4); add the 4th verdict kind to every table naming
   `approved`/`cure_first`/`rejected` (the "Screens ↔ files" table, the STATE
   description); add the "Composed-summary belt" section's render-side note
   (Task 5, composed_ru now RENDERED, closing the gap the section's own text
   flagged as fix-4's job).
3. `logging-events.md`: add every new event named in Tasks 4, 7, 9, 14
   (`doctor_card_copy_lost`, `doctor_delivery_missing_video`,
   `doctor_delivery_document_fallback`, `doctor_crosscheck_warning`) and
   remove `doctor_verdict_pin_failed` (retired, Task 4).
4. dry card restamp: `libs.telegram.board_card`'s card-scope sha (Task 2
   made the docstring's "doctor wires it fix-4" note true — update the
   verified-sha line to the Task 2 commit's short sha, per dry SKILL.md §1).
5. Case-bank confirmation (R1 — the plan's obligation to the polygon):
   re-read `conveyor-5-brain-case-bank.md` lines 451-514 (already done this
   session, §1.1) — confirm NO edit is needed (every case-bank entry fix-4
   touches is ALREADY accurate against the shipped code, verified this
   session); if Execute's actual implementation diverges from this plan's
   assumptions in a way that changes the BRAIN-FACING contract (e.g. a
   different verdict-kind string than `preliminary_approved`), Execute
   updates the case-bank entry in the SAME commit (the case-bank file itself
   is `docs/development/**`, pre-authorized per `process.md`, NOT a brain
   file — editing IT is not a polygon-only action, only editing `ai/**` is).

**Definition of Done:** every doc named above matches the shipped code
exactly; `docs/system/dry-symbols/` regenerated if any public symbol
signature changed (per dry SKILL.md's shard-freshness mechanism — run
whatever regeneration command `tooling/dry/` provides, confirm via
`tooling/dry/README.md` at Execute).

---

## 6. Case-bank duties (R1 — written now, verbatim, for the polygon)

Per design §4.4's "Case-bank duties" line: "delivery summary voice (groups,
never comma walls — entry exists); verdict vocabulary pin («предварительно
подходит») so the FACTS drift-lock starts guarding it."

- **Delivery summary voice**: entry ALREADY EXISTS —
  `conveyor-5-brain-case-bank.md` lines 451-468 ("Design decision:
  doctor-delivery formats…") — verified accurate against this plan's Tasks
  11-13 scope this session. **No edit needed.**
- **Verdict vocabulary pin**: entry ALREADY EXISTS — lines 493-505 ("Case:
  the doctor brain resurrected a rejected case…", the "New verdict vocabulary
  for doctor-2 first look" paragraph) and lines 507-514 ("Design anchor: the
  four doctor-flow cases…", "incl. «предварительно подходит» only on
  incomplete panels"). **No edit needed** — the code-side "drift-lock" this
  duty refers to is `tests/apps/doctor/test_brain_contract.py`'s
  `_VERDICT_KIND_PENDING` exemption (Task 3), which is the ENGINE-side half
  of this duty and ships in Task 3's own commit, mirroring the EXACT existing
  pattern for `_BRAIN_PENDING_ARGS` (F2-59) and `DecisionKind - {DONOR_ANSWER}`
  (F2-06) already in the same test file.

No NEW case-bank prose is owed by fix-4 — both duties are satisfied by
already-shipped case-bank text (from the 2026-07-22/23/24 acceptance-campaign
recording) plus this plan's engine-side drift-lock exemptions. This is
recorded here, verbatim, as the R1-mandated evidence trail — a future
reviewer checking "did fix-4 discharge its case-bank duty" finds the answer
in this section without re-deriving it.

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design §4.4 item and every ledger id (F2-08,
  F2-11, F2-55-доп-2, F2-56, F2-57, F2-58, F2-59, F2-60, F2-62, F2-64, F2-67,
  F2-68 case-2) maps to a task (§5.1 coverage map); terminology matches the
  codebase exactly (`DoctorVerdictKind`, `CaseRound`, `DoctorCaseSnapshot`,
  `board_caption`, `plan_hint_texts` — all read from source, none invented).
- [x] COMPLETENESS: PASS — §5.1 coverage map has zero orphan ledger items and
  zero orphan tasks; every branch the design's grill (§5, items 1-10) worries
  about that touches fix-4 (item 6, fix-5 stalls — N/A here; item 8, case
  bank half-contracts — closed §6) is addressed; NOT DONE items (F2-58 checks
  4/5/possibly-1, F2-55-доп-2's anketa digest) are explicit, not silently
  dropped.
- [x] GRANULARITY: PASS — 15 independently testable tasks, each with its own
  RED/GREEN steps, Definition of Done, and risk/rollback; no task bundles two
  unrelated ledger items except where the design itself couples them (F2-59 +
  F2-68's "never pinned" in Task 4 — same code site, same commit, explicitly
  justified in Task 4's own text).
- [x] DEPENDENCY: PASS — topological order in §5's diagram matches every
  task's own "Depends on" line (cross-checked this session, no contradiction
  found); `[P]` tasks (6, 7, 8, 9) verified independent of every other task's
  file list (no overlapping files with Tasks 1-5/10-14).
- [x] TESTABILITY: PASS — every task names the exact test file, the exact
  `pytest -k` run command, and the expected PASS/FAIL outcome; Tasks 10's
  two tests are the documented exception (expected-green regression proofs,
  not TDD pairs — explicitly reasoned, not hand-waved).
- [x] FRESH-EXECUTOR: PASS — every task's "Interfaces" section states exact
  signatures with defaults; every BLAST-GREP note gives the exact grep
  command AND its verified output this session, so a zero-context executor
  re-runs the same command and gets the same starting point, never guesses.
- [x] SAFETY: PASS — every task has a "Risk / rollback" line; the
  highest-blast-radius task (Task 11, universal rename-on-delivery) has the
  most detailed degrade-path analysis, reusing the EXISTING
  `_resolve_photo`-style fallback rather than introducing a new failure mode.
- [x] RELOCATIONS: N/A — no task moves or renames a file (confirmed: every
  task edits functions/adds fields IN PLACE; `git mv`/path changes: zero).
- [x] TESTABILITY / OBSERVABILITY: PASS — new events named per task (Tasks 7,
  9, 11, 14) with level + keys; Task 15 folds every one into
  `logging-events.md` in the same phase; tasks with no new event (1, 2, 3, 5,
  6, 8, 10, 12, 13) are pure render/data/test changes with no new I/O path,
  reasoned explicitly in §1.2's skill-audit paragraph, not silently skipped.
- [x] ERROR-SURFACING: PASS — every new ERROR-level log (Task 7's
  `doctor_card_copy_lost`, Task 9's `doctor_delivery_missing_video`) pages
  the existing `TelegramErrorHandler` topic (no new handler needed — the
  existing `logger.error()` → error-topic pipe is repo-wide, per
  `error-handling.md` §3); no new user-facing silent-failure path introduced.
- [x] GROUND-TRUTH: PASS — §4's External-API ledger covers the only two
  externally-sourced facts this plan depends on (`FSInputFile`'s signature,
  `BlobStore`'s Protocol), both live-verified this session with the exact
  command + output shown; every internal-codebase fact carries a file:line
  citation verified against an actual `Read` this session (2 citation errors
  found and fixed during this very gate — §6 below documents the process,
  not just the outcome).
- [x] CROSS-REFS: PASS — re-grepped every `Task [0-9]` reference after all
  edits (`grep -n "Task [0-9]"`, run twice — once before, once after the
  BLAST-GREP fixes); every reference points at a task that exists and whose
  content matches the claim (e.g. "Task 3 closes it" in Task 4 ↔ Task 3
  genuinely adds the enum member Task 4 depends on).
- [x] RED-FIXTURES: PASS — every fixture claimed RED was verified against the
  actual current source read this session (not assumed); Task 10's two
  fixtures are the documented exception, explicitly reasoned as
  regression-proofs rather than mislabeled as RED (the RED-FIXTURES gate's
  own carve-out for this exact shape).
- [x] PATH-PIN: PASS — every cited path was verified to exist via `Read`,
  `grep`, or `find` this session; **2 line-number citation errors were found
  and corrected during this gate** (`compute_doctor_1st.py`'s guard line
  110, not 116; `delivery.py`'s video-order line 110, not 109) — the gate
  did its job; one path (`tests/apps/doctor/features/board/test_card_ops.py`)
  is explicitly marked "no such file exists today — created by this task"
  per the gate's own allowed shape for a not-yet-existing path.
- [x] BLAST-GREP: PASS — **2 real gaps were found and fixed during this
  gate**: (1) `plan_hint_texts` has 3 call sites, not 2 (`formatting.py:122`
  was missed on the first pass — added to Task 6 with its own test); (2)
  `board_caption`/`record_round` signature changes were re-examined against
  ALL their callers (5 and 9 respectively, verified via fresh `grep`), and
  both were redesigned to avoid breaking any of them (`board_caption`:
  `_question_caption` explicitly excluded and inlined instead;
  `record_round`: the new param defaults to `None`). No DI/container graph
  changes exist in this plan (confirmed — no task adds a Dishka provider or
  `container.get` call), so the container-specific sub-checks are N/A.
- [x] REUSE-CATALOG: PASS — §1.1 names the cards read (all 6 dry shards,
  MANDATORY per SKILL.md §4) and the nearest component per new concept
  (`board_card` for layout, `media_albums`/`dm_files` considered and
  correctly NOT reused for Task 11's local rename need, per the dry ladder's
  2nd-consumer rule); the reuse-probe was RE-RUN this session for the 2
  genuinely new concepts (crosscheck, twin-card recreate) with its exact
  output quoted, confirming build-new is honest for both.
