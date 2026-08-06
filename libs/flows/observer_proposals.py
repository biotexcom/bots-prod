"""Observer proposal fate persistence + STATE lines (f7; the phase plan
that carried the section numbers is deleted per process.md — git log is the
archive).

The silent observer raises ONLY business proposals; every raise persists one
row here and every press outcome writes its fate — the analytics substrate the
brain-improvement loop reads (scorecard/misses/latencies stay QUERIES, never
code). Shared by `apps/doctor` and `apps/lab` from birth → `libs/` (PLACE rule
2). The repo raises on failure (the `libs.llm.capture.repo` pattern — callers
own the degrade policy); no `@stamina.retry` (the Pool reconnects). Imports
libs only (the `brain_dialog` drift-locked pattern).
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Awaitable, Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Literal

import structlog
from aiogram.exceptions import TelegramAPIError
from pydantic import BaseModel, ConfigDict

from libs.models.enums import FileKind

if TYPE_CHECKING:
    from datetime import datetime
    from pathlib import Path

    import asyncpg
    from aiogram.fsm.context import FSMContext

    from libs.flows.brain_dialog import OnReplyPosted, ReplyPosted
    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)

# STATE line labels — brain-facing interface tokens, pinned byte-identical in
# `tests/apps/doctor/test_brain_contract.py` (Task 13). Change = brain change.
STATE_LABEL_PENDING = "pending proposal:"
STATE_LABEL_OPEN_QUESTIONS = "open questions:"
STATE_LABEL_RECENT_RELAYS = "recent relays:"


class ObserverProposalKind(StrEnum):
    """What the observer proposed — the fate table's analytics key."""

    RELAY_OUT = "relay_out"
    VERDICT = "verdict"
    REPEAT_ENTRY = "repeat_entry"
    PROGRAM_SWITCH = "program_switch"
    # f9 §4.5: a doctor's ruling on a pre-entry question (before any workup).
    PRE_ENTRY = "pre_entry"
    # fix-6 T5b: `donor_answer` (F2-06) is GONE — the after-a-reject donor
    # question retired with the node at fix-5, and role separation is absolute.
    # An unknown kind now files as CLARIFY/unsure, which is the correct fate.
    CLARIFY = "clarify"


class ProposalConfidence(StrEnum):
    """Confident raise (3 buttons) vs unsure raise (edit+cancel only)."""

    CONFIDENT = "confident"
    UNSURE = "unsure"


class ProposalFate(StrEnum):
    """Terminal outcomes; NULL in the DB = still pending."""

    CONFIRMED = "confirmed"
    EDITED_CONFIRMED = "edited_confirmed"
    CANCELLED = "cancelled"
    SUPERSEDED = "superseded"
    EXPIRED = "expired"


class PressClass(StrEnum):
    """A relay's press class (f8a §4.1): a plain Q&A the AUTHOR confirms travels
    vs a medical INSTRUCTION the duty doctor confirms. Brain-facing vocabulary,
    pinned byte-identical in `tests/apps/doctor/test_brain_contract.py`."""

    QA = "qa"
    INSTRUCTION = "instruction"


class PresserCriterion(StrEnum):
    """Why a row's designated presser was chosen — the analytics key for the
    press-rights split (f8a §4.1). Brain-facing; contract-pinned."""

    AUTHOR_RELAY = "author_relay"
    DOCTOR_DECISION = "doctor_decision"


@dataclass(frozen=True, slots=True)
class PendingGlanceFile:
    """One glance-forked file waiting on the topic FSM (f8c row 27) — the 4-key
    stash entry every writer/reader used to hand-build as a dict. The FSM keeps
    the `dump()` dicts (JSON); the seam parses them back at RAISE time."""

    file_id: str
    file_kind: str
    category: str
    marker: str
    # lab-dob-cross-check §4.6a: NON-EMPTY marks the mix-up belt's OWN entry.
    # All four escalation reasons stash, and DISPUTED_MATCH also fires for a
    # two-slot analysis name, so nothing in the marker string could tell them
    # apart. It is also the source of the snapshot's `mixup_cleared_names`.
    sibling_names: tuple[str, ...] = ()

    def dump(self) -> dict[str, object]:
        """The JSON shape the FSM stash stores (the 4 str keys, plus the list)."""
        return {
            "file_id": self.file_id,
            "file_kind": self.file_kind,
            "category": self.category,
            "marker": self.marker,
            "sibling_names": list(self.sibling_names),
        }

    @classmethod
    def parse(cls, raw: object) -> PendingGlanceFile | None:
        """A malformed/legacy stash entry reads as None — never blocks a raise.

        The four str keys stay STRICT; the fifth is read defensively, so a
        legacy 4-key entry and a junk value both degrade to «not a belt entry»
        rather than losing the whole file."""
        if not isinstance(raw, dict):
            return None
        vals = {k: raw.get(k) for k in ("file_id", "file_kind", "category", "marker")}
        if not all(isinstance(v, str) for v in vals.values()):
            return None
        names = raw.get("sibling_names")
        # ALL-or-nothing: a half-read list would arm the belt with a PARTIAL
        # name set, and the same set later becomes the snapshot's cleared mark —
        # clearing some twins and silently keeping others.
        siblings = (
            tuple(names)
            if isinstance(names, list) and all(isinstance(n, str) for n in names)
            else ()
        )
        return cls(**vals, sibling_names=siblings)  # type: ignore[arg-type]


