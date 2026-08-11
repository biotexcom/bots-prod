# dry cards — apps/potential zone

## Contents
- `apps.potential.services.track_state.conversation_state` — the per-performer conversation fold
- `apps.potential.features.potential_pipeline.render.thread_message` — the thread message surface
- `apps.potential.common.action_payload` — the ONE `ACTION_EXTENDED` payload builder
- `apps.potential.services.track_state.primaries` — the cycle's ONE program-authority boundary
- `apps.potential.services.duty_routing` — which doctor OWNS a round
- `apps.potential.features.potential_pipeline.render.identity_confrontation` — «is this the same girl?», as ONE rich message

### apps.potential.common.action_payload
`apps/potential/common/action_payload.py`
**Card scope:** paths `apps/potential/common/action_payload.py` · verified `eb4897d54`
- **Use when:** a service extends a scheduled action — analyses, treatment
  (prolong AND reschedule), doctor stage, the free-form "other" track, waiting
  period. Five writers
  build the same `ACTION_EXTENDED` payload; `extend_action_payload()` is the ONE
  home for its shape and for the F2-33 `important` rule (the manager's words are
  ALWAYS stored; the flag alone decides whether the card shows them — fix-6 T5
  added the keyword `important: bool | None`, the BRAIN's say, `None` keeping
  the legacy derivation; `ManagerReason` bundles full_ru/full_uz/important into
  one value for a writer whose signature would cross the argument cap). Enforced by
  the ast-grep rule `use-extend-action-payload` — a hand-built `payload={…}` on an
  `ACTION_EXTENDED` append is a gate error.
- **Extension points:** `extra=` carries the per-action date key
  (`new_end_date` / `new_expected_date` / `new_scheduled_date`) plus any
  per-service fields (`original_lang`, `normalized_by_llm`); the builder never
  guesses which date an action uses.
- **NOT for / do not merge with:** every OTHER payload that chains by
  `previous_event_id` — verdicts, `ANALYSIS_RESULT`, cancels. They share the
  chaining key, not the shape, and the rule is scoped to `ACTION_EXTENDED` alone
  so they keep their own literals.
- **Example** (from `other_service.reschedule_other`):
  `payload=extend_action_payload(previous_event_id=previous_event_id, full_ru=full_ru, full_uz=full_uz, extra={"new_end_date": new_end_date.isoformat()})`

### apps.potential.services.track_state.conversation_state
`apps/potential/services/track_state/conversation_state.py`
**Card scope:** paths `apps/potential/services/track_state/conversation_state.py` · verified `eb4897d54`
- **Use when:** anything needs to know what the manager and ONE performer have
  said to each other — the thread renderer, the 💬N badge counts, a future
  history surface. `compute_conversation_state(events)` folds every
  `LAB_MESSAGE`/`DOCTOR_MESSAGE` into per-performer rounds; a round ends at that
  performer's read watermark, so the next message starts fresh (fix-2 §4.6);
  the round's `unseen_count` property IS the 💬N badge — derived from its
  items, never stored.
- **Extension points:** `ConversationPerformer` gains a member when a new
  counterpart can converse. The watermark is the MAX of the legacy
  `PARTNER_MESSAGES_SEEN` pass and `CONVERSATION_READ` — never drop the legacy
  half, it is what kept live girls' history from resurfacing.
- **NOT for / do not merge with:** `question_state` (a FORMAL gated question,
  one at a time per performer — a conversation is just words, and a future
  performer may converse without ever holding a question; the enums are
  deliberately separate); `fold.unread_partner_message_events` (the raw legacy
  pass this GENERALIZES, still used inside it).
- **Example:** `compute_conversation_state(card.events).for_performer(
  ConversationPerformer.LAB)`.

### apps.potential.features.potential_pipeline.render.thread_message
`apps/potential/features/potential_pipeline/render/thread_message.py`
**Card scope:** paths `apps/potential/features/potential_pipeline/render/thread_message.py` · verified `eb4897d54`
- **Use when:** rendering a conversation for the manager. `build_thread_view`
  returns the text + the two-button keyboard; `ThreadCb(prefix="thr")` carries
  `act` (r/k, a `Literal`), `cid`, `perf` and `up_to` — the newest event id the
  RENDERED message shows; the mark-read button watermarks exactly that, never
  the live DB max, so a stale-screen press cannot swallow a mid-debounce reply.
  Files render as WORD-LINKS through
  `libs.files.link_tokens` — numbered only when a kind repeats, joined by two
  SPACES and never a dot (owner).
- **Extension points:** a new file kind adds its label to
  `libs.templates.thread_speech` and a branch in `_file_word`. The line format
  itself lives in `libs.telegram.speech` — extend THERE, not here.
