"""Tests for visa_bot error hierarchy."""

from uuid import UUID

from libs.errors import BaseAppError
from visa_bot.errors import GirlNotFoundError, VisaBotError


class TestVisaBotError:
    def test_is_base_app_error(self) -> None:
        assert VisaBotError is BaseAppError


class TestGirlNotFoundError:
    def test_inherits_from_visa_bot_error(self) -> None:
        err = GirlNotFoundError(girl_id=UUID("12345678-1234-1234-1234-123456789abc"))
        assert isinstance(err, VisaBotError)

    def test_message_contains_girl_id(self) -> None:
        gid = UUID("12345678-1234-1234-1234-123456789abc")
        err = GirlNotFoundError(girl_id=gid)
        assert str(gid) in err.message

    def test_stores_girl_id(self) -> None:
        gid = UUID("12345678-1234-1234-1234-123456789abc")
        err = GirlNotFoundError(girl_id=gid)
        assert err.girl_id == gid
