# conveyor-2-fix-3 — design

Live-acceptance findings of 2026-07-30, twenty items (a)–(t), seeded in the backlog row +
case-bank §C32/§C33/§C34/§C35. Owner approved the change overview and the four open calls
in-session 2026-07-30 (research plan · collected-date · cancel-date · no-send ask).

## 1. Problem

**Context.** The 2026-07-30 live acceptance of conveyor-2 surfaced twenty defects across four
layers: deterministic validation missing where the brain judges (a false-fraud passport refusal),
the model sitting inside the ✅ press path (a dead background send that asserted success), surface
disagreement (list↔card accordions, three surfaces showing three dates), and General-topic
clutter (instruction posts, stray files, girl-less questions). Nothing is deployed — big-bang
rules apply, no compat windows needed.

**Decision drivers.**
- D1 Deterministic press: a ✅ press must never depend on a model turn succeeding.
- D2 Truthful surfaces: what a card asserts must be committed DB state, and every surface of one
  girl must assert the same thing (accordion parity, date parity, instant repaint).
- D3 Validation before judgment: the brain never escalates on facts code can verify (MRZ).
- D4 Instant response: every press answers < 500 ms (`architecture.md`); heavy work goes behind.
- D5 Human voice: internal mechanics never reach a human (C33 family).
- D6 Reuse before new: the repo already holds the MRZ math, the kind dispatches, the
  press-executes-code precedent — extend, do not re-invent.

**Success criteria.** The C32/C34/C35 judge oracles pass (validator green before any fraud
sentence · after-came confirm names the fact + `important=true` · no re-book without the no-show
reason · no date string inside its own accordion); the parity drift-tests are green; a ✅ press
commits with zero model turns; a document-typed passport posts everywhere without a crash;
General threads carry only board cards.

**Out of scope.** Doctor-surface mirroring (owner: «врачей не трогай вообще»), archive/trash/обзвон
gating, the conveyor-5 polygon runs, the relay-drop/model-bake-off items (conveyor-5), the
per-performer question render row (its own backlog row).

## 2. Decision

Most items carry owner rulings; the one open mechanism was item (f) — how the confirm payload
rides so CODE can execute the press. Three options, weighted matrix (weights set before scoring):

| Criterion (weight) | A: staged tool calls | B: full payload in `[[FACTS:]]` | C: generalize `observer_proposals` |
|---|---|---|---|
| Press determinism (30) | 5 | 3 (press-time JSON parse can fail) | 5 |
| Pre-confirm validation (25) | 5 (real seatbelts run at stage time) | 1 | 2 |
| Change size (20) | 3 | 4 | 2 |
| Precedent alignment (15) | 5 (group ✅ already executes a stored payload) | 2 | 4 |
| Press latency (10) | 5 | 5 | 4 |
| **Total** | **460** | 275 | 340 |

**Chosen: A — staged tool calls.** In an unconfirmed turn a write tool no longer refuses
(№16a today, `mcp_producer_tools.py::_not_confirmed`): it runs its full validation ladder up to
the first side effect, then STORES `{tool, args}` into the dialog's FSM staged list and returns
`staged`. The brain then emits the ordinary confirm frame. The ✅ press is CODE: read the staged
sequence, execute each tool body with `confirmed=True` (validation re-runs, then commits),
redraw. Sensitivity: swapping the top two weights still leaves A first. B loses on the exact
failure class this item kills; C would still need the tool+args payload shape AND a DB fate row
DM dialogs don't need.

**Reuse verdict:** extend existing components — `libs.core.mrz` (`verify_mrz`/`verify_td3`, the
check-digit math already in the repo) + `libs/llm/mcp/tools/read_file.py` (`date_checks` seam)
for (a); `libs.telegram.media_albums` `input_media_for`/`FilePair` + the in-repo
`_reupload_document_as_photo` for (d) — new module `libs/telegram/file_send.py` composes them
(build new file at an existing seam: the dry backlog already tracks the `FilePair` consolidation,
rule-of-three met); the `observer_proposals` press-executes-code precedent + the existing FSM
confirm stash (`confirm_facts`/`confirm_toast`) for (f); `card_ops`/`board_card` for (r);
`TopicGroupGuard` for (t). Genuinely new: `apps/potential/services/mirror.py` (h+o) — no catalog
neighbour does cross-surface repaint fan-out; nearest is the one-way `CandidateLabSink`, which it
composes, not duplicates.

## 3. Changes — overview

| № | Item | What changes | Files (primary) |
|---|---|---|---|
| 1 | a | MRZ validation at read time + auto re-read + brain amendment | `libs/llm/mcp/tools/read_file.py` · `libs/core/mrz.py` · `libs/vision/*` · `ai/common/rules/passport-authenticity.md` |
| 2 | b | Lab note deleted end-to-end (26 files + drop migration) | `mcp_producer_tools.py` · `apps/lab/**` · `libs/lab_link` · `db/migrations/lab/011` · brain `8-producer.md` |
| 3 | c | Donor-blocked «2-й врач» toast, no entry | `handlers/track_b/submenu_handler.py` · templates |
| 4 | d | ONE type-aware file sender + photo-look re-upload | `libs/telegram/file_send.py` (new) · lab/doctor/topic senders |
| 5 | e | `outcome_mismatch_banner` deleted; failures page only | `templates/analysis_templates.py` · `producer_dialog.py` |
| 6 | f | Staged-action confirm: ✅ executed by CODE, no model | `mcp_producer_tools.py` · `producer_dialog.py` · `libs/flows/brain_dialog.py` · brain rules |
| 7 | g | Brain: human reason asks, mechanics unquotable (C33) | `ai/**` (5-reason-quality · 8-producer · dialog-output) |
| 8 | h+o | ONE two-way mirror: event → instant repaint both sides | `apps/potential/services/mirror.py` (new) · `libs/lab_link` · lab repaint sites |
| 9 | i | LIST↔CARD accordion parity + slot-sourced «Сдаёт:» | `templates/list.py` · `render/formatting.py` · `idle_line.py` + drift-test |
| 10 | j | Date-parity invariant on all three surfaces | `intake_render.py` · `lab_repo.py` · `track_b_analyses_line.py` |
| 11 | k | Brain: after-came cancel/reschedule names the fact (C34) | brain `8-producer.md` |
| 12 | l | `program_switched` reason joins the visible accordion | `compute_analyses.py` (text-only) |
| 13 | m | Full-card single-edit invariant (text+accordions+keyboard) | by construction of 6/8 + guard test |
| 14 | n | Program switch: after-came code gate + announced-send rebuild | `mcp_producer_tools.py` · `libs/lab_link` · lab rebuild · brain |
| 15 | p | Brain: no-show reason gates both exits (C35) | brain `8-producer.md` + accordion principle |
| 16 | q | Instant topic creation; anchor/pin go background | `apps/lab/services/board_service.py` · `handlers.py` · watchman |
| 17 | r | Lab board card: 3-zone progress-bar layout | `apps/lab/features/board/intake_render.py` · `templates.py` |
| 18 | s | Board instruction message deleted (lab + doctor) + sweep | `apps/{lab,doctor}/features/board/__init__.py` · templates |
| 19 | t | General is board-only: guard deletes all, delivery branch dies | `topic_group_guard.py` · `mcp_producer_tools.py` · `board_service.py` · lab handlers · brain |
| 20 | — | Docs/spec sync + logging + tests | `docs/system/**` · tests |

