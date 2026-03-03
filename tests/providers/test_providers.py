"""Tests for provider auto-discovery and REQUEST scope providers."""

import pytest
from dishka import make_async_container

from call_bot.providers import get_all_providers
from call_bot.repositories.contact_repo import ContactRepository
from call_bot.repositories.manager_repo import ManagerRepository
from call_bot.services.batch_service import BatchService
from call_bot.services.call_result_service import CallResultService
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import ContactReader, ContactWriter, ManagerReader


class TestGetAllProviders:
    def test_returns_list(self) -> None:
        providers = get_all_providers()
        assert isinstance(providers, list)
        assert len(providers) >= 6

    def test_all_are_provider_instances(self) -> None:
        from dishka import Provider

        providers = get_all_providers()
        for p in providers:
            assert isinstance(p, Provider)

    def test_returns_fresh_instances(self) -> None:
        first = get_all_providers()
        second = get_all_providers()
        for p1, p2 in zip(first, second, strict=True):
            assert p1 is not p2

    def test_contains_expected_provider_types(self) -> None:
        from call_bot.providers.batch import BatchProvider
        from call_bot.providers.call_result import CallResultProvider
        from call_bot.providers.contact import ContactProvider
        from call_bot.providers.import_ import ImportProvider
        from call_bot.providers.infra import InfraProvider
        from call_bot.providers.manager import ManagerProvider
        from call_bot.providers.unitalk import UnitalkProvider

        providers = get_all_providers()
        types = {type(p) for p in providers}
        assert types == {
            InfraProvider,
            ContactProvider,
            BatchProvider,
            CallResultProvider,
            ImportProvider,
            ManagerProvider,
            UnitalkProvider,
        }


class TestProviderResolution:
    @pytest.mark.asyncio
    async def test_provides_contact_repository(self) -> None:
        container = make_async_container(*get_all_providers())
        async with container() as request:
            repo = await request.get(ContactRepository)
            assert isinstance(repo, ContactRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_contact_reader_protocol(self) -> None:
        container = make_async_container(*get_all_providers())
        async with container() as request:
            reader = await request.get(ContactReader)
            assert isinstance(reader, ContactRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_contact_writer_protocol(self) -> None:
        container = make_async_container(*get_all_providers())
        async with container() as request:
            writer = await request.get(ContactWriter)
            assert isinstance(writer, ContactRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_batch_service(self) -> None:
        container = make_async_container(*get_all_providers())
        async with container() as request:
            service = await request.get(BatchService)
            assert isinstance(service, BatchService)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_call_result_service(self) -> None:
        container = make_async_container(*get_all_providers())
        async with container() as request:
            service = await request.get(CallResultService)
            assert isinstance(service, CallResultService)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_import_service(self) -> None:
        container = make_async_container(*get_all_providers())
        async with container() as request:
            service = await request.get(ImportService)
            assert isinstance(service, ImportService)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_manager_repository(self) -> None:
        container = make_async_container(*get_all_providers())
        async with container() as request:
            repo = await request.get(ManagerRepository)
            assert isinstance(repo, ManagerRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_manager_reader_protocol(self) -> None:
        container = make_async_container(*get_all_providers())
        async with container() as request:
            reader = await request.get(ManagerReader)
            assert isinstance(reader, ManagerRepository)
        await container.close()
