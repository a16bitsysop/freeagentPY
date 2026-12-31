"""
Unit tests for the BankAPI class using offline dummy data and mocks.

Covers file handling, transaction explanations, ID lookups, and API integrations.
"""

# pylint: disable=protected-access, too-few-public-methods
import base64
import logging
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Import BankAPI from bank.py
from freeagent.bank import BankAPI
from freeagent.payload import ExplanationPayload, UpdatePayload


# Dummy ExplanationPayload class for testing
class DummyPayload:
    """Dummy payload class for simulating ExplanationPayload in tests."""

    def __init__(self) -> None:
        self.attachment = {}
        self.description = "Test"
        self.gross_value = 123.45
        self.nominal_code = "250"


class TestBankAPI:
    """Unit tests for the BankAPI class using MagicMock and dummy data."""

    def setup_method(self) -> None:
        """Build a BankAPI wired to a mock parent for each test."""
        # Dummy parent with API methods mocked
        self.parent = MagicMock()
        self.parent.api_base_url = "https://api.freeagent.com/v2/"
        self.api = BankAPI(self.parent)
        # Mock bank_account and category lookup
        self.parent.bank_account = MagicMock()
        self.parent.category.get_nominal_name.return_value = "Test Category"

    def test_check_file_size_allows_small_file(self, tmp_path: Path) -> None:
        """Test that a small file passes file size validation."""
        path = tmp_path / "small.bin"
        path.write_bytes(b"x" * (1024 * 10))  # 10KB
        assert self.api._check_file_size(path) == 10240

    def test_check_file_size_raises_on_large(self, tmp_path: Path) -> None:
        """Test that a large file raises a ValueError."""
        path = tmp_path / "large.bin"
        path.write_bytes(b"x" * (6 * 1024 * 1024))  # 6MB
        with pytest.raises(ValueError, match="Attachment too large"):
            self.api._check_file_size(path)

    def test_encode_file_base64(self, tmp_path: Path) -> None:
        """Test that file contents are encoded as base64 correctly."""
        content = b"abc123"
        path = tmp_path / "file.bin"
        path.write_bytes(content)
        b64 = self.api._encode_file_base64(path)

        assert b64 == base64.b64encode(content).decode("utf-8")

    def test_get_filetype_valid_and_invalid(self) -> None:
        """Test allowed and disallowed file types."""
        valid = Path("file.pdf")
        assert self.api._get_filetype(valid) == "application/x-pdf"
        invalid = Path("file.exe")
        with pytest.raises(ValueError, match="Unsupported file type"):
            self.api._get_filetype(invalid)

    def test_attach_file_to_explanation(self, tmp_path: Path) -> None:
        """Test attaching a file to an explanation payload."""
        # Prepare a small file
        path = tmp_path / "data.bin"
        path.write_bytes(b"data")
        payload = DummyPayload()
        self.api._get_filetype = MagicMock(return_value="application/x-pdf")
        self.api._encode_file_base64 = MagicMock(return_value="ZGF0YQ==")
        self.api.attach_file_to_explanation(payload, path, "desc")
        assert "file_name" in payload.attachment
        assert payload.attachment["description"] == "desc"

    def test_explain_transaction_dryrun(self) -> None:
        """Test dry-run mode for explaining a transaction."""
        payload = DummyPayload()
        with patch(
            "freeagent.bank.serialize_for_api",
            return_value={"description": "desc", "gross_value": 111},
        ):
            self.api.explain_transaction(payload, dryrun=True)
        self.parent.post_api.assert_not_called()

    def test_explain_transaction_real(self) -> None:
        """Test real mode posts the explanation to parent API."""
        payload = DummyPayload()
        with patch(
            "freeagent.bank.serialize_for_api",
            return_value={"description": "desc", "gross_value": 111},
        ):
            self.api.explain_transaction(payload, dryrun=False)
        self.parent.post_api.assert_called_once()

    def test_explain_transaction_uploads_attachment_separately(self) -> None:
        """Test the attachment is posted to the new explanation's endpoint."""
        base = self.parent.api_base_url
        self.parent.post_api.return_value = {
            "bank_transaction_explanation": {
                "url": f"{base}bank_transaction_explanations/7",
            },
        }
        payload = ExplanationPayload(
            nominal_code="250",
            dated_on=date(2026, 1, 1),
            gross_value=Decimal("5.00"),
            attachment={"file_name": "a.pdf"},
        )

        self.api.explain_transaction(payload, printout=False)

        created, uploaded = self.parent.post_api.call_args_list
        assert "attachment" not in created.args[2]
        assert uploaded.args == (
            "bank_transaction_explanations/7/attachments",
            "attachments",
            [{"file_name": "a.pdf"}],
        )

    def test_explain_update_dryrun(self) -> None:
        """Test dry-run mode for updating an explanation."""
        payload = DummyPayload()
        with patch(
            "freeagent.bank.serialize_for_api",
            return_value={"description": "desc", "gross_value": 111},
        ):
            self.api.explain_update("url", payload, dryrun=True)
        self.parent.put_api.assert_not_called()

    def test_explain_update_real(self) -> None:
        """Test real mode updates the explanation in parent API."""
        payload = DummyPayload()
        with patch(
            "freeagent.bank.serialize_for_api",
            return_value={"description": "desc", "gross_value": 111},
        ):
            self.api.explain_update("url", payload, dryrun=False)
        self.parent.put_api.assert_called_once()

    def test_explain_transaction_without_description_logs(
        self,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Test logging works when the optional description is not set."""
        payload = ExplanationPayload(
            nominal_code="250",
            dated_on=date(2026, 1, 1),
            gross_value=Decimal("5.00"),
        )
        with caplog.at_level(logging.INFO, logger="freeagent.bank"):
            self.api.explain_transaction(payload, printout=True, dryrun=True)
        assert caplog.messages == ["None 5.00"]

    def test_explain_update_without_description_logs(
        self,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Test explain_update logging works when the description is not set."""
        payload = ExplanationPayload(
            nominal_code="250",
            dated_on=date(2026, 1, 1),
            gross_value=Decimal("5.00"),
        )
        with caplog.at_level(logging.INFO, logger="freeagent.bank"):
            self.api.explain_update("url", payload, printout=True, dryrun=True)
        assert caplog.messages == ["None 5.00"]

    def test_explain_list(self) -> None:
        """Test explain_list iterates and calls appropriate methods."""
        # Mock explain_transaction and explain_update
        self.api.explain_transaction = MagicMock()
        self.api.explain_update = MagicMock()

        # Create payloads
        explanation_payload = ExplanationPayload(
            nominal_code="001",
            dated_on="2023-01-01",
            gross_value=100,
        )
        update_payload = UpdatePayload(
            url="http://test/1",
            payload=ExplanationPayload(
                nominal_code="002",
                dated_on="2023-01-02",
                gross_value=200,
            ),
        )

        # Call explain_list
        self.api.explain_list(
            [explanation_payload, update_payload],
            dryrun=True,
            separator=" | ",
        )

        # Verify calls
        self.api.explain_transaction.assert_called_once_with(
            explanation_payload,
            printout=False,
            dryrun=True,
        )
        self.api.explain_update.assert_called_once_with(
            update_payload.url,
            update_payload.payload,
            printout=False,
            dryrun=True,
        )

    def test_explain_list_with_bank_transaction(self) -> None:
        """Test explain_list with bank_transaction set on ExplanationPayload."""
        self.api.explain_transaction = MagicMock()

        # Mock parent.get_api to return a dummy bank transaction
        mock_tx = MagicMock()
        mock_tx.bank_transaction = {"bank_account": "http://bank/acc/1"}
        self.parent.get_api.return_value = [mock_tx]

        # Mock parent.bank_account.get_name_by_uri
        self.parent.bank_account.get_name_by_uri.return_value = "Business Account"

        explanation_payload = ExplanationPayload(
            nominal_code="001",
            dated_on="2023-01-01",
            gross_value=100,
            bank_transaction="https://api.freeagent.com/v2/bank_transactions/123",
        )

        self.api.explain_list([explanation_payload], dryrun=True)

        # Verify get_api was called to fetch transaction details
        self.parent.get_api.assert_called_with("bank_transactions/123")
        self.parent.bank_account.get_name_by_uri.assert_called_with("http://bank/acc/1")
        self.api.explain_transaction.assert_called_once_with(
            explanation_payload,
            printout=False,
            dryrun=True,
        )

    def test_explain_list_looks_up_shared_bank_transaction_once(self) -> None:
        """Test items for the same bank transaction only fetch it once."""
        self.api.explain_transaction = MagicMock()
        mock_tx = MagicMock()
        mock_tx.bank_transaction = {"bank_account": "http://bank/acc/1"}
        self.parent.get_api.return_value = [mock_tx]
        self.parent.bank_account.get_name_by_uri.return_value = "Business Account"
        payload = ExplanationPayload(
            nominal_code="001",
            dated_on="2023-01-01",
            gross_value=100,
            bank_transaction="https://api.freeagent.com/v2/bank_transactions/123",
        )

        self.api.explain_list([payload, payload, payload], dryrun=True)

        self.parent.get_api.assert_called_once_with("bank_transactions/123")
        assert self.api.explain_transaction.call_count == 3

    def test_explain_list_with_separator(self) -> None:
        """Test explain_list with a custom separator."""
        # Mock explain_transaction
        self.api.explain_transaction = MagicMock()

        # Create payload with custom separator
        explanation_payload = ExplanationPayload(
            nominal_code="001",
            dated_on="2023-01-01",
            gross_value=100,
            description="Part1 || Part2",
        )

        # Call explain_list with custom separator
        self.api.explain_list([explanation_payload], dryrun=True, separator=" || ")

        # Verify calls
        self.api.explain_transaction.assert_called_once_with(
            explanation_payload,
            printout=False,
            dryrun=True,
        )

    def test_get_unexplained_transactions(self) -> None:
        """Test retrieval of unexplained transactions."""
        dummy_return = {"transactions": [1, 2, 3]}
        self.parent.get_api.return_value = dummy_return
        result = self.api.get_unexplained_transactions("accid")

        # Verify it was called with the full URL
        expected_url = "https://api.freeagent.com/v2/bank_accounts/accid"
        self.parent.get_api.assert_called_once_with(
            "bank_transactions",
            {"bank_account": expected_url, "view": "unexplained"},
        )
        assert result == dummy_return

    def test_get_unexplained_transactions_with_url(self) -> None:
        """Test retrieval when a full URL is already provided."""
        dummy_return = {"transactions": [1, 2, 3]}
        self.parent.get_api.return_value = dummy_return
        full_url = "https://api.freeagent.com/v2/bank_accounts/123"
        result = self.api.get_unexplained_transactions(full_url)

        self.parent.get_api.assert_called_with(
            "bank_transactions",
            {"bank_account": full_url, "view": "unexplained"},
        )
        assert result == dummy_return
