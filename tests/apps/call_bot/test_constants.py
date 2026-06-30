from apps.call_bot.common.constants import BATCH_SIZE


def test_batch_size_is_ten() -> None:
    assert BATCH_SIZE == 10


def test_batch_size_is_int() -> None:
    assert isinstance(BATCH_SIZE, int)