@dataclass(frozen=True, slots=True)
class TriggerSpan:
    """The INPUT-line message-id span a raise was triggered by (f8b §4.7) —
    replaces the 2-key dict convention in both runners + the repo."""

    from_message_id: int
    to_message_id: int

    def dump(self) -> dict[str, int]:
        """The jsonb shape (same 2 keys the runners always stored)."""
        return {
            "from_message_id": self.from_message_id,
            "to_message_id": self.to_message_id,
        }

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> TriggerSpan | None:
        """{} (the tool-raise shape) -> None; a malformed legacy analytics row
        also reads as None — a span never blocks a row read."""
        from_id = raw.get("from_message_id")
        to_id = raw.get("to_message_id")
        # bool is an int subclass — a malformed row with true/false must read
        # as None per this method's own contract, not become a "span".
        if (
            isinstance(from_id, int)
            and isinstance(to_id, int)
            and not isinstance(from_id, bool)
            and not isinstance(to_id, bool)
        ):
            return cls(from_message_id=from_id, to_message_id=to_id)
        return None


class RelayOutPayload(BaseModel):
    """The RELAY_OUT row payload (f8b §4.7): typed at the repo boundary so an
    unknown recipient is a LOUD parse failure, never a silent lab-route.
    `extra="allow"` keeps jsonb evolution additive (database.md §20)."""

    model_config = ConfigDict(frozen=True, extra="allow")

    recipient: Literal["manager", "lab", "doctor"]
    text: str
    text_ru: str
    file_nos: list[int] = []
    file_ids: list[str] = []
    file_kinds: list[FileKind] = []
    answers_ref: str | None = None
    press_class: PressClass
    body: str = ""
    album_msg_ids: list[int] = []


class DecisionPayload(BaseModel):
    """The VERDICT / REPEAT_ENTRY / PROGRAM_SWITCH row payload (f8b §4.7)."""

    model_config = ConfigDict(frozen=True, extra="allow")

    body: str
    facts: dict[str, Any] = {}
    album_msg_ids: list[int] = []


class ClarifyPayload(BaseModel):
    """The CLARIFY (question) row payload (f8b §4.7)."""

    model_config = ConfigDict(frozen=True, extra="allow")

    body: str


type ObserverPayload = RelayOutPayload | DecisionPayload | ClarifyPayload

_PAYLOAD_MODEL_BY_KIND: dict[
    ObserverProposalKind,
    type[RelayOutPayload] | type[DecisionPayload] | type[ClarifyPayload],
] = {
    ObserverProposalKind.RELAY_OUT: RelayOutPayload,
    ObserverProposalKind.VERDICT: DecisionPayload,
    ObserverProposalKind.REPEAT_ENTRY: DecisionPayload,
    ObserverProposalKind.PROGRAM_SWITCH: DecisionPayload,
    ObserverProposalKind.PRE_ENTRY: DecisionPayload,
    ObserverProposalKind.CLARIFY: ClarifyPayload,
}


def parse_payload(
    kind: ObserverProposalKind, payload: dict[str, Any]
) -> ObserverPayload:
    """RELAY_OUT -> RelayOutPayload; VERDICT/REPEAT_ENTRY/PROGRAM_SWITCH ->
    DecisionPayload; CLARIFY -> ClarifyPayload. Raises pydantic.ValidationError
    LOUD on an unknown recipient / wrong shape — never a silent lab-route."""
    return _PAYLOAD_MODEL_BY_KIND[kind].model_validate(payload)


@dataclass(frozen=True, slots=True)
class DesignatedPresser:
    """The single finger a proposal's buttons wait for (f8a §4.1): the case duty
    doctor for a decision, the citing author for a qa relay."""

    telegram_id: int
    # A SpeakerRole value (see libs.models.enums.SpeakerRole — the enum is the
    # authority; a qa relay legitimately cites a manager/owner author).
    role: str
    name: str


