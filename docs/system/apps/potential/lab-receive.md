# System — lab receive loop (Conveyor-1d)

What happens on the MANAGER's side after a girl was dispatched to a lab
(`sent_to_lab`, see `producer-dialog.md`): the lab's milestones flow back as
`candidate_events`, the card/list re-colour, and the lab↔manager Q&A pairs up.
Event payloads: `events-catalog.md` «Receive loop». The lab-side wiring that
CALLS the sink: `system/apps/lab/general-board.md` + `intake.md`.

## The seam
`libs/lab_link::CandidateLabSink` (the reverse port; `lab-link.md`) →
`apps/potential/adapters/lab_sink.py::EventCandidateLabSink` (APP scope,
`providers/lab_sink.py`). Milestones are **send_id-anchored** and idempotent
per `(event_type, send_id)` — a lab retry never double-writes. Sink failures
on the lab side are isolated (`_report_milestone` catches + `logger.exception`)
so a potential-side outage never breaks the lab's own flow.

primary-and-transition §4.1 added a fifth milestone to this seam:
`analysis_accepted`, fired by `apps/lab/services/lab_intake_service.py::_report_accepted`
on EVERY accepted file that filled a slot (post-commit, the `_report_blood`
contract — infra failure → `lab_accepted_sink_failed` at ERROR, swallowed; a bug
propagates). The same `(event_type, send_id)` idempotency keeps ONE row per
round, so firing on every accept IS the self-heal for a lost first write, and
the manager's open card repaints once per round rather than once per file.

