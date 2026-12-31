"""Unit tests for the TransactionAPI class using offline dummy data and mocks."""

# pylint: disable=protected-access, too-few-public-methods
from unittest.mock import MagicMock

from freeagent.transaction import TransactionAPI


class TestTransactionAPI:
    """Unit tests for the TransactionAPI class using MagicMock and dummy data."""

    def setup_method(self) -> None:
        """Build a TransactionAPI wired to a mock parent for each test."""
        # Set up a mock parent with get_api
        self.parent = MagicMock()
        self.api = TransactionAPI(self.parent)

    def test_get_transactions_success(self) -> None:
        """Test that transactions are fetched correctly for a valid category."""
        nominal_code = "123"
        start_date = "2023-01-01"
        end_date = "2023-01-31"
        expected_transactions = {"transactions": ["transaction1", "transaction2"]}
        self.parent.get_api.return_value = expected_transactions

        transactions = self.api.get_transactions(nominal_code, start_date, end_date)

        self.parent.get_api.assert_called_once_with(
            "accounting/transactions",
            {
                "nominal_code": nominal_code,
                "from_date": start_date,
                "to_date": end_date,
            },
        )
        assert transactions == expected_transactions