@dataclass(frozen=True, slots=True)
class FateHookSeams:
    """The runner's per-raise customization of the shared fate hook (f8a/f8b):
    the decision presser stamped on a decision raise, the strip-keyboard
    callback that pulls a SUPERSEDED proposal's buttons the moment the newer
    raise lands (§4.4), and the lab-only `pending_files` reader. All default
    off. The evidence-album seam is GONE (fix-2 F2-53 §3: evidence files ride
    IN the confirm via `group_confirm.post_group_confirm`, not a separate
    under-proposal album)."""

    decision_presser: DesignatedPresser | None = None
    strip_keyboard: Callable[[int], Awaitable[None]] | None = None
    # f8c row 27/29: an async reader of the topic FSM's `pending_files` stash — the
    # hook reads it at RAISE time (after the turn's updates landed) so a lab RELAY_OUT
    # carries the glance files it answers. Lab-only; None elsewhere.
    pending_files: Callable[[], Awaitable[list[PendingGlanceFile]]] | None = None
    # lab-dob-cross-check §4.6a: the worker's own-words answer to the ONE mix-up
    # question, arriving as a whole-line `[[FACTS: {"kind": "mixup_answer", …}]]`.
    # The CALLBACK owns its errors (the `strip_keyboard` contract). Lab-only;
    # None elsewhere, so the doctor surface is byte-identical.
    mixup_answer: Callable[[dict[str, Any]], Awaitable[None]] | None = None


# The default no-op seams (frozen singleton — B008: no call in an arg default).
_NO_SEAMS = FateHookSeams()


@dataclass(frozen=True, slots=True)
class ProposalRow:
    """One observer_proposals row (jsonb fields already decoded by the codec)."""

    id: int
    contact_id: int | None
    surface: str
    chat_id: int
    thread_id: int | None
    kind: ObserverProposalKind
    confidence: ProposalConfidence
    summary: str
    # DB truth stays the raw jsonb dict; consumers parse via `parse_payload`.
    payload: dict[str, Any]
    trigger_span: TriggerSpan | None
    brain_version: str
    model: str
    proposal_msg_id: int | None
    fate: ProposalFate | None
    fate_at: datetime | None
    fate_actor_id: int | None
    fate_actor_role: str | None
    edit_diff: dict[str, Any] | None
    superseded_by: int | None
    wrong_role_presses: int
    effect_event_id: int | None
    relay: dict[str, Any] | None
    created_at: datetime | None
    # f8a designated-presser columns (mig conduit/009) — defaulted so every
    # existing constructor still builds.
    designated_presser_id: int | None = None
    designated_presser_role: str | None = None
    designated_presser_name: str | None = None
    presser_criterion: PresserCriterion | None = None
    presser_rationale: str | None = None


def _row_from(rec: asyncpg.Record) -> ProposalRow:
    return ProposalRow(
        id=rec["id"],
        contact_id=rec["contact_id"],
        surface=rec["surface"],
        chat_id=rec["chat_id"],
        thread_id=rec["thread_id"],
        kind=ObserverProposalKind(rec["kind"]),
        confidence=ProposalConfidence(rec["confidence"]),
        summary=rec["summary"],
        payload=rec["payload"],
        trigger_span=TriggerSpan.parse(rec["trigger_span"] or {}),
        brain_version=rec["brain_version"],
        model=rec["model"],
        proposal_msg_id=rec["proposal_msg_id"],
        fate=ProposalFate(rec["fate"]) if rec["fate"] is not None else None,
        fate_at=rec["fate_at"],
        fate_actor_id=rec["fate_actor_id"],
        fate_actor_role=rec["fate_actor_role"],
        edit_diff=rec["edit_diff"],
        superseded_by=rec["superseded_by"],
        wrong_role_presses=rec["wrong_role_presses"],
        effect_event_id=rec["effect_event_id"],
        relay=rec["relay"],
        created_at=rec["created_at"],
        designated_presser_id=rec["designated_presser_id"],
        designated_presser_role=rec["designated_presser_role"],
        designated_presser_name=rec["designated_presser_name"],
        presser_criterion=(
            PresserCriterion(rec["presser_criterion"])
            if rec["presser_criterion"] is not None
            else None
        ),
        presser_rationale=rec["presser_rationale"],
    )


_INSERT = """
INSERT INTO call_bot.observer_proposals
    (contact_id, surface, chat_id, thread_id, kind, confidence, summary,
     payload, trigger_span, brain_version, model,
     designated_presser_id, designated_presser_role, designated_presser_name,
     presser_criterion, presser_rationale)
VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
RETURNING id
"""

# `thread_id IS NOT DISTINCT FROM $2` — NULL-safe topic match (General = NULL).
_TOPIC_WHERE = "chat_id = $1 AND thread_id IS NOT DISTINCT FROM $2"