## States & colours (fold: `services/track_state/compute_analyses.py`)
| Milestone | AnalysesState | Card 🧪 line (`render/track_b_analyses_line.py`) | List idle (`render/idle_line.py`) |
|---|---|---|---|
| `sent_to_lab` | ACTIVE, `send_id` set | 🟡/🟠 by date («ждём») | — |
| `lab_came` | ACTIVE + `came_on` | 🔵 `taking_analyses()` on the day; then «ждём результат N дн.» (`waiting_results(days)`, Tashkent day arithmetic) | — |
| `analyses_collected` | CLOSED_SUCCESS, keeps `send_id` + `deviations` | 🟢 + `<blockquote expandable>` of `deviation_line()`s (↑/↓ vs the printed reference) or `no_deviations()`; a ф3 УЗИ finding renders `⚠️ {label}: {finding_text}` in the SAME block | `💤 ✅ 🧪` |
| `analysis_accepted` | (no `AnalysesState` change — folded separately by `services/track_state/primaries.py::compute_primaries`) | — (card renders of primaries state are out of scope) | — |
| `blood_type_verified` | (audit only — no fold state) | — (the card's `🏥 {blood_type}` line reads `contacts.blood_type`, which the lab hook overwrote) | — |
| `lab_no_show` | CLOSED_NEGATIVE `lab_no_show`, empty `full_*` | 🔴 + `lab_no_show_fact()` — an unresolved FLAG, not a reasoned close | `💤 🔴 🧪` |
| `close_send` after 🔴 | CLOSED_NEGATIVE `no_show` via `supersedes_send_id` | standard reasoned ❌ + accordion | `💤 ❌ 🧪` |
| `reschedule_send` | new ACTIVE send (`supersedes_send_id` closes the old round) | back to 🟡/🟠 | — |

`Deviation` is a frozen dataclass (`models/analyses_state.py`); parsing is
tolerant (`_parse_deviations` drops malformed entries, never crashes a fold). ф3
added a discriminated `kind: "numeric" | "finding"` (default `"numeric"` → old
payloads read numeric) + `finding_text`/`label`; `flag` is `| None` (a finding has
no direction). `_parse_deviations` branches on `kind` — a finding needs only
`panel_item`/`label`/`finding_text`; `deviation_line` renders a finding
`⚠️ {label}: {finding_text}` (form-verbatim, same string both languages). The
lab-side `finding_entries(snap)` produces these entries; the RU `label` rides the
sink payload so `potential` never imports the lab panels (boundary-safe).

## Manager conduct — through the brain only (D5b)
The transitional waiting sub-card died in 1d: EVERY 🧪 tap (EMPTY, CLOSED and
ACTIVE alike) enters the buttonless producer dialog (`producer-dialog.md`).
Reschedule/close/question are conducted via the `reschedule_send` /
`close_send` / `deliver_to_topic` tools — all gated on `ToolContext.confirmed`.

## Q&A pairing + 💬 badges
- Lab → manager: the lab dialog's ✅ writes `lab_message(direction="lab")`
  (`apps/lab/features/dialog/`); manager → lab: `deliver_to_topic` writes
  `direction="manager"` and posts into the girl's topic via
  `LabDispatcher.deliver`.
- A girl-bound `direction="manager"` delivery IS a confirm outcome (fix-4 §4.1):
  `ProducerOutcomeService.outcome` counts a fresh `lab_message(direction="manager")`
  as a satisfied ✅ turn, so the producer dialog collapses without a false
  «couldn't process» banner. The `direction` filter is load-bearing — a concurrent
  `direction="lab"` receive-loop row is NOT confirm-gated and must not fake an
  outcome. See `producer-dialog.md`.
- Unseen = lab-direction messages after that performer's read watermark.
  **fix-2:** the source is `services/track_state/conversation_state.py`, whose
  watermark is the MAX of the legacy `partner_messages_seen.up_to_event_id`
  pass and the new `CONVERSATION_READ` event (the SQL twin
  `libs/repositories/unseen_lab_messages.py` still serves the 💎 tab badge).
- Badge surfaces, all `💬N` WITH the number since fix-2 (ledger 8): 💎 tab,
  list row after the name, card 🧪 button, submenu 🧪 button. The dialog-entry
  hint is DELETED. Cleared ONLY by the manager — [Прочитано] on the thread, or
  her own reply (`CONVERSATION_READ`); the brain can no longer clear a badge.

## Pending identity
`record_identity_answer(answer="pending")` (the manager's "wait / I'll check"
answer to the identity confrontation — NOT confirm-gated, fix-3) writes
`identity_check_pending`. **The ⏳ CARD line it used to raise is DELETED**
(queue §2, T1: «он зайдёт ещё раз» — the manager returns to the girl anyway),
together with `compute_pending_identity`, `build_pending_identity_part` and the
`PotentialCardData` field. The event itself is load-bearing and stays: it is
what `identity_search` reports as `pending: true`, and what T12's blocking
producer STATE line reads (`system/producer-dialog.md` § `confront_identity`).
A pair stops being pending on a newer `contact_link_suspected` (with
`confirmed`) OR an `identity_refuted` for the same pair. The "no — a
different person" answer is `record_identity_answer(answer="refuted")`
→ `identity_refuted` (clears the line + suppresses the pair).

## General-topic boundary — CLOSED (fix-3 §4.19, item t)
There is no girl-less lane any more. `candidate_events.contact_id` is NOT NULL,
and rather than keeping an event-less side channel the owner closed the door:
General carries board cards only, so every lab question rides the GIRL'S topic
and a girl with no live send is refused (`NOT_DISPATCHED_YET`) — her topic is
born with her dispatch. The `general` / `lab_id` tool arguments, the girl-less
`deliver`, and the whole lab General dialog are deleted. Lab-initiated routing
(«send to all managers or one») is Conveyor-2.

## The instant mirror (fix-3 §4.8, items h+o)
Every successful `candidate_events` append fires ONE hook —
`apps/potential/services/mirror.py::MirrorService.on_event` — wrapped around all
three write paths (`MirrorEventWriter`, the lab sink, the doctor sink). It
repaints what is ON SCREEN right now, from FRESH state, and never fails the
write it followed:
- MANAGER half — resolve `contacts.assigned_to`, read her
  `RedisPotentialSession` handler state, and re-render the screen she is on by
  NAME (`card` · `submenu_a` · `submenu_b` · `list`); `dialog` is never painted
  over, and the presser's own event is skipped (`mirror_skip`).
- LAB half — `contact_reassigned` → `LabDispatcher.repaint_identity`;
  `program_switched` with a still-EMPTY send, ANNOUNCED or ARRIVED → `rebuild_send_program` (the
  program is read fresh from `contacts.program_type`).
Events: `mirror_push_started` / `mirror_push_completed` (INFO),
`mirror_push_skipped` (DEBUG), `mirror_push_failed` (exception),
`mirror_lab_started` / `mirror_lab_completed`, `mirror_lab_rebuild_started` /
`mirror_lab_rebuild_completed`, `mirror_lab_program_unknown` (WARNING).

## Tests
Fold: `tests/apps/potential/services/track_state/test_compute_analyses_receive.py`
(hypothesis order-robust pool) + `test_unseen_and_pending.py`. Renders:
`render/test_receive_lines.py`, `render/test_badges.py`. Sink:
`tests/apps/potential/adapters/test_lab_sink.py` (real DB). Closed loop:
`tests/apps/potential/scenarios/test_receive_loop_e2e.py`.
