"""Potential constants — page size, filter keys."""

from typing import Final

PAGE_SIZE: Final[int] = 5

# Maximum age (inclusive) for surrogate-donor program eligibility.
DONOR_AGE_MAX_INCLUSIVE: Final[int] = 31
# 1d §D-4.13: surrogate programs stop at 40 — a CODE gate (tools + card mode).
SURROGATE_AGE_MAX_INCLUSIVE: Final[int] = 40

# fix-3 §4.4: the producer rule's "fresh ≈ 2 months" window — CODE does the
# date math (models are unreliable at temporal arithmetic).
PASSPORT_FRESH_DAYS: Final[int] = 60

# Coke (COC) course length in days.
COKE_COURSE_DAYS: Final[int] = 21

# fix-5 F2-65: Telegram's `answerCallbackQuery.text` limit. Every door toast that
# substitutes a doctor's own words clips to it — the words are the payload, the
# cap is the transport.
POPUP_MAX_LEN: Final[int] = 200
