"""Contact form DI provider — service + protocol aliases."""

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from apps.call_bot.repositories.protocols import (
    ContactByIdReader,
    ContactFieldUpdater,
    ContactPhoneReader,
    ContactPhoneWriter,
)
from apps.call_bot.repositories.protocols import (
    ContactCreator as RepoContactCreator,
)
from apps.call_bot.services.contact_form_service import ContactFormService
from apps.call_bot.services.protocols import (
    ContactCreator as ServiceContactCreator,
)
from apps.call_bot.services.protocols import (
    FormReader,
    FormWriter,
    PageDataReader,
    PipelineRecorder,
)
from libs.repositories.protocols import ObzvonGateReader


class ContactFormProvider(Provider):
    """ContactFormService at REQUEST scope."""

    @provide(scope=Scope.REQUEST)
    def form_service(
        self,
        contact_reader: ContactByIdReader,
        field_updater: ContactFieldUpdater,
        phone_reader: ContactPhoneReader,
        phone_writer: ContactPhoneWriter,
        contact_creator: RepoContactCreator,
        pool: asyncpg.Pool,
        pipeline_entry: PipelineRecorder,
        gate: ObzvonGateReader,
    ) -> AnyOf[
        ContactFormService,
        FormReader,
        FormWriter,
        PageDataReader,
        ServiceContactCreator,
    ]:
        return ContactFormService(
            contact_reader=contact_reader,
            field_updater=field_updater,
            phone_reader=phone_reader,
            phone_writer=phone_writer,
            contact_creator=contact_creator,
            pool=pool,
            pipeline_entry=pipeline_entry,
            gate=gate,
        )