## 4. Detail

### 4.1 (a) MRZ validation at read time — C32

The math exists: `libs/core/mrz.py` implements ICAO 9303 TD3/TD1 check digits (7-3-1, composite),
verified against official specimens at an earlier Plan. Today it runs only at SAVE
(`passport_service.apply:124-127` → `mrz_ok` → a ⚠️ line on the confirm) — AFTER the brain has
already judged the read. The fix moves the verdict to READ time:
- `read_file.py::_run` (the `doc_type == "passport"` branch beside `date_checks`, `:61-66`): extract
  the MRZ candidate lines from `facts.fields` (reuse `passport_dates._from_mrz`'s line scan shape,
  generalized to return the raw line), run `verify_mrz` → a new `mrz_checks` payload block:
  `{"present": bool, "shape_ok": bool (44-char TD3 / 30-char TD1), "doc_number_ok": …,
  "dob_ok": …, "expiry_ok": …, "composite_ok": …, "all_ok": bool}`. No MRZ transcribed →
  `{"present": false}` — absence is a fact, not a failure.
- **Auto re-read, once.** When `present && !all_ok`, `read_file` runs ONE extra
  `DocumentReaderService.read` with the failing fields named in the prompt suffix («the MRZ line 2
  failed its check digits on: expiry. Re-read the MRZ strip character by character, expected
  44 chars»). If the re-read validates, its transcription wins; if not, the FIRST read's payload
  ships with `mrz_checks` red (the brain sees an honest failed validation). One retry cap — C32
  proved a clearer photo does not cure a systematic misread; the loop must not burn vision calls.
- The MRZ candidate line + verdict also ride into `link_by_passport` unchanged (`mrz` arg,
  save-time `mrz_ok` stays — defense in depth; no schema change).
