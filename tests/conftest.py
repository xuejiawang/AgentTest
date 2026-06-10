import pytest

from src.mcp_tools.mock_backend import reset_runtime_state


@pytest.fixture(autouse=True)
def reset_backend():
    reset_runtime_state()
