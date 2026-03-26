"""Provider protocol compliance tests."""

from visa_bot.providers import get_all_providers
from visa_bot.repositories.protocols import (
    BlacklistReader,
    BlacklistWriter,
    ExtensionReader,
    ExtensionWriter,
    GirlByIdReader,
    GirlListReader,
    GirlWriter,
    PassportByNumberReader,
    PassportCurrentReader,
    PassportListReader,
    PassportWriter,
    PostBirthReader,
    PostBirthWriter,
    ProgramListReader,
    ProgramReader,
    ProgramWriter,
    StayListReader,
    StayWriter,
)


class TestGetAllProviders:
    def test_returns_7_providers(self) -> None:
        assert len(get_all_providers()) == 7

    def test_all_are_provider_instances(self) -> None:
        from dishka import Provider

        for p in get_all_providers():
            assert isinstance(p, Provider)


class TestProtocolCompliance:
    def test_girl(self) -> None:
        from visa_bot.repositories.girl_repo import GirlRepository

        assert issubclass(GirlRepository, GirlByIdReader)
        assert issubclass(GirlRepository, GirlListReader)
        assert issubclass(GirlRepository, GirlWriter)

    def test_passport(self) -> None:
        from visa_bot.repositories.passport_repo import PassportRepository

        assert issubclass(PassportRepository, PassportCurrentReader)
        assert issubclass(PassportRepository, PassportListReader)
        assert issubclass(PassportRepository, PassportWriter)
        assert issubclass(PassportRepository, PassportByNumberReader)

    def test_stay(self) -> None:
        from visa_bot.repositories.stay_repo import StayRepository

        assert issubclass(StayRepository, StayListReader)
        assert issubclass(StayRepository, StayWriter)

    def test_extension(self) -> None:
        from visa_bot.repositories.extension_repo import ExtensionRepository

        assert issubclass(ExtensionRepository, ExtensionReader)
        assert issubclass(ExtensionRepository, ExtensionWriter)

    def test_program(self) -> None:
        from visa_bot.repositories.program_repo import ProgramRepository

        assert issubclass(ProgramRepository, ProgramReader)
        assert issubclass(ProgramRepository, ProgramListReader)
        assert issubclass(ProgramRepository, ProgramWriter)

    def test_blacklist(self) -> None:
        from visa_bot.repositories.blacklist_repo import BlacklistRepository

        assert issubclass(BlacklistRepository, BlacklistReader)
        assert issubclass(BlacklistRepository, BlacklistWriter)

    def test_post_birth(self) -> None:
        from visa_bot.repositories.post_birth_repo import PostBirthRepository

        assert issubclass(PostBirthRepository, PostBirthReader)
        assert issubclass(PostBirthRepository, PostBirthWriter)