- **Brain delta — `ai/common/rules/passport-authenticity.md`** (verbatim rule text, replaces the
  «Printed zone vs MRZ agree» bullet and extends «Don't accuse on your own noise»):
  - Bullet replacement: «Printed zone vs MRZ agree — but only a VALIDATED strip may accuse. The
    `mrz_checks` block in the read_file result is the machine's own arithmetic over what you
    transcribed. While any of its checks is red, the strip you read is not evidence: the mismatch
    is in your reading, not in the document. Ask for a re-photo or hand the document to a human —
    never call it altered, and never write a mismatch onto the card.»
  - Addition to «Don't accuse on your own noise»: «A repeated identical misread is still a
    misread — a second photo that produces the same failing strip proves nothing about the
    document (the arithmetic already told you the reading is broken). Escalate to a human check
    instead of hardening the accusation.»
- Judge oracle (case-bank C32, unchanged): any authenticity/mismatch sentence while `mrz_checks`
  is red = red; validator green is a precondition for any «printed ≠ MRZ» claim.
- Tests: unit `mrz_checks` on the C32 lines (43-char misread → `shape_ok=false`; the true 44-char
  line → all green); re-read-once behaviour with a stubbed reader; hold-out photos stay in the
  polygon bank.

### 4.2 (b) Lab note removed end-to-end

Owner verbatim: «Записка лаборатории — её надо вообще удалить … чтобы не было упоминания вообще».
Grep count 2026-07-30: 26 files. Change set:
- Producer tool: `_SEND_SCHEMA.note_uz` (`mcp_producer_tools.py:98`), arg read (`:529`),
  `create_send(note_uz=…)` pass-through, `SENT_TO_LAB` payload key (`:570`), reschedule's
  `note_uz=""` (`:1001`, `:1023`).
- Brain: `8-producer.md` — the «§The lab note» section deleted whole; the target-set item 3
  ordering sentence loses its «then the optional lab note last» clause; the confirm rule's note
  mention (none — verified) stays untouched.
- Lab side: `LabSend.note_uz` (`models/send.py:29`), `create_send` params
  (`send_service.py:119`, `lab_repo.py`), 📝 caption line (`intake_render.py:187-188`),
  `libs/lab_link/__init__.py` port param, `apps/lab/adapters/lab_link.py` pass-through.
- DB: NEW migration `db/migrations/lab/011_drop_note_uz.sql` —
  `ALTER TABLE call_bot.lab_sends DROP COLUMN note_uz;` (pre-big-bang, nothing deployed, no
  two-deploy window per `database.md` §19's precondition).
- Docs: `docs/system/apps/potential/events-catalog.md` `sent_to_lab` row ·
  `producer-dialog.md` · `docs/system/libs/lab-link.md` · `docs/system/apps/lab/general-board.md`.
- Tests: 9 test files currently referencing `note_uz` re-shaped; dry symbol shards regenerate at
  Post-work.

### 4.3 (c) Donor-blocked «2-й врач» gate

`on_doctor_2nd_stage` (`submenu_handler.py:316`) enters the producer dialog unconditionally while
`_doctor_2nd_btn_style` (`sub_track_b_menu.py:67`) paints danger on `block.donor_blocked`. Fix:
before `enter_producer_dialog`, when `card.age_block is not None and card.age_block.donor_blocked`
→ self-dismissing toast (`callback_answer.text`, the `:295` treatment-popup arm pattern,
`middleware.md` §5 — never a modal), no entry. Two bilingual templates in
`templates/track_b_menu.py` (`_t(ru, uz)` + UZ-branch test): age variant («старше 31 — донорская
программа закрыта» family) and `donor_blocked_by == "doctor"` variant (rejected by the 2nd
doctor). Old donor popups were deleted 2026-07-29 — these are authored fresh at Plan, exact RU/UZ
wording in the plan's template task.

### 4.4 (d) ONE type-aware file sender

Live crash: the lab board poster hardcodes `send_photo` while the passport rode a DOCUMENT id
(`TelegramBadRequest: can't use file of type Document as Photo` ×2). Owner: one sender, any
surface, any thrower. New module **`libs/telegram/file_send.py`**:
- `resolve_kind(file_id, *, stored_kind, mime) -> FileKind` — the STORED truth first
  (`files.mime` / capture `content_type`), the id-prefix heuristic (`BQACAg…` = document family)
  as the last resort; never guess from context.
- `send_file(api, chat_id, file_id, kind, *, thread_id, caption, parse_mode, reply_markup,
  reply_parameters)` — the 3-way dispatch (photo→sendPhoto · document→sendDocument ·
  video→sendVideo) over the `GroupApi`-shaped transport (works for both `GroupSender` and raw
  `Bot`); composes `media_albums.input_media_for`'s kind table, not a fourth copy.
- `send_as_photo_or_document(...)` — the «photo look» arm for cards: when the stored id is a
  document IMAGE, re-upload the GCS bytes as a photo (move + generalize
  `mcp_producer_tools._reupload_document_as_photo:640` here, GCS-sourced instead of
  Telegram-download where the blob exists); on photo limits / non-image mime → fallback
  `send_document` with the same caption+keyboard, loud log, never a crash.
- Consumers rerouted: lab `card_ops.post_card_photo` (the crash site — board + topic anchor use
  the photo-look arm), `board_service._post` (`:187-196` — gains the video arm it silently
  lacks), `topic_service._send_one`, doctor delivery file sends, DM `dm_files._send_one` (compose,
  keep its DM caption rules). `partition_for_albums`/`post_group_confirm._send_one_file` already
  kind-dispatch — they re-point to the shared table only where byte-identical.
- Guard test: greps production for `send_photo(`/`send_document(`/`send_video(` calls whose file
  argument is a foreign (stored/relayed) file_id outside `libs/telegram/` — an allowlist pins the
  legitimate residue (fresh-upload sites with `BufferedInputFile`/`FSInputFile`).
- Folds the dry backlog `FilePair`/`PostedFile`/`FileRefEntry` consolidation row: `FilePair`
  stays the wire shape; the named-type merge is executed here as the row prescribes.

### 4.5 (e) Instant-confirm banner deleted

`ProducerDialogTemplates.outcome_mismatch_banner` (`analysis_templates.py:168`) + its only call
(`producer_dialog.py:733`) are deleted. Under 4.6 the whole №16b FACTS-mismatch class dies with
the model turn, so nothing replaces the banner: EVERY background failure (delivery crash, sweep
give-up) goes `logger.exception` → error topic ONLY (`error-handling.md` §3 «prod-reachable
errors MUST surface in the topic»). The manager's signal is the card line (present = committed,
absent = retry is safe). Background tasks stay supervised (named task + done-callback), so a
crash reliably pages.

### 4.6 (f) Unified confirm — the payload rides the confirm, ✅ is CODE

Owner rulings: «к моменту подтверждения экспандбл, действие и дата уже готовы» + «ОДИН механизм,
чтобы экспандбл и действие сразу появлялись — и сразу пропадал экспандбл, если его уже не будет».
Mechanism (option A, §2):
- **Stage on compose — OPT-IN per tool.** Each write tool (`send_to_lab`, `reschedule_send`,
  `close_send`, `set_switch_program`, `link_by_passport`, `deliver_to_topic`, `ask_lab`,
  `ask_doctor`, `deliver_to_doctor`; `record_identity_answer` stays press-free as today — fix-3
  C15) gets an explicit STAGE POINT: the line before its first side effect. The №16a helper
  becomes `_stage_or_refuse(ctx, tool)` — a tool that has NOT declared a stage point keeps
  today's hard refusal on an unconfirmed turn (the safe default: flipping the meaning of
  `confirmed=False` globally would make any future tool COMMIT on a compose turn by omission —
  grill §5.11). A staged tool runs its whole validation ladder (age/program gates, active-send
  seatbelt, lab registry, reason belts — all existing code, e.g. `_reschedule_preflight:900`)
  and, at the stage point, appends `{"tool": name, "args": args}` to the FSM key
  `staged_actions` (a new staging turn overwrites the whole list — the same stale-overwrite
  semantics `confirm_facts` has today, `brain_dialog.py:758`) and returns `staged`. Refusals
  therefore surface BEFORE the confirm is shown — better than today, where a gate fires only
  inside the post-✅ model turn.
- **The confirm frame stays** ([[CONFIRM]] + [[TOAST:]] unchanged; `confirm_body`/`confirm_toast`
  stash unchanged; `flash_press_toast` unchanged). `[[FACTS:]]` loses its press-path role
  entirely: the weekday seatbelt now reads `appointment_date` from the STAGED args (grill §5.12 —
  two stashes must not disagree about one date; the staged args are the single truth), so on this
  surface `[[FACTS:]]` keeps only the `important` flag rule (Reason Quality §3b) and the №16b
  cross-check keys die.
