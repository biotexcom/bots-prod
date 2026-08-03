"""Tests for provider auto-discovery and REQUEST scope providers."""

from datetime import timedelta
from unittest.mock import AsyncMock

from aiogram.fsm.storage.redis import RedisStorage
from dishka import Provider, Scope, make_async_container, provide

from apps.call_bot.providers import get_all_providers
from apps.call_bot.providers.storage import StorageProvider
from apps.call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from apps.call_bot.repositories.contact_repo import ContactRepository
from apps.call_bot.repositories.manager_repo import ManagerRepository
from apps.call_bot.repositories.protocols import (
    ContactBatchReader,
    ContactByIdReader,
    ContactDispositionWriter,
    LiveCardByDigitsReader,
    PhoneGuardGateway,
)
from apps.call_bot.services.batch_service import BatchService
from apps.call_bot.services.disposition_service import DispositionService
from apps.call_bot.services.protocols import BatchFetcher, DispositionApplier
from apps.potential.providers import get_all_providers as get_selection_providers
from apps.qa.providers import get_all_providers as get_qa_providers
from libs.core.config import Settings
from libs.doctor_link import DoctorDispatcher
from libs.providers import get_libs_providers
from libs.repositories.protocols import (
    ManagerAuthChecker,
    ManagerListReader,
    ManagerRoleReader,
)


class _MockDoctorDispatcher(Provider):
    """ф4: the potential graph now includes DoctorDispatchProvider (needs the
    DoctorDispatcher port) + LabSinkProvider (needs the dispatch service) — a
    mocked port keeps this call_bot wiring test off the full doctor/lab graph."""

    @provide(scope=Scope.APP)
    def dispatcher(self) -> DoctorDispatcher:
        return AsyncMock(spec=DoctorDispatcher)


