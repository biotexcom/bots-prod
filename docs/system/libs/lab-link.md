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
                          appointment_date) -> int: ...
    async def cancel_send(send_id, *, reason) -> None: ...   # 1d Task 10
    async def repaint_identity(send_id) -> None: ...         # fix-3 §4.8 (item o)
    async def rebuild_send_program(send_id, program: LabLinkProgram) -> None: ...
                                                             # fix-3 §4.14 (item n)
    async def deliver(*, lab_id=None, send_id: int, text_uz, files,
                      reply_to_message_id=None, sender_id=None,
                      origin=None) -> int: ...

class CandidateLabSink(Protocol):                            # 1d Task 6 — the REVERSE seam
    async def lab_came(*, contact_id, send_id, came_on) -> None: ...
    async def lab_no_show(*, contact_id, send_id, on_date) -> None: ...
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
send_id, program)` re-cuts an ANNOUNCED send for a new program — row, snapshot
(`merge_snapshot_for_program`), board card, topic icon + title; the lab side
refuses it for any non-announced send (fix-3 §4.14). Both are driven by
`apps/potential/services/mirror.py`.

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
