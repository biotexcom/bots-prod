"""The manual-add use case: adopt an existing card, or insert a new one.

THE GUARD LIVES HERE. The post-phone screen is UX — between it and this save a
call can start, another manager can take her, or she can enter the program — so
every refusal branch is re-evaluated inside the transaction, under a per-number
advisory lock and a row lock. That is what makes two concurrent saves of one
number impossible to turn into twins (design §4.7).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import structlog
from redis.exceptions import RedisError

from apps.call_bot.errors import ManualAddRefusalCode, ManualAddRefused
from apps.call_bot.features.trainee.gate_recompute import fire_and_forget_recompute
from apps.call_bot.models.enums import Disposition
from apps.call_bot.services.adopt import merge_phones, merged_fields
from apps.call_bot.services.contact_form_service import (
    MAX_PHONES,
    _phone_to_dict,
    normalize_phones,
)
from apps.call_bot.services.take_replace_service import fire_and_forget_take_replace
from libs.core.phone import normalize_phone
from libs.repositories.phone_guard import lock_phone_digits

if TYPE_CHECKING:
    import asyncpg

    from apps.call_bot.models.enums import BloodType, City
    from apps.call_bot.models.live_card import LiveCardByDigits
    from apps.call_bot.repositories.protocols import (
        ContactAdopter,
        PhoneGuardGateway,
    )
    from apps.call_bot.repositories.redis_call_state import RedisCallState
    from apps.call_bot.services.contact_form_service import PhoneUpdate
    from apps.call_bot.services.protocols import PipelineRecorder
    from apps.call_bot.services.take_replace_service import TakeReplaceService
    from libs.models.contact import Contact
    from libs.repositories.protocols import ObzvonGateReader

logger = structlog.get_logger(__name__)

_PIPELINE_STATUSES = frozenset({"hot", "warm"})


@dataclass(frozen=True, slots=True)
class ManualAddForm:
    """The eight card fields the Mini App form submits, already normalized.

    A typed object rather than a loose dict: the insert arm passes each field
    to a typed repository call, and an untyped mapping there costs a cast per
    field and hides a rename.
    """

    name: str
    city: str | None
    age: int | None
    height: int | None
    weight: int | None
    children_count: int | None
    cesarean_count: int | None
    blood_type: str | None

    def as_fields(self) -> dict[str, object]:
        """The column→value mapping the field updater writes."""
        return {
            "name": self.name,
            "city": self.city,
            "age": self.age,
            "height": self.height,
            "weight": self.weight,
            "children_count": self.children_count,
            "cesarean_count": self.cesarean_count,
            "blood_type": self.blood_type,
        }


@dataclass(frozen=True, slots=True)
class CreateOutcome:
    """What the save did — the endpoint returns the id, the service acts on the rest."""

    contact_id: int
    adopted: bool
    previous_holder: int | None


class ManualAddService:
    """«➕ Добавить анкету» — one transaction, adopt-or-insert."""

    __slots__ = (
        "_call_state",
        "_contacts",
        "_gate",
        "_phones",
        "_pipeline_entry",
        "_pool",
        "_take_replace",
    )

    def __init__(
        self,
        *,
        contacts: ContactAdopter,
        phones: PhoneGuardGateway,
        pool: asyncpg.Pool,
        pipeline_entry: PipelineRecorder,
        gate: ObzvonGateReader,
        call_state: RedisCallState,
        take_replace: TakeReplaceService,
    ) -> None:
        self._contacts = contacts
        self._phones = phones
        self._pool = pool
        self._pipeline_entry = pipeline_entry
        self._gate = gate
        self._call_state = call_state
        self._take_replace = take_replace

    async def create_contact(  # noqa: PLR0913
        self,
        *,
        telegram_id: int,
        name: str,
        city: City | None = None,
        age: int | None = None,
        height: int | None = None,
        weight: int | None = None,
        children_count: int | None = None,
        cesarean_count: int | None = None,
        blood_type: BloodType | None = None,
        phones: list[PhoneUpdate],
    ) -> CreateOutcome:
        """Save the form: adopt the card that owns one of these numbers, or INSERT.

        Raises `ManualAddRefused` when the girl must not be touched — the same
        four branches the screen shows, re-decided on committed state.
        """
        logger.info("manual_add_started", telegram_id=telegram_id, count=len(phones))
        # Fail fast, outside the transaction: the cap, the ⭐ and dialability.
        corrected, entered_has_uz = normalize_phones(phones)
        digits = [normalize_phone(p.phone) for p in corrected]

        async with self._pool.acquire() as conn, conn.transaction():
            await lock_phone_digits(conn, digits)
            cards = await self._phones.find_live_cards_by_digits_on_conn(conn, digits)
            outcome = await self._save(
                conn,
                cards=cards,
                telegram_id=telegram_id,
                digits=digits,
                corrected=corrected,
                entered_has_uz=entered_has_uz,
                form=ManualAddForm(
                    name=name.title() if name else name,
                    city=city.value if city else None,
                    age=age,
                    height=height,
                    weight=weight,
                    children_count=children_count,
                    cesarean_count=cesarean_count,
                    blood_type=blood_type.value if blood_type else None,
                ),
            )

        try:
            await self._after_commit(telegram_id, outcome)
        except RedisError:
            # The card IS saved — a Redis hiccup in the post-commit tail must
            # not turn a success into a «save failed» toast. Screens self-heal
            # on the next tap; the topic is paged.
            logger.exception(
                "manual_add_after_commit_failed",
                telegram_id=telegram_id,
                contact_id=outcome.contact_id,
            )
        logger.info(
            "manual_add_completed",
            telegram_id=telegram_id,
            contact_id=outcome.contact_id,
            adopted=outcome.adopted,
        )
        return outcome

    async def _save(
        self,
        conn: asyncpg.Connection,
        *,
        cards: list[LiveCardByDigits],
        telegram_id: int,
        digits: list[str],
        corrected: list[PhoneUpdate],
        entered_has_uz: bool,
        form: ManualAddForm,
    ) -> CreateOutcome:
        ids = {c.contact_id for c in cards}
        if len(ids) > 1:
            # Merging two people would destroy data — a developer decides.
            raise ManualAddRefused(
                ManualAddRefusalCode.TWO_CARDS, contact_ids=tuple(sorted(ids))
            )
        if not ids:
            return await self._insert(
                conn,
                telegram_id=telegram_id,
                digits=digits,
                corrected=corrected,
                has_uz_phone=entered_has_uz,
                form=form,
            )
        return await self._adopt(
            conn,
            card=cards[0],
            telegram_id=telegram_id,
            corrected=corrected,
            form=form,
        )

    async def _insert(
        self,
        conn: asyncpg.Connection,
        *,
        telegram_id: int,
        digits: list[str],
        corrected: list[PhoneUpdate],
        has_uz_phone: bool,
        form: ManualAddForm,
    ) -> CreateOutcome:
        """No live card owns these numbers — a NEW card, trashed twin or not."""
        trashed_id = await self._phones.find_trashed_by_digits_on_conn(conn, digits)
        if trashed_id is not None:
            # LOCKED §10: a trashed row is never restored; the girl gets a new
            # card beside it and her history is still SHOWN on the screen. Same
            # behaviour as ad intake's `ad_lead_trash_resurfaced`.
            logger.info(
                "manual_add_trash_resurfaced",
                telegram_id=telegram_id,
                trashed_contact_id=trashed_id,
            )
        contact_id = await self._contacts.create_contact_on_conn(
            conn,
            name=form.name,
            telegram_id=telegram_id,
            city=form.city,
            age=form.age,
            height=form.height,
            weight=form.weight,
            children_count=form.children_count,
            cesarean_count=form.cesarean_count,
            blood_type=form.blood_type,
            has_uz_phone=has_uz_phone,
        )
        await self._phones.replace_phones_on_conn(
            conn, contact_id, [_phone_to_dict(p) for p in corrected]
        )
        await self._pipeline_entry.record_on_conn(
            conn,
            contact_id=contact_id,
            disposition=Disposition.MANUALLY_ADDED.value,
            telegram_id=telegram_id,
            source="webapp",
        )
        return CreateOutcome(contact_id=contact_id, adopted=False, previous_holder=None)

    async def _adopt(
        self,
        conn: asyncpg.Connection,
        *,
        card: LiveCardByDigits,
        telegram_id: int,
        corrected: list[PhoneUpdate],
        form: ManualAddForm,
    ) -> CreateOutcome:
        """One live card owns a number — update it instead of making a twin."""
        adopter = self._contacts
        existing = await adopter.get_for_update_on_conn(conn, card.contact_id)
        if existing is None:  # trashed between the lookup and the lock
            raise ManualAddRefused(
                ManualAddRefusalCode.TWO_CARDS, contact_ids=(card.contact_id,)
            )
        await self._refuse_if_untouchable(card, existing, telegram_id)

        own_pipeline_card = _is_pipeline_active(existing) and (
            existing.assigned_to == telegram_id
        )
        previous_holder = existing.assigned_to

        merged = merge_phones(
            await self._phones.get_by_contact_id_on_conn(conn, card.contact_id),
            corrected,
            cap=MAX_PHONES,
        )
        if merged.dropped:
            # LOCKED §20: ten is the ceiling and nothing fails at it.
            logger.info(
                "manual_add_phones_trimmed",
                contact_id=card.contact_id,
                dropped=merged.dropped,
            )
        await adopter.update_fields_on_conn(
            conn,
            card.contact_id,
            {
                **merged_fields(form.as_fields(), existing),
                "has_uz_phone": merged.has_uz_phone,
            },
        )
        await self._phones.replace_phones_on_conn(conn, card.contact_id, merged.rows)

        if own_pipeline_card:
            # Her own card, already in his pipeline: fields + phones only. No
            # second entry event — which also makes a double-submit idempotent.
            return CreateOutcome(
                contact_id=card.contact_id, adopted=False, previous_holder=None
            )

        await adopter.mark_adopted_on_conn(conn, card.contact_id, telegram_id)
        await self._pipeline_entry.record_on_conn(
            conn,
            contact_id=card.contact_id,
            disposition=Disposition.MANUALLY_ADDED.value,
            telegram_id=telegram_id,
            source="webapp",
        )
        logger.info(
            "manual_add_adopted",
            telegram_id=telegram_id,
            contact_id=card.contact_id,
            previous_holder=previous_holder,
        )
        return CreateOutcome(
            contact_id=card.contact_id,
            adopted=True,
            previous_holder=previous_holder,
        )

    async def _refuse_if_untouchable(
        self, card: LiveCardByDigits, existing: Contact, telegram_id: int
    ) -> None:
        """Three of the screen's four refusals, re-decided on the LOCKED row.

        OWN_POTENTIAL is deliberately absent — for the adder's own pipeline
        card the save is the idempotent field update below, not a refusal —
        and TWO_CARDS was already decided in `_save`.
        """
        if existing.assigned_to is not None and await self._is_on_a_call(
            existing.assigned_to, card.contact_id
        ):
            raise ManualAddRefused(ManualAddRefusalCode.CALL_IN_PROGRESS)
        if existing.status == "in_program":
            # Without this the save would flip her back to `hot` and silently
            # pull her OUT of the program (owner 2026-07-31).
            raise ManualAddRefused(ManualAddRefusalCode.IN_PROGRAM)
        if _is_pipeline_active(existing) and existing.assigned_to != telegram_id:
            raise ManualAddRefused(ManualAddRefusalCode.TAKEN)

    async def _is_on_a_call(self, holder: int, contact_id: int) -> bool:
        state = await self._call_state.get_state(holder, contact_id)
        return (
            state.started_at is not None
            and state.result is None
            and state.before_call_error is None
        )

    async def _after_commit(self, telegram_id: int, outcome: CreateOutcome) -> None:
        """Post-commit tail: the roster gate, then the silent hand-over."""
        # She entered the roster — re-lock her owner's обзвон exactly like create.
        fire_and_forget_recompute(self._gate, telegram_id)
        holder = outcome.previous_holder
        if holder is None:
            return
        if holder == telegram_id:
            # A self-adopt: strip his own list synchronously so his own
            # re-render cannot race it, then top up in the background.
            await self._take_replace.strip_now(holder, outcome.contact_id)
        fire_and_forget_take_replace(self._take_replace, holder, outcome.contact_id)


def _is_pipeline_active(contact: Contact) -> bool:
    return (
        contact.status in _PIPELINE_STATUSES
        and contact.pipeline_added_at is not None
        and contact.assigned_to is not None
    )