class ObserverProposalsRepo:
    """asyncpg persistence for proposal fates; raises — callers own degrade."""

    __slots__ = ("_brain_version", "_pool")

    def __init__(self, pool: asyncpg.Pool, *, brain_version: str) -> None:
        self._pool = pool
        self._brain_version = brain_version

    async def insert_raise(  # noqa: PLR0913 — the plan-pinned raise signature
        self,
        *,
        contact_id: int | None,
        surface: str,
        chat_id: int,
        thread_id: int | None,
        kind: ObserverProposalKind,
        confidence: ProposalConfidence,
        summary: str,
        payload: ObserverPayload,
        trigger_span: TriggerSpan | None,
        model: str,
        designated_presser: DesignatedPresser | None = None,
        presser_criterion: PresserCriterion | None = None,
        presser_rationale: str | None = None,
    ) -> int:
        """Insert-before-post (G4): the row exists before the proposal message.
        The designated-presser triple (f8a) is stamped here when the raiser
        knows the finger the buttons wait for; NULL falls back to the gate."""
        pid = await self._pool.fetchval(
            _INSERT,
            contact_id,
            surface,
            chat_id,
            thread_id,
            kind.value,
            confidence.value,
            summary,
            payload.model_dump(mode="json"),
            trigger_span.dump() if trigger_span else {},
            self._brain_version,
            model,
            designated_presser.telegram_id if designated_presser else None,
            designated_presser.role if designated_presser else None,
            designated_presser.name if designated_presser else None,
            presser_criterion.value if presser_criterion else None,
            presser_rationale,
        )
        assert pid is not None  # INSERT..RETURNING always yields
        return int(pid)

    async def set_msg_id(self, pid: int, msg_id: int) -> None:
        """Back-fill the posted proposal message id after the post succeeds."""
        await self._pool.execute(
            "UPDATE call_bot.observer_proposals SET proposal_msg_id = $2 WHERE id = $1",
            pid,
            msg_id,
        )

    async def set_fate(
        self,
        pid: int,
        fate: ProposalFate,
        *,
        actor_id: int | None = None,
        actor_role: str | None = None,
        edit_diff: dict[str, Any] | None = None,
        effect_event_id: int | None = None,
    ) -> None:
        """Idempotent: the first terminal fate wins (fate IS NULL guard)."""
        await self._pool.execute(
            "UPDATE call_bot.observer_proposals"
            " SET fate = $2, fate_at = now(), fate_actor_id = $3,"
            "     fate_actor_role = $4, edit_diff = $5, effect_event_id = $6"
            " WHERE id = $1 AND fate IS NULL",
            pid,
            fate.value,
            actor_id,
            actor_role,
            edit_diff,
            effect_event_id,
        )

    async def mark_superseded(self, old_id: int, new_id: int) -> None:
        """A newer raise of the same (topic, kind) replaces the pending one."""
        await self._pool.execute(
            "UPDATE call_bot.observer_proposals"
            " SET fate = $3, fate_at = now(), superseded_by = $2"
            " WHERE id = $1 AND fate IS NULL",
            old_id,
            new_id,
            ProposalFate.SUPERSEDED.value,
        )

    async def record_relay_sent(self, pid: int, relay: dict[str, Any]) -> None:
        """Stamp the delivered relay's send facts (msg ids, recipient, sent_at)."""
        await self._pool.execute(
            "UPDATE call_bot.observer_proposals SET relay = $2 WHERE id = $1",
            pid,
            relay,
        )

    async def record_relay_answered(self, pid: int, answer_msg_id: int) -> None:
        """Merge the answer facts into the relay jsonb (closes the open question)."""
        await self._pool.execute(
            "UPDATE call_bot.observer_proposals"
            " SET relay = coalesce(relay, '{}'::jsonb) || jsonb_build_object("
            "     'answered_at', now()::text, 'answer_msg_id', $2::bigint)"
            " WHERE id = $1",
            pid,
            answer_msg_id,
        )

    async def record_relay_event_id(self, pid: int, event_id: int) -> None:
        """Stamp the produced doctor_message event id into the relay jsonb the
        moment the sink insert returns (f8a §4.6) — a killed-then-resumed press
        reads it and never re-inserts."""
        await self._pool.execute(
            "UPDATE call_bot.observer_proposals"
            " SET relay = coalesce(relay, '{}'::jsonb) || jsonb_build_object("
            "     'event_id', $2::bigint)"
            " WHERE id = $1",
            pid,
            event_id,
        )

    async def bump_wrong_role(self, pid: int) -> None:
        """Count a rights-refused ✅ press on this proposal (analytics)."""
        await self._pool.execute(
            "UPDATE call_bot.observer_proposals"
            " SET wrong_role_presses = wrong_role_presses + 1 WHERE id = $1",
            pid,
        )

    async def get(self, pid: int) -> ProposalRow | None:
        """One proposal by id, or None (the press handler's row resolve)."""
        rec = await self._pool.fetchrow(
            "SELECT * FROM call_bot.observer_proposals WHERE id = $1", pid
        )
        return None if rec is None else _row_from(rec)

    async def latest_pending(
        self, chat_id: int, thread_id: int | None
    ) -> ProposalRow | None:
        """The newest undecided proposal of the topic (press-handler fallback)."""
        rec = await self._pool.fetchrow(
            f"SELECT * FROM call_bot.observer_proposals WHERE {_TOPIC_WHERE}"
            " AND fate IS NULL ORDER BY id DESC LIMIT 1",
            chat_id,
            thread_id,
        )
        return None if rec is None else _row_from(rec)

    async def pending_of_kind(
        self, chat_id: int, thread_id: int | None, kind: ObserverProposalKind
    ) -> ProposalRow | None:
        """The topic's pending proposal of one kind (the supersede subject)."""
        rec = await self._pool.fetchrow(
            f"SELECT * FROM call_bot.observer_proposals WHERE {_TOPIC_WHERE}"
            " AND fate IS NULL AND kind = $3 ORDER BY id DESC LIMIT 1",
            chat_id,
            thread_id,
            kind.value,
        )
        return None if rec is None else _row_from(rec)

    async def pending_by_msg_id(
        self, chat_id: int, thread_id: int | None, msg_id: int
    ) -> ProposalRow | None:
        """The pending proposal whose keyboard-carrier message is `msg_id` — the
        press-side "which proposal does THIS pressed message belong to" resolve
        (f8a §4.1, Amendment 1). Supersede is PER-KIND, so a pending VERDICT and
        a pending RELAY_OUT legally coexist; resolving by stash/latest alone
        would mis-target the press and mis-fire the outdated toast on the second
        one. `set_msg_id` stores `msg_ids[-1]` (the keyboard carrier), so a
        multi-part confirm resolves by its last part."""
        rec = await self._pool.fetchrow(
            f"SELECT * FROM call_bot.observer_proposals WHERE {_TOPIC_WHERE}"
            " AND proposal_msg_id = $3 AND fate IS NULL",
            chat_id,
            thread_id,
            msg_id,
        )
        return None if rec is None else _row_from(rec)

    async def pending_for_topic(
        self, chat_id: int, thread_id: int | None
    ) -> list[ProposalRow]:
        """Every undecided proposal of the topic (the STATE `pending` line)."""
        recs = await self._pool.fetch(
            f"SELECT * FROM call_bot.observer_proposals WHERE {_TOPIC_WHERE}"
            " AND fate IS NULL ORDER BY id",
            chat_id,
            thread_id,
        )
        return [_row_from(r) for r in recs]

    async def open_relays(
        self, chat_id: int, thread_id: int | None
    ) -> list[ProposalRow]:
        """Delivered relays still awaiting an answer (STATE `open questions`)."""
        recs = await self._pool.fetch(
            f"SELECT * FROM call_bot.observer_proposals WHERE {_TOPIC_WHERE}"
            " AND relay IS NOT NULL AND relay->>'answered_at' IS NULL"
            " ORDER BY id",
            chat_id,
            thread_id,
        )
        return [_row_from(r) for r in recs]

    async def latest_confirmed_relay_at(
        self, chat_id: int, thread_id: int | None
    ) -> datetime | None:
        """The newest CONFIRMED/EDITED_CONFIRMED relay fate of this thread —
        the lab's «I answered» instant in lab-one §4.1's unanswered-exchange
        predicate. `relay IS NOT NULL` (the `recent_confirmed_relays`
        precedent): a proposal confirmed but never delivered never opened an
        exchange, so it cannot close one. Rides the same index as its sibling —
        no new index."""
        fate_at: datetime | None = await self._pool.fetchval(
            f"SELECT fate_at FROM call_bot.observer_proposals WHERE {_TOPIC_WHERE}"
            " AND relay IS NOT NULL"
            " AND fate IN ($3, $4) ORDER BY id DESC LIMIT 1",
            chat_id,
            thread_id,
            ProposalFate.CONFIRMED.value,
            ProposalFate.EDITED_CONFIRMED.value,
        )
        return fate_at

    async def recent_confirmed_relays(
        self, chat_id: int, thread_id: int | None, *, limit: int = 5
    ) -> list[ProposalRow]:
        """The last N delivered relays — the brain's dedup source (G9: STATE,
        never the pixel)."""
        recs = await self._pool.fetch(
            f"SELECT * FROM call_bot.observer_proposals WHERE {_TOPIC_WHERE}"
            " AND relay IS NOT NULL"
            " AND fate IN ($3, $4) ORDER BY id DESC LIMIT $5",
            chat_id,
            thread_id,
            ProposalFate.CONFIRMED.value,
            ProposalFate.EDITED_CONFIRMED.value,
            limit,
        )
        return [_row_from(r) for r in recs]

    async def chain_first_payload(self, pid: int) -> dict[str, Any]:
        """The FIRST proposal payload of `pid`'s supersede chain (edit_diff base,
        Clarify 14). `superseded_by` points old → new, so walk backwards."""
        payload = await self._pool.fetchval(
            """
            WITH RECURSIVE chain AS (
                SELECT id, payload FROM call_bot.observer_proposals WHERE id = $1
                UNION ALL
                SELECT p.id, p.payload FROM call_bot.observer_proposals p
                JOIN chain c ON p.superseded_by = c.id
            )
            SELECT payload FROM chain ORDER BY id ASC LIMIT 1
            """,
            pid,
        )
        assert payload is not None  # the row itself is always in the chain
        return dict(payload)

    async def expire_pending_for_topic(
        self, chat_id: int, thread_id: int | None
    ) -> int:
        """Mark the swept topic's pending rows expired; returns the count."""
        tag = await self._pool.execute(
            f"UPDATE call_bot.observer_proposals SET fate = $3, fate_at = now()"
            f" WHERE {_TOPIC_WHERE} AND fate IS NULL",
            chat_id,
            thread_id,
            ProposalFate.EXPIRED.value,
        )
        return int(tag.rsplit(" ", 1)[-1])


