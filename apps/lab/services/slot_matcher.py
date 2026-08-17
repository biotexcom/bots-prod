"""perception → slot: the CODE that replaced the intake operator (lab-one §4.12).

A file's reading (`DocumentFacts` from the eye) plus HER panel is enough to
decide, mechanically, which slots the file fills — or that the file is an
EXCEPTION a human sentence must answer. Nothing here talks to a model; the
output feeds the UNCHANGED `apply_slotting` rulebook, which still owns
freshness, dedup, the УЗИ gate and the foreign-duplicate guard.

The design constraint that shapes every rule below: **a false ACCEPT is the one
unacceptable error.** Filing another girl's analysis into this girl's panel is
invisible and irreversible; an unnecessary ESCALATION costs one brain sentence
and is visible to everyone. So every rule here is conservative by construction —
exact-or-substring for slots, a strict per-token distance for names, and an
escalation wherever the evidence is ambiguous rather than absent.

Pure: no I/O, no logging, no clock. The service layer supplies the facts — and
that includes the girl's reference BIRTHDATE, which arrives as a parameter
rather than as a repository lookup, so this module still reads no repo.
"""

from __future__ import annotations

import dataclasses
import unicodedata
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Final, Literal

from apps.lab.features.board.panels import (
    ANKETA_SLOT_ID,
    VIDEO_TWIN_BY_US_SLOT,
    panel_items,
)
from apps.lab.models.snapshot import Parameter
from apps.lab.services.slotting import (
    DobMismatch,
    SlotDecision,
    SlottingInput,
    UnresolvedRow,
)
from libs.core.uzbek_latin import latinize_uzbek
from libs.vision.prompt import DocType

if TYPE_CHECKING:
    from collections.abc import Sequence

    from apps.lab.models.snapshot import LabSnapshot
    from libs.llm.engine.document_reader import DocumentFacts
    from libs.models.enums import FileKind

# How far one passport token may be from its printed twin and still count as
# the same word — one edit absorbs a transliteration slip («Muslima» /
# «Muslimа») without letting a different name through.
MAX_TOKEN_EDITS: Final[int] = 1
# How many tokens must match before the file is HERS at all. Two is the
# surname+given-name pair; one is a coincidence (half the region shares a
# surname), which is why one match escalates rather than accepts.
MIN_MATCHED_TOKENS: Final[int] = 2

# The ONE spelling of the printed-birthdate field, imported by the tri-sync
# guard test. Queue №8 declares it in the eye's strict-core schema; a field
# asked for but NOT declared comes back empty and the insurance silently does
# not exist — which is why the guard, not a comment, holds the two together.
DOB_FIELD: Final[str] = "patient_date_of_birth"

# doc_types that are not an analysis at all — a human sentence answers them.
_NON_ANALYSIS: Final[frozenset[DocType]] = frozenset(
    (
        DocType.PASSPORT,
        DocType.SELFIE,
        DocType.RECEIPT,
        DocType.SCREENSHOT,
        DocType.DOCUMENT,
        DocType.OTHER,
    )
)
_ANALYSIS_DOC_TYPES: Final[frozenset[DocType]] = frozenset(
    (DocType.ANALYSIS_FORM, DocType.CONCLUSION)
)


class EscalationReason(StrEnum):
    """Why this file needs the ONE conversational operator (§4.13)."""

    UNREADABLE = "unreadable"
    UNKNOWN_WHOSE = "unknown_whose"
    DISPUTED_MATCH = "disputed_match"
    NON_ANALYSIS = "non_analysis"


@dataclass(frozen=True, slots=True)
class Escalation:
    """The matcher declined to decide. `detail` is the MACHINE reason the
    marker line carries into the topic — never a sentence for a human; the
    brain composes those."""

    reason: EscalationReason
    detail: str
    # Set ONLY by the sibling belt: the one ARRIVED name the printed name also
    # passed for. Structural on purpose (Post-work reviewer finding): the
    # service stashes and later CLEARS exactly this name — clearing the whole
    # `arrived_sibling_names` read would silently disarm the belt for pairs
    # the worker was never asked about, re-opening the false-ACCEPT hole this
    # module exists to close.
    sibling: str | None = None


type MatchVerdict = SlottingInput | Escalation


def _normalize(text: str) -> str:
    """Casefold, transliterate Cyrillic→Latin, strip punctuation and accents.

    Uses the PURE half of `latinize_uzbek` (no logging) — this module is a
    non-seam caller, per the component's card."""
    latin = latinize_uzbek(text)
    decomposed = unicodedata.normalize("NFKD", latin)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    spaced = "".join(c if c.isalnum() or c.isspace() else " " for c in stripped)
    return spaced.casefold()


