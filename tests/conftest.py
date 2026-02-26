import pytest
import stamina


@pytest.fixture(autouse=True)
def _disable_retries() -> None:
    stamina.set_testing(True)
