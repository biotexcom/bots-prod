"""Central Hypothesis strategies for call-bot tests."""

from datetime import UTC, datetime

from hypothesis import strategies as st

from call_bot.models.enums import ManagerRole

# Primitives
error_messages = st.text(min_size=0, max_size=200)
contact_ids = st.integers(min_value=1, max_value=2**63 - 1)
row_numbers = st.integers(min_value=0, max_value=1_000_000)
detail_keys = st.text(
    alphabet=st.characters(categories=["L"]),
    min_size=1,
    max_size=20,
)
detail_values = st.text(min_size=0, max_size=100)
error_details = st.dictionaries(keys=detail_keys, values=detail_values, max_size=5)

# Contact field strategies
phones = st.from_regex(r"\+7\d{10}", fullmatch=True)
names = st.text(min_size=1, max_size=100) | st.none()
cities = st.text(min_size=1, max_size=100) | st.none()
ages = st.integers(min_value=18, max_value=60) | st.none()
heights = st.integers(min_value=140, max_value=200) | st.none()
weights = st.integers(min_value=40, max_value=150) | st.none()
children_counts = st.integers(min_value=0, max_value=20) | st.none()
booleans_or_none = st.booleans() | st.none()
cesarean_counts = st.sampled_from(["0", "1", "2", "больше"]) | st.none()
blood_types = (
    st.sampled_from(["I+", "I-", "II+", "II-", "III+", "III-", "IV+", "IV-"])
    | st.none()
)
sources = (
    st.sampled_from(["manual", "facebook", "whatsapp", "recommendation"]) | st.none()
)
statuses = st.sampled_from(["new", "called", "not_reached"])

# Manager field strategies
telegram_ids = st.integers(min_value=1, max_value=2**63 - 1)
manager_names = st.text(min_size=1, max_size=100)
manager_roles = st.sampled_from(list(ManagerRole))

# Import result strategies
totals = st.integers(min_value=0, max_value=10_000)
import_errors = st.lists(st.text(min_size=1, max_size=100), max_size=20)
aware_datetimes = st.datetimes(
    min_value=datetime(2020, 1, 1),
    max_value=datetime(2030, 1, 1),
    timezones=st.just(UTC),
)
