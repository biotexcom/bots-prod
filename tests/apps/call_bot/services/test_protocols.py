"""Tests for service protocols — structural subtyping checks."""

from apps.call_bot.repositories.protocols import ContactBatchReader
from apps.call_bot.services.protocols import CallInitiator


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


class TestContactBatchReaderProtocol:
    def test_assign_batch_is_protocol_method(self) -> None:
        assert hasattr(ContactBatchReader, "assign_batch")

    def test_count_all_is_protocol_method(self) -> None:
        assert hasattr(ContactBatchReader, "count_all")

    def test_get_id_at_offset_is_protocol_method(self) -> None:
        assert hasattr(ContactBatchReader, "get_id_at_offset")
