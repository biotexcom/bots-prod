"""EventChain — previous_event_id bookkeeping shared by the Track B folds."""

from apps.potential.services.track_state.analysis import EventChain


def test_empty_chain_accepts_nothing() -> None:
    assert not EventChain().accepts(1)
    assert not EventChain().accepts(None)


def test_start_extend_accepts_any_chain_member() -> None:
    chain = EventChain()
    chain.start(10)
    chain.extend(11)
    assert chain.accepts(10)  # the ORIGINAL schedule id still closes
    assert chain.accepts(11)  # ...and so does the chain head
    assert not chain.accepts(12)


def test_start_resets_previous_chain() -> None:
    chain = EventChain()
    chain.start(10)
    chain.start(20)
    assert not chain.accepts(10)
    assert chain.accepts(20)


def test_reset_clears() -> None:
    chain = EventChain()
    chain.start(10)
    chain.reset()
    assert not chain.accepts(10)


def test_corrupt_previous_id_rejected_not_raised() -> None:
    # Payload is untyped JSONB — an unhashable or non-int previous_event_id
    # must answer False, never raise TypeError past the list-page boundary.
    chain = EventChain()
    chain.start(10)
    assert not chain.accepts([10])
    assert not chain.accepts("10")
    assert not chain.accepts({"id": 10})