def _all_providers() -> tuple[Provider, ...]:
    """Phase S1b: DispositionProvider + CallTopicServiceProvider now depend on
    potential providers — include them in every container under test.
    """
    return (
        *get_libs_providers(),
        *get_all_providers(),
        *get_selection_providers(),
        *get_qa_providers(),
        _MockDoctorDispatcher(),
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
        from apps.call_bot.providers.add_contact_screen import (
            AddContactScreenProvider,
        )
        from apps.call_bot.providers.batch import BatchProvider
        from apps.call_bot.providers.call_service import CallServiceProvider
        from apps.call_bot.providers.call_state import CallStateProvider
        from apps.call_bot.providers.contact import ContactProvider
        from apps.call_bot.providers.contact_form import ContactFormProvider
        from apps.call_bot.providers.contact_phone import ContactPhoneProvider
        from apps.call_bot.providers.disposition import DispositionProvider
        from apps.call_bot.providers.main_message import MainMessageServiceProvider
        from apps.call_bot.providers.manager import ManagerProvider
        from apps.call_bot.providers.manual_add import ManualAddProvider
        from apps.call_bot.providers.pipeline_entry import PipelineEntryProvider
        from apps.call_bot.providers.storage import StorageProvider
        from apps.call_bot.providers.tab_render_coordinator import (
            TabRenderCoordinatorProvider,
        )
        from apps.call_bot.providers.take_replace import TakeReplaceProvider
        from apps.call_bot.providers.trainee_card import TraineeCardProvider
        from apps.call_bot.providers.trainee_session import TraineeSessionProvider
        from apps.call_bot.providers.unitalk import UnitalkProvider
        from apps.call_bot.providers.webhook_card_renderer import (
            WebhookCardRendererProvider,
        )

        providers = get_all_providers()
        types = {type(p) for p in providers}
        assert types == {
            AddContactScreenProvider,
            ContactProvider,
            ContactFormProvider,
            ContactPhoneProvider,
            BatchProvider,
            CallServiceProvider,
            CallStateProvider,
            DispositionProvider,
            MainMessageServiceProvider,
            ManualAddProvider,
            WebhookCardRendererProvider,
            ManagerProvider,
            PipelineEntryProvider,
            StorageProvider,
            TabRenderCoordinatorProvider,
            TraineeCardProvider,
            TakeReplaceProvider,
            TraineeSessionProvider,
            UnitalkProvider,
        }


class TestProviderResolution:
    """Tests that use both libs + call_bot providers for full DI graph."""

    async def test_provides_contact_repository(self) -> None:
        container = make_async_container(*_all_providers())
        async with container() as request:
            repo = await request.get(ContactRepository)
            assert isinstance(repo, ContactRepository)
        await container.close()

    async def test_provides_contact_batch_reader_protocol(self) -> None:
        container = make_async_container(*_all_providers())
        async with container() as request:
            reader = await request.get(ContactBatchReader)
            assert isinstance(reader, ContactRepository)
        await container.close()

    async def test_provides_add_contact_screen_service(self) -> None:
        from apps.call_bot.services.add_contact_screen import AddContactScreenService

        container = make_async_container(*_all_providers())
        async with container() as request:
            screen = await request.get(AddContactScreenService)
            assert isinstance(screen, AddContactScreenService)
        await container.close()

    async def test_provides_live_card_by_digits_reader_protocol(self) -> None:
        container = make_async_container(*_all_providers())
        async with container() as request:
            reader = await request.get(LiveCardByDigitsReader)
            assert isinstance(reader, ContactPhoneRepository)
        await container.close()

    async def test_provides_phone_guard_gateway_protocol(self) -> None:
        container = make_async_container(*_all_providers())
        async with container() as request:
            gateway = await request.get(PhoneGuardGateway)
            assert isinstance(gateway, ContactPhoneRepository)
        await container.close()

    async def test_provides_contact_by_id_reader_protocol(self) -> None:
        container = make_async_container(*_all_providers())
        async with container() as request:
            reader = await request.get(ContactByIdReader)
            assert isinstance(reader, ContactRepository)
        await container.close()

    async def test_provides_batch_service(self) -> None:
        container = make_async_container(*_all_providers())
        async with container() as request:
            service = await request.get(BatchService)
            assert isinstance(service, BatchService)
        await container.close()

    async def test_provides_batch_fetcher_protocol(self) -> None:
        container = make_async_container(*_all_providers())
        async with container() as request:
            fetcher = await request.get(BatchFetcher)
            assert isinstance(fetcher, BatchService)
        await container.close()

    async def test_provides_manager_repository(self) -> None:
        container = make_async_container(*_all_providers())
        async with container() as request:
            repo = await request.get(ManagerRepository)
            assert isinstance(repo, ManagerRepository)
        await container.close()

    async def test_provides_manager_auth_checker_protocol(self) -> None:
        container = make_async_container(*_all_providers())
        async with container() as request:
            checker = await request.get(ManagerAuthChecker)
            assert isinstance(checker, ManagerRepository)
        await container.close()

    async def test_provides_manager_role_reader_protocol(self) -> None:
        container = make_async_container(*_all_providers())
        async with container() as request:
            reader = await request.get(ManagerRoleReader)
            assert isinstance(reader, ManagerRepository)
        await container.close()

    async def test_provides_manager_list_reader_protocol(self) -> None:
        container = make_async_container(*_all_providers())
        async with container() as request:
            reader = await request.get(ManagerListReader)
            assert isinstance(reader, ManagerRepository)
        await container.close()

    async def test_provides_contact_disposition_writer_protocol(self) -> None:
        container = make_async_container(*_all_providers())
        async with container() as request:
            writer = await request.get(ContactDispositionWriter)
            assert isinstance(writer, ContactRepository)
        await container.close()

    async def test_provides_disposition_service(self) -> None:
        container = make_async_container(*_all_providers())
        async with container() as request:
            service = await request.get(DispositionService)
            assert isinstance(service, DispositionService)
        await container.close()

    async def test_provides_disposition_applier_protocol(self) -> None:
        container = make_async_container(*_all_providers())
        async with container() as request:
            applier = await request.get(DispositionApplier)
            assert isinstance(applier, DispositionService)
        await container.close()


class TestStorageProviderTtl:
    """Asserts against the built `RedisStorage` object, not a hardcoded
    literal — `middleware.md` §16 promises these two TTLs for real."""

    async def test_state_and_data_ttl_are_seven_days(self, settings: Settings) -> None:
        class _SettingsProvider(Provider):
            @provide(scope=Scope.APP)
            def settings(self) -> Settings:
                return settings

        container = make_async_container(StorageProvider(), _SettingsProvider())
        storage = await container.get(RedisStorage)
        assert storage.state_ttl == timedelta(days=7)
        assert storage.data_ttl == timedelta(days=7)
        await container.close()
