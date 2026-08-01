# libs/lab_link — the ONLY potential→lab seam (foundation §17)

`apps/potential` may never import `apps.lab`; the producer dispatches a girl
to a lab through this port alone.

## Port (`libs/lab_link/__init__.py` — imports stdlib/typing ONLY)
```python
type LabLinkProgram = Literal["surrogate", "surrogate_donor", "donor"]

class LabNotLoadedError(LookupError): ...  # lab id not in the boot registry

class LabDispatcher(Protocol):
    async def create_send(*, contact_id, lab_id, program: LabLinkProgram,
                          passport_file_id, passport_name,
                          appointment_date,
                          carry_from_send_id: int | None = None) -> int: ...
                                                             # primary-and-transition §4.6
    async def cancel_send(send_id, *, reason) -> None: ...   # 1d Task 10
    async def repaint_identity(send_id) -> None: ...         # fix-3 §4.8 (item o)
    async def rebuild_send_program(send_id, program: LabLinkProgram) -> None: ...
                                                             # primary-and-transition §4.4
    async def deliver(*, lab_id=None, send_id: int, text_uz, files,
                      reply_to_message_id=None, sender_id=None,
                      origin=None) -> int: ...

class CandidateLabSink(Protocol):                            # 1d Task 6 — the REVERSE seam
    async def lab_came(*, contact_id, send_id, came_on) -> None: ...
    async def lab_no_show(*, contact_id, send_id, on_date) -> None: ...
    async def analysis_accepted(*, contact_id, send_id, panel_item,
                                accepted_on) -> None: ...     # primary-and-transition §4.1
    async def analyses_collected(*, contact_id, send_id, collected_on,
                                 deviations) -> None: ...
    async def lab_message(*, contact_id, send_id, text_uz, text_ru, file_ids,
                          reply_to_message_id=None, created_by=0) -> None: ...
```
The program literals are string-identical to `LabProgram` (enum-boundary
discipline: each side coerces at its edge; the producer's `_PROGRAMS`
whitelist is DERIVED from this Literal and drift-locked to both app enums).
`SendService.create_send` raises `LabNotLoadedError` BEFORE any insert when
the lab id is missing from its boot snapshot — the producer tool catches
exactly this type (a deep `KeyError` from the post-commit path propagates).

`cancel_send(reason)` is idempotent (`lab_send_cancel_noop`) + deletes the girl's
topic. `reason="rescheduled"` DELETES the old board card outright (F2-35 — a
replacement card follows right after, so history lives in the topic + DB, never
a tombstone); any other reason keeps a tombstone edit — UZ caption
`cancelled_by_manager` «❌ Bekor qilindi».
`deliver` posts a manager message into the GIRL'S topic
(`BoardService.deliver_message`). fix-3 §4.19 (item t): `send_id` is REQUIRED —
General carries board cards only, so there is no girl-less destination and the
type says so; a caller with no send refuses BEFORE the port
(`mcp_producer_tools._deliver_into_lab_topic` → `NOT_DISPATCHED_YET`;
`apps/doctor/services/relay_executor._deliver_lab` → kept pending +
`relay_lab_no_send`).

`repaint_identity(send_id)` re-renders the board card + topic title after a
transfer or a corrected passport name (fix-3 §4.8). `rebuild_send_program(
send_id, program)` re-cuts a send for a new program — row, snapshot
(`merge_snapshot_for_program`), board card, topic icon + title. The lab-side
belt guards FILLS, not arrival (primary-and-transition §4.4): ANNOUNCED **and**
ARRIVED are rebuildable while the panel is still empty, and the check plus the
re-cut run inside ONE `apply_to_snapshot` transaction, so a fill landing
mid-rebuild cannot be clobbered. A panel that already holds a fill refuses and
pages `lab_rebuild_program_refused` at ERROR with `reason="filled_slots"`; a
non-rebuildable status refuses at INFO with `reason="status"`. Both are driven
by `apps/potential/services/mirror.py`, whose `_rebuild_program` query selects
`status IN ('announced', 'arrived')` — an 'announced'-only query would leave the
widened belt unreachable.

`create_send(carry_from_send_id=…)` seeds a top-up round from that send's FINAL
snapshot instead of an empty panel (primary-and-transition §4.6): the slots are
re-cut for the new program by `merge_snapshot_for_program`, so the girl is asked
only for what the new panel adds, in ANY lab. The previous round's own
bookkeeping — collected marks, `collected_by`/`collected_at`, header message id,
board-expand state and the file trail — is reset; only the slots carry.
`None` (the default) is today's empty panel, byte-identical.

`analysis_accepted(...)` is the REVERSE report of the cycle's boundary
(primary-and-transition §4.1): the lab fires it on EVERY accepted file that
filled a slot, and the adapter's `_write_milestone` keeps ONE row per send, so a
first write lost to a transient failure self-heals on the next accept. Only
`apps/potential/services/track_state/primaries.py::compute_primaries` folds it —
drift-locked by `tests/apps/potential/drift_locks/test_one_boundary.py`.

## Adapters — BOTH directions
`CandidateLabSink` is the lab→potential half: implemented by
`apps/potential/adapters/lab_sink.py::EventCandidateLabSink` (APP scope,
`apps/potential/providers/lab_sink.py`), consumed by `apps/lab/services/
send_service.py` (came/no-show), `lab_intake_service.py` (collected) and the
lab dialog feature (messages). Idempotency: SELECT-then-skip on
`payload->>'send_id'` per milestone type (C17).

## Adapter (lab side)
`apps/lab/adapters/lab_link.py::SendServiceLabDispatcher` wraps
`SendService.create_send`, coercing `program → LabProgram`. Provided AS
`LabDispatcher` at REQUEST scope by `LabProvider` (`apps/lab/providers/lab.py`).
Migration `lab/003_send_contact.sql` added the columns the port carries:
`lab_sends.contact_id` (FK + index; `ON DELETE SET NULL` since
`lab/004_send_contact_fk.sql` so `move_to_trash` never trips the FK),
`appointment_date`. The `note_uz` column that shipped with them was DROPPED
end-to-end in fix-3 §4.2 (`db/migrations/lab/011_drop_note_uz.sql`) — the note
existed nowhere but the board caption and the owner retired it whole.

## Consumer (potential side)
`send_to_lab` (`apps/potential/mcp_producer_tools.py`) resolves `LabDispatcher`
from a fresh request sub-container. The `LABS:` state block and the lab
seatbelt read the SHARED `call_bot.lab_partners` table via the potential-owned
thin reader `apps/potential/repositories/lab_partners_reader.py` (same
shared-schema pattern as `managers`; the DDL owner is the call_bot migration).

## Drift-locks
`tests/libs/lab_link/test_port_boundary.py`:
- `libs/lab_link` imports stdlib/typing only (AST walk);
- no file under `apps/potential` contains the lab project's import path.
`tests/apps/lab/adapters/test_lab_link_adapter.py` pins the structural
conformance + the literal→enum coercion.
