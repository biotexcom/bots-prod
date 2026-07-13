---
name: dry
description: Catalog of this repo's reusable components (dry-mechanism cards) + the reuse-ladder rules + the naming glossary. Use when designing or planning ANY new module, helper, service, renderer or handler — BEFORE writing new code — to check what already exists; when NAMING any new public symbol (function, method, class, constant) — the «Naming is the search key» glossary maps concepts to canonical name shapes so the reuse probe can find the code later; when deciding whether to extract duplicated code (rule of three), merge two similar blocks, promote a component to common/ or libs/, or demote one; and when judging wrong-abstraction risk. Consult it at every Design/Plan reuse moment even when nobody says «dry», «reuse» or «duplicate» — proposing a new component without reading the cards is the exact failure this skill prevents.
---

# dry — the component catalog + reuse ladder

## 1. What this is

The curated half of the `tooling/dry/` code-reuse mechanism (machinery + gate:
`tooling/dry/README.md`; generated consumer counts: `docs/system/dry-registry.md`).
Cards below describe components that already exist so that new code is written
INTO them, not beside them.

- **Read the cards BEFORE proposing new code** at Design and Plan — a threshold
  hit inside the phase's own code becomes the plan's FIRST task (preparatory
  refactor); Execute never writes the 3rd duplicate — it extracts on the spot,
  in its own commit.
- **A card update ships in the SAME commit as the component change** it
  documents (CLAUDE.md standing exception 3 — this skill is edited autonomously).
- Card keys are DOTTED MODULE PATHS (= registry component keys, grimp
  granularity). A method-level helper is documented INSIDE its module's card,
  never as its own key. Numbers (consumer counts) live ONLY in the registry —
  never copy them into cards.
- **Card scope line (optional, recommended):** directly after the path line a
  card MAY carry ``**Card scope:** paths `a.py`, `b.py` · verified `<short-sha>` ``
  — the paths the card's claims were verified against and the commit they were
  verified at. `tooling/dry/cards_freshness.py` (check.sh step 7c) reports a
  stamped card STALE once any scope path changes after its sha — restamp after
  re-reading. Cards without the line report as "unstamped" (no back wall).

## 2. Reuse ladder

**Two axes — do not conflate.** SIZE (function → class → module → package)
grows when code BLOATS — judged by ruff thresholds (`C901` complexity 10 ·
`PLR0912` branches 12 · `PLR0913` args 8 · `PLR0915` statements 50) + the
1000-line file cap, ratcheted shrink-only in `tooling/dry/size-baseline.json`.
PLACE (feature → `<proj>/common/` → `libs/`) grows with CONSUMERS — computed by
the registry. Independent axes.

**PLACE rules (mechanical, not owner decisions):**
1. 2nd consumer in one project = MAY extract (if same meaning); 3rd = MUST
   (rule of three — Fowler/Roberts).
2. 2nd PROJECT needs it = MUST move to `libs/` immediately — no counter;
   cross-project imports are forbidden, so `libs/` is the only legal path.
3. External-repo consumer → standalone lib: FROZEN (single repo, recorded so
   nobody "improves" it).
4. DEMOTION: a `libs/` module with single-project consumers for 1 month →
   do-or-drop, move via `/prove-pure-move`. The registry's ⬇️ list is
   report-only — a human files the `### dry` backlog row.

**Extraction floor:** below the detector floor (~4 similar lines / 100 tokens)
do NOT extract — even the radar stays silent. EXCEPTION: a business rule is
extracted however short.

**Wrong-abstraction tripwire (Sandi Metz):** if merging two similar blocks
requires per-consumer params/branches in the shared code — NOT one component,
do not merge; record the verdict in the card's "NOT for" field once. Cure for an
existing wrong abstraction = inline back into callers, delete unused branches.

**Per-stage principles are pointers, not copies:** structure/placement →
`python-layered-architecture`; abstractions → `python-design-patterns`;
line-level style → PEP 8 / `python-idioms`.

**When improvements STOP:** all locks green + not a ladder candidate = done.
Do not polish further.

## 3. Naming is the search key

A public symbol's NAME is how the next author (and the reuse probe) will find
it — a name encodes the CONCEPT, not the mechanics: `mime_for_kind`, not `_m`;
`resolve_kind_via_chain`, not `_walk`. Before naming a new public symbol, scan
the glossary below: if the concept has a canonical term, use its shape.

- **Good / bad:** `build_report(day)` (concept: build a surface) vs
  `mk_rep(d)` (unsearchable); `wait_days_for_track(track)` (map value→value)
  vs `calc(t)`.
- **Enforcement is advisory** — review judgement at Design/Plan/Execute, not a
  linter; the payoff is that `reuse_probe` queries (EN or RU) actually match
  your symbol next phase.

| concept | canonical term | synonyms | RU query aliases |
|---|---|---|---|
| build/render a surface | `build_*` / `render_*` | format, compose | собрать, отрисовать |
| map value→value | `<x>_for_<y>` | mapping, lookup | маппинг, соответствие |
| walk a chain/history | `*_via_chain` / `walk_*` | traverse, fold | цепочка, обход |
| guard/validate | `ensure_*` / `validate_*` | check, verify | проверка |

