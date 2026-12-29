import pytest


@pytest.fixture
def mock_bluetooth_adapters():
    """Bluetooth is not used here."""
    yield
