"""Potential domain errors."""

# ReportBuildError now lives in libs/ (generic across report tools — see MCP2)
# and is re-exported here so existing `potential` imports keep their path.
from libs.core.errors import BaseAppError, InfraError, ReportBuildError, UserError

__all__ = [
    "ArchiveWriteError",
    "CallbackAlreadyReturned",
    "CallbackQueueWriteError",
    "DifWriteError",
    "EventNotFoundError",
    "FinalePreconditionsNotMet",
    "FinaleWriteError",
    "FinalizationError",
    "FinalizationRepeatError",
    "PassportDobMissingError",
    "PotentialError",
    "ReassignTargetMissingError",
    "ReassignWriteError",
    "ReportBuildError",
]


class PotentialError(BaseAppError):
    """Root for potential domain errors."""


class EventNotFoundError(PotentialError):
    """CandidateEvent not found by id — lookup during flow finalization (S4+)."""


class FinalizationRepeatError(PotentialError):
    """This terminal event already happened since the girl's LAST entry.

    The domain replacement for the four dropped «one decision per life» unique
    indexes: it refuses a stale-button double-tap while allowing a legitimate
    second lap through the pipeline. Each caller maps it to its own
    user-visible error.
    """


class PassportDobMissingError(PotentialError):
    """fix-4 §4.9: a passport read without a DOB is not saved — the send/
    reschedule age gates key on `contact_passports.dob` while the card
    keys on `contacts.date_of_birth`; a dob-less row lets them diverge
    (AGE_STOP card + passing gate). Raised by `PassportApplyService.apply`
    (the single choke point — covers every future caller, incl. the
    reuse/re-read path: an unreadable read must not refresh freshness);
    `link_by_passport` translates it to a brain refusal (re-shoot)."""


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
    finalization event since her LAST entry — caught by the domain guard
    `ensure_no_terminal_since_last_entry`, which replaced the dropped partial
    unique index `idx_unique_contact_joined_program`).

    Handler maps this to a bilingual toast via `popup_finale_already_done()` /
    `popup_finale_preconditions_not_met()` and re-renders the card.
    """


class DifWriteError(FinalizationError):
    """Failed to write a Track D event (dif_injected/flown + side effects)."""


class CallbackAlreadyReturned(UserError):
    """Return-to-queue refused — she already went back since her last entry.

    Raised by `ReturnToQueueService.return_to_queue` when the domain guard
    `ensure_no_terminal_since_last_entry` catches a stale-keyboard double-tap.
    (It replaced `idx_unique_contact_returned_to_queue`, dropped by
    `potential/006` — that index also refused a legitimate second lap.)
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
