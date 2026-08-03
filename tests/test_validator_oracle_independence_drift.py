"""Retro 2026-07-18 §9 — a validator's property-test oracle must never be
built from the module's own predicate.

`latinize_uzbek`'s first property test asserted
`not contains_cyrillic(latinize_uzbek(x))`, using the module's OWN detector
as the oracle for the module's own absolute claim — a tautology that could
only ever confirm the detector's blind spots. It shipped scanning
U+0400-04FF only, so 251 of the 507 Cyrillic codepoints in Unicode passed
through green. The fix in `tests/libs/core/test_uzbek_latin.py` builds both
the generator (`_ALL_CYRILLIC`) and the oracle (`_cyrillic_free`) from
`unicodedata`, independent of `libs.core.uzbek_latin`'s own `_CYRILLIC_RANGES`
table.

This is the deterministic guard for that requirement: it greps each
registered site's source so a later edit cannot quietly swap the independent
oracle back for the module's own predicate without going red.

LIVING REGISTRY: any new validator/detector whose property test proves the
module's own absolute claim (e.g. "output carries zero X") adds its row here
in the SAME commit — the `required` marker is the independent-oracle call
that must stay present, `banned` is the tautological the-module-checks-
itself pattern that must stay absent.
"""

from __future__ import annotations

from tests.boundary_helpers import _REPO_ROOT

_ORACLE_INDEPENDENCE_SITES: tuple[tuple[str, str, str], ...] = (
    (
        "tests/libs/core/test_uzbek_latin.py",
        "_cyrillic_free(latinize_uzbek(text))",  # independent (unicodedata) oracle
        "contains_cyrillic(latinize_uzbek(",  # the module-checks-itself tautology
    ),
)


def test_validator_property_test_oracles_stay_independent() -> None:
    for rel, required, banned in _ORACLE_INDEPENDENCE_SITES:
        src = (_REPO_ROOT / rel).read_text(encoding="utf-8")
        assert required in src, (
            f"{rel} lost its independent property-test oracle ({required!r}) — "
            "retro 2026-07-18 §9: a validator's property-test oracle must come "
            "from a source independent of the module's own predicate"
        )
        assert banned not in src, (
            f"{rel} reintroduced the module's own predicate as its property-test "
            f"oracle ({banned!r}) — the exact tautology from retro 2026-07-18 §9 "
            "that let 251/507 Cyrillic codepoints leak through green"
        )