(Seed table — grows opportunistically; each row = one concept, one canonical
term. `tooling/dry/probe/glossary.py` parses this exact 4-column table — keep
the header row intact.)

## 4. Cards

### apps.lab.features.board.card_ops
`apps/lab/features/board/card_ops.py`
**Card scope:** paths `apps/lab/features/board/card_ops.py` · verified `be9f6869`
- **Use when:** posting or repainting a lab checklist card (board or topic) —
  the ONE card post/edit site; every caption edit in `apps/lab` MUST route here
  (ast-grep rule `use-card-ops-edit-card-caption`).
- **Extension points:** `log_event` (per-caller warn event name);
  `edit_card_caption_raw(sender, group_id, message_id, caption, kb)` for
  precomputed caption+keyboard paths — `kb=None` strips the keyboard (tombstone
  path); the single `_CARD_PARSE_MODE = "HTML"` constant.
- **NOT for / do not merge with:** plain operator/verdict/ladder/dialog text —
  those keep a None parse mode at their own sites (frozen by the parse-mode
  boundary drift-lock `tests/apps/lab/features/board/test_card_parse_mode_boundary.py`).
- **Example** (from `send_service._edit_board_card`):
  `await edit_card_caption(self._sender, group_id=group_id, message_id=send.board_message_id, send=send, snapshot=snapshot, place="board", expanded=False, jump_url=jump_url, has_topic=has_topic, manager=manager)`

### apps.lab.services.board_service
`apps/lab/services/board_service.py`
**Card scope:** paths `apps/lab/services/board_service.py` · verified `be9f6869`
- **Use when:** a lab send needs its pinned passport-card anchor posted into a
  personal topic — `post_topic_anchor(send, cfg, thread_id, snapshot, manager,
  *, restored)` is THE reuse surface (shared by lazy open_topic
  create/rebuild AND the eager create_send path). A method never gets its own
  card key — it is documented here, inside its module's card.
- **Extension points:** `restored=` flag switches the restored-header variant;
  the anchor is persisted as the topic header (repo side) so callers never
  hand-manage message ids.
- **NOT for / do not merge with:** —
- **Example** (from `open_topic`):
  `await self.post_topic_anchor(send, cfg, thread_id, snapshot, manager, restored=prior)`

### libs.core.uzbek_latin
`libs/core/uzbek_latin.py`
**Card scope:** paths `libs/core/uzbek_latin.py` · verified `f3524c54`
- **Use when:** Uzbek text written by a BRAIN is about to be stored or shown to a
  person — call `guard_uzbek_latin(text, **log_fields)` at that seam. It returns
  Latin-only text, is silent on clean input, logs `uzbek_latin_guard_fired` (INFO)
  on a real correction and `uzbek_latin_guard_dropped_char` (WARNING) first if it
  had to DELETE an unmapped codepoint. Measured: the brain leaks Cyrillic into its
  Uzbek line ≈1/3 of runs and no prompt wording stops it, so a NEW Uzbek surface
  must guard at its seam — the brain rule alone is not a guarantee.
- **Extension points:** `latinize_uzbek` (pure, no logging) for a non-seam caller;
  `contains_cyrillic` / `unmapped_cyrillic` for a check without a rewrite. The
  `_CYRILLIC_RANGES` table covers all 507 Cyrillic codepoints (property-tested
  against a `unicodedata` oracle — never re-derive it from a single block).
- **NOT for / do not merge with:** machine payloads and Russian text. `[[FACTS:]]`
  JSON is DB-cross-checked and carries the girl's own Russian name; medical
  `Parameter` values are verbatim off a Russian form; a `ru` turn is legitimately
  Cyrillic. Guard the human-visible Uzbek halves ONLY — the caller decides by the
  turn's resolved OUTPUT-LANGUAGE, never by sniffing the text.
- **Example** (from `brain_dialog._guard_uz_output`):
  `guard_uzbek_latin(body, field="body", **log_extra)`

### libs.telegram.group_sender
`libs/telegram/group_sender.py`
**Card scope:** paths `libs/telegram/group_sender.py` · verified `be9f6869`
- **Use when:** ANY send/edit into a forum group — the ONE flood-aware gateway
  (per-chat FIFO paced at ~20 actions/min, RetryAfter pauses the whole queue,
  no-op edit suppression, same-message edit coalescing). Never call
  `bot.send_*`/`bot.edit_*` directly for group traffic.
- **Extension points:** `send_message/photo/document/video`,
  `edit_message_text/caption/reply_markup`, `pin_chat_message`;
  `message_thread_id` accepts the General pseudo-id and translates it to the
  wire-correct `None` (`_general_to_none`, F-2A-1).
- **NOT for / do not merge with:** demote VETOED — owner 2026-07-08: the doctor
  project (conduit) becomes its 2nd consuming project soon, so `libs/` is
  the correct home per PLACE rule 2; the registry's machine ⬇️ candidate line
  for this module is expected and stays report-only — do NOT file a `### dry`
  backlog row for it.
