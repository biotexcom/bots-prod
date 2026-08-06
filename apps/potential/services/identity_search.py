"""IdentitySearchService — "same person?" discovery for the producer's
passport ladder (1c §4.5/§4.8, foundation §9).

ONE `$`-parameterized round-trip (no N+1): UNION arms over exact passport №,
exact DOB and the normalized phone (live + trash), aggregated per contact with
the matched keys. Read-only — linking is a separate append-only event
(`CONTACT_LINK_SUSPECTED`, written by `link_by_passport`)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

import asyncpg
import structlog

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.models.identity import KEY_ORDER, MatchKey
from libs.core.phone import normalize_phone

logger = structlog.get_logger(__name__)

# queue №5 (owner 2026-08-05): TEN, aligned with Telegram's 10-photo album bound
# so one confrontation message always fits every candidate that has a photo. More
# than ten identity hits is data corruption, not a real case — the cap is logged
# (`truncated=True`) so a cut result never reads as "covered everything".
_LIMIT = 10

_SEARCH_SQL = """
WITH matches AS (
    SELECT c.id AS contact_id, c.name, c.date_of_birth AS dob,
           false AS in_trash, 'passport_no'::text AS matched_key,
           NULL::text AS matched_phone
    FROM call_bot.contact_passports p
    JOIN call_bot.contacts c ON c.id = p.contact_id
    WHERE p.passport_no = $1 AND c.id <> $4
  UNION ALL
    -- 1d mig conduit/005: a trashed girl's passport row (contact_id SET
    -- NULL) resolves via contacts_trash by original_contact_id — the id is
    -- the ORIGINAL contact number (non-unique, mig 012) so the newest trash
    -- row wins.
    SELECT t.id, t.name, NULL::date, true, 'passport_no', NULL::text
    FROM call_bot.contact_passports p
    JOIN LATERAL (
        SELECT tr.id, tr.name FROM call_bot.contacts_trash tr
        WHERE tr.id = p.original_contact_id
        ORDER BY tr.trash_id DESC LIMIT 1
    ) t ON true
    WHERE p.passport_no = $1 AND p.contact_id IS NULL
      AND p.original_contact_id IS NOT NULL AND p.original_contact_id <> $4
  UNION ALL
    SELECT c.id, c.name, c.date_of_birth, false, 'dob', NULL::text
    FROM call_bot.contacts c
    WHERE $2::date IS NOT NULL AND c.date_of_birth = $2 AND c.id <> $4
  UNION ALL
    SELECT c.id, c.name, c.date_of_birth, false, 'phone', ph.phone
    FROM call_bot.contact_phones ph
    JOIN call_bot.contacts c ON c.id = ph.contact_id
    WHERE ph.phone = ANY($3::text[]) AND c.id <> $4
  UNION ALL
    SELECT t.id, t.name, NULL::date, true, 'phone', pht.phone
    FROM call_bot.contact_phones_trash pht
    JOIN call_bot.contacts_trash t ON t.trash_id = pht.contact_trash_id
    WHERE pht.phone = ANY($3::text[]) AND t.id <> $4
),
agg AS (
    SELECT contact_id, in_trash,
           max(name) AS name, max(dob) AS dob,
           array_agg(DISTINCT matched_key) AS matched_keys,
           max(matched_phone) AS matched_phone
    FROM matches
    GROUP BY contact_id, in_trash
)
SELECT a.contact_id, a.in_trash, a.name, a.dob, a.matched_keys,
       a.matched_phone,
       (SELECT array_agg(ph.phone ORDER BY ph.id)
          FROM call_bot.contact_phones ph
         WHERE ph.contact_id = a.contact_id) AS phones,
       (SELECT p.telegram_file_id
          FROM call_bot.contact_passports p
         WHERE p.contact_id = a.contact_id
         ORDER BY p.id DESC LIMIT 1) AS passport_file_id,
       (SELECT mg.pseudonym
          FROM call_bot.contacts c
          JOIN call_bot.managers mg ON mg.telegram_id = c.assigned_to
         WHERE c.id = a.contact_id) AS manager_name,
       (SELECT to_char(c.pipeline_added_at, 'YYYY-MM')
          FROM call_bot.contacts c
         WHERE c.id = a.contact_id
           AND c.pipeline_added_at IS NOT NULL) AS owned_since,
       EXISTS (
           SELECT 1 FROM call_bot.candidate_events e
           WHERE e.event_type = 'identity_refuted'
             AND (
               (e.contact_id = $4
                AND (e.payload->>'other_contact_id')::bigint = a.contact_id)
               OR (e.contact_id = a.contact_id
                   AND (e.payload->>'other_contact_id')::bigint = $4)
             )
       ) AS refuted,
       EXISTS (
           SELECT 1 FROM call_bot.candidate_events pe
           WHERE pe.event_type = 'identity_check_pending'
             AND (
               (pe.contact_id = $4
                AND (pe.payload->>'other_contact_id')::bigint = a.contact_id)
               OR (pe.contact_id = a.contact_id
                   AND (pe.payload->>'other_contact_id')::bigint = $4)
             )
             AND pe.id > COALESCE((
               SELECT max(re.id) FROM call_bot.candidate_events re
               WHERE re.event_type IN ('contact_link_suspected', 'identity_refuted')
                 AND (
                   (re.contact_id = $4
                    AND (re.payload->>'other_contact_id')::bigint = a.contact_id)
                   OR (re.contact_id = a.contact_id
                       AND (re.payload->>'other_contact_id')::bigint = $4)
                 )
             ), 0)
       ) AS pending
