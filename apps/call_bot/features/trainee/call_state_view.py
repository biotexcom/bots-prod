"""ContactState → UI semantics — pure view functions (no I/O).

Single home for every render decision derived from the Redis call state, so the
contact card and the batch list can never diverge on what "готово"/итог means.
Both renderers import from here; neither re-derives the rules locally.

Redis ``ContactState`` is the SINGLE source of truth for what the obzvon UI
renders. The DB stays the durable business record and is never read back for the
in-session card/list render — see ``selected_disposition``.
"""

from __future__ import annotations

import structlog

from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.enums import TRASH_DISPOSITIONS, CallResult, Disposition

logger = structlog.get_logger(__name__)

# Disposition string values that paint the list button red regardless of reach.
_TRASH_VALUES: frozenset[str] = frozenset(d.value for d in TRASH_DISPOSITIONS)


def _parse_disposition(raw: str | None) -> Disposition | None:
    """Defensive Disposition parse — corrupt/unknown blob value → None, never raises."""
    if not raw:
        return None
    try:
        return Disposition(raw)
    except ValueError:
        logger.warning("unknown_disposition", raw_disposition=raw)
        return None


def selected_disposition(state: ContactState) -> Disposition | None:
    """The итог the obzvon UI renders, taken from Redis call state ONLY.

    Source-of-truth accessor. ``ContactState.disposition`` is stored as the raw
    enum *value* string; convert it back to ``Disposition`` so callers keep a
    typed value. An empty/unknown string yields ``None`` (never raises) — same
    defensive pattern as ``_parse_call_result``: a corrupt blob must not crash
    the render, it self-heals to the "no итог yet" view.
    """
    return _parse_disposition(state.disposition)


def pending_confirm_disposition(state: ContactState) -> Disposition | None:
    """The итог awaiting confirm (obzvon-1 §G), from the Redis blob ONLY.

    Same defensive parse as ``selected_disposition`` — a corrupt
    ``pending_disposition`` self-heals to the buttons card, never crashes.
    """
    return _parse_disposition(state.pending_disposition)


def is_processed(state: ContactState) -> bool:
    """Готово (processed) iff an итог (disposition) is set.

    Single source of truth used by every consumer: button colour
    (``button_style``), the all-done flag (``format_batch_text``), the «Новый
    список» server guard, and the fresh-ad 📱 icon. A girl called without an
    итог stays NOT processed → blue → still in the list. Wrong phone is no
    longer special: it now receives a real bot-set итог (wrong_number) on the
    auto-trash path, so the disposition check covers it.
    """
    return state.disposition is not None


def button_style(state: ContactState) -> str:
    """Map ContactState to a Telegram button style (explicit precedence).

    Top-down, first match wins:
      1. no итог yet                       -> "primary" (blue)
      2. итог is a trash disposition        -> "danger"  (red)
      3. reached (ANSWER) + non-trash итог  -> "success" (green)
      4. otherwise (not reached + итог)     -> "danger"  (red)

    Branch 1 reuses ``is_processed`` so "готово" has a single definition.
    """
    if not is_processed(state):
        return "primary"
    if state.disposition in _TRASH_VALUES:
        return "danger"
    if state.result == CallResult.ANSWER:
        return "success"
    return "danger"


# Combos where the call button should NOT reappear after a result (spec: 📞=Нет).
_NO_CALL_COMBOS: frozenset[tuple[str, int]] = frozenset(
    {
        ("ANSWER", 16),
        ("FAIL", 1),
        ("FAIL", 41),
    }
)

# Dispositions after which "📞 Позвонить" reappears.
_CALL_AFTER_DISPOSITIONS: frozenset[Disposition] = frozenset(
    {
        Disposition.NOT_TALKED,
        Disposition.NO_AUDIO,
        Disposition.NO_ANSWER,
        Disposition.BUSY,
    }
)


def show_call_after_result(state: str, cause: int) -> bool:
    """Whether 📞 reappears after a (non-disposition) call result."""
    return (state, cause) not in _NO_CALL_COMBOS


def show_call_after_disposition(disposition: Disposition) -> bool:
    """Whether 📞 reappears after a selected итог."""
    return disposition in _CALL_AFTER_DISPOSITIONS
