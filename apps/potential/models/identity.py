"""Identity-match key — the closed set of evidence a "same person?" match can
rest on. Shared by the search service (which PRODUCES it) and the models it
flows into (`IdentityCandidate`, `PendingIdentity`), so one type describes the
concept everywhere and a bogus key is unrepresentable.
"""

from __future__ import annotations

from typing import Literal

type MatchKey = Literal["passport_no", "dob", "phone"]

# Canonical priority order for matched_on (strongest evidence first).
KEY_ORDER: tuple[MatchKey, ...] = ("passport_no", "dob", "phone")