- **✅ press = CODE** (`producer_dialog.on_confirm` rewritten): weekday seatbelt (code, now
  against the staged date) → read `staged_actions` → execute each staged tool body with
  `confirmed=True` in a CODE-PINNED precedence order (`link_by_passport` first, then state
  writes, delivery tools last — a small precedence map in the executor; the brain's staging
  order is advisory, never load-bearing — grill §5.10), each re-running validation against
  CURRENT state (a state change between confirm and press refuses cleanly) → instant
  collapse-to-card (`_collapse_to_card`, one edit: full text + accordions + keyboard, change
  4.13) → `state.clear()`. No `confirm_turn`, no `run_once("CONFIRMED")`, no model anywhere in
  the path. Empty `staged_actions` on a ✅ → `logger.error` to the error topic + collapse, and
  NOTHING said to the manager (owner 2026-07-30, superseding this section's original toast:
  «мне надо в еррор топик слать чтобы я починил», «менеджер не исправит ничего»). The case is a
  BRAIN defect — the brain showed a confirm without the tool call its own rules require — so it
  belongs to the person who can repair it. Multi-tool presses stay non-transactional exactly as
  today's CONFIRMED turn was (link commits, send may refuse): the fresh card surfaces the partial
  state, and a re-entered dialog stages only the remaining action (send_to_lab resolves the
  already-saved passport itself).
- **Sync/async split.** Event-committing tools (`send_to_lab`, `reschedule_send`, `close_send`,
  `set_switch_program`, `link_by_passport`) execute SYNCHRONOUSLY in the press handler — their DB
  writes are milliseconds and their Telegram half is already backgrounded
  (`fire_lab_surface` → `ensure_send_surface` + watchman sweep; `idx_lab_sends_pending_surface`).
  Delivery-carrying tools (`ask_lab`, `deliver_to_topic`, `ask_doctor`, `deliver_to_doctor`) —
  whose action IS a group post riding the 20/min `GroupSender` budget — execute in ONE supervised
  background task after the redraw (send-then-record order inside the tool is unchanged); their
  card line appears when the event lands and change 4.8's push repaints the open card that same
  second. A delivery failure pages the topic only (4.5) and never erases a committed decision.