def _tokens(text: str) -> tuple[str, ...]:
    return tuple(t for t in _normalize(text).split() if t)


def _edit_distance_within(left: str, right: str, budget: int) -> bool:
    """True when `left` and `right` are within `budget` single-character edits.

    Bounded on purpose: a full Levenshtein table over long strings is wasted
    work when the answer is only ever «≤1 edit or not»."""
    if abs(len(left) - len(right)) > budget:
        return False
    if left == right:
        return True
    if budget <= 0:
        return False
    # One insertion/deletion/substitution — walk to the first divergence.
    for i, (a, b) in enumerate(zip(left, right, strict=False)):
        if a != b:
            return (
                _edit_distance_within(left[i + 1 :], right[i + 1 :], budget - 1)
                or _edit_distance_within(left[i:], right[i + 1 :], budget - 1)
                or _edit_distance_within(left[i + 1 :], right[i:], budget - 1)
            )
    return True


def _matched_token_count(passport: tuple[str, ...], printed: tuple[str, ...]) -> int:
    """How many PASSPORT tokens appear in the printed name, each within the
    edit budget. A printed token is consumed once — two passport tokens cannot
    both match the same printed word."""
    remaining = list(printed)
    matched = 0
    for token in passport:
        hit = next(
            (
                other
                for other in remaining
                if _edit_distance_within(token, other, MAX_TOKEN_EDITS)
            ),
            None,
        )
        if hit is not None:
            remaining.remove(hit)
            matched += 1
    return matched