def build_observer_state_lines(
    *,
    pending: Sequence[ProposalRow],
    open_relays: Sequence[ProposalRow],
    recent: Sequence[ProposalRow],
    incoming_open: Sequence[str] = (),
) -> list[str]:
    """Up to three English-labelled STATE lines (design §4.2). `incoming_open`
    entries arrive pre-tokenized (`[m<event_id>] …` — the manager-question side,
    Task 9); empty inputs emit no line."""
    lines: list[str] = []
    if pending:
        body = " | ".join(f"[p{r.id}] {r.kind.value}: {r.summary}" for r in pending)
        lines.append(f"{STATE_LABEL_PENDING} {body}")
    open_entries = [f"[p{r.id}] {r.summary}" for r in open_relays]
    open_entries.extend(incoming_open)
    if open_entries:
        lines.append(f"{STATE_LABEL_OPEN_QUESTIONS} " + " | ".join(open_entries))
    if recent:
        body = " | ".join(f"[p{r.id}] {r.summary}" for r in recent)
        lines.append(f"{STATE_LABEL_RECENT_RELAYS} {body}")
    return lines


# The decision kinds whose confirm the DUTY DOCTOR presses (f8a §4.1, f9 §4.5) —
# a CLARIFY / RELAY_OUT raise never carries a hook-stamped decision presser.
_DECISION_HOOK_KINDS: frozenset[ObserverProposalKind] = frozenset(
    {
        ObserverProposalKind.VERDICT,
        ObserverProposalKind.REPEAT_ENTRY,
        ObserverProposalKind.PROGRAM_SWITCH,
        ObserverProposalKind.PRE_ENTRY,
    }
)

