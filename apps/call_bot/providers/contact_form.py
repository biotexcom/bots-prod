"""Contact form DI provider — service + protocol aliases."""

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from apps.call_bot.repositories.protocols import (
    ContactByIdReader,
    ContactFieldUpdater,
    ContactPhoneReader,
    PhoneConflictGateway,
)
from apps.call_bot.services.contact_form_service import ContactFormService
from apps.call_bot.services.protocols import (
    FormReader,
    FormWriter,
    PageDataReader,
)


class ContactFormProvider(Provider):
    """ContactFormService at REQUEST scope — the EDIT path.

    The create/adopt use case is `ManualAddProvider`; this service no longer
    answers the `ContactCreator` key.
    """

    @provide(scope=Scope.REQUEST)
    def form_service(
        self,
        contact_reader: ContactByIdReader,
        field_updater: ContactFieldUpdater,
        phone_reader: ContactPhoneReader,
        phone_writer: PhoneConflictGateway,
        pool: asyncpg.Pool,
    ) -> AnyOf[
        ContactFormService,
        FormReader,
        FormWriter,
        PageDataReader,
    ]:
        return ContactFormService(
            contact_reader=contact_reader,
            field_updater=field_updater,
            phone_reader=phone_reader,
            phone_writer=phone_writer,
            pool=pool,
        )
