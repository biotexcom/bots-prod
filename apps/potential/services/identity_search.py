"""IdentitySearchService — "same person?" discovery for the producer's
passport ladder (1c §4.5/§4.8, foundation §9).

ONE `$`-parameterized round-trip (no N+1): UNION arms over exact passport №,
exact DOB and the normalized phone (live + trash), aggregated per contact with
the matched keys. Read-only — linking is a separate append-only event
(`CONTACT_LINK_SUSPECTED`, written by `link_by_passport`)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

import asyncpg
import structlog

from libs.core.phone import normalize_phone

logger = structlog.get_logger(__name__)

type MatchKey = Literal["passport_no", "dob", "phone"]

# Canonical priority order for matched_on (strongest evidence first).
_KEY_ORDER: tuple[MatchKey, ...] = ("passport_no", "dob", "phone")

# More than 20 identity hits is data corruption, not a real case — the cap is
# logged so a truncated result never reads as "covered everything".
_LIMIT = 20

_SEARCH_SQL = """
WITH matches AS (
    SELECT c.id AS contact_id, c.name, c.date_of_birth AS dob,
           false AS in_trash, 'passport_no'::text AS matched_key
    FROM call_bot.contact_passports p
    JOIN call_bot.contacts c ON c.id = p.contact_id
    WHERE p.passport_no = $1 AND c.id <> $4
  UNION ALL
    SELECT c.id, c.name, c.date_of_birth, false, 'dob'
    FROM call_bot.contacts c
    WHERE $2::date IS NOT NULL AND c.date_of_birth = $2 AND c.id <> $4
  UNION ALL
    SELECT c.id, c.name, c.date_of_birth, false, 'phone'
    FROM call_bot.contact_phones ph
    JOIN call_bot.contacts c ON c.id = ph.contact_id
    WHERE $3::text IS NOT NULL AND ph.phone = $3 AND c.id <> $4
  UNION ALL
    SELECT t.id, t.name, NULL::date, true, 'phone'
    FROM call_bot.contact_phones_trash pht
    JOIN call_bot.contacts_trash t ON t.trash_id = pht.contact_trash_id
    WHERE $3::text IS NOT NULL AND pht.phone = $3 AND t.id <> $4
)
SELECT contact_id, in_trash,
       max(name) AS name, max(dob) AS dob,
       array_agg(DISTINCT matched_key) AS matched_keys
FROM matches
GROUP BY contact_id, in_trash
ORDER BY in_trash, contact_id
LIMIT $5
"""


@dataclass(frozen=True, slots=True)
class IdentityCandidate:
    contact_id: int
    name: str | None
    dob: date | None
    in_trash: bool  # a trash hit carries the girl's ORIGINAL contact id, no DOB
    matched_on: tuple[MatchKey, ...]  # SQL emits exactly these three literals


class IdentitySearchService:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def search(
        self,
        *,
        passport_no: str,
        dob: date | None,
        phone: str | None,
        exclude_contact_id: int,
    ) -> list[IdentityCandidate]:
        normalized = normalize_phone(phone) if phone else None
        rows = await self._pool.fetch(
            _SEARCH_SQL, passport_no, dob, normalized, exclude_contact_id, _LIMIT
        )
        candidates = [
            IdentityCandidate(
                contact_id=r["contact_id"],
                name=r["name"],
                dob=r["dob"],
                in_trash=r["in_trash"],
                matched_on=tuple(
                    k for k in _KEY_ORDER if k in r["matched_keys"]
                ),
            )
            for r in rows
        ]
        logger.info(
            "identity_search_completed",
            passport_no=passport_no,
            dob=str(dob) if dob else None,
            phone=normalized,
            exclude_contact_id=exclude_contact_id,
            found=len(candidates),
            truncated=len(candidates) == _LIMIT,
        )
        return candidates
