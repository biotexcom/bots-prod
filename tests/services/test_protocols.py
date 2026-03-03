"""Tests for service protocols — structural subtyping checks."""

from call_bot.services.protocols import CallInitiator


class _FakeCallInitiator:
    async def direct_call(self, *, sip: str, number: str, meta: str) -> None:
        pass


class _MissingMethod:
    async def make_call(self) -> None:  # wrong method name
        pass


class TestCallInitiatorProtocol:
    def test_valid_implementation(self) -> None:
        assert isinstance(_FakeCallInitiator(), CallInitiator)

    def test_missing_method_not_instance(self) -> None:
        assert not isinstance(_MissingMethod(), CallInitiator)