def _str(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _facts_field(facts: DocumentFacts, key: str) -> Any:
    """One reading, wherever the eye put it: top-level `structured`, then
    `fields`. The lab prompt asks for a flat object, but a model that nests it
    under the manager contract's `fields` must not silently read as empty."""
    if key in facts.structured:
        return facts.structured[key]
    return facts.fields.get(key, "")


def _int_or_none(value: Any) -> int | None:
    """A page number as the eye may return it — an int, or a digit string."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


def _parse_form_date(raw: str) -> date | None:
    try:
        return date.fromisoformat(raw.strip()[:10])
    except ValueError:
        return None


def _panel_of(snapshot: LabSnapshot) -> dict[str, tuple[str, ...]]:
    """Her slots, each with its alias set — HER panel only, so a file naming an
    analysis that is not on her list can never match one."""
    ids = {slot.panel_item for slot in snapshot.slots}
    return {
        item.id: item.aliases
        for item in panel_items(snapshot.program)
        if item.id in ids
    }


def slots_for_words(words: str, snapshot: LabSnapshot) -> list[str]:
    """PUBLIC: the panel slots a manager's spoken words resolve to.

    The `place_file` hand (the manager answered «это анкета» / «УЗИ малого
    таза») maps the words through the SAME alias vocabulary the matcher uses,
    plus the panel display labels — so whatever a human calls a slot in either
    room's language lands on the same id the eye's reading would."""
    panel = _panel_of(snapshot)
    hits = _slots_for(words, panel)
    if hits:
        return hits
    normalized = _normalize(words)
    return [
        item.id
        for item in panel_items(snapshot.program)
        if item.id in panel
        and (
            _normalize(item.display) == normalized
            or _normalize(item.label_ru) == normalized
        )
    ]


def _slots_for(analysis_name: str, panel: dict[str, tuple[str, ...]]) -> list[str]:
    """Every slot whose alias set claims this printed analysis name.

    Exact-or-substring against the NORMALIZED alias — deliberately dumb. A
    fuzzy slot match is how another girl's «Гепатит B» quietly becomes this
    girl's «Гепатит C»."""
    printed = _normalize(analysis_name)
    if not printed:
        return []
    return [
        slot_id
        for slot_id, aliases in panel.items()
        if any(
            alias and (alias == printed or alias in printed)
            for alias in (_normalize(a) for a in aliases)
        )
    ]


# The two ADVISORY vocabularies, typed exactly as `Parameter` types them.
# Coercing through a `match` on literal patterns rather than a set membership
# test is deliberate: the checker NARROWS on the patterns, so it verifies that
# what comes out is a legal value. A `raw in _VALID_FLAGS` guard is just as
# correct at runtime and completely unchecked — and these two fields are the
# ones an eye is most likely to answer in its own words.
type ParamFlag = Literal["normal", "above", "below"]
type ParamConfidence = Literal["high", "medium", "low"]


def _as_flag(raw: object) -> ParamFlag:
    match raw:
        case "normal" | "above" | "below":
            return raw
        case _:
            return "normal"


def _as_confidence(raw: object) -> ParamConfidence | None:
    match raw:
        case "high" | "medium" | "low":
            return raw
        case _:
            return None


def parameter_from_row(raw: dict[str, Any]) -> Parameter:
    """One printed table row → one stored `Parameter`.

    Moved here verbatim from the retired `apps/lab/mcp_tools.py` (lab-one
    §4.13): the eye now supplies the rows the operator used to type, and the
    same re-validation applies — the incoming `flag` and `extraction_confidence`
    are ADVISORY, so an unknown value falls back rather than persisting.
    `needs_review` stays CODE-derived and is never taken from the input."""
    flag = _as_flag(raw.get("flag"))
    confidence = _as_confidence(raw.get("extraction_confidence"))
    ref_version_raw = raw.get("ref_version")
    return Parameter(
        name=str(raw.get("name", "")),
        value=str(raw.get("value", "")),
        unit=str(raw.get("unit", "")),
        reference=str(raw.get("reference", "")),
        flag=flag,
        ref_version=str(ref_version_raw) if ref_version_raw else None,
        extraction_confidence=confidence,
        needs_review=confidence == "low",
    )


def _rows_of(entry: dict[str, Any]) -> list[Parameter]:
    rows = entry.get("rows")
    if not isinstance(rows, list):
        return []
    return [parameter_from_row(r) for r in rows if isinstance(r, dict)]


def seen_description(facts: DocumentFacts) -> str:
    """What the eye saw, in one line: `doc_type · name · analyses`.

    PUBLIC because an ESCALATED file needs it too (lab-one §4.13): the marker
    the conversational operator receives carries this line, so a sentence about
    the file can be specific without paying for a second read. Reads the printed
    name out of the facts, which is what a caller who is not the matcher wants.
    """
    return _seen_description(facts, _str(_facts_field(facts, "patient_name")))


def _seen_description(facts: DocumentFacts, patient_name: str) -> str:
    """A FACT summary built by CODE (§4.12 rule 5) — never brain voice. The
    Latin guard still applies at `record()`, as today."""
    doc_type = _str(facts.doc_type) or "?"
    parts = [doc_type]
    if patient_name:
        parts.append(patient_name)
    names = [
        _str(a.get("name"))
        for a in _analyses(facts)
        if isinstance(a, dict) and _str(a.get("name"))
    ]
    if names:
        parts.append(", ".join(names[:5]))
    return " · ".join(parts)


def _afc_present(facts: DocumentFacts) -> bool:
    """The ф3 §4.5 donor seatbelt's input, read off the eye's `afc_counts_present`.

    ABSENT means present: the field is only ever filled for a pelvic form, and
    `apply_slotting` fires `MISSING_FOLLICLE_COUNT` on a POSITIVE «no» — so a
    silent field must not reject every other form in the panel. Only a literal
    «no» disarms the fill, which is the same asymmetry `SlotDecision.afc_present`
    was born with (default True)."""
    return _str(_facts_field(facts, "afc_counts_present")).casefold() != "no"


def _analyses(facts: DocumentFacts) -> list[Any]:
    raw = _facts_field(facts, "analyses")
    return raw if isinstance(raw, list) else []


def _organs(facts: DocumentFacts) -> list[str]:
    """Every organ the eye saw in an ultrasound file (owner 2026-08-07: labs
    differ — five separate per-organ videos OR one combined sweep; the eye
    names EVERY organ either way, so both shapes land the same)."""
    raw = _facts_field(facts, "organs")
    if not isinstance(raw, list):
        return []
    return [name for name in (_str(o) for o in raw) if name]


def _organ_decisions(
    facts: DocumentFacts,
    panel: dict[str, tuple[str, ...]],
    taken: set[str],
    *,
    label: str,
) -> list[SlotDecision]:
    """One decision per us_* slot an eye-named organ resolves to.

    No DISPUTED escalation here on purpose: organ words are short and the
    per-slot stems are disjoint, so a double hit is a same-slot repeat, not an
    ambiguity — and a combined sweep NAMES several organs, which is the whole
    point."""
    out: list[SlotDecision] = []
    for organ in _organs(facts):
        for slot_id in _slots_for(organ, panel):
            if slot_id in taken:
                continue
            taken.add(slot_id)
            out.append(
                SlotDecision(
                    panel_item=slot_id,
                    analysis_name=f"{label}: {organ}",
                    conclusion=_str(_facts_field(facts, "conclusion_text")) or None,
                    has_finding=_str(_facts_field(facts, "names_pathology")).casefold()
                    == "yes",
                )
            )
    return out


def _video_verdict(facts: DocumentFacts, snapshot: LabSnapshot) -> MatchVerdict:
    """A VIDEO is either her ultrasound recording or it is not — the code gate
    in `apply_slotting` then rejects a non-ultrasound video (a certain
    rejection, D10), so nothing here needs a brain.

    Owner 2026-08-09 (F2-56 evolved): the single «Видео УЗИ» slot is gone —
    each ultrasound zone has its own video twin. A clip's organ words resolve
    to the zone CONCLUSION slot (where the organ stems live); the fill goes to
    that slot's video twin AND (2026-08-07, kept) the conclusion slot itself,
    so a lab that ships only recordings still completes the zone. Five
    separate clips fill one twin each; one combined sweep fills every zone it
    names. A real ultrasound clip naming NO recognizable organ yields no
    decision — `in_panel=False` sends it down the brain-worded not-in-panel
    reply instead of a silent guess."""
    is_ultrasound = _doc_type(facts) is DocType.ULTRASOUND_VIDEO
    present = {s.panel_item for s in snapshot.slots}
    decisions: list[SlotDecision] = []
    if is_ultrasound:
        panel = _panel_of(snapshot)
        taken: set[str] = set()
        has_finding = _str(_facts_field(facts, "names_pathology")).casefold() == "yes"
        conclusion = _str(_facts_field(facts, "conclusion_text")) or None
        for organ in _organs(facts):
            for slot_id in _slots_for(organ, panel):
                twin = VIDEO_TWIN_BY_US_SLOT.get(slot_id)
                for target in (twin, slot_id):
                    if target is None or target not in present or target in taken:
                        continue
                    taken.add(target)
                    decisions.append(
                        SlotDecision(
                            panel_item=target,
                            analysis_name=f"UZI video: {organ}",
                            conclusion=conclusion,
                            has_finding=has_finding,
                        )
                    )
    return SlottingInput(
        file_id="",
        name_match=True,
        is_form=True,
        in_panel=bool(decisions),
        form_date=None,
        decisions=decisions,
        seen_description=_seen_description(facts, ""),
        is_ultrasound=is_ultrasound,
    )


def _anketa_arm(
    facts: DocumentFacts, snapshot: LabSnapshot, passport_dob: date | None = None
) -> MatchVerdict:
    """Owner 2026-08-07: the questionnaire is a PANEL slot, not a foreign
    document. The name gate still stands when a name IS printed (a stranger's
    anketa must bounce to the brain, same as a stranger's form) — a nameless
    continuation page passes: there is no evidence against her on it, and
    bouncing every page 2+ would spam the room.

    Owner 2026-08-09 (live acceptance): DIGITS beat handwriting. An anketa's
    name line is handwritten cursive, and the eye's deciphering of it invented
    strangers twice on HER own pages («Ашурбекова», «Маширова» — both were
    Majidova's hand). The same sheet carries her birthdate; when the printed
    birthdate IS hers, the page is hers and the name guess is never even
    graded. The DOB field is exact-equality, same as `_second_signature`."""
    printed = _trusted_name(facts)
    if printed:
        printed_dob = _parse_form_date(_str(_facts_field(facts, DOB_FIELD)))
        dob_is_hers = (
            printed_dob is not None
            and passport_dob is not None
            and printed_dob == passport_dob
        )
        if not dob_is_hers:
            whose = _name_escalation(printed, _tokens(snapshot.passport_name or ""))
            if whose is not None:
                return whose
    return _anketa_verdict(facts, snapshot, printed)


def _anketa_verdict(
    facts: DocumentFacts, snapshot: LabSnapshot, printed_name: str
) -> MatchVerdict:
    """A filled questionnaire closes the `anketa` slot (owner 2026-08-07 —
    until the eye learned the word, anketa pages bounced as «not in panel»).

    No freshness gate: an anketa is not a lab result, its date is the day the
    girl filled it. Multi-page packs land as repeats on the same slot — the
    duplicate arm of `apply_slotting` absorbs them like any re-sent file."""
    in_panel = any(s.panel_item == ANKETA_SLOT_ID for s in snapshot.slots)
    return SlottingInput(
        file_id="",
        name_match=True,
        is_form=True,
        in_panel=in_panel,
        form_date=None,
        decisions=(
            [SlotDecision(panel_item=ANKETA_SLOT_ID, analysis_name="Anketa")]
            if in_panel
            else []
        ),
        seen_description=_seen_description(facts, printed_name),
        # Owner 2026-08-17: the sheet's shape + printed page number ride into
        # the journal so delivery can lay the листы in their true order.
        anketa_page_kind=_str(_facts_field(facts, "anketa_page_kind")).casefold(),
        anketa_page_no=_int_or_none(_facts_field(facts, "anketa_page_no")),
    )


def _trusted_name(facts: DocumentFacts) -> str:
    """The printed name, ONLY when the eye vouches for it (owner 2026-08-09,
    the identity ladder): a name graded `partial`/`illegible` — handwriting the
    eye deciphered with effort or could not read — is NO identity signal and is
    treated as absent, so it can neither bounce her own page as a stranger's
    («Ашурбекова» from her cursive, live 2026-08-09) nor vouch for a foreign
    one. An ABSENT grade (legacy readings, printed forms) counts as clear.
    The hard signals (printed birthdate, passport digits) keep their own gates
    — this ladder only demotes the WEAKEST field, exactly as record-linkage
    practice orders the two."""
    confidence = _str(_facts_field(facts, "patient_name_confidence")).casefold()
    if confidence in ("partial", "illegible"):
        return ""
    return _str(_facts_field(facts, "patient_name"))


def _doc_type(facts: DocumentFacts) -> DocType | None:
    try:
        return DocType(_str(facts.doc_type))
    except ValueError:
        return None


def _routing_escalation(
    doc_type: DocType | None, facts: DocumentFacts
) -> Escalation | None:
    """Rule 1, as a gate: is this file an ANALYSIS at all?

    `unreadable` is checked before anything else because an unreadable file
    yields no reliable name and no reliable analysis list, so no later rule may
    fire on its empty fields — the same ordering `apply_slotting` uses for its
    own unreadable flag."""
    if doc_type is None or doc_type is DocType.UNREADABLE or not facts.parse_ok:
        return Escalation(
            EscalationReason.UNREADABLE,
            f"doc_type={_str(facts.doc_type) or '?'} parse_ok={facts.parse_ok}",
        )
    if doc_type not in _ANALYSIS_DOC_TYPES:
        return Escalation(EscalationReason.NON_ANALYSIS, f"doc_type={doc_type.value}")
    return None


def _name_escalation(printed_name: str, passport: tuple[str, ...]) -> Escalation | None:
    """Rule 2, as a gate: is this file HERS?"""
    matched = _matched_token_count(passport, _tokens(printed_name))
    if not passport or matched == 0:
        return Escalation(
            EscalationReason.UNKNOWN_WHOSE,
            f"printed_name={printed_name!r} matched=0/{len(passport)}",
        )
    if matched < MIN_MATCHED_TOKENS and len(passport) >= MIN_MATCHED_TOKENS:
        # Some evidence, not enough of it — the pressure valve (G3).
        return Escalation(
            EscalationReason.DISPUTED_MATCH,
            f"printed_name={printed_name!r} matched={matched}/{len(passport)}",
        )
    return None


def _ambiguous_sibling(
    printed_name: str,
    snapshot: LabSnapshot,
    arrived_sibling_names: Sequence[str],
    *,
    disarm: bool,
) -> str | None:
    """The first ARRIVED sibling of the same lab whose name the printed name
    would ALSO pass for (lab-dob-cross-check §4.6a).

    Re-runs `_name_escalation` — the very gate the file just passed — rather
    than a parallel comparison, so the belt and the gate are incapable of
    disagreeing about what «matches» means. The cleared mark rides the snapshot
    the matcher already holds, so a later file of the same pack costs no extra
    query. Order is the caller's (`ORDER BY o.id`), so the reported sibling is
    deterministic."""
    if disarm:
        return None
    cleared = {_normalize(name) for name in snapshot.mixup_cleared_names}
    passport = _tokens(printed_name)
    return next(
        (
            name
            for name in arrived_sibling_names
            if _normalize(name) not in cleared
            and _name_escalation(name, passport) is None
        ),
        None,
    )


def _second_signature(
    facts: DocumentFacts,
    snapshot: LabSnapshot,
    *,
    printed_name: str,
    passport_dob: date | None,
    arrived_sibling_names: Sequence[str],
    disarm_sibling_belt: bool,
) -> MatchVerdict | None:
    """lab-dob-cross-check §4.3/§4.6a — the SECOND signature, or None to carry on.

    Read only once the name gate has PASSED: «the name did match, and the
    birthdate did not» is the whole meaning of the refusal it can return.

    Two mutually exclusive belts, in this order:
      * both dates present and DIFFERENT → a `SlottingInput` carrying the
        mismatch, which the rulebook refuses;
      * either date missing → the ARRIVED-sibling ambiguity check.
    Equal dates return None twice over: the file is hers, and the belt is
    skipped because the date already separated the twins — asking on top of a
    decision the code just made would be noise."""
    printed_dob = _parse_form_date(_str(_facts_field(facts, DOB_FIELD)))
    if printed_dob is not None and passport_dob is not None:
        if printed_dob == passport_dob:
            return None
        # EXACT equality (design §2.3). Linkage tools grade DOB tolerantly
        # because their job is to FIND the same person; ours is the inverse —
        # to refuse a DIFFERENT person whose name is already near-identical,
        # and a tolerant compare would re-open exactly the gap this belt closes.
        return SlottingInput(
            file_id="",
            name_match=True,
            is_form=True,
            # No slot is claimed: the rulebook refuses before any claim could
            # matter, so claiming one would be a fact nobody may act on.
            in_panel=False,
            form_date=_parse_form_date(_str(_facts_field(facts, "form_date"))),
            decisions=[],
            seen_description=_seen_description(facts, printed_name),
            dob_mismatch=DobMismatch(printed=printed_dob, passport=passport_dob),
        )

    sibling = _ambiguous_sibling(
        printed_name, snapshot, arrived_sibling_names, disarm=disarm_sibling_belt
    )
    if sibling is None:
        return None
    return Escalation(
        EscalationReason.DISPUTED_MATCH,
        f"printed_name={printed_name!r} also matches arrived "
        f"sibling {sibling!r} (same lab, arrival pressed)",
        sibling=sibling,
    )


def _was_read(doc_type: DocType | None, facts: DocumentFacts) -> bool:
    """Did the eye actually SEE this file?

    False for a failed parse and for both flavours of «I could not read it» — an
    absent `doc_type` and an explicit `UNREADABLE`. Named because every rule
    below depends on it and the inline form was a double negative.
    """
    return (
        doc_type is not None and facts.parse_ok and doc_type is not DocType.UNREADABLE
    )


def _analysis_decisions(
    facts: DocumentFacts, panel: dict[str, tuple[str, ...]]
) -> tuple[list[SlotDecision], list[UnresolvedRow]] | Escalation:
    """The analyses table -> (slot decisions, unresolved rows), or DISPUTED.

    Owner 2026-08-09 (live acceptance): when an analysis NAME matches no slot,
    look INSIDE it — a composite form («Биохимические анализы», «ПЦР») carries
    its panel items as ROWS (АЛТ, АСТ, gonococcus…), and every lab titles such
    bundles its own way while the rows keep standard medical names. Row-level
    matching is the universal arm; the name arm stays first because a matched
    name carries the whole row table into ONE slot."""
    decisions: list[SlotDecision] = []
    unresolved: list[UnresolvedRow] = []
    for entry in _analyses(facts):
        if not isinstance(entry, dict):
            continue
        name = _str(entry.get("name"))
        hits = _slots_for(name, panel)
        if len(hits) > 1:
            # Fix (owner 2026-08-10): a DOMINANT full-name match beats an
            # incidental fragment — «Цитология шейки матки» IS the PAP cell's
            # printed name, and the 4-letter «матк» stem of the pelvic УЗИ must
            # not force a question about it.
            hits = _dominant_hit(name, hits, panel)
        if len(hits) > 1:
            # A TRUE dispute (two real matches): the BRAIN decides by meaning —
            # the same hybrid door the rows use — and asks the room only when
            # it is unsure itself. Never a silent guess, never an instant fork.
            unresolved.append(
                UnresolvedRow(
                    name=name,
                    parameters=_rows_of(entry),
                    why=f"ambiguous: {sorted(hits)}",
                )
            )
            continue
        if hits:
            merge_decision(
                decisions,
                SlotDecision(
                    panel_item=hits[0],
                    analysis_name=name,
                    parameters=_rows_of(entry),
                    conclusion=_str(_facts_field(facts, "conclusion_text")) or None,
                    recommendation=(
                        _str(_facts_field(facts, "recommendation_text")) or None
                    ),
                    has_finding=_str(_facts_field(facts, "names_pathology")).casefold()
                    == "yes",
                    afc_present=_afc_present(facts),
                ),
            )
            continue
        row_decisions, row_unresolved = _row_level_decisions(facts, entry, panel)
        for row_decision in row_decisions:
            merge_decision(decisions, row_decision)
        unresolved.extend(row_unresolved)
    return decisions, unresolved


def _longest_matched_alias(printed_norm: str, aliases: tuple[str, ...]) -> int:
    """Length of the LONGEST normalized alias this printed name matched."""
    return max(
        (
            len(alias_norm)
            for alias in aliases
            if (alias_norm := _normalize(alias))
            and (alias_norm == printed_norm or alias_norm in printed_norm)
        ),
        default=0,
    )


def _dominant_hit(
    name: str, hits: list[str], panel: dict[str, tuple[str, ...]]
) -> list[str]:
    """Fix (owner 2026-08-10): among several slot hits, a match at least TWICE
    as long as every other one is the cell the form actually names — the rest
    are incidental fragments («матк» inside «Цитология шейки матки»). A close
    race stays ambiguous and goes to the brain, never to a guess."""
    printed = _normalize(name)
    scored = sorted(
        ((slot, _longest_matched_alias(printed, panel[slot])) for slot in hits),
        key=lambda pair: -pair[1],
    )
    if len(scored) > 1 and scored[0][1] >= 2 * max(scored[1][1], 1):
        return [scored[0][0]]
    return hits


def merge_decision(decisions: list[SlotDecision], new: SlotDecision) -> None:
    """Owner 2026-08-09 (fix 1): ONE file printing one analysis as several
    blocks/rows (ЦМВ IgG + ЦМВ IgM, a PAP conclusion's lines) lands in ONE
    cell — the later block APPENDS its values to the cell's decision, quietly.
    Without this the second block either forked a «nothing was lost» reply
    (noise) or no-opped in `_fill_decisions` (its values never stored).

    PUBLIC: the brain-mapping arm (`lab_intake_service`) merges through the
    same door, so both arms keep one behaviour."""
    for i, prev in enumerate(decisions):
        if prev.panel_item == new.panel_item:
            decisions[i] = dataclasses.replace(
                prev,
                parameters=[*prev.parameters, *new.parameters],
                conclusion=prev.conclusion or new.conclusion,
                recommendation=prev.recommendation or new.recommendation,
                has_finding=prev.has_finding or new.has_finding,
            )
            return
    decisions.append(new)


def _row_level_decisions(
    facts: DocumentFacts, entry: dict[str, Any], panel: dict[str, tuple[str, ...]]
) -> tuple[list[SlotDecision], list[UnresolvedRow]]:
    """The composite-form arm: rows matched one by one, grouped per slot.

    Owner 2026-08-09 (the hybrid): a row the dictionary cannot place — no slot
    matched, or two did — is no longer dropped silently. It rides out as an
    `UnresolvedRow` for the BRAIN to place by meaning (or to refuse humanly);
    the chlamydia/HbA1c/CMV losses were exactly this silence."""
    per_slot: dict[str, list[Parameter]] = {}
    unresolved: list[UnresolvedRow] = []
    rows = _rows_of(entry)
    for row in rows:
        row_hits = _slots_for(row.name, panel)
        if len(row_hits) > 1:
            row_hits = _dominant_hit(row.name, row_hits, panel)
        if len(row_hits) == 1:
            per_slot.setdefault(row_hits[0], []).append(row)
        elif row.name:
            why = "no_match" if not row_hits else f"ambiguous: {sorted(row_hits)}"
            unresolved.append(UnresolvedRow(name=row.name, parameters=[row], why=why))
    entry_name = _str(entry.get("name"))
    if not per_slot and not unresolved and entry_name and not rows:
        # A rowless entry whose TITLE matched nothing — the title itself is
        # the unresolved unit (e.g. a conclusion named by an unknown organ).
        unresolved.append(UnresolvedRow(name=entry_name, parameters=[], why="no_match"))
    return [
        SlotDecision(
            panel_item=slot_id,
            analysis_name=rows_for_slot[0].name,
            parameters=rows_for_slot,
            conclusion=_str(_facts_field(facts, "conclusion_text")) or None,
            recommendation=_str(_facts_field(facts, "recommendation_text")) or None,
            has_finding=_str(_facts_field(facts, "names_pathology")).casefold()
            == "yes",
            afc_present=_afc_present(facts),
        )
        for slot_id, rows_for_slot in per_slot.items()
    ], unresolved


def match_perception(
    facts: DocumentFacts,
    snapshot: LabSnapshot,
    file_kind: FileKind,
    *,
    passport_dob: date | None = None,
    arrived_sibling_names: Sequence[str] = (),
    disarm_sibling_belt: bool = False,
) -> MatchVerdict:
    """The whole matcher: one reading + her panel → slots, or an escalation.

    Rule order is load-bearing. `unreadable` comes first because an unreadable
    file yields no reliable name and no reliable analysis list, so no later
    rule may fire on its empty fields — the same reason `apply_slotting` checks
    its own unreadable flag first.

    `passport_dob` is keyword-only WITH a default so every shipped 3-positional
    call site stays valid, and it is a PARAMETER rather than a lookup because
    this module reads no repo — the service supplies the facts.
    """
    doc_type = _doc_type(facts)
    # A VIDEO that was read at all goes down the video arm: it is either her
    # ultrasound recording or a certain rejection, and neither needs a name or
    # an analysis list. An unread video falls through to the escalation below.
    if file_kind == "video" and _was_read(doc_type, facts):
        return _video_verdict(facts, snapshot)
    if doc_type is DocType.ULTRASOUND_VIDEO:
        # A still typed as a video recording is not a recording — treat it as
        # the picture it is and let the analysis rules below decide.
        doc_type = DocType.CONCLUSION
    if doc_type is DocType.ANKETA:
        return _anketa_arm(facts, snapshot, passport_dob)
    if (routing := _routing_escalation(doc_type, facts)) is not None:
        return routing

    printed_name = _trusted_name(facts)
    if (
        whose := _name_escalation(printed_name, _tokens(snapshot.passport_name or ""))
    ) is not None:
        return whose

    if (
        second := _second_signature(
            facts,
            snapshot,
            printed_name=printed_name,
            passport_dob=passport_dob,
            arrived_sibling_names=arrived_sibling_names,
            disarm_sibling_belt=disarm_sibling_belt,
        )
    ) is not None:
        return second

    panel = _panel_of(snapshot)
    assembled = _analysis_decisions(facts, panel)
    if isinstance(assembled, Escalation):
        return assembled
    decisions, unresolved_rows = assembled
    # Owner 2026-08-07: an ultrasound CONCLUSION names its organs too — each
    # closes its own us_* slot beside whatever the analyses table matched.
    taken = {d.panel_item for d in decisions}
    decisions.extend(_organ_decisions(facts, panel, taken, label="UZI"))
    if not decisions and not _analyses(facts) and not _organs(facts):
        conclusion_text = _str(_facts_field(facts, "conclusion_text")).strip()
        if conclusion_text:
            # The funnel (live 2026-08-11, the cytology case): the eye read a
            # DESCRIPTIVE document — no table rows, but real text («результат
            # цитологического исследования … NILM»). That text is one
            # unresolved ITEM for the brain to place by meaning, exactly like
            # a row the dictionary missed — never an instant dead end.
            summary = " ".join(conclusion_text.split())[:200]
            return SlottingInput(
                file_id="",
                name_match=True,
                is_form=True,
                in_panel=False,
                form_date=_parse_form_date(_str(_facts_field(facts, "form_date"))),
                decisions=[],
                seen_description=_seen_description(facts, printed_name),
                unresolved_rows=[
                    UnresolvedRow(
                        name=summary,
                        parameters=[],
                        why="no_rows",
                        conclusion=conclusion_text,
                    )
                ],
            )
        # Truly nothing to look at: no rows, no organs, no text. The brain
        # gets it and says a human sentence.
        return Escalation(
            EscalationReason.UNREADABLE,
            f"doc_type={doc_type.value if doc_type else '?'} zero rows read",
        )
    return SlottingInput(
        file_id="",
        name_match=True,
        is_form=True,
        # No slot matched but the file IS an analysis → the shipped «not in her
        # list» rejection, a CERTAIN one the code can state (D10).
        in_panel=bool(decisions),
        form_date=_parse_form_date(_str(_facts_field(facts, "form_date"))),
        decisions=decisions,
        seen_description=_seen_description(facts, printed_name),
        blood_group=_str(_facts_field(facts, "blood_group")) or None,
        unresolved_rows=unresolved_rows,
    )
