"""No sentence is copied between brain bundles (owner 2026-07-28).

Found the hard way at fix-6: «ask ONE question … never a second while the first
still hangs» lived in BOTH the doctor's `1-observer.md` and the lab's
`CLAUDE.md`, and contradicted the shared «Conductor» rule both of them load.
Fixing one copy would have left the other broken, and the R2 sweep never looked
across surfaces because nothing made it.

The rule this REPLACES was «remember to grep whether the sentence you are fixing
also lives in another brain». Memory is exactly what failed, so this is a test:
copy a sentence into a second bundle and it goes RED, with the choice spelled
out — promote it to `ai/common/rules/*` (the home of shared knowledge,
brain-template «Rules vs skills, and shared knowledge») or reword so the two
surfaces genuinely diverge.

TWO things this had to get right, and the first draft got both wrong:
 · the unit is the SENTENCE, not the paragraph — fix-6's twins sat inside
   paragraphs that opened differently, so a paragraph comparison saw nothing;
 · the match must be NEAR, not exact — the two copies had already drifted by two
   words («never a second question while» vs «never a second while»), which is
   precisely how a copy rots and why catching it matters.
`test_the_detector_still_catches_the_case_it_was_built_for` pins both against
the historical strings, so a future simplification cannot quietly blind it.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
_BUNDLES = _REPO / "ai" / "surfaces"

# Below this a sentence is a heading, a bullet stub or a bare interface token —
# shared by construction, and flagging it would drown the real finding in noise.
_MIN_WORDS = 12
# Two sentences this similar are one sentence that drifted, not two authors
# reaching the same words. fix-6's real pair scores ~0.97.
_NEAR = 0.90

# DATA, not prose: the locked RU/UZ output vocabulary and the transliteration
# subject itself — the same two exemptions the pure-English pin carries.
_EXEMPT_FILES = frozenset({"2-glossary.md", "uzbek-latin.md"})

_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+")

# INHERITED duplication, SHRINK-ONLY. These two pairs predate the guard; the
# guard exists so no THIRD one is ever added. Each is a real candidate for
# `ai/common/rules/*` — recorded here rather than refactored blind at the end of
# the session that found them. A pair leaves this list the moment it is
# promoted; nothing is ever added.
_INHERITED = (
    # F2-53 §4 button-lift, taught identically to both group surfaces by the
    # fix-6 §TEXTS. Shared by construction — belongs in a common rule.
    "Meaning unchanged",
    # The «Never add, never lose» pointer, older than fix-6.
    "Both texts of a step say the same thing",
)


def _inherited(sentence: str) -> bool:
    return any(sentence.startswith(head) for head in _INHERITED)


def _sentences(text: str) -> list[str]:
    """Prose sentences, whitespace folded — a copy that survived a re-wrap is
    still a copy, and spotting THAT by eye is what failed at fix-6."""
    out: list[str] = []
    for chunk in text.split("\n\n"):
        stripped = chunk.strip()
        if not stripped or stripped.startswith(("#", "|", "```", "<example>")):
            continue
        for piece in _SENTENCE_END.split(re.sub(r"\s+", " ", stripped)):
            if len(piece.split()) >= _MIN_WORDS:
                out.append(piece.strip())
    return out


def _near(a: str, b: str) -> bool:
    # Cheap length gate first: SequenceMatcher over every pair is the slow part.
    if abs(len(a) - len(b)) > max(len(a), len(b)) * 0.3:
        return False
    return SequenceMatcher(None, a, b).ratio() >= _NEAR


def _brain_files() -> list[Path]:
    # The sanctioned walk: a raw rglob also scans leftover worktree copies and
    # phantom-REDs (tests/boundary_helpers.py).
    from tests.boundary_helpers import iter_repo_files

    return sorted(
        p
        for p in iter_repo_files(suffix=".md", under="ai/surfaces")
        if p.name not in _EXEMPT_FILES
        # `qa-assistant/**` holds manager SKILLS, not brains — a different
        # template governs them and they may legitimately repeat themselves.
        and "qa-assistant" not in p.parts
    )


def _sentences_by_bundle() -> dict[Path, list[tuple[str, Path]]]:
    by_bundle: dict[Path, list[tuple[str, Path]]] = {}
    for path in _brain_files():
        bundle = path.relative_to(_BUNDLES).parts[0]
        key = _BUNDLES / bundle
        for sentence in _sentences(path.read_text(encoding="utf-8")):
            by_bundle.setdefault(key, []).append((sentence, path))
    return by_bundle


def test_no_sentence_is_copied_between_brain_bundles() -> None:
    by_bundle = _sentences_by_bundle()
    bundles = sorted(by_bundle)
    dupes: list[str] = []
    for i, left in enumerate(bundles):
        for right in bundles[i + 1 :]:
            for a, a_path in by_bundle[left]:
                for b, b_path in by_bundle[right]:
                    if _inherited(a):
                        continue
                    if _near(a, b):
                        dupes.append(
                            f"«{a[:80]}…»\n    {a_path.relative_to(_REPO)}\n"
                            f"    {b_path.relative_to(_REPO)}"
                        )
    assert not dupes, (
        "the same sentence lives in two brain bundles — promote it to "
        "ai/common/rules/* or reword so the surfaces genuinely diverge:\n"
        + "\n".join(dupes)
    )


def test_no_bundle_quotes_a_shared_rule_verbatim() -> None:
    """The same defect one level up: a bundle repeating a common rule almost
    word for word. The shared file is the single home — cite it, never copy it,
    or the copy drifts and the two disagree exactly like fix-6's twins."""
    from tests.boundary_helpers import iter_repo_files

    shared = [
        (s, p)
        for p in sorted(iter_repo_files(suffix=".md", under="ai/common/rules"))
        if p.name not in _EXEMPT_FILES
        for s in _sentences(p.read_text(encoding="utf-8"))
    ]
    leaks: list[str] = []
    for path in _brain_files():
        for sentence in _sentences(path.read_text(encoding="utf-8")):
            for shared_sentence, source in shared:
                if _near(sentence, shared_sentence):
                    leaks.append(
                        f"«{sentence[:80]}…»\n    in {path.relative_to(_REPO)}\n"
                        f"    already in {source.relative_to(_REPO)}"
                    )
    assert not leaks, (
        "a brain bundle repeats a shared rule — the shared file is the one "
        "home:\n" + "\n".join(leaks)
    )


