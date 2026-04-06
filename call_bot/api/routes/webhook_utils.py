"""Shared utilities for webhook route handlers."""


def parse_meta(meta: str) -> tuple[int, int] | None:
    """Parse 'contact_id:telegram_id' from Unitalk meta string."""
    parts = meta.split(":", 1)
    if len(parts) != 2:
        return None
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None
