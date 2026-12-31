"""Unit tests for the public FreeAgent client."""

from freeagent import FreeAgent


class TestFreeAgentClient:
    """Tests for FreeAgent client construction."""

    def test_default_api_base_url(self) -> None:
        """Test the client uses the live API URL by default."""
        client = FreeAgent()
        assert client.api_base_url == "https://api.freeagent.com/v2/"

    def test_custom_api_base_url(self) -> None:
        """Test a sandbox URL can be passed in and is used by the client."""
        sandbox = "https://api.sandbox.freeagent.com/v2/"
        client = FreeAgent(api_base_url=sandbox)
        assert client.api_base_url == sandbox
        assert client.bank.parent is client
