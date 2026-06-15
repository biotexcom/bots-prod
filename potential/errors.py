"""Potential domain errors."""

from libs.errors import BaseAppError, InfraError, UserError

__all__ = [
    "ArchiveWriteError",
    "CallbackAlreadyReturned",
    "CallbackQueueWriteError",
    "DifWriteError",
    "EventNotFoundError",
    "FinalePreconditionsNotMet",
    "FinaleWriteError",
    "FinalizationError",
    "PotentialError",
    "ReassignTargetMissingError",
    "ReassignWriteError",
    "ReportBuildError",
]


class PotentialError(BaseAppError):
    """Root for potential domain errors."""


class EventNotFoundError(PotentialError):
    """CandidateEvent not found by id — lookup during flow finalization (S4+)."""


class FinalizationError(InfraError):
    """Base for finalization transactional errors (Phase S6)."""


class CallbackQueueWriteError(FinalizationError):
    """Failed to write contact_returned_to_queue + UPDATE contacts (Phase 9)."""


class FinaleWriteError(FinalizationError):
    """Failed to write contact_joined_program + UPDATE contacts (Phase 6)."""


class ArchiveWriteError(FinalizationError):
    """Failed to write contact_archived event + UPDATE contacts.status='archived'
    + move_to_trash RPC (Phase 8).

    The transaction is wrapped in `async with conn.transaction():` so any
    `asyncpg.PostgresError` (or `InterfaceError`) inside auto-rolls back; the
    service catches at the OUTER boundary and translates to this error so
    handlers can show a bilingual toast without coupling to asyncpg specifics.
    """


class FinalePreconditionsNotMet(UserError):
    """Finale-write blocked by stale-keyboard re-check.

    Raised by `FinaleService.mark_joined_program` when `compute_finale_preconditions`
    returns `met=False` (e.g. an analysis verdict flipped to `treatment_needed`
    after the trainee opened the sub-card, OR the contact already has a
    finalization event in the log — caught via DB-level partial unique index
    `idx_unique_contact_joined_program`).

    Handler maps this to a bilingual toast via `popup_finale_already_done()` /
    `popup_finale_preconditions_not_met()` and re-renders the card.
    """


class DifWriteError(FinalizationError):
    """Failed to write a Track D event (dif_injected/flown + side effects)."""


class CallbackAlreadyReturned(UserError):
    """Return-to-queue blocked by partial UNIQUE index — already returned.

    Raised by `ReturnToQueueService.return_to_queue` when
    `idx_unique_contact_returned_to_queue` trips on a stale-keyboard double-tap.
    Handler shows a bilingual "already returned" toast (no retry).
    """


class ReassignTargetMissingError(UserError):
    """Transfer target manager row no longer exists — deleted (or its telegram_id
    changed) between the transfer-screen render and the tap. The screen lists only
    active managers, but the tap-time lookup is by telegram_id with no is_active
    filter, so a merely *deactivated* target still resolves and the reassign
    succeeds; only a missing row raises this. User-recoverable: reopen the card and
    pick another manager. (Was a bare ``ValueError`` in ``ReassignService``.)"""


class ReassignWriteError(InfraError):
    """Reassign transaction (UPDATE contacts + INSERT contact_reassigned) failed —
    a DB/infra error. ``ReassignService`` wraps ``asyncpg`` at the OUTER boundary
    so the handler can show a bilingual toast without coupling to asyncpg
    specifics (same pattern as ``ArchiveWriteError``)."""


class ReportBuildError(PotentialError):
    """Building the Потенциальные .xlsx failed (DB read or openpyxl render). The
    qa report handler catches it, replies a bilingual fallback, and
    `logger.exception`s so the error topic sees it (mirrors ArchiveWriteError's
    outer-boundary convention)."""
