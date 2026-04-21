"""Tests for provider auto-discovery and REQUEST scope providers."""

from dishka import make_async_container

from call_bot.providers import get_all_providers
from call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from call_bot.repositories.contact_repo import ContactRepository
from call_bot.repositories.manager_repo import ManagerRepository
from call_bot.repositories.protocols import (
    ContactBatchReader,
    ContactBulkWriter,
    ContactByIdReader,
    ContactDispositionWriter,
    ContactPhoneChecker,
)
from call_bot.services.batch_service import BatchService
from call_bot.services.disposition_service import DispositionService
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import BatchFetcher, CsvImporter, DispositionApplier
from libs.providers import get_libs_providers
from libs.repositories.protocols import (
    ManagerAuthChecker,
    ManagerListReader,
    ManagerRoleReader,
)


class TestGetAllProviders:
    def test_returns_list(self) -> None:
        providers = get_all_providers()
        assert isinstance(providers, list)
        assert len(providers) >= 10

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
        from call_bot.providers.call_service import CallServiceProvider
        from call_bot.providers.call_state import CallStateProvider
        from call_bot.providers.call_topic_service import CallTopicServiceProvider
        from call_bot.providers.contact import ContactProvider
        from call_bot.providers.contact_form import ContactFormProvider
        from call_bot.providers.contact_phone import ContactPhoneProvider
        from call_bot.providers.disposition import DispositionProvider
        from call_bot.providers.import_ import ImportProvider
        from call_bot.providers.manager import ManagerProvider
        from call_bot.providers.ocr import OcrProvider
        from call_bot.providers.storage import StorageProvider
        from call_bot.providers.trainee_card import TraineeCardProvider
        from call_bot.providers.trainee_session import TraineeSessionProvider
        from call_bot.providers.unitalk import UnitalkProvider

        providers = get_all_providers()
        types = {type(p) for p in providers}
        assert types == {
            ContactProvider,
            ContactFormProvider,
            ContactPhoneProvider,
            BatchProvider,
            CallServiceProvider,
            CallStateProvider,
            CallTopicServiceProvider,
            DispositionProvider,
            ImportProvider,
            ManagerProvider,
            OcrProvider,
            StorageProvider,
            TraineeCardProvider,
            TraineeSessionProvider,
            UnitalkProvider,
        }


class TestProviderResolution:
    """Tests that use both libs + call_bot providers for full DI graph."""

    async def test_provides_contact_repository(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            repo = await request.get(ContactRepository)
            assert isinstance(repo, ContactRepository)
        await container.close()

    async def test_provides_contact_batch_reader_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            reader = await request.get(ContactBatchReader)
            assert isinstance(reader, ContactRepository)
        await container.close()

    async def test_provides_contact_phone_checker_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            checker = await request.get(ContactPhoneChecker)
            assert isinstance(checker, ContactPhoneRepository)
        await container.close()

    async def test_provides_contact_by_id_reader_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            reader = await request.get(ContactByIdReader)
            assert isinstance(reader, ContactRepository)
        await container.close()

    async def test_provides_contact_bulk_writer_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            writer = await request.get(ContactBulkWriter)
            assert isinstance(writer, ContactRepository)
        await container.close()

    async def test_provides_batch_service(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            service = await request.get(BatchService)
            assert isinstance(service, BatchService)
        await container.close()

    async def test_provides_import_service(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            service = await request.get(ImportService)
            assert isinstance(service, ImportService)
        await container.close()

    async def test_provides_batch_fetcher_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            fetcher = await request.get(BatchFetcher)
            assert isinstance(fetcher, BatchService)
        await container.close()

    async def test_provides_csv_importer_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            importer = await request.get(CsvImporter)
            assert isinstance(importer, ImportService)
        await container.close()

    async def test_provides_manager_repository(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            repo = await request.get(ManagerRepository)
            assert isinstance(repo, ManagerRepository)
        await container.close()

    async def test_provides_manager_auth_checker_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            checker = await request.get(ManagerAuthChecker)
            assert isinstance(checker, ManagerRepository)
        await container.close()

    async def test_provides_manager_role_reader_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            reader = await request.get(ManagerRoleReader)
            assert isinstance(reader, ManagerRepository)
        await container.close()

    async def test_provides_manager_list_reader_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            reader = await request.get(ManagerListReader)
            assert isinstance(reader, ManagerRepository)
        await container.close()

    async def test_provides_contact_disposition_writer_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            writer = await request.get(ContactDispositionWriter)
            assert isinstance(writer, ContactRepository)
        await container.close()

    async def test_provides_disposition_service(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            service = await request.get(DispositionService)
            assert isinstance(service, DispositionService)
        await container.close()

    async def test_provides_disposition_applier_protocol(self) -> None:
        container = make_async_container(*get_libs_providers(), *get_all_providers())
        async with container() as request:
            applier = await request.get(DispositionApplier)
            assert isinstance(applier, DispositionService)
        await container.close()
