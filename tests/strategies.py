"""Central Hypothesis strategies for call-bot tests."""

from hypothesis import strategies as st

# Primitives
error_messages = st.text(min_size=0, max_size=200)
contact_ids = st.integers(min_value=1, max_value=2**63 - 1)
row_numbers = st.integers(min_value=0, max_value=1_000_000)
detail_keys = st.text(
    alphabet=st.characters(categories=("L",)),
    min_size=1,
    max_size=20,
)
detail_values = st.text(min_size=0, max_size=100)
error_details = st.dictionaries(keys=detail_keys, values=detail_values, max_size=5)