- **NOT for / do not merge with:** `libs.telegram.speech` (the one-line speaker
  format, shared with the group relays — this composes a whole SCREEN out of
  those lines); the deleted `inbox_items` renderer it replaced.
- **Display law:** the body crosses `md_to_telegram_html` exactly once here; the
  composer never double-escapes. Pinned by the T8 `_COMPOSERS` guard.
- **Example:** see `handlers/track_b/thread.py::post_thread_fresh`.

### apps.potential.services.track_state.primaries
`apps/potential/services/track_state/primaries.py`
**Card scope:** paths `apps/potential/services/track_state/primaries.py` · verified `eb4897d54`
- **Use when:** anything needs to know whether the cycle's program is still the
  MANAGER's to change. `compute_primaries(events) -> PrimariesState` folds the
  mirrored `analysis_accepted` milestone; `.started` is the boundary — the round's
  FIRST accepted analysis (primary-and-transition §4.2). Pure, no I/O, one O(n)
  pass over `card.events`, exactly like its `track_state/*` siblings.
- **Extension points:** `PrimariesState` carries `first_send_id`, `started_on`,
  `accepted_send_ids` and `last_accepted_send_id` — the last is what a top-up
  send passes as `carry_from_send_id` (§4.6). Add a FIELD here rather than a
  second fold anywhere else.
- **NOT for / do not merge with:** never write a second accepted-analysis
  counter — a gate, a render or lab-topic-dialog block E all READ this fold.
  `tests/apps/potential/drift_locks/test_one_boundary.py` reds any other module
  that so much as names `ANALYSIS_ACCEPTED`. It is also NOT the home of standing
  doctor blocks: those live in `effective_program.py` and, unlike this fold, do
  NOT reset on `ADDED_TO_PIPELINE`.
- **Example** (from `mcp_producer_tools._run_set_switch_program`):
  `if compute_primaries(card.events).started: return _refuse(...)`

### apps.potential.services.duty_routing
`apps/potential/services/duty_routing.py`
**Card scope:** paths `apps/potential/services/duty_routing.py` · verified `eb4897d54`
- **Use when:** you need the DUTY that owns a round — `duty_for_program` (the
  conveyor's default: a pure donor round is the 2nd doctor's, everything else the
  1st's), `duty_for_plan_doctor` (the step's own doctor), `duty_for_transition`
  (the side a doctor-authorized transition ADDED). Three pure answers, one home,
  so a fourth site cannot spell the mapping a fourth way (§4.7).
- **Extension points:** `duty_for_plan_doctor` is DERIVED from
  `verdict_plan.DUTY_TO_DOCTOR`, so the two can never drift; a new program joins
  `_COMPONENTS` and every answer follows.
- **NOT for / do not merge with:** it decides ROUTING only. Whether a program is
  allowed at all is `mcp_producer_tools._program_gate` + `effective_program`;
  whether the round may be dispatched is `primaries`. An unknown program string
  returns None — never route a girl blind.
- **Example** (from `doctor_dispatch._dispatch_one_locked`):
  `expected_duty = ctxt.ordered_duty or duty_for_program(str(program))`

### apps.potential.features.potential_pipeline.render.identity_confrontation
`apps/potential/features/potential_pipeline/render/identity_confrontation.py`
**Card scope:** paths `apps/potential/features/potential_pipeline/render/identity_confrontation.py` · verified `773e009eb`
- **Use when:** a passport read found girls who may be the same person and the
  manager has to answer — `build_identity_confrontation(passport_name=…,
  candidates=…)` returns the rich message AND its keyboard: the read name as the only bold
  node, the count in WORDS, one collapsed `details` per candidate carrying her
  photo, blue number buttons five per row, and the ✖️ «no match» button always
  last on its own row. Nothing follows the last candidate.
- **Extension points:** `ConfrontationCandidate` is the input record (pure
  primitives + an optional `photo_file_id`); `matched_line(candidate)` is the
  C20 wording rule on its own, reusable wherever a match has to be NAMED — what
  the shown photo proves is a bare field name, what no photo can show is printed
  as its raw value with no label.
- **NOT for / do not merge with:** `services/identity_search.py` (WHO matched —
  this renders the answer, it never searches); `handlers/identity_answer.py` +
  `services/identity_answer_service.py` (what the press WRITES). The module is
  PURE — no repo, no bot, no I/O — which is what lets the thirteen owner cases
  be one parametrized matrix.
- **Trap:** the caller resolves the photo KIND first; `photo_file_id` must be
  None unless `resolve_kind(...)` said "photo", because a document-stored
  passport crashes `InputRichBlockPhoto` on send.
- **Guard:** `tests/apps/potential/features/potential_pipeline/render/test_identity_confrontation.py`
  (the thirteen cases, the C20 rules, the single bold node, nothing-follows).