- **Example** (from `card_ops.post_card_photo`):
  `await sender.send_photo(group_id, photo, message_thread_id=thread_id, caption=..., reply_markup=..., parse_mode="HTML")`

### libs.vision.prompt
`libs/vision/prompt.py`
**Card scope:** paths `libs/vision/prompt.py` · verified `be9f6869`
- **Use when:** any vision eye (Gemini / Claude / a future third) needs the
  JSON-extraction preamble — prepend `NEUTRAL_VISION_PROMPT` to the per-file
  prompt. One constant, every eye imports it (fix-4 grill §5.3b parity).
- **Extension points:** the doc_type vocabulary inside the constant —
  drift-locked by `tests/libs/vision/test_doc_type_vocabulary.py`.
- **NOT for / do not merge with:** per-surface BRAIN prompts (`ai/`), the
  per-file caller `prompt` argument.
- **Example** (from `gemini_reader.read`):
  `f"{NEUTRAL_VISION_PROMPT}\n\n{prompt}"`

### libs.llm.capture.model
`libs/llm/capture/model.py`
**Card scope:** paths `libs/llm/capture/model.py` · verified `341d0e16`
- **Use when:** you need the brain-dialog capture vocabularies (`TurnKind`,
  `DialogOutcome`, `TurnActor`), the per-dialog `DialogMeta`, the `TurnRow`
  insert bundle, or `party_for_surface(surface)` — the conveyor-2 phase-2 append-only store's
  shared value types.
- **Extension points:** a new surface/party/outcome/kind is a NEW enum member
  (stored as text, no db enum); reserved §4.20 kinds join `TurnKind` additively.
  `registry_key` is the operator-scoped triple `(surface, dialog_key, operator_id)`
  (phase-3 Variant A — two operators in one topic get distinct dialogs).
- **NOT for / do not merge with:** `libs.models.enums.Surface` (the brain axis,
  imported here); the LLM ACCOUNTING vocabulary (`libs.llm.usage` — per-call
  cost, a different concept).
- **Example:** `DialogMeta(surface=Surface.QA, party="manager", flow_run_id=fid,
  initiator_id=tid).registry_key`.

### libs.llm.capture.repo
`libs/llm/capture/repo.py`
**Card scope:** paths `libs/llm/capture/repo.py` · verified `341d0e16`
- **Use when:** you need raw asyncpg writes for `call_bot.brain_dialogs`
  (find-or-create, merge_context, idempotent close) + `brain_dialog_turns`
  (insert_turn, amend_turn_payload) — the SQL layer under the recorder.
- **Extension points:** `find_or_create` upserts on `flow_run_id`; `close` is
  first-wins (`outcome IS NULL` guard); `amend_turn_payload` is the ONE
  write-once payload merge (O1 `shown`).
- **NOT for / do not merge with:** `libs.files.repo` (the files table),
  `libs.llm.usage` (accounting). This repo RAISES; the recorder owns the
  drop-on-failure policy — do not add catches here.
- **Example:** `dialog_id, max_seq = await BrainDialogsRepo(pool).find_or_create(meta)`.

### libs.llm.capture.recorder
`libs/llm/capture/recorder.py`
**Card scope:** paths `libs/llm/capture/recorder.py` · verified `341d0e16`
- **Use when:** any surface must RECORD a brain conversation — `DialogRecorder`
  is the ONE writer. `open()` (find-or-create, awaited ≈1 ms) returns a
  `DialogHandle`; on the reply path use `try_open()` (degrades to None on a DB
  failure — capture never breaks the answer). `record_turn` assigns seq
  synchronously and enqueues; every DB write is fire-and-forget and DROPPED on
  failure. `close_for(surface, dialog_key, operator_id, outcome)` /
  `close_meta(meta, outcome)` (single-source close from `meta.registry_key`) /
  `drain` end dialogs.
- **Extension points:** `open(register=False)` for self-owned handles (engine
  automint, lab-intake per-file); the registry keys on the operator-scoped triple
  `(surface, dialog_key, operator_id)` (phase-3 Variant A).
- **NOT for / do not merge with:** `libs.llm.usage.LlmUsageRecorder` (accounting,
  not conversations — the swallow-failure PATTERN is shared, the home is not).
- **Example:** `h = await recorder.open(meta); h.record_turn(TurnActor.BRAIN,
  TurnKind.BRAIN_REPLY, {"text": ans}); h.close(DialogOutcome.ANSWERED)`.

### libs.providers.dialog_capture
`libs/providers/dialog_capture.py`
**Card scope:** paths `libs/providers/dialog_capture.py` · verified `341d0e16`
- **Use when:** the DI wiring for the conveyor-2 phase-2 recorder — `DialogCaptureProvider`
  provides the APP-scope `DialogRecorder` and drains it on teardown. Manually
  listed in `get_libs_providers()` (DI §6 — libs providers are NOT
  auto-discovered).
- **Extension points:** none — one `@provide` with `yield` + `drain()`.
- **NOT for / do not merge with:** `libs.providers.llm_usage` (the accounting
  recorder provider — a distinct APP singleton).
- **Example:** `make_async_container(DialogCaptureProvider(),
  context={asyncpg.Pool: pool})`.
