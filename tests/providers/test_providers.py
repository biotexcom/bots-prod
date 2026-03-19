"""Tests for provider auto-discovery and REQUEST scope providers."""

import pytest
from dishka import make_async_container

from call_bot.providers import get_all_providers
from call_bot.repositories.contact_repo import ContactRepository
from call_bot.repositories.protocols import (
    ContactBatchReader,
    ContactBulkWriter,
    ContactByIdReader,
    ContactPhoneChecker,
)
from call_bot.services.batch_service import BatchService
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import BatchFetcher, CsvImporter, WebhookResultConsumer
from call_bot.services.webhook_result_store import WebhookResultStore
from libs.providers import get_libs_providers
from libs.repositories.manager_repo import ManagerRepository
from libs.repositories.protocols import (
    ManagerAuthChecker,
    ManagerListReader,
    ManagerRoleReader,
)


class TestGetAllProviders:
    def test_returns_list(self) -> None:
        providers = get_all_providers()
        assert isinstance(providers, list)
        assert len(providers) >= 7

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
        from call_bot.providers.call_poller import CallPollerProvider
        from call_bot.providers.contact import ContactProvider
        from call_bot.providers.dev_load import DevLoadProvider
        from call_bot.providers.import_ import ImportProvider
        from call_bot.providers.ocr import OcrProvider
        from call_bot.providers.storage import StorageProvider
        from call_bot.providers.unitalk import UnitalkProvider
        from call_bot.providers.webhook import WebhookProvider

        providers = get_all_providers()
        types = {type(p) for p in providers}
        assert types == {
            ContactProvider,
            BatchProvider,
            CallPollerProvider,
            DevLoadProvider,
            ImportProvider,
            OcrProvider,
            StorageProvider,
            UnitalkProvider,
            WebhookProvider,
        }


class TestProviderResolution:
    """Tests that use both libs + call_bot providers for full DI graph."""

    @pytest.mark.asyncio
    async def test_provides_contact_repository(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            repo = await request.get(ContactRepository)
            assert isinstance(repo, ContactRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_contact_batch_reader_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            reader = await request.get(ContactBatchReader)
            assert isinstance(reader, ContactRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_contact_phone_checker_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            checker = await request.get(ContactPhoneChecker)
            assert isinstance(checker, ContactRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_contact_by_id_reader_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            reader = await request.get(ContactByIdReader)
            assert isinstance(reader, ContactRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_contact_bulk_writer_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            writer = await request.get(ContactBulkWriter)
            assert isinstance(writer, ContactRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_batch_service(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            service = await request.get(BatchService)
            assert isinstance(service, BatchService)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_import_service(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            service = await request.get(ImportService)
            assert isinstance(service, ImportService)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_batch_fetcher_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            fetcher = await request.get(BatchFetcher)
            assert isinstance(fetcher, BatchService)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_csv_importer_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            importer = await request.get(CsvImporter)
            assert isinstance(importer, ImportService)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_webhook_result_consumer_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            consumer = await request.get(WebhookResultConsumer)
            assert isinstance(consumer, WebhookResultStore)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_manager_repository(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            repo = await request.get(ManagerRepository)
            assert isinstance(repo, ManagerRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_manager_auth_checker_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            checker = await request.get(ManagerAuthChecker)
            assert isinstance(checker, ManagerRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_manager_role_reader_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            reader = await request.get(ManagerRoleReader)
            assert isinstance(reader, ManagerRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_manager_list_reader_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            reader = await request.get(ManagerListReader)
            assert isinstance(reader, ManagerRepository)
        await container.close()