def test_the_detector_still_catches_the_case_it_was_built_for() -> None:
    """The fix-6 twins, verbatim as they stood before the repair. A future
    simplification of `_near` / `_sentences` that stops flagging THESE has
    blinded the guard, whatever else it still passes."""
    doctor = (
        "When something is missing, ask ONE question, phrased so a single "
        "answer lets you act; never a second question while the first still "
        "hangs — interrogation is not your job."
    )
    lab = (
        "When something is missing, ask ONE question, phrased so a single "
        "answer lets you act; never a second while the first still hangs — "
        "interrogation is not your job."
    )
    # They had ALREADY drifted by two words — exact matching would miss them.
    assert doctor != lab
    assert _near(doctor, lab)
    # And each is long enough to be picked up in the first place.
    assert _sentences(doctor) and _sentences(lab)


def test_the_inherited_list_only_ever_shrinks() -> None:
    """A ratchet, like the repo's noqa and clone baselines: the count is the
    debt this guard was born with. Raising it means somebody duplicated prose
    and widened the exemption instead of promoting the text — the exact move
    this test exists to stop."""
    assert len(_INHERITED) <= 2


def test_two_genuinely_different_rules_are_not_flagged() -> None:
    """The other direction: the guard must not push surfaces to diverge for the
    sake of it. Two rules about different things stay unflagged."""
    a = (
        "A nurse pronouncing a verdict is an opinion: pass silently and propose "
        "nothing, naming her missing right in the reason."
    )
    b = (
        "Every room line reaches you as a numbered line, and an answer to a "
        "relayed manager message must travel back to that manager."
    )
    assert not _near(a, b)
