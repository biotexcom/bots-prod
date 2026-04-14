"""Integration tests for ContactRepository against real local Postgres."""

import asyncpg
import pytest

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

from call_bot.errors import ContactNotFoundError  # noqa: E402
from call_bot.models.contact import Contact  # noqa: E402
from call_bot.models.enums import City  # noqa: E402
from call_bot.repositories.contact_repo import ContactRepository  # noqa: E402
from call_bot.repositories.protocols import (  # noqa: E402
    ContactAssignmentFetcher,
    ContactAssignmentReleaser,
    ContactBatchReader,
    ContactBulkWriter,
    ContactByIdReader,
    ContactCallMarker,
    ContactCreator,
)
from tests.conftest import create_test_contact_pg  # noqa: E402

_TRAINEE_TG_ID = 111222333


class TestContactRepositoryProtocols:
    def test_implements_batch_reader(self, repo: ContactRepository) -> None:
        assert isinstance(repo, ContactBatchReader)

    def test_implements_by_id_reader(self, repo: ContactRepository) -> None:
        assert isinstance(repo, ContactByIdReader)

    def test_implements_bulk_writer(self, repo: ContactRepository) -> None:
        assert isinstance(repo, ContactBulkWriter)

    def test_implements_call_marker(self, repo: ContactRepository) -> None:
        assert isinstance(repo, ContactCallMarker)

    def test_implements_assignment_fetcher(self, repo: ContactRepository) -> None:
        assert isinstance(repo, ContactAssignmentFetcher)

    def test_implements_assignment_releaser(self, repo: ContactRepository) -> None:
        assert isinstance(repo, ContactAssignmentReleaser)

    def test_implements_contact_creator(self, repo: ContactRepository) -> None:
        assert isinstance(repo, ContactCreator)


