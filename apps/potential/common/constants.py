"""Potential constants — page size, filter keys."""

from typing import Final

PAGE_SIZE: Final[int] = 5

# Maximum age (inclusive) for surrogate-donor program eligibility.
DONOR_AGE_MAX_INCLUSIVE: Final[int] = 31
# 1d §D-4.13: surrogate programs stop at 40 — a CODE gate (tools + card mode).
SURROGATE_AGE_MAX_INCLUSIVE: Final[int] = 40

# Coke (COC) course length in days.
COKE_COURSE_DAYS: Final[int] = 21