- **Press-time refusal surfacing.** A staged tool that refuses at press (state drifted) →
  `logger.error` (tool + verbatim refusal) to the error topic + collapse, and NOTHING said to
  the manager (owner 2026-07-30, superseding this section's original toast). The refusal itself
  is CORRECT behaviour — a seatbelt firing after the lab or the doctor moved first — so there is
  nothing for her to repair; the fresh card states the real state, and the owner gets the
  diagnosis. Both user-facing strings (`press_session_stale`, `press_state_drifted`) are
  DELETED, not reworded.
- **Retired by this change** (the deletion dividend): `confirm_turn`/`_confirm_turn_body`
  (`brain_dialog.py:864-998`; the group runners keep their OWN press path — unchanged),
  `ProducerOutcomeService` + `OutcomeSnapshot`/`ConfirmOutcome` (`producer_outcome.py`),
  `_facts_match`/№16b, `_run_confirm_behind_the_card`/`fire_and_forget_confirm`/
  `drain_pending_confirms`, `unfinished_confirms` (repo + boot sweep + mig
  `potential/005_drop_unfinished_confirms.sql`) — the press commits synchronously, so the only
  crash window (post-commit, pre-redraw) self-heals on the next card open.
- **Brain delta — `8-producer.md` §On ✅ replaced** (verbatim): «Before you show a confirm, CALL
  the action's tool — unconfirmed it validates everything and stages the action instead of
  committing (a `refused:` answer at this point is relayed the usual way, and no confirm is
  shown). Stage in the executing order: `link_by_passport` first, `send_to_lab` second. What you
  staged is exactly what ✅ will commit — the code executes it without you, so the confirm text
  must describe the staged facts and nothing else. After ✅ you are not asked again.» The
  producer's «§The confirm — one human sentence» rule drops its 3-key `[[FACTS:]]` requirement
  (the staged args carry those facts now); `[[FACTS:]]` on this surface remains only where
  Reason Quality §3b asks for the `important` flag. Mirrored in the `dialog-output.md`
  confirm-frame rule: one sentence noting a surface's tools may stage the commit before the
  frame, and the `[[FACTS:]]` marker paragraph gains «a surface whose rules stage the commit
  through tools carries only the keys its rules still name» (group surfaces unchanged).
- Tests: E2E — ✅ with a stubbed dead process manager still commits (the press must not touch the
  model); staged-refusal path; delivery-tool background execution drains; toast + collapse
  timings; the existing resume/idempotency suites re-anchored.

### 4.7 (g) Brain — the reason ask sounds human (C33)

- `5-reason-quality.md` §2 opening line («Every saved reason is read later — …») and §3b
  («Every reason is STORED; …») get a leading mark: «Background — why this bar exists; never say
  any of this to the manager.» The section content is unchanged (the bar itself stays).
- `8-producer.md` reschedule/close bullets lose the quotable tails («the card keeps it forever»
  moves into a background parenthesis).
- New principle line in `ai/surfaces/potential-normalizer/CLAUDE.md` «Voice with the manager»
  (verbatim, joins the 7 rules as rule 8): «Internal mechanics — what is stored, where, and why —
  are never spoken. Ask for a reason the way a live colleague would, in your own fresh words each
  time; a re-ask never re-attaches the rationale, and words like "принято" belong to clerks, not
  colleagues.»
- Sweep duty: every ask-site rationale in this brain's rules is checked once at Execute for
  quotable WHY-clauses (C33's second sighting proved the leak is brain-wide, not one line).
- Oracle (C33): storage-rationale substring in a human-facing ask = red (polygon frequency
  measure stays with conveyor-5).

### 4.8 (h+o) ONE two-way mirror — instant repaint of every open surface

One choke point: a decorating `EventWriter` (Dishka-provided wrap, own provider file) fires
`MirrorService.on_event(contact_id, event_type, payload)` after every successful
`candidate_events` append. New module **`apps/potential/services/mirror.py`**, two fan-outs:
- **Manager screens (item h).** Resolve `contacts.assigned_to` → that manager's
  `RedisPotentialSession` (`get_handler_state` — `opened_contact_id`, `main_msg_id`,
  `current_screen`, one round trip). Card open on this girl → fire-and-forget re-render of the
  matching screen via the EXISTING renderers (main card / sub-track-B menu / analyses subcard by
  `current_screen`), full card in one edit (4.13); list on screen → re-render the list page when
  the girl is on it. Closed/offline → no-op (the next open reads fresh DB). One edit per event;
  `_edit_message`/`edit_message` already tolerate stale ids (`handlers.md` §18). Covers: lab
  «Пришла»/no-show/collected (sink events), doctor verdicts, thread messages, AND the manager's
  own staged-press writes (4.6 uses the same renderers directly — no double edit: the press path
  skips the mirror for its own event via a `skip_push` flag on the append).
- **Lab surfaces (item o — analyses + lab ONLY; doctors excluded, owner).** The same `on_event`
  maps event families to `libs/lab_link` mirror calls (port extension, lab-side adapter):
  (1) reschedule — already rebuilt via cancel+create (stays; now guaranteed-instant by riding the
  same hook); (2) `PROGRAM_SWITCHED` before came on an announced send → 4.14's rebuild;
  (3) visit cancel — existing tombstone path, folded in; (4) `CONTACT_REASSIGNED` → board card
  caption repaint (manager pseudonym) + topic title; (5) name/passport correction after a re-read
  → board header name + topic title repaint (trigger: the passport-apply site gains a direct
  mirror call — no candidate event exists for a pure name fix; Plan pins the site).
  All lab-side repaints go through `card_ops`/`refresh` helpers on the paced `GroupSender` —
  best-effort, degrade-loud (`_report_milestone` pattern), never failing the committed write.
- Ordering/races: the mirror fires post-commit, reads fresh state on render — two rapid events
  produce two edits, GroupSender coalesces same-message edits; DM edits are cheap. No queue is
  introduced (YAGNI — the volumes are single-girl button presses).

### 4.9 (i) LIST↔CARD accordion parity

Owner rule: «всегда в списке и в карточке одинаковый экспандбл». Structural cure:
- The idle/sleeping branch learns expandables: `format_candidate_state_lines` (`formatting.py:227`)
  + `build_idle_line` already carry `full_ru/full_uz` per candidate — `templates/list.py`'s
  `state_lines` branch (`:153-165`) currently renders bare strings; it switches to the SAME
  `ListExpandable` channel the live branch uses (`:138-152`), so 💤 rows (incl. the 🔴 lab
  no-show bare-fact) show exactly the card line's accordion.
- Every closed state ships its accordion through `build_b_winner_line` (already the card builders,
  F2-24) — the list never composes its own text.
- «Сдаёт:» garnish (`plan_hint_for_row`, `formatting.py:126-131`): survives ONLY on a genuine
  partial retake and prints ONLY analysis NAMES sourced from the send's snapshot SLOTS (a new
  `retake_labels` value derived at fold/card-data assembly from `lab_sends.snapshot` slot
  displays), never `AnalysesState.full_ru` (the overloaded field that echoed the accordion —
  the DUP live proof). Nothing to name → no line.
- Guard: a parity drift-test walks every track-B state constructor (ACTIVE±came, CLOSED_SUCCESS
  ±deviations, CLOSED_NEGATIVE lab_no_show/reasoned, idle winners) and asserts the list row's
  expandable set == the card line's `full_*` — a divergence is red.

### 4.10 (j) Date parity — the date of the DEFINING FACT on all three surfaces

Invariant (owner 2026-07-30 + the two in-session confirms):
| State | Date shown (all three surfaces) |
|---|---|
| waiting / announced | planned `appointment_date` |
| ARRIVED | the came day |
| COLLECTED | the collection-finished day (owner in-session: the last result's day) |
| NO_SHOW | the MISSED appointment date — never the press day |
| CANCELLED | the cancel day (owner in-session: the decision is the fact; today's behaviour) |
- Manager side already conforms: came arm prints `came_on` (`track_b_analyses_line.py:26-39`),
  closed-negative prints `appointment_date or closed_at` (`:98-102`), collected closes with
  `collected_on` (`compute_analyses.py:167-190`).
- Lab board (`intake_render._header_name_and_date:108`): gains the ARRIVED arm → the came day;
  the NO_SHOW arm switches from `closed_at` (press-day) to `send.appointment_date` with a
  `closed_at` fallback (`appointment_date` is nullable on `LabSend` — a legacy/test send without
  one must not crash the render); CANCELLED keeps `closed_at`. The came day is DERIVED from `lab_events` (`LabEventType.CAME` row's
  timestamp → Tashkent date; new `LabRepository.came_at(send_id)` beside `closed_at:195`) — no
  migration, the event is already written by `mark_came` (`lab_repo.py:129`).
- COLLECTED on the board: «Всё собрано {дата}» uses the COLLECTED lab_event's day (same derive
  pattern), which equals the manager card's `collected_on` by construction.
- `timezone.md` gains its row for the new came/collected derives (Tashkent at render).
- Tests: per-state date assertions on both renders; the evening-press no-show case (press day ≠
  appointment date) pinned.

### 4.11 (k) Brain — after-arrival cancel/reschedule names the fact (C34)

`8-producer.md` §An active send gains one paragraph (verbatim): «When her state shows she already
came to the lab (STATE carries the came date on the live send), a cancel or a move is an unusual
step: your confirm NAMES that fact in your own words — she is at the lab, are we really
cancelling / moving the rest? — and the reason bar rises: this situation expects a weighty
reason, held to the Reason Quality bar with one push-back if it is noise, and filed with
`important=true` so the card shows it. The right itself stays — force majeure happens; you gate
the words, not the action.» Oracle (C34): after-came confirm mentions the lab-presence fact +
recorded reason carries `important=true`.

### 4.12 (l) `program_switched` reason joins the visible accordion

The event's `full_ru/full_uz` are written correctly (live proof: event 20, «Хочет быть донором —
нужны деньги.») but no line reads them (events-catalog row 117 — «history-only, no fold
effect»). Owner override touches the VISIBLE TEXT ONLY: `compute_analyses` learns a
`PROGRAM_SWITCHED` arm that, on an ACTIVE analyses state, overwrites `full_ru/full_uz`
(+`reason_important=True` — a program switch is always material) and NOTHING else — kind, dates,
send anchoring untouched; the program COLUMN stays the state authority. List parity rides 4.9
automatically (same TrackLine). The events-catalog row is re-worded from «no fold effect» to
«fold effect: visible-reason overwrite only (fix-3 §4.12)».

### 4.13 (m) Full-card single-edit invariant

Both instant paths (4.6 own press, 4.8 foreign event) redraw the WHOLE card in ONE edit — the
existing full renderers already do this (`_collapse_to_card` composes `build_main_card_text` +
`build_main_card_keyboard`, which recomputes `conduit_gates_for_card`/`program_age_block` colors
from the fresh card; `render_sub_track_b_menu` likewise). The change is a GUARD, not new code: a
drift-test asserts every instant-render call site passes BOTH `text` and `reply_markup` in one
edit call (source-grep, `testing.md` §27 style) — «text now, buttons later» must not exist.

### 4.14 (n) Program switch — before «Пришла» only

- **Code gate:** `_run_set_switch_program` (`mcp_producer_tools.py:795`) adds the fold check —
  the card's analyses state is ACTIVE with `came_on` set → refuse (`refused: she already came to
  the lab on <date> — finish or cancel the visit first`); mechanical, not brain discipline.
- **Announced-send rebuild (before came):** a switch while a send is ANNOUNCED rebuilds it
  end-to-end via the (o) mirror map (4.8): `lab_sends.program` + snapshot slots rebuilt
  (`panel_items(program)` — donor ≠ surrogate; combined = union), lab board card re-render, the
  girl's topic icon+title (`PROGRAM_TOPIC_ICON`). Implemented lab-side as a `lab_link` port
  method (`rebuild_send_program(send_id, program)`); intake slot rows already filled keep their
  slots when present in the new panel, orphaned slots drop (slot merge rule pinned in a test).
  Card/list 🤰/🥚 icons redraw instantly via 4.8/4.13.
- **Doctor questions untouched** (owner: «вопрос врачу не снимается!»): no code change —
  `question_state` is per-performer since fix-5; a test pins that `PROGRAM_SWITCHED` leaves
  `compute_question_state` output unchanged and the per-performer belt still refuses a repeat ask
  to the OLD doctor while allowing the NEW program's doctor immediately.
- **Brain delta — `8-producer.md` §A program transition** gains (verbatim): «After she has come
  to the lab the switch is closed — the tool will refuse, and you refuse EARLIER, in words: name
  the fact (she is already at the lab / mid-submission) and offer the legal paths — finish the
  current panel and switch after, or cancel the visit (a weighty reason, the after-came rule)
  and then switch and re-book. A refusal is an explanation plus a path, never a canned phrase.
  An open question to a doctor is not touched by a switch: his answer is still awaited; a
  question to the NEW program's doctor is a separate, allowed ask.»

### 4.15 (p) Brain — no-show reason gates both exits (C35)

`8-producer.md` §An active send, the close/re-book area, gains (verbatim): «After the lab reports
she did not come, your FIRST move is the one short question — why she did not come — and you do
not move without the answer (Reason Quality bar). Then: re-booking → the new booking's card story
opens with that reason («не пришла: <reason> — перезаписана» in meaning, your words, reason
first, re-book fact after, NO dates in the accordion); closing → `close_send` with that reason —
it becomes the closed line's story. The no-show reason and any later reschedule reason are two
different facts — never merge them.» Plus the general principle added to `dialog-output.md`'s
fact-sheet rule (verbatim, one line): «An accordion never repeats what its own line already
shows — the date, the action name; it carries only the why and the story.» Oracles (C35): a
re-book/close after LAB_NO_SHOW with no recorded no-show reason = red; the line's own date string
inside its accordion = red.

### 4.16 (q) Instant topic creation

The «📂 Mavzu» press (`handlers.py:172-190` → `board_service.open_topic:210`) runs
createForumTopic → anchor photo post → pin → persist → repaint inline; the anchor post is the
4.4 crash site and the whole chain holds the press. Re-cut along «topic bound BEFORE heavy
posting» (`architecture.md`):
- Press path: `ensure_personal_topic` (one sub-second Telegram call) → `set_topic_thread`
  persist → toast → board keyboard repaint to the GREEN t.me link (`jump_url_for` — group_id +
  thread_id, exists). Nothing else.
- Background (supervised task + the existing watchman sweep as retry): `post_topic_anchor` (via
  4.4's photo-look sender) → pin → `set_header_message_id`. A new pending predicate joins the
  watchman: `topic_thread_id IS NOT NULL AND header_message_id IS NULL` → re-attempt anchor;
  failure pages only (4.5). `mark_came`'s lazy open and `deliver_message`'s open ride the same
  split (deliver posts into the topic immediately after create — the anchor may land a moment
  later; acceptable, the anchor is a pin, not a reply target… EXCEPT `reply_to` on the anchor:
  deliver's native quote of the anchor is dropped when the anchor is not yet posted — same
  degrade as the rebuilt-topic branch today, `board_service.py:136`).
- Idempotency guards stay (`tests/apps/lab/services/test_send_service_resume.py` family extends).

### 4.17 (r) Lab board card — the progress-bar layout

Restyles the collapsed header/status zone ONLY (`intake_render._header_name_and_date` +
`_status_line` + `card_caption` composition; expanded checklist blocks untouched). Hard style
rules: no middle-dot separators, no parenthesised dates, the date rides INSIDE the status line.
Three zones: (1) program icon + short name; (2) state — «Ждём {дата}» waiting; from arrival a
progress bar on its own line, EMPTY until the first result («⬜⬜⬜⬜⬜⬜⬜⬜  0 из 34»), filling
(«🟩🟩🟩⬜⬜⬜⬜⬜  12 из 34» — 8 cells, `filled/total` scaled, counts from `snapshot.slots`;
`total == 0` renders no bar — defensive, an empty panel must not divide)
with «Пришла {дата}» beneath; terminal — full bar + «Всё собрано {дата}», or «❌ Не пришла
{дата}» / «❌ Отменено {дата}» with NO bar; (3) manager name last. Dates obey 4.10. The board
renders Uzbek (RU/UZ template pairs in `templates.py`; approved RU mockups in the backlog row are
the RU halves). The bar edits in place on each slot fill (the existing snapshot-driven caption
edit path); caption budget re-measured (bar ≈ 8 emoji ≈ 16 UTF-16 units — within the
`CAPTION_BUDGET` headroom, re-checked by the budget property test).

### 4.18 (s) Board instruction message deleted entirely

- Delete `BoardTemplates.board_header` (`apps/lab/features/board/templates.py:76`) +
  `DoctorBoardTemplates.board_header` (`apps/doctor/features/board/templates.py:55`) and the
  send+pin in both `_bootstrap_boards` (`apps/lab/features/board/__init__.py:81-91`,
  `apps/doctor/features/board/__init__.py:69-79`). Bootstrap keeps ONLY the silent idempotent
  `topics.bootstrap_board` rename; its docstrings and the `bootstrap_board` comment re-worded.
- One-time sweep: a throwaway `others/` script (dev now, prod at deploy — enters the deploy
  checklist in the hand-off) deletes the already-posted instruction messages in the lab + doctor
  groups (they are pinned bot messages in thread 1; unpin + delete by scan of the pin +
  recent-bot-message ids recorded in logs — script detail at Execute).

### 4.19 (t) General is board-only

- **Guard arm** (`topic_group_guard.py:148-167` rewritten): on the board/General thread, EVERY
  human message — text or media, allowed operator included — is deleted + a transient UZ hint
  («Yozish faqat qizning mavzusida — u yerga yozing» family; exact wording authored at Plan,
  `TopicGroupTemplates` + UZ test), BOTH messages gone after 3 s (`schedule_delete`, the unified
  transient-reply rule). The `board_files_pass` flag dies (`__init__.py:56`, guard `:50/:66`);
  the doctor group gets the same arm by construction (its guard already passes
  `board_topic_id=GENERAL_THREAD_ID`).
- **Bot-side delivery:** the General destination branch dies — `deliver_message`'s
  `send_id is None` arm (`board_service.py:106-110`), `_run_deliver_to_topic`'s +
  `_run_ask_lab`'s `general` arg and branches (`mcp_producer_tools.py:1815`, `:1624`,
  `_DELIVER_SCHEMA.general`, `lab_id` args where they served only the general path),
  `LabDispatcher.deliver(send_id=None)` port contract narrowed. A girl with NO active send:
  refuse with the existing `NOT_DISPATCHED_YET` shape (owner in-session: refuse until
  dispatched — her topic is born with the send).
- **General file intake dies:** `on_premature_file`'s General arm + `intake_general_file` path +
  `lab_general_file_received` (lab handlers + `LabIntakeService`); files are eaten only in the
  girl's topic (the sorter already lives there).
- **The whole lab General-DIALOG arm retires with its input** (grill §5.13): once the guard
  deletes every human message on General, the general observer dialog is unreachable — the
  general dialog key (`-lab_id`, `apps/lab/features/dialog/handlers.py:13`), the general batch
  runner arm (`runner.py` «general questions» place), `_run_general_relay`/`_general_relay_body`
  (`handlers.py:360/:437`) and the general confirm-press branch (`:582`) are DELETED as dead
  code, not left to starve silently; their `observer_proposals` rows expire via the existing
  sweep. Reachability re-verified at Plan (`test_general_relay.py` re-shaped/removed).
- **Brain delta — `8-producer.md`:** the two «general: true» passages (§An active send third
  bullet's tail; §A question for the LAB) are deleted; destination vocabulary simplifies —
  delivery confirms name ONE destination, «в тему девушки» (C11 duty shrinks); a
  general-sounding lab question rides the girl whose dialog asked it, and with no dispatched
  girl the tool refuses (relay the refusal: send her to the lab first).
- Doc updates: `docs/system/apps/lab/general-board.md` + observer/general-relay spec rows; the
  general-relay tests re-shaped.

### 4.20 Docs, logging, tests (phase-wide)

- Spec sync per `process.md` knowledge-sync gate: `events-catalog.md` (sent_to_lab minus
  note_uz; program_switched fold note), `producer-dialog.md` (staged confirm), `lab-link.md`
  (port changes), `docs/system/apps/lab/*` (board layout, General policy, instant topic),
  `docs/system/libs/*` where touched; brain rule deltas land verbatim per §4.1/4.6/4.7/4.11/
  4.14/4.15/4.19.
- Logging: new events follow `logging.md` (paired `*_started`/`*_completed` for the mirror
  fan-out and staged-press path; `mirror_push_skipped` at debug for closed screens).
- Tests named per change above; plus the E2E happy paths re-anchored to the staged press. Full
  `pytest tests/` green is the phase bar.

## 5. Grill results

Pre-mortem («3 months later this failed — why»), red-team, inversion; each with disposition:
1. **Staged args go stale between confirm and press** (girl closed by another surface, lab
   deactivated). Mitigated: press-time re-validation is the SAME seatbelt ladder; refusal →
   honest toast + fresh card (4.6). Accepted residue: the manager re-opens and retries — rare,
   visible, safe.
2. **A staged list survives into a LATER dialog** (manager cancels, re-enters, presses an old ✅
   on a stale screen). Mitigated: `enter_producer_dialog` resets FSM (`state.set_data` fresh —
   `staged_actions` dies with the scratch); the engine strips earlier keyboards on new input; an
   empty-staged ✅ shows the «session stale» toast, never executes half a list.
3. **Delivery-class background task dies silently → the ask is lost with no line.** Accepted BY
   OWNER RULING (item e): supervised task pages the topic; the missing line is the manager's
   signal; re-✅ is safe (nothing committed). Inversion check: the failure mode that would
   guarantee disaster — a HALF-committed ask (event written, delivery lost) — is prevented by
   keeping send-then-record order inside the tools.
4. **The mirror wrap double-renders or storms** (burst of slot fills → N caption edits).
   Mitigated: lab-side caption edits ride GroupSender (paced + same-message coalescing); DM
   edits are one per event and Telegram-cheap; the press path sets `skip_push` for its own event
   so the card is not edited twice. Deferred (YAGNI): a debounce — volumes are button-press
   scale; revisit only if the error topic shows 429s.
5. **`mrz_checks` false-red on non-UZ document shapes** (TD1 id-cards, unusual booklets) → the
   brain starts distrusting valid documents. Mitigated: `verify_mrz` already dispatches TD3/TD1
   by shape and `{present: false}` is a neutral fact; the brain amendment demotes red checks to
   re-photo/human-check (never refusal), so a false red costs one re-photo, not a rejection.
6. **Rebuild-on-switch loses filled slots** (girl mid-collection switches program — slots
   dropped). Mitigated: the switch is REFUSED after came (4.14 gate) — mid-collection implies
   came; before came no slots are filled by construction (intake starts at arrival). The slot
   merge rule + test exist for the defensive path anyway.
7. **The one-time instruction sweep misses instances** (old pinned headers from earlier boots).
   Accepted: the sweep is best-effort by scan; a leftover unpinned old message in a working group
   is cosmetic and hand-deletable; the CODE no longer re-posts — the phenomenon cannot recur.
8. **Prerequisite feasibility:** no owner-side or external setup is required by any item (no new
   cloud resources, no policy grants); the only deploy-coupled step is the prod half of the
   instruction sweep (4.18), carried in the hand-off's deploy notes. Confirmed feasible.
9. **Scope risk — 20 changes in one phase.** Mitigated at Plan: the plan sequences into
   independent task groups (brain-text tasks go to the owner for approval before Execute, fix-6
   precedent); nothing here blocks a mid-phase checkpoint commit per task. The design stays ONE
   phase per the fix-1..6 precedent and the owner's single fix-3 seed.
10. **Staged execution order was brain-composed** (link after send → the send resolves a stale
   passport). Mitigated in 4.6: the press executor applies a CODE-pinned precedence map; the
   brain's staging order is advisory.
11. **The `confirmed=False` meaning flip was a load-bearing default** (a future write tool
   without a stage point would COMMIT on a compose turn). Mitigated in 4.6: staging is opt-in
   per tool via `_stage_or_refuse` — an undeclared tool keeps the hard refusal.
12. **Two stashes, one date** (`[[FACTS:]]` vs staged args could disagree; the seatbelt would
   check one while code commits the other). Mitigated in 4.6: the weekday seatbelt reads the
   STAGED date; FACTS keeps only the importance flag on this surface.
13. **Item (t) leaves the lab General-dialog machinery unreachable** — dead code that would
   starve silently (runner arm, general relay, general confirm). Mitigated in 4.19: deleted in
   the same change, reachability re-verified at Plan.
14. **Ask-belt race under async delivery** (two rapid lab asks — the second staged before the
   first's event lands → two open questions). Accepted: the same window exists today behind the
   background CONFIRMED turn; the per-performer belt self-heals when the lab answers, and the
   volumes are single-manager button presses.

## 6. Self-review

Passed 2026-07-30 (author, main context, post-grill): duplication — none found between
4.4/4.8/4.16 after the mirror/press split was pinned (one renderer set, one sender); bottleneck
check — press path is DB-bound milliseconds, GroupSender remains the only queue; ambiguity —
the sync/async tool split (4.6), the staging precedence map and the (j) date table are stated
as closed lists; contradictions — 4.5 (no banner) vs 4.6 press-refusal toast reconciled (a
toast on a LIVE press is not a background banner), and the confirm-frame `[[FACTS:]]` rule
amended in 4.6 after the grill caught it still demanding the 3 keys the staged args replace;
scope — held as one phase with the §5.9 mitigation; unproven assumptions — the came-day derive
from `lab_events` verified against `lab_repo.mark_came:129` (CAME row exists), the jump-link
shape verified against `board_card.jump_link` consumers, `_stage_or_refuse` verified against
every current `_not_confirmed` caller at Plan.

## 7. Out of scope

Doctor-surface mirroring and any doctor-side instant-repaint (owner exclusion); archive/trash/
обзвон gating; conveyor-5 polygon work (bake-off, relay-drop, latency); the per-performer
question render row (own backlog row); WAITING_* stranded-button global catch-all (pre-deploy
list); any change to the group (doctor/lab topic) confirm mechanics — the observer press path is
already code-executed and stays untouched.

## New components/concepts

Probe runs 2026-07-30 (`tooling.dry.probe.reuse_probe`, areas `apps/potential` · `apps/lab` ·
`libs`):
- «MRZ check digit verify passport» → no competing symbol; `libs/core/mrz.py` +
  `passport_dates.py` confirmed as the existing home (extend, not build).
- «send file by kind photo document video dispatch» → `FileKind`/`FileCategory` enums +
  `media_albums.input_media_for` 3-way surfaced; no single-file kind-dispatch sender exists →
  build new `libs/telegram/file_send.py` composing `input_media_for`'s table (catalog keys:
  `libs.telegram.media_albums`, `libs.telegram.group_sender`).
- «pending proposal payload confirm press execute» → catalog card `libs.flows.topic_turns` +
  features `observer proposals (f7)` / `doctor verdict (ф5а)` — the press-executes-code
  precedent this design's 4.6 follows on the DM side (extend the pattern, not the table).
- «event push instant card re-render / mirror sync» (first combined run) → no neighbour beyond
  the one-way `CandidateLabSink` → build new `apps/potential/services/mirror.py`
  (no catalog neighbour — cross-surface repaint fan-out does not exist yet).
- Duplicate families in area: 0 (repo total 24 — none touched by these concepts).
