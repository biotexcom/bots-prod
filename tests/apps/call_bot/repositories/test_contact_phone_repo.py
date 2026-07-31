"""Integration tests for ContactPhoneRepository against local Postgres."""

import asyncpg
import pytest
import pytest_asyncio

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]

from apps.call_bot.models.contact_phone import ContactPhone  # noqa: E402
from apps.call_bot.repositories.contact_phone_repo import (  # noqa: E402
    ContactPhoneRepository,
)
from apps.call_bot.repositories.protocols import (  # noqa: E402
    ContactPhoneReader,
    ContactPhoneWriter,
    LiveCardByDigitsReader,
    PhoneGuardGateway,
    PhoneRow,
)
from tests.conftest import create_test_contact_pg  # noqa: E402


@pytest_asyncio.fixture
async def phone_repo(test_pool: asyncpg.Pool) -> ContactPhoneRepository:
    return ContactPhoneRepository(test_pool)


def _phone_row(phone: str, *, is_primary: bool) -> PhoneRow:
    return PhoneRow(
        phone=phone,
        country_code="UZ",
        is_primary=is_primary,
        has_telegram=False,
        telegram_username=None,
        has_whatsapp=False,
    )


class TestProtocols:
    def test_implements_reader(self, phone_repo: ContactPhoneRepository) -> None:
        assert isinstance(phone_repo, ContactPhoneReader)

    def test_implements_writer(self, phone_repo: ContactPhoneRepository) -> None:
        assert isinstance(phone_repo, ContactPhoneWriter)

    def test_implements_live_card_reader(
        self, phone_repo: ContactPhoneRepository
    ) -> None:
        assert isinstance(phone_repo, LiveCardByDigitsReader)

    def test_implements_phone_guard_gateway(
        self, phone_repo: ContactPhoneRepository
    ) -> None:
        assert isinstance(phone_repo, PhoneGuardGateway)


class TestGetByContactId:
    async def test_returns_empty(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        result = await phone_repo.get_by_contact_id(contact.id)
        assert result == []

    async def test_returns_phones(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        await test_pool.execute(
            """INSERT INTO call_bot.contact_phones (contact_id, phone, is_primary)
               VALUES ($1, $2, true), ($1, $3, false)""",
            contact.id,
            "+998900001111",
            "+998900002222",
        )
        result = await phone_repo.get_by_contact_id(contact.id)
        assert len(result) == 2
        assert all(isinstance(p, ContactPhone) for p in result)
        assert result[0].is_primary is True


class TestReplacePhones:
    async def test_replaces_and_returns(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        phones: list[PhoneRow] = [
            _phone_row("+998900001111", is_primary=True),
            _phone_row("+998900002222", is_primary=False),
        ]
        result = await phone_repo.replace_phones(contact.id, phones)
        assert len(result) == 2
        assert result[0].phone == "+998900001111"


async def _add_phone(pool: asyncpg.Pool, contact_id: int, phone: str) -> None:
    await pool.execute(
        "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1, $2)",
        contact_id,
        phone,
    )


class TestFindLiveCardsByDigits:
    """The lookup the manual-add flow was missing — digit-keyed, no manager JOIN."""

    async def test_finds_a_plus_prefixed_row_by_its_bare_digits(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        await _add_phone(test_pool, contact.id, "+998900001111")

        found = await phone_repo.find_live_cards_by_digits(["998900001111"])

        assert [c.contact_id for c in found] == [contact.id]
        assert found[0].digits_key == "998900001111"

    async def test_returns_an_ownerless_card_with_no_pseudonym(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        # 2850 of 7339 production cards are ownerless — the old INNER JOIN on
        # managers made every one of them invisible and the screen said «free».
        contact = await create_test_contact_pg(test_pool)
        await test_pool.execute(
            "UPDATE call_bot.contacts SET assigned_to = NULL WHERE id = $1",
            contact.id,
        )
        await _add_phone(test_pool, contact.id, "998900002222")

        found = await phone_repo.find_live_cards_by_digits(["998900002222"])

        assert len(found) == 1
        assert found[0].assigned_to is None
        assert found[0].pseudonym is None

    async def test_resolves_two_digit_keys_in_one_call(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        first = await create_test_contact_pg(test_pool)
        second = await create_test_contact_pg(test_pool)
        await _add_phone(test_pool, first.id, "998900003333")
        await _add_phone(test_pool, second.id, "998900004444")

        found = await phone_repo.find_live_cards_by_digits(
            ["998900003333", "998900004444"]
        )

        assert {c.contact_id for c in found} == {first.id, second.id}

    async def test_a_trashed_number_is_not_a_live_card(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        await _add_phone(test_pool, contact.id, "+998900005555")
        await test_pool.execute(
            "SELECT call_bot.move_to_trash($1, $2, $3)", contact.id, "rejected", None
        )

        assert await phone_repo.find_live_cards_by_digits(["998900005555"]) == []

        async with test_pool.acquire() as conn:
            trashed = await phone_repo.find_trashed_by_digits_on_conn(
                conn, ["998900005555"]
            )
        assert trashed == contact.id

    async def test_empty_input_issues_no_query(
        self, phone_repo: ContactPhoneRepository
    ) -> None:
        assert await phone_repo.find_live_cards_by_digits([]) == []
