"""Dynamic hint helper -- single dispatch loop, data tables per flow.

Architecture §3.10. S2 ships the helper + tests; concrete tables land in
S4 (period), S5 (analyses/treatment), S6 (other).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HintRule:
    predicate: Callable[[int], bool]
    template: str


type HintTable = tuple[HintRule, ...]


def compute_hint(days_diff: int, table: HintTable) -> str:
    """Return the template of the first matching rule with `{n}` -> abs(days_diff)."""
    for rule in table:
        if rule.predicate(days_diff):
            return rule.template.format(n=abs(days_diff))
    return ""
