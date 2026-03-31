"""RefreshResult — return type for CallService.refresh()."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RefreshResult:
    """Result of checking call status via History API.

    Exactly one flag is True (or all False for "not in CALLING state").
    """

    too_early: bool = False
    still_calling: bool = False
    api_error: bool = False
    state_changed: bool = False