# The kinds whose posted message CARRIES the single blue confirm button (the
# decision confirms + the relay preview). A CLARIFY question is BUTTONLESS by
# design (f8b §4.10 — real correspondence), yet its row is pending like any
# other: the F2-53 §4 lift/restore protocol and the press gates MUST filter on
# this set, or a restore would CREATE a pressable confirm on a plain question
# (post-work fix 2026-07-25). Inclusion-list on purpose — an unknown future
# kind fails SAFE (never gets a keyboard attached).
KEYBOARD_KINDS: frozenset[ObserverProposalKind] = _DECISION_HOOK_KINDS | {
    ObserverProposalKind.RELAY_OUT
}


def _classify_reply(
    posted: ReplyPosted,
) -> tuple[ObserverProposalKind, ProposalConfidence]:
    """A confirm carries its decision kind in `[[FACTS:]]`; a plain raise is an
    unsure CLARIFY. F2-06: an ABSENT/UNKNOWN kind on a confirm now files
    CLARIFY/unsure — a forgotten kind must never masquerade as a confident
    VERDICT (the 2026-07-21 donor-answer row-17 lie)."""
    if not posted.is_confirm:
        return ObserverProposalKind.CLARIFY, ProposalConfidence.UNSURE
    kind_raw = ""
    if posted.facts_raw:
        with suppress(ValueError, TypeError):
            facts = json.loads(posted.facts_raw)
            if isinstance(facts, dict):
                kind_raw = str(facts.get("kind", ""))
    if not kind_raw:
        # No declared kind — the legacy lenient default. A bare doctor confirm
        # (the brain emits FACTS on real decisions; its absence) stays a verdict.
        return ObserverProposalKind.VERDICT, ProposalConfidence.CONFIDENT
    try:
        return ObserverProposalKind(kind_raw), ProposalConfidence.CONFIDENT
    except ValueError:
        # F2-06: a PRESENT but unrecognized kind must never file a confident
        # VERDICT — the next forgotten kind degrades to an unsure clarify.
        return ObserverProposalKind.CLARIFY, ProposalConfidence.UNSURE


def build_strip_keyboard_cb(
    sender: GroupSender, chat_id: int
) -> Callable[[int], Awaitable[None]]:
    """The `FateHookSeams.strip_keyboard` callback both group runners share (f8a
    §4.4): pull a SUPERSEDED proposal's keyboard via the paced GroupSender. A
    failed strip is tolerated at WARNING — the fate row is the truth and the
    press-side outdated toast is the safety net."""

    async def _strip(mid: int) -> None:
        try:
            await sender.edit_message_reply_markup(chat_id, mid, None)
        except TelegramAPIError as exc:
            logger.warning(
                "observer_superseded_keyboard_strip_failed",
                chat_id=chat_id,
                message_id=mid,
                error=str(exc),
            )

    return _strip


