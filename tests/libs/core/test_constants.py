from apps.call_bot.common.constants import BATCH_SIZE as CALL_BATCH_SIZE
from libs.core.constants import AD_ASSIGN_ADVISORY_LOCK_KEY, BATCH_SIZE


def test_cap_is_ten_and_single_sourced() -> None:
    assert BATCH_SIZE == 10
    # call_bot re-exports the SAME object (no duplicate literal).
    assert CALL_BATCH_SIZE is BATCH_SIZE


def test_advisory_lock_key_is_a_stable_bigint() -> None:
    assert isinstance(AD_ASSIGN_ADVISORY_LOCK_KEY, int)
    assert -(2**63) <= AD_ASSIGN_ADVISORY_LOCK_KEY < 2**63
