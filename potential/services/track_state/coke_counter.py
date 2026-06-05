"""Coke-course length constant (21-day course).

`_CYCLE_LENGTH` is the only live export — imported by `sort_key.py` (via
`_COKE_TOTAL`). The former `compute_last_coke_cycle` header counter was replaced
by the per-stage `compute_coke` fold and removed.
"""

from __future__ import annotations

from typing import Final

_CYCLE_LENGTH: Final[int] = 21
