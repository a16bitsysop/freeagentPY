"""Unit tests for the BankAccountAPI class."""

# pylint: disable=protected-access
from unittest.mock import MagicMock

import pytest

from freeagent.bank_account import BankAccountAPI


class TestBankAccountAPI:
    """Unit tests for the BankAccountAPI class."""

    def setup_method(self) -> None:
        """Build a BankAccountAPI wired to a mock parent for each test."""
        self.parent = MagicMock()
        self.api = BankAccountAPI(self.parent)

    def test_get_id_by_name(self) -> None:
        """Test finding a bank account ID by name."""
        acct1 = MagicMock()
        acct1.configure_mock(
            name="Standard",
            url="http://x/1",
            type="StandardBankAccount",
        )
        acct2 = MagicMock()
        acct2.configure_mock(name="PayPal", url="http://x/2", type="PaypalAccount")
        self.api.bank_accounts = [acct1, acct2]

        # Case insensitive match
        assert self.api.get_id_by_name("standard") == "1"
        assert self.api.get_id_by_name("PAYPAL") == "2"

        # Filter by type
        assert self.api.get_id_by_name("standard", "StandardBankAccount") == "1"
        assert self.api.get_id_by_name("standard", "PaypalAccount") is None

        # Not found
        assert self.api.get_id_by_name("NonExistent") is None

    def test_get_name_by_id(self) -> None:
        """Test finding a bank account name by ID."""
        acct1 = MagicMock()
        acct1.configure_mock(name="Standard", url="http://x/1")
        self.api.bank_accounts = [acct1]

        assert self.api.get_name_by_id("1") == "Standard"
        assert self.api.get_name_by_id(1) == "Standard"

        with pytest.raises(ValueError, match="Bank account with ID"):
            self.api.get_name_by_id("999")

    def test_get_name_by_uri(self) -> None:
        """Test finding a bank account name by URI."""
        acct1 = MagicMock()
        acct1.configure_mock(name="Standard", url="http://x/1")
        self.api.bank_accounts = [acct1]

        assert self.api.get_name_by_uri("http://x/1") == "Standard"

        with pytest.raises(ValueError, match="Bank account with URI"):
            self.api.get_name_by_uri("http://x/999")

    def test_get_first_id_by_type(self) -> None:
        """Test finding the first account ID of a certain type."""
        acct1 = MagicMock()
        acct1.configure_mock(url="http://x/1", type="StandardBankAccount")
        acct2 = MagicMock()
        acct2.configure_mock(url="http://x/2", type="PaypalAccount")
        self.api.bank_accounts = [acct1, acct2]

        assert self.api.get_first_id_by_type("PaypalAccount") == "2"
        assert self.api.get_first_id_by_type("CreditCardAccount") is None

    def test_get_primary_id(self) -> None:
        """Test finding the primary bank account ID."""
        acct1 = MagicMock()
        acct1.configure_mock(url="http://x/1", is_primary=False)
        acct2 = MagicMock()
        acct2.configure_mock(url="http://x/2", is_primary=True)
        self.api.bank_accounts = [acct1, acct2]

        assert self.api.get_primary_id() == "2"

    def test_get_primary_url(self) -> None:
        """Test finding the primary bank account URL."""
        acct1 = MagicMock()
        acct1.configure_mock(url="http://x/1", is_primary=False)
        acct2 = MagicMock()
        acct2.configure_mock(url="http://x/2", is_primary=True)
        self.api.bank_accounts = [acct1, acct2]

        assert self.api.get_primary_url() == "http://x/2"

    def test_get_paypal_id(self) -> None:
        """Test finding PayPal account ID by name."""
        acct = MagicMock()
        acct.configure_mock(name="PayPal", url="http://x/2", type="PaypalAccount")
        self.api.bank_accounts = [acct]
        assert self.api.get_paypal_id("PayPal") == "2"

    def test_get_first_paypal_id(self) -> None:
        """Test retrieval of the first PayPal account ID."""
        acct = MagicMock()
        acct.configure_mock(name="PayPal", url="http://x/2", type="PaypalAccount")
        self.api.bank_accounts = [acct]
        assert self.api.get_first_paypal_id() == "2"

    def test_get_id_by_name_paypal_currency(self) -> None:
        """Test finding a bank account ID by name with Paypal::CurrencyAccount type."""
        acct = MagicMock()
        acct.configure_mock(
            name="PayPal",
            url="http://x/2",
            type="Paypal::CurrencyAccount",
        )
        self.api.bank_accounts = [acct]
        assert self.api.get_id_by_name("PayPal", "PaypalAccount") == "2"

    def test_get_first_paypal_id_currency(self) -> None:
        """Test the first PayPal account ID with a CurrencyAccount type."""
        acct = MagicMock()
        acct.configure_mock(
            name="PayPal",
            url="http://x/2",
            type="Paypal::CurrencyAccount",
        )
        self.api.bank_accounts = [acct]
        assert self.api.get_first_paypal_id() == "2"

    def test_get_id(self) -> None:
        """Test standard account ID lookup by name."""
        acct = MagicMock()
        acct.configure_mock(name="Main", url="http://x/3", type="StandardBankAccount")
        self.api.bank_accounts = [acct]
        assert self.api.get_id("Main") == "3"
