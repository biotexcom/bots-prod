# dry cards — apps/potential zone

## Contents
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
