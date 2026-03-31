"""DI provider for GoogleSheetsClient."""

from collections.abc import Iterator

from dishka import Provider, Scope, provide

from libs.config import Settings
from libs.google_sheets import GoogleSheetsClient


class GoogleSheetsProvider(Provider):
    @provide(scope=Scope.APP)
    def google_sheets_client(self, settings: Settings) -> Iterator[GoogleSheetsClient]:
        """Create GoogleSheetsClient. Yield for APP scope convention."""
        yield GoogleSheetsClient(
            settings.google_oauth_credentials_path,
            settings.google_authorized_user_path,
        )