FROM agg a
ORDER BY a.in_trash, a.contact_id
LIMIT $5
"""


@dataclass(frozen=True, slots=True)
class IdentityCandidate:
    contact_id: int
    name: str | None
    dob: date | None
    in_trash: bool  # a trash hit carries the girl's ORIGINAL contact id, no DOB
    matched_on: tuple[MatchKey, ...]  # SQL emits exactly these three literals
    # 1d §D-4.12 confrontation data — everything screen B shows in ONE search:
    phones: tuple[str, ...] = ()  # ALL her numbers
    matched_phone: str | None = None  # the one that hit (brain bolds it)
    passport_file_id: str | None = None  # latest passport photo (whitelist)
    manager_name: str | None = None  # owning manager pseudonym
    owned_since: str | None = None  # pipeline month, "2026-05"
    # fix-3 §4.3: an unanswered «та же девушка?» — the brain reminds, never
    # re-confronts.
    pending: bool = False


def open_identity_pairs(events: Sequence[CandidateEvent]) -> tuple[int, ...]:
    """Which other-card ids still have an UNANSWERED «та же девушка?» question.

    The events-side twin of the `pending` column in `_SEARCH_SQL` above, and it
    lives in this file ON PURPOSE: the two must agree, and a reader who changes
    one has to see the other (C19 (b) — «ONE source of truth, not two»; the
    agreement is asserted by a test that drives both over the same rows).

    The rule, identical in both: an `identity_check_pending` for the pair whose
    id is GREATER than every `contact_link_suspected` / `identity_refuted` for
    that same pair. Only THIS girl's rows are visible here (the SQL also sees the
    mirror direction, which is why it stays the authority for the search itself);
    for the producer's STATE that is exactly right — it asks what SHE still owes
    an answer about.

    A pair that was EVER refuted is never open, whatever came after: §D-4.12's
    «a REFUTED pair is never re-asked» is enforced by the `refuted` column above,
    which drops the candidate from the search entirely — so a later stray pending
    row could never produce a message for her to press. Reporting it as open
    would ask her about a question that no longer exists on her screen. This
    clause is NOT decoration: without it the two predicates disagreed on the
    re-asked and answer-then-ask orderings, and the agreement test in
    `tests/apps/potential/services/test_identity_search.py` is what found it.

    Ordered oldest-question-first so the brain names the cards in the order they
    were asked."""
    latest_pending: dict[int, int] = {}
    latest_answer: dict[int, int] = {}
    ever_refuted: set[int] = set()
    for ev in events:
        other = ev.payload.get("other_contact_id")
        if not isinstance(other, int):
            continue
        if ev.event_type == EventType.IDENTITY_CHECK_PENDING:
            latest_pending[other] = max(latest_pending.get(other, 0), ev.id)
        elif ev.event_type in (
            EventType.CONTACT_LINK_SUSPECTED,
            EventType.IDENTITY_REFUTED,
        ):
            latest_answer[other] = max(latest_answer.get(other, 0), ev.id)
            if ev.event_type == EventType.IDENTITY_REFUTED:
                ever_refuted.add(other)
    return tuple(
        other
        for other, asked in sorted(latest_pending.items(), key=lambda kv: kv[1])
        if other not in ever_refuted and asked > latest_answer.get(other, 0)
    )


class IdentitySearchService:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def search(
        self,
        *,
        passport_no: str,
        dob: date | None,
        phones: Sequence[str],
        exclude_contact_id: int,
    ) -> list[IdentityCandidate]:
        # fix-3 §4.2: CODE supplies the girl's own numbers — normalize + dedupe
        # preserving order; the phone arm keys on ANY of them.
        normalized = [
            n for n in dict.fromkeys(normalize_phone(p) for p in phones if p) if n
        ]
        rows = await self._pool.fetch(
            _SEARCH_SQL, passport_no, dob, normalized, exclude_contact_id, _LIMIT
        )
        suppressed_refuted = sum(1 for r in rows if r["refuted"])
        candidates = [
            IdentityCandidate(
                contact_id=r["contact_id"],
                name=r["name"],
                dob=r["dob"],
                in_trash=r["in_trash"],
                matched_on=tuple(k for k in KEY_ORDER if k in r["matched_keys"]),
                phones=tuple(r["phones"] or ()),
                matched_phone=r["matched_phone"],
                passport_file_id=r["passport_file_id"],
                manager_name=r["manager_name"],
                owned_since=r["owned_since"],
                pending=r["pending"],
            )
            for r in rows
            # §D-4.12: a REFUTED pair is never re-asked.
            if not r["refuted"]
        ]
        # queue №5 (owner 2026-08-05, «чтобы показывал всех — и потолок 10»):
        # the §D-4.12 LADDER is dead. It dropped phone-only rows in code whenever
        # a passport-№ hit was present, so a manager never saw a girl the search
        # had actually found and could not judge for herself. Everything found is
        # returned now; the cap is what keeps the message finite. The refuted-pair
        # suppression above and the `pending` flag are untouched.
        logger.info(
            "identity_search_completed",
            passport_no=passport_no,
            dob=str(dob) if dob else None,
            phones=normalized,
            exclude_contact_id=exclude_contact_id,
            found=len(candidates),
            suppressed_refuted=suppressed_refuted,
            truncated=len(rows) == _LIMIT,
        )
        return candidates