class TestGetById:
    async def test_returns_contact(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        raw = await create_test_contact_pg(test_pool, name="TestGetById")
        contact = await repo.get_by_id(raw.id)
        assert isinstance(contact, Contact)
        assert contact.name == "TestGetById"
        assert contact.id == raw.id

    async def test_not_found_raises(self, repo: ContactRepository) -> None:
        with pytest.raises(ContactNotFoundError) as exc_info:
            await repo.get_by_id(999999)
        assert exc_info.value.contact_id == 999999


class TestBulkInsert:
    async def test_inserts_multiple_rows(
        self,
        repo: ContactRepository,
    ) -> None:
        rows = [
            {"name": "Anna"},
            {"name": "Maria"},
            {"name": "Test"},
        ]
        ids = await repo.bulk_insert(rows)
        assert len(ids) == 3
        assert all(isinstance(i, int) for i in ids)

    async def test_returns_empty_for_empty_list(
        self,
        repo: ContactRepository,
    ) -> None:
        ids = await repo.bulk_insert([])
        assert ids == []

    async def test_inserted_data_is_readable(
        self,
        repo: ContactRepository,
    ) -> None:
        rows = [{"name": "Readable"}]
        ids = await repo.bulk_insert(rows)
        assert len(ids) == 1
        contact = await repo.get_by_id(ids[0])
        assert contact.name == "Readable"


class TestAssignBatch:
    async def test_returns_contacts(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """Insert 3 new contacts, assign 2, verify status=assigned + assigned_to."""
        await create_test_contact_pg(test_pool, name="Contact 1")
        await create_test_contact_pg(test_pool, name="Contact 2")
        await create_test_contact_pg(test_pool, name="Contact 3")

        assigned = await repo.assign_batch(_TRAINEE_TG_ID, count=2)

        assert len(assigned) == 2
        for contact in assigned:
            assert isinstance(contact, Contact)
            assert contact.status == "assigned"
            assert contact.assigned_to == _TRAINEE_TG_ID
            assert contact.assigned_at is not None

    async def test_skips_already_assigned(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """Assign all contacts, try again — get empty list."""
        await create_test_contact_pg(test_pool, name="Skip A")
        await create_test_contact_pg(test_pool, name="Skip B")

        await repo.assign_batch(_TRAINEE_TG_ID, count=10)
        second = await repo.assign_batch(_TRAINEE_TG_ID, count=10)

        assert second == []

    async def test_empty_table(self, repo: ContactRepository) -> None:
        """No contacts in table — returns empty list."""
        result = await repo.assign_batch(_TRAINEE_TG_ID, count=5)
        assert result == []

    async def test_respects_after_id(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """Insert 3 contacts, assign with after_id=first.id — should skip first."""
        c1 = await create_test_contact_pg(test_pool, name="After 1")
        await create_test_contact_pg(test_pool, name="After 2")
        await create_test_contact_pg(test_pool, name="After 3")

        assigned = await repo.assign_batch(_TRAINEE_TG_ID, count=10, after_id=c1.id)

        assert len(assigned) == 2
        assigned_ids = [c.id for c in assigned]
        assert c1.id not in assigned_ids


class TestMarkCalled:
    async def test_marks_contact_as_called(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """Assign a contact, mark called, verify status + last_call_status."""
        await create_test_contact_pg(test_pool, name="Mark 1")
        assigned = await repo.assign_batch(_TRAINEE_TG_ID, count=1)
        contact = assigned[0]

        await repo.mark_called(contact.id, "ANSWER")

        updated = await repo.get_by_id(contact.id)
        assert updated.status == "called"
        assert updated.last_call_status == "ANSWER"


class TestMarkCalledBatch:
    async def test_marks_multiple_contacts(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        await create_test_contact_pg(test_pool, name="Batch Mark 1")
        await create_test_contact_pg(test_pool, name="Batch Mark 2")
        assigned = await repo.assign_batch(_TRAINEE_TG_ID, count=2)

        updates = [
            (assigned[0].id, "ANSWER", 16),
            (assigned[1].id, "NOANSWER", None),
        ]
        await repo.mark_called_batch(updates)

        c1 = await repo.get_by_id(assigned[0].id)
        c2 = await repo.get_by_id(assigned[1].id)
        assert c1.status == "called"
        assert c1.last_call_status == "ANSWER"
        assert c2.status == "called"
        assert c2.last_call_status == "NOANSWER"

    async def test_empty_updates_noop(self, repo: ContactRepository) -> None:
        """Empty list of updates does nothing (no error)."""
        await repo.mark_called_batch([])


class TestGetAssignedIds:
    async def test_returns_assigned_ids(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """Assign 2 contacts, verify IDs match."""
        await create_test_contact_pg(test_pool, name="Assigned 1")
        await create_test_contact_pg(test_pool, name="Assigned 2")
        assigned = await repo.assign_batch(_TRAINEE_TG_ID, count=2)
        expected_ids = sorted(c.id for c in assigned)

        result = await repo.get_assigned_ids(_TRAINEE_TG_ID)

        assert result == expected_ids

    async def test_returns_empty_when_none_assigned(
        self, repo: ContactRepository
    ) -> None:
        result = await repo.get_assigned_ids(_TRAINEE_TG_ID)
        assert result == []


class TestReleaseAssigned:
    async def test_releases_contacts_back_to_new(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """Assign 2 contacts, release, verify back to new."""
        await create_test_contact_pg(test_pool, name="Release 1")
        await create_test_contact_pg(test_pool, name="Release 2")
        assigned = await repo.assign_batch(_TRAINEE_TG_ID, count=2)

        count = await repo.release_assigned(_TRAINEE_TG_ID)

        assert count == 2
        for contact in assigned:
            updated = await repo.get_by_id(contact.id)
            assert updated.status == "new"
            assert updated.assigned_to is None
            assert updated.assigned_at is None

    async def test_release_returns_zero_when_none_assigned(
        self, repo: ContactRepository
    ) -> None:
        count = await repo.release_assigned(_TRAINEE_TG_ID)
        assert count == 0


class TestUpdateFields:
    async def test_updates_name(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        contact = await create_test_contact_pg(test_pool, name="Old Name")
        await repo.update_fields(contact.id, {"name": "New Name"})
        updated = await repo.get_by_id(contact.id)
        assert updated.name == "New Name"

    async def test_updates_multiple_fields(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        contact = await create_test_contact_pg(test_pool, name="Old", age=20)
        await repo.update_fields(
            contact.id,
            {"name": "New", "age": 30, "city": "Ташкент"},
        )
        updated = await repo.get_by_id(contact.id)
        assert updated.name == "New"
        assert updated.age == 30
        assert updated.city == City.TASHKENT

    async def test_clears_nullable_field(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        contact = await create_test_contact_pg(test_pool, age=25)
        await repo.update_fields(contact.id, {"age": None})
        updated = await repo.get_by_id(contact.id)
        assert updated.age is None

    async def test_forbidden_column_raises(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        with pytest.raises(ValueError, match="Forbidden columns"):
            await repo.update_fields(contact.id, {"id": 999})


class TestCreateContact:
    async def test_creates_contact_with_all_fields(
        self,
        repo: ContactRepository,
    ) -> None:
        contact_id = await repo.create_contact(
            name="Тестовая",
            telegram_id=_TRAINEE_TG_ID,
            city="Ташкент",
            age=25,
            height=168,
            weight=55,
            children_count=1,
            cesarean_count=0,
            blood_type="II+",
        )
        assert contact_id > 0
        contact = await repo.get_by_id(contact_id)
        assert contact.name == "Тестовая"
        assert contact.assigned_to == _TRAINEE_TG_ID
        assert contact.status.value == "assigned"
        assert contact.disposition is not None
        assert contact.disposition.value == "manually_added"
        assert contact.disposition_by == _TRAINEE_TG_ID

    async def test_creates_contact_with_minimal_fields(
        self,
        repo: ContactRepository,
    ) -> None:
        contact_id = await repo.create_contact(
            name="Мария",
            telegram_id=_TRAINEE_TG_ID,
        )
        assert contact_id > 0
        contact = await repo.get_by_id(contact_id)
        assert contact.name == "Мария"
        assert contact.assigned_to == _TRAINEE_TG_ID
        assert contact.city is None
        assert contact.age is None