async def _dispatch_mixup_answer(seams: FateHookSeams, facts: dict[str, Any]) -> None:
    """lab-dob-cross-check §4.6a: hand a `mixup_answer` FACTS line to its seam.

    A free function rather than two inline lines so `build_reply_fate_hook`
    stays under the C901 complexity ratchet."""
    if seams.mixup_answer is not None and facts.get("kind") == "mixup_answer":
        await seams.mixup_answer(facts)


def build_reply_fate_hook(
    *,
    proposals: ProposalRaiseSide,
    state: FSMContext,
    surface: str,
    contact_id: int | None,
    topic: tuple[int, int | None],  # (chat_id, thread_id) — the raise's topic
    model: str,
    trigger_span: TriggerSpan | None,
    seams: FateHookSeams = _NO_SEAMS,
) -> OnReplyPosted:
    """The runner-owned `on_reply_posted` impl BOTH group runners share (f7
    Task 4): classify the posted reply → insert the fate row → back-fill its
    msg id → supersede the previous pending row of the same kind (row + f8a
    §4.4: strip its keyboard immediately via `seams.strip_keyboard`) → stash
    `pending_proposal_id` in the topic FSM. Owns its errors (Clarify 8; G4:
    the reply is already posted — human first). f8a: a decision confirm
    (verdict/repeat_entry/program_switch) stamps `seams.decision_presser` — the
    case duty doctor — as the single finger its buttons wait for."""
    chat_id, thread_id = topic
    decision_presser = seams.decision_presser

    async def hook(posted: ReplyPosted) -> None:
        try:
            kind, confidence = _classify_reply(posted)
            body = posted.body.strip()
            summary = body.splitlines()[0][:200] if body else kind.value
            facts: dict[str, Any] = {}
            if posted.facts_raw:
                with suppress(ValueError, TypeError):
                    parsed = json.loads(posted.facts_raw)
                    if isinstance(parsed, dict):
                        facts = parsed
            # BEFORE any repo touch on purpose — the supersede READ included,
            # not just the insert (Post-work finding: the dispatch used to sit
            # after `pending_of_kind`, so a DB blip on that read dropped the
            # human's answer): the answer must be acted on even when the
            # analytics path fails (the blanket guard below logs
            # `observer_fate_write_failed` and swallows).
            await _dispatch_mixup_answer(seams, facts)
            prev = await proposals.pending_of_kind(chat_id, thread_id, kind)
            is_decision = kind in _DECISION_HOOK_KINDS
            payload: ObserverPayload
            if is_decision:
                payload = DecisionPayload(body=posted.body, facts=facts)
            elif kind is ObserverProposalKind.RELAY_OUT:
                # f8c row 29: a lab RELAY_OUT confirm — build the typed payload with
                # the glance files it answers (read from the topic FSM stash at raise
                # time). An unknown recipient raises ValidationError → caught by the
                # blanket guard below (the reply stays posted; the press gate then
                # finds no row and refuses stale — acceptable, logged).
                stash = (
                    await seams.pending_files()
                    if seams.pending_files is not None
                    else []
                )
                payload = RelayOutPayload(
                    recipient=facts.get("recipient", ""),
                    text=posted.body,
                    text_ru=str(facts.get("text_ru", "") or ""),
                    press_class=PressClass.QA,
                    file_ids=[f.file_id for f in stash],
                    file_kinds=[f.file_kind for f in stash],
                )
            else:
                payload = ClarifyPayload(body=posted.body)
            rationale = facts.get("press_rationale") if is_decision else None
            pid = await proposals.insert_raise(
                contact_id=contact_id,
                surface=surface,
                chat_id=chat_id,
                thread_id=thread_id,
                kind=kind,
                confidence=confidence,
                summary=summary,
                payload=payload,
                trigger_span=trigger_span,
                model=model,
                designated_presser=decision_presser if is_decision else None,
                presser_criterion=(
                    PresserCriterion.DOCTOR_DECISION if is_decision else None
                ),
                presser_rationale=rationale if isinstance(rationale, str) else None,
            )
            await proposals.set_msg_id(pid, posted.msg_ids[-1])
            logger.info(
                "observer_proposal_raised",
                pid=pid,
                kind=kind.value,
                confidence=confidence.value,
                surface=surface,
                contact_id=contact_id,
                chat_id=chat_id,
                thread_id=thread_id,
            )
            # F2-53 §3: a CONFIDENT decision confirm now posts its evidence files
            # IN the confirm (the engine's confirm_files seam) — the old
            # under-proposal album retired. The C11 «cited nothing» WARN stays.
            if is_decision and confidence is ProposalConfidence.CONFIDENT:
                _warn_if_no_evidence(pid, facts)
            if prev is not None:
                await proposals.mark_superseded(prev.id, pid)
                # f8a §4.4: strip the superseded proposal's keyboard the moment
                # the newer raise lands — the callback owns its own Telegram
                # errors (the hook does not fail on a strip miss).
                if (
                    seams.strip_keyboard is not None
                    and prev.proposal_msg_id is not None
                ):
                    await seams.strip_keyboard(prev.proposal_msg_id)
                logger.info(
                    "observer_proposal_superseded",
                    pid=prev.id,
                    superseded_by=pid,
                    kind=kind.value,
                    surface=surface,
                )
            await state.update_data(pending_proposal_id=pid)
        except Exception:
            logger.exception(
                "observer_fate_write_failed",
                chat_id=chat_id,
                thread_id=thread_id,
                surface=surface,
            )

    return hook


