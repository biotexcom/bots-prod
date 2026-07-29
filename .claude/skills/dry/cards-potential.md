# dry cards — apps/potential zone

## Contents
- `apps.potential.services.track_state.conversation_state` — the per-performer conversation fold
- `apps.potential.features.potential_pipeline.render.thread_message` — the thread message surface
- `apps.potential.common.action_payload` — the ONE `ACTION_EXTENDED` payload builder

### apps.potential.common.action_payload
`apps/potential/common/action_payload.py`
**Card scope:** paths `apps/potential/common/action_payload.py` · verified `0063cc2c`
- **Use when:** a service extends a scheduled action — analyses, treatment
  (prolong AND reschedule), doctor stage, the free-form "other" track, waiting
  period. Five writers
  build the same `ACTION_EXTENDED` payload; `extend_action_payload()` is the ONE
  home for its shape and for the F2-33 `important` rule (the manager's words are
  ALWAYS stored; the flag alone decides whether the card shows them). Enforced by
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
**Card scope:** paths `apps/potential/services/track_state/conversation_state.py` · verified `e4383c608`
- **Use when:** anything needs to know what the manager and ONE performer have
  said to each other — the thread renderer, the 💬N badge counts, a future
  history surface. `compute_conversation_state(events)` folds every
  `LAB_MESSAGE`/`DOCTOR_MESSAGE` into per-performer rounds; a round ends at that
  performer's read watermark, so the next message starts fresh (fix-2 §4.6).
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
**Card scope:** paths `apps/potential/features/potential_pipeline/render/thread_message.py` · verified `e4383c608`
- **Use when:** rendering a conversation for the manager. `build_thread_view`
  returns the text + the two-button keyboard; `ThreadCb(prefix="thr")` carries
  `act` (r/k), `cid`, `perf`. Files render as WORD-LINKS through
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
