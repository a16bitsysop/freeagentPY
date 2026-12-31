"""Unit tests for the utility functions in freeagent.utils."""

# pylint: disable=protected-access, too-few-public-methods
import logging
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from freeagent.utils import (
    _infer_type,
    list_to_dataclasses,
    log_or_print,
    make_dataclass_from_dict,
    serialize_for_api,
    singularize,
)


class TestSingularize:
    """Tests for the singularize helper."""

    def test_regular_plurals(self) -> None:
        """Test common plural endpoint keys are singularized."""
        assert singularize("bank_transactions") == "bank_transaction"
        assert singularize("bank_accounts") == "bank_account"

    def test_ies_and_es_endings(self) -> None:
        """Test 'ies' and 'es' plural endings."""
        assert singularize("categories") == "category"
        assert singularize("addresses") == "address"
        assert singularize("statuses") == "status"

    def test_singular_unchanged(self) -> None:
        """Test singular words are left unchanged."""
        assert singularize("business") == "business"


class TestInferType:
    """Tests for the _infer_type helper."""

    def test_bool_not_int(self) -> None:
        """Test bool is not mis-inferred as int."""
        assert _infer_type(True) is bool
        assert _infer_type(1) is int

    def test_datetime_strings(self) -> None:
        """Test ISO-ish strings infer as datetime."""
        assert _infer_type("2023-01-01T12:30:00Z") is datetime
        assert _infer_type("2023-01-01T12:30:00+01:00") is datetime

    def test_date_and_decimal(self) -> None:
        """Test date and decimal strings infer correctly."""
        assert _infer_type("2023-01-01") is date
        assert _infer_type("1.50") is Decimal
        assert _infer_type(1.5) is Decimal

    def test_plain_string(self) -> None:
        """Test plain strings stay str."""
        assert _infer_type("hello") is str


class TestMakeDataclass:
    """Tests for dynamic dataclass creation with type conversion."""

    def test_converts_with_inferred_types(self) -> None:
        """Test type conversion on dynamic dataclass creation."""
        data = {
            "id": 1,
            "amount": "12.50",
            "dated_on": "2023-01-15",
            "created_at": "2023-01-15T10:00:00Z",
            "is_primary": True,
            "nested": {"x": 1},
        }
        obj = make_dataclass_from_dict("BankAccount", data)
        assert obj.amount == Decimal("12.50")
        assert obj.dated_on == date(2023, 1, 15)
        assert obj.created_at == datetime(2023, 1, 15, 10, 0, tzinfo=timezone.utc)
        assert obj.is_primary is True
        assert obj.nested == {"x": 1}

    def test_none_values_stay_none(self) -> None:
        """Test None values are kept as None."""
        obj = make_dataclass_from_dict("BankAccount", {"id": 1, "amount": None})
        assert obj.amount is None

    def test_skips_non_identifier_keys(self) -> None:
        """Test keys that are not valid identifiers are skipped."""
        obj = make_dataclass_from_dict("Thing", {"a-b": 1, "ok": 2})
        assert obj.ok == 2
        assert not hasattr(obj, "a-b")

    def test_list_to_dataclasses_filters_non_dicts(self) -> None:
        """Test non-dict entries are filtered out."""
        objs = list_to_dataclasses("Category", [{"id": 1}, {"id": 2}, "not-a-dict"])
        assert len(objs) == 2

    def test_keyword_keys_get_trailing_underscore(self) -> None:
        """Test keys that are Python keywords are kept with a trailing underscore."""
        obj = make_dataclass_from_dict("Thing", {"from": "2023-01-01", "ok": 2})
        assert obj.from_ == date(2023, 1, 1)
        assert obj.ok == 2

    def test_same_shape_shares_class(self) -> None:
        """Test items with the same fields reuse one dataclass type."""
        first = make_dataclass_from_dict("Item", {"id": 1})
        second = make_dataclass_from_dict("Item", {"id": 2})
        assert type(first) is type(second)
        assert isinstance(second, type(first))


class TestSerializeForApi:
    """Tests for the serialize_for_api helper."""

    def test_converts_values_and_drops_none(self) -> None:
        """Test Decimal and date values become strings and None is dropped."""
        result = serialize_for_api(
            {"amount": Decimal("1.50"), "dated_on": date(2023, 1, 1), "skip": None},
        )
        assert result == {"amount": "1.50", "dated_on": "2023-01-01"}


class TestLogOrPrint:
    """Unit tests for log_or_print."""

    def test_logs_when_logging_is_set_up(
        self,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Test the message is logged if there is a handler."""
        logger = logging.getLogger("freeagent.test")
        with (
            caplog.at_level(logging.INFO, logger=logger.name),
            patch("builtins.print") as mock_print,
        ):
            log_or_print(logger, "%s %s", "a", 1)

        assert caplog.messages == ["a 1"]
        mock_print.assert_not_called()

    def test_prints_when_logging_is_not_set_up(self) -> None:
        """Test the message is printed if there are no handlers."""
        logger = MagicMock()
        logger.hasHandlers.return_value = False
        with patch("builtins.print") as mock_print:
            log_or_print(logger, "%s %s", "a", 1)

        mock_print.assert_called_once_with("a 1")
        logger.info.assert_not_called()