def _warn_if_no_evidence(pid: int, facts: dict[str, Any]) -> None:
    """C11: a CONFIDENT decision confirm should cite its basis files in
    `evidence_file_nos` (they now ride IN the confirm, F2-53 §3). An empty set is
    analytics-visible, not enforced — WARN so «cited nothing» stays greppable."""
    nos = [n for n in facts.get("evidence_file_nos", []) if isinstance(n, int)]
    if not nos:
        logger.warning("observer_confirm_no_evidence", pid=pid)


def _without_album_ids(payload: dict[str, Any]) -> dict[str, Any]:
    """The payload minus its `album_msg_ids` bookkeeping key (C8 compare) — old
    rows still carry the key even though fix-2 stopped writing it (F2-53 §3)."""
    return {k: v for k, v in payload.items() if k != "album_msg_ids"}


async def resolve_pending_row(
    proposals: ProposalPressSide,
    data: dict[str, Any],
    *,
    chat_id: int,
    thread_id: int | None,
) -> ProposalRow | None:
    """f7 §4.5 step 1: the FSM stash first, the topic's latest pending row as
    the fallback (a tool-raised proposal never stashes — Task 6). Returns None
    when nothing PENDING exists (stale keyboard). Shared by both group ✅
    press gates (doctor + lab; ✏️/◀ retired in groups — F2-53 §5) — the
    resolve rule is identical either way."""
    row: ProposalRow | None = None
    pid = data.get("pending_proposal_id")
    if pid:
        row = await proposals.get(int(pid))
    if row is None or row.fate is not None:
        row = await proposals.latest_pending(chat_id, thread_id)
    if row is None or row.fate is not None:
        return None
    return row


async def write_confirmed_fate(
    proposals: ProposalPressSide,
    row: ProposalRow,
    *,
    presser_id: int,
    actor_role: str | None = None,
    effect_event_id: int | None = None,
) -> bool:
    """The shared CONFIRMED / EDITED_CONFIRMED fate write (post-work dedup —
    the lab commit, the doctor decision fate and the RelayExecutor each carried
    a byte-identical copy): compare the chain's FIRST payload with the pressed
    row's, write the matching fate (+ the edit diff when they differ). Returns
    True when the payload was edited along the chain. Callers keep their own
    `observer_proposal_confirmed` log lines — the field sets differ per surface
    (stable analytics keys, logging.md §8)."""
    first = await proposals.chain_first_payload(row.id)
    # C8: album_msg_ids is per-row bookkeeping (the pressed row has it, the
    # chain head does not) — strip it from BOTH sides so a superseded chain
    # never reads as an edit purely because its album ids differ.
    first_cmp = _without_album_ids(first)
    final_cmp = _without_album_ids(row.payload)
    edited = first_cmp != final_cmp
    if edited:
        await proposals.set_fate(
            row.id,
            ProposalFate.EDITED_CONFIRMED,
            actor_id=presser_id,
            actor_role=actor_role,
            edit_diff={"first": first_cmp, "final": final_cmp},
            effect_event_id=effect_event_id,
        )
    else:
        await proposals.set_fate(
            row.id,
            ProposalFate.CONFIRMED,
            actor_id=presser_id,
            actor_role=actor_role,
            effect_event_id=effect_event_id,
        )
    return edited


def brain_version_at_boot(repo_root: Path) -> str:
    """The git sha of the brain rules (`ai/`) at boot — stamped on every raise
    for the per-version scorecard. Any failure (no git in the prod container,
    not a repo) → the literal "unknown" (design §4.8). Sync ON PURPOSE: runs
    once at APP-provider boot, never per request."""
    try:
        proc = subprocess.run(  # fixed argv, no user input
            ["git", "-C", str(repo_root), "log", "-1", "--format=%h", "--", "ai/"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return proc.stdout.strip() or "unknown"


# Re-export the narrow DI §14 slices (defined in `observer_protocols.py` to keep
# this file under the 1000-line cap) so consumers import them from one home.
from libs.flows.observer_protocols import (  # noqa: E402
    ProposalPressSide,
    ProposalRaiseSide,
    ProposalStateReader,
    ProposalSweepSide,
)

__all__ = [
    "ProposalPressSide",
    "ProposalRaiseSide",
    "ProposalStateReader",
    "ProposalSweepSide",
]
