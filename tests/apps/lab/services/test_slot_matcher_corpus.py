"""lab-one §4.12 acceptance gate — the matcher measured against REAL names.

**What the №24 corpus turned out to be (found at Execute, 2026-08-03).** The
plan called for «the matcher over the labeled corpus, false-accept rate ZERO».
The corpus (`others/harvest/data/`, 4332 labeled rows) labels MESSAGES by
discourse category — `other`, `own_question`, `verdict`, `prescription`… — and
carries a media inventory of raw files. It has NO per-file ground truth: no
doc_type, no panel slot, no «this form belongs to that girl». So the gate as
written cannot be computed: there is nothing to compare a slot decision against.

What the corpus DOES carry is real people's names, as managers actually typed
them — including near-collisions no synthetic fixture would invent («Юлдашева
Сарв» beside «Юлдашева Сарвиноз»). That is exactly the axis of the one
unacceptable error: a form printed with one girl's name filed into another
girl's panel. This gate measures THAT, adversarially, over every wrong pairing
in the corpus.

The corpus lives in gitignored `others/` and is not part of the repo, so this
module SKIPS when it is absent (the pg-test precedent, `testing.md`). On the LAB
box it runs for real.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.services.slot_matcher import (
    MAX_TOKEN_EDITS,
    Escalation,
    _edit_distance_within,
    _tokens,
    match_perception,
)
from apps.lab.services.slotting import SlottingInput
from libs.llm.engine.document_reader import DocumentFacts
from libs.vision.prompt import DocType

_CORPUS = Path("/root/clinic-bot/others/harvest/data/messages.jsonl")

# Surname + given name (+ optional patronymic) as they are typed in the clinic's
# own chats — Russian-script Uzbek names, the shape every form prints.
_NAME_RE = re.compile(
    r"\b([А-ЯЁ][а-яё]{3,}(?:ова|ева|бекова|уллаева))\s+([А-ЯЁ][а-яё]{2,})"
    r"(?:\s+([А-ЯЁ][а-яё]{4,}вна))?"
)
# Enough pairings to be meaningful without turning the suite into a benchmark:
# 60 names → 3540 wrong pairings.
_MAX_NAMES = 60


def _corpus_names() -> list[str]:
    seen: dict[str, None] = {}
    with _CORPUS.open(encoding="utf-8") as fh:
        for line in fh:
            try:
                text = json.loads(line).get("text") or ""
            except (ValueError, AttributeError):
                continue
            for match in _NAME_RE.finditer(text):
                full = " ".join(p for p in match.groups() if p)
                seen.setdefault(full, None)
    return list(seen)[:_MAX_NAMES]


@pytest.fixture(scope="module")
def names() -> list[str]:
    if not _CORPUS.exists():
        pytest.skip(
            "the №24 corpus is not on this box — it lives in gitignored "
            "others/harvest/data/ (see the module docstring)"
        )
    found = _corpus_names()
    if len(found) < 10:
        pytest.skip(f"only {len(found)} names parsed from the corpus — too few")
    return found


def _facts(printed_name: str) -> DocumentFacts:
    return DocumentFacts(
        doc_type=DocType.ANALYSIS_FORM.value,
        structured={
            "patient_name": printed_name,
            "analyses": [{"name": "ВИЧ (HIV)"}],
        },
        parse_ok=True,
    )


def _is_spelling_variant(left: str, right: str) -> bool:
    """Two strings the matcher CANNOT tell apart by construction: same token
    count, every token within the edit budget. In this corpus every such pair
    is one girl typed twice — «Ендирбаева Фарида» and «Ендербаева Фарида» are
    34 seconds apart in the same manager's messages, as are «Элчибаева Роза»
    and «Элчибоева Руза». That band is what MAX_TOKEN_EDITS exists for."""
    # NORMALIZED exactly as the matcher does — comparing the raw strings would
    # describe a different blind spot than the one the code actually has
    # («Эшниазова»/«Ешниезова» are two edits apart in Cyrillic and one apart
    # after transliteration, which is what the matcher sees).
    a, b = _tokens(left), _tokens(right)
    if len(a) != len(b):
        return False
    return all(
        _edit_distance_within(x, y, MAX_TOKEN_EDITS) for x, y in zip(a, b, strict=True)
    )


def test_zero_false_accepts_across_every_wrong_pairing(names: list[str]) -> None:
    """THE gate (G3): a form printed with a DIFFERENT girl's name, offered to
    this girl's panel, must NEVER be accepted. Escalating is fine — that is the
    pressure valve; accepting is the one error that cannot be seen or undone.

    «Different girl» excludes the spelling-variant band above, which the
    matcher is designed not to distinguish and which the corpus shows to be the
    same person. The residual that band leaves is measured by the test below —
    it is stated, not hidden."""
    false_accepts: list[tuple[str, str]] = []
    pairings = 0
    for owner in names:
        snapshot = build_initial_snapshot(LabProgram.SURROGATE, owner)
        for other in names:
            if other == owner or _is_spelling_variant(owner, other):
                continue
            pairings += 1
            verdict = match_perception(_facts(other), snapshot, "document")
            if isinstance(verdict, SlottingInput) and verdict.decisions:
                false_accepts.append((owner, other))
    assert not false_accepts, (
        f"false_accepts={len(false_accepts)} of {pairings} wrong pairings — "
        f"first: {false_accepts[:3]}. Tighten MAX_TOKEN_EDITS / "
        f"MIN_MATCHED_TOKENS rather than shipping a single one."
    )


def test_the_spelling_variant_band_is_measured_not_assumed_away(
    names: list[str],
) -> None:
    """The residual, in numbers (G3). Names within one edit per token are ONE
    person to this matcher. If two DIFFERENT girls ever have names that close,
    her form would be accepted into the other's panel — the accepted risk the
    design takes to absorb transliteration slips.

    This test does not fail on the band; it pins that the band stays SMALL, so
    a future threshold loosening that widens it goes red."""
    band = [
        (a, b) for a in names for b in names if a != b and _is_spelling_variant(a, b)
    ]
    ratio = len(band) / max(1, len(names) * (len(names) - 1))
    assert ratio < 0.01, (
        f"the indistinguishable band grew to {len(band)} pairs ({ratio:.2%}) — "
        f"a wider band is a wider false-accept surface: {band[:4]}"
    )


def test_the_right_girl_is_still_accepted(names: list[str]) -> None:
    """The gate above is trivially satisfiable by escalating everything — this
    is the other half: her OWN form still lands, or the matcher is useless and
    every file would reach the brain."""
    accepted = 0
    for owner in names:
        snapshot = build_initial_snapshot(LabProgram.SURROGATE, owner)
        verdict = match_perception(_facts(owner), snapshot, "document")
        if isinstance(verdict, SlottingInput) and verdict.decisions:
            accepted += 1
    rate = accepted / len(names)
    assert rate > 0.95, f"only {accepted}/{len(names)} own forms accepted ({rate:.0%})"


def test_near_collisions_escalate_rather_than_accept(names: list[str]) -> None:
    """Real near-collisions (a shared surname, one given name a prefix of the
    other) are the corpus's own adversarial cases — they must land in the
    DISPUTED valve."""
    by_surname: dict[str, list[str]] = {}
    for full in names:
        by_surname.setdefault(full.split()[0], []).append(full)
    collisions = [group for group in by_surname.values() if len(group) > 1]
    if not collisions:
        pytest.skip("no shared-surname pairs in this corpus slice")
    for group in collisions:
        owner, other = group[0], group[1]
        snapshot = build_initial_snapshot(LabProgram.SURROGATE, owner)
        verdict = match_perception(_facts(other), snapshot, "document")
        assert isinstance(verdict, Escalation), (
            f"{other!r} was ACCEPTED into {owner!r}'s panel — a shared surname "
            f"must never be enough"
        )
