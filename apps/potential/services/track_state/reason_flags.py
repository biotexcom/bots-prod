"""reason_is_important — the ONE read of the F2-33 `important` payload flag.

Every fold that folds a manager's reason calls this, so the legacy fallback
exists once instead of per-branch (norm 2).
"""

from __future__ import annotations

from collections.abc import Mapping


def reason_is_important(payload: Mapping[str, object]) -> bool:
    """F2-33: does this reason belong on the card?

    Legacy payloads (everything written before fix-5) carry no `important` key —
    they fall back to «he typed something», which is what the old
    `extension_count > 0` accordion gate amounted to in practice: a first
    scheduling has no typed reason, a reschedule does. So already-stored girls
    render exactly as before."""
    flag = payload.get("important")
    if flag is None:
        return bool(str(payload.get("full_ru", "")).strip())
    return bool(flag)
