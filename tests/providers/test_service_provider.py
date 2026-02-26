"""Tests for ServiceProvider — REQUEST scope DI provider."""

import pytest
from dishka import make_async_container

from call_bot.providers.infra_provider import InfraProvider
from call_bot.providers.service_provider import ServiceProvider
from call_bot.repositories.contact_repo import ContactRepository
from call_bot.services.batch_service import BatchService
from call_bot.services.call_result_service import CallResultService
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import ContactReader, ContactWriter


class TestServiceProvider:
    @pytest.mark.asyncio
    async def test_provides_contact_repository(self) -> None:
        container = make_async_container(InfraProvider(), ServiceProvider())
        async with container() as request:
            repo = await request.get(ContactRepository)
            assert isinstance(repo, ContactRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_contact_reader_protocol(self) -> None:
        container = make_async_container(InfraProvider(), ServiceProvider())
        async with container() as request:
            reader = await request.get(ContactReader)
            assert isinstance(reader, ContactRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_contact_writer_protocol(self) -> None:
        container = make_async_container(InfraProvider(), ServiceProvider())
        async with container() as request:
            writer = await request.get(ContactWriter)
            assert isinstance(writer, ContactRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_batch_service(self) -> None:
        container = make_async_container(InfraProvider(), ServiceProvider())
        async with container() as request:
            service = await request.get(BatchService)
            assert isinstance(service, BatchService)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_call_result_service(self) -> None:
        container = make_async_container(InfraProvider(), ServiceProvider())
        async with container() as request:
            service = await request.get(CallResultService)
            assert isinstance(service, CallResultService)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_import_service(self) -> None:
        container = make_async_container(InfraProvider(), ServiceProvider())
        async with container() as request:
            service = await request.get(ImportService)
            assert isinstance(service, ImportService)
        await container.close()
