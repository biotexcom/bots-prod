"""Contact form service — business logic for webapp form endpoints."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, NamedTuple

import structlog

from apps.call_bot.errors import AccessDeniedError, PhoneValidationError
from apps.call_bot.features.trainee.gate_recompute import fire_and_forget_recompute
from apps.call_bot.models.enums import Disposition
from apps.call_bot.models.form_data import FormData, PhoneData
from apps.call_bot.repositories.protocols import (
    ContactByIdReader,
    ContactFieldUpdater,
    ContactPhoneReader,
    ContactPhoneWriter,
    PhoneRow,
)
from apps.call_bot.repositories.protocols import (
    ContactCreator as RepoContactCreator,
)
from libs.core.phone import (
    ParsedPhone,
    PhoneFormError,
    parse_phone_for_form,
    parse_uz_phone,
)

if TYPE_CHECKING:
    import asyncpg

    from apps.call_bot.models.contact import Contact
    from apps.call_bot.models.contact_phone import ContactPhone
    from apps.call_bot.models.enums import BloodType, City
    from apps.call_bot.services.protocols import PipelineRecorder
    from libs.repositories.protocols import ObzvonGateReader

logger = structlog.get_logger(__name__)

# LOCKED §7/§20: ten numbers per card is the ceiling and nothing fails at it.
# Mirrored by the DB trigger (migration 024), both request schemas and the
# webapp's phone-manager — a change here is a change in all four.
MAX_PHONES: Final = 10


@dataclass(frozen=True, slots=True)
class PhoneUpdate:
    """Validated phone data for writing. No API schema dependency."""

    phone: str
    country_code: str
    is_primary: bool
    has_telegram: bool
    telegram_username: str | None
    has_whatsapp: bool


class NormalizedPhones(NamedTuple):
    """Result of normalize_phones: the corrected phone list + dialability flag.

    A NamedTuple so the two outputs are self-documenting (`.phones` /
    `.has_uz_phone`) while existing `phones, has_uz = normalize_phones(...)`
    tuple-unpacking call sites keep working.
    """

    phones: list[PhoneUpdate]
    has_uz_phone: bool


class ContactFormService:
    """Webapp form: read + update contact fields and phones."""

    __slots__ = (
        "_contact_creator",
        "_contact_reader",
        "_field_updater",
        "_gate",
        "_phone_reader",
        "_phone_writer",
        "_pipeline_entry",
        "_pool",
    )

    def __init__(
        self,
        *,
        contact_reader: ContactByIdReader,
        field_updater: ContactFieldUpdater,
        phone_reader: ContactPhoneReader,
        phone_writer: ContactPhoneWriter,
        pool: asyncpg.Pool,
        pipeline_entry: PipelineRecorder,
        gate: ObzvonGateReader,
        contact_creator: RepoContactCreator | None = None,
    ) -> None:
        self._contact_reader = contact_reader
        self._field_updater = field_updater
        self._phone_reader = phone_reader
        self._phone_writer = phone_writer
        self._pool = pool
        self._pipeline_entry = pipeline_entry
        self._gate = gate
        self._contact_creator = contact_creator

    async def get_form(self, contact_id: int, *, telegram_id: int) -> FormData:
        """Load contact + phones for the form. Checks access."""
        contact = await self._contact_reader.get_by_id(contact_id)
        if contact.assigned_to != telegram_id:
            raise AccessDeniedError(contact_id=contact_id)

        phones = await self._phone_reader.get_by_contact_id(contact_id)
        return _build_form_data(contact, phones)

    async def get_page_data(self, contact_id: int) -> FormData:
        """Load contact + phones for page embedding. No access check."""
        contact = await self._contact_reader.get_by_id(contact_id)
        phones = await self._phone_reader.get_by_contact_id(contact_id)
        return _build_form_data(contact, phones)

    async def update_form(  # noqa: PLR0913
        self,
        contact_id: int,
        *,
        telegram_id: int,
        name: str | None,
        city: City | None,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        cesarean_count: int | None,
        blood_type: BloodType | None,
        phones: list[PhoneUpdate],
    ) -> None:
        """Validate and save form fields + phones. Checks access."""
        contact = await self._contact_reader.get_by_id(contact_id)
        if contact.assigned_to != telegram_id:
            raise AccessDeniedError(contact_id=contact_id)

        # Validate + enforce ⭐-on-Uzbek + compute dialability
        corrected_phones, has_uz_phone = normalize_phones(phones)

        # Build field dict — always full replace (all 8 fields + dialability)
        fields: dict[str, object] = {
            "name": name.title() if name else name,
            "city": city.value if city else None,
            "age": age,
            "height": height,
            "weight": weight,
            "children_count": children_count,
            "cesarean_count": cesarean_count,
            "blood_type": blood_type.value if blood_type else None,
            "has_uz_phone": has_uz_phone,
        }

        await self._field_updater.update_fields(contact_id, fields)
        logger.info("form_fields_updated", contact_id=contact_id)

        # Replace phones atomically
        phone_dicts = [_phone_to_dict(p) for p in corrected_phones]
        await self._phone_writer.replace_phones(contact_id, phone_dicts)
        logger.info(
            "form_phones_replaced", contact_id=contact_id, count=len(corrected_phones)
        )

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
    ) -> int:
        """Create a manually-added candidate atomically: contact + phones +
        pipeline event + marker. Lands in «Потенциальные» as 🆕 or not at all."""
        if self._contact_creator is None:
            msg = "ContactCreator dependency not provided"
            raise RuntimeError(msg)
        # fail fast, before the transaction; also fixes ⭐ + computes dialability
        corrected_phones, has_uz_phone = normalize_phones(phones)

        phone_dicts = [_phone_to_dict(p) for p in corrected_phones]

        async with self._pool.acquire() as conn, conn.transaction():
            contact_id = await self._contact_creator.create_contact_on_conn(
                conn,
                name=name.title() if name else name,
                telegram_id=telegram_id,
                city=city.value if city else None,
                age=age,
                height=height,
                weight=weight,
                children_count=children_count,
                cesarean_count=cesarean_count,
                blood_type=blood_type.value if blood_type else None,
                has_uz_phone=has_uz_phone,
            )
            await self._phone_writer.replace_phones_on_conn(
                conn, contact_id, phone_dicts
            )
            await self._pipeline_entry.record_on_conn(
                conn,
                contact_id=contact_id,
                disposition=Disposition.MANUALLY_ADDED.value,
                telegram_id=telegram_id,
                source="webapp",
            )

        # POST-COMMIT: a manually-added girl enters the roster → re-lock her owner
        # (edge m). Fire-and-forget; the recompute reads the committed roster.
        fire_and_forget_recompute(self._gate, telegram_id)
        logger.info(
            "contact_created_via_form", contact_id=contact_id, count=len(phones)
        )
        return contact_id


def normalize_phones(phones: list[PhoneUpdate]) -> NormalizedPhones:
    """Validate phones, enforce the ⭐-on-Uzbek invariant, compute has_uz_phone.

    Per-number parsing AND the 7-country whitelist (the UNSUPPORTED_COUNTRY
    decision) live in libs.core.phone.parse_phone_for_form; this service owns
    only the cross-phone business rules — ⭐-on-Uzbek placement and the
    has_uz_phone aggregation. Returns NormalizedPhones(phones, has_uz_phone).
    Raises PhoneValidationError with a code the webapp maps to a bilingual
    message: too_many_phones / exactly_one_primary / invalid_phone /
    unsupported_country. Each rejection logs `form_phones_rejected` at INFO so
    the form path is reconstructable by reason, like the bot's phone_rejected_*.
    """
    if len(phones) > MAX_PHONES:
        logger.info("form_phones_rejected", reason="too_many_phones", count=len(phones))
        raise PhoneValidationError("too_many_phones")
    if sum(1 for p in phones if p.is_primary) != 1:
        logger.info("form_phones_rejected", reason="exactly_one_primary")
        raise PhoneValidationError("exactly_one_primary")

    parsed: list[ParsedPhone] = []
    for p in phones:
        result = parse_phone_for_form(p.phone)
        if result is PhoneFormError.UNSUPPORTED_COUNTRY:
            logger.info("form_phones_rejected", reason="unsupported_country")
            raise PhoneValidationError("unsupported_country")
        if result is PhoneFormError.INVALID:
            logger.info("form_phones_rejected", reason="invalid_phone")
            raise PhoneValidationError("invalid_phone")
        parsed.append(result)

    # Dialability is "any dialable UZ number" (mobile OR city/regional landline) —
    # parse_uz_phone keys on country_code 998 only, the SAME definition ad-intake
    # (has_uz_number) uses. One shared definition means a UZ landline-only contact
    # is queued and dialable, never blocked by a false "not Uzbek" popup.
    uz_indices = [i for i, r in enumerate(parsed) if parse_uz_phone(r.e164) is not None]
    has_uz = bool(uz_indices)
    star_moved = False
    if has_uz:
        current = next(i for i, p in enumerate(phones) if p.is_primary)
        if current not in uz_indices:
            target = uz_indices[0]
            phones = [
                replace(p, is_primary=(i == target)) for i, p in enumerate(phones)
            ]
            star_moved = True

    logger.info(
        "phones_normalized",
        count=len(phones),
        has_uz_phone=has_uz,
        star_moved_to_uz=star_moved,
    )
    return NormalizedPhones(phones, has_uz)


def _build_form_data(contact: Contact, phones: list[ContactPhone]) -> FormData:
    """Map a Contact + its phones to the form DTO (shared by both readers)."""
    return FormData(
        name=contact.name,
        city=contact.city.value if contact.city else None,
        age=contact.age,
        height=contact.height,
        weight=contact.weight,
        children_count=contact.children_count,
        cesarean_count=contact.cesarean_count,
        blood_type=contact.blood_type.value if contact.blood_type else None,
        phones=[_phone_to_data(p) for p in phones],
    )


def _phone_to_data(phone: ContactPhone) -> PhoneData:
    return PhoneData(
        id=phone.id,
        phone=phone.phone,
        country_code=phone.country_code,
        is_primary=phone.is_primary,
        has_telegram=phone.has_telegram,
        telegram_username=phone.telegram_username,
        has_whatsapp=phone.has_whatsapp,
    )


def _phone_to_dict(phone: PhoneUpdate) -> PhoneRow:
    """Flatten a validated PhoneUpdate to the RPC's jsonb row shape.

    Single source for the phone-row keys, shared by update_form and
    create_contact so the key list lives in one place.
    """
    return {
        "phone": phone.phone,
        "country_code": phone.country_code,
        "is_primary": phone.is_primary,
        "has_telegram": phone.has_telegram,
        "telegram_username": phone.telegram_username,
        "has_whatsapp": phone.has_whatsapp,
    }
