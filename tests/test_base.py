"""
Unit tests for the FreeAgentBase class using offline dummy data and mocks.

Covers serialization, API get/put/post calls, pagination, and OAuth flow.
"""

# pylint: disable=protected-access, too-few-public-methods
import logging
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from freeagent.base import FreeAgentBase
from freeagent.payload import ExplanationPayload


class TestFreeAgentBase:
    """Unit tests for the FreeAgentBase class using MagicMock and dummy data."""

    def setup_method(self) -> None:
        """Build a FreeAgentBase for each test."""
        self.api = FreeAgentBase()

    def test_serialize_for_api(self) -> None:
        """Test that Decimal, date, datetime and nested values are converted."""
        obj = {
            "amount": Decimal("1.50"),
            "dated_on": date(2023, 1, 1),
            # The sample mirrors the API, whose timestamps carry no time zone
            "created_at": datetime(2023, 1, 1, 12, 30, 0),  # noqa: DTZ001
            "nested": {"rate": Decimal("2.0")},
            "items": [Decimal("1.00"), date(2023, 2, 2)],
            "skip": None,
        }
        result = self.api.serialize_for_api(obj)
        assert result == {
            "amount": "1.50",
            "dated_on": "2023-01-01",
            "created_at": "2023-01-01T12:30:00",
            "nested": {"rate": "2.0"},
            "items": ["1.00", "2023-02-02"],
        }
        assert "skip" not in result

    def test_serialize_for_api_dataclass(self) -> None:
        """Test that dataclass instances are serialized like dicts."""
        payload = ExplanationPayload(
            nominal_code="250",
            dated_on=date(2023, 1, 1),
            gross_value=Decimal("10.99"),
            description="Inc",
        )
        result = self.api.serialize_for_api(payload)
        assert result["gross_value"] == "10.99"
        assert result["dated_on"] == "2023-01-01"
        assert result["description"] == "Inc"
        assert "attachment" not in result

    def test_get_api_single_page(self) -> None:
        """Test a single-page response with no further pagination."""
        response = MagicMock()
        response.json.return_value = {"bank_transactions": [{"id": 1}, {"id": 2}]}
        self.api.session = MagicMock()
        self.api.session.get.return_value = response

        items = self.api.get_api("bank_transactions")

        assert len(items) == 2
        assert items[0].id == 1
        self.api.session.get.assert_called_once_with(
            "https://api.freeagent.com/v2/bank_transactions",
            params={"page": 1, "per_page": 100},
        )

    def test_get_api_grouped_dict_response(self) -> None:
        """Test a response whose key maps to an object of grouped lists."""
        response = MagicMock()
        response.json.return_value = {
            "categories": {
                "income_categories": [{"description": "Sales", "nominal_code": "001"}],
                "admin_expenses_categories": [
                    {"description": "Rent", "nominal_code": "100"},
                ],
            },
        }
        self.api.session = MagicMock()
        self.api.session.get.return_value = response

        result = self.api.get_api("categories")

        assert len(result) == 1
        assert result[0].income_categories[0]["description"] == "Sales"
        assert result[0].admin_expenses_categories[0]["nominal_code"] == "100"

    def test_get_api_pagination(self) -> None:
        """Test that a full page of 100 triggers fetching the next page."""
        page1 = MagicMock()
        page1.json.return_value = {"bank_transactions": [{"id": i} for i in range(100)]}
        page2 = MagicMock()
        page2.json.return_value = {"bank_transactions": [{"id": 100}]}
        self.api.session = MagicMock()
        self.api.session.get.side_effect = [page1, page2]

        items = self.api.get_api("bank_transactions")

        assert len(items) == 101
        assert items[-1].id == 100
        assert self.api.session.get.call_count == 2
        assert self.api.session.get.call_args_list[1].kwargs["params"]["page"] == 2

    def test_get_api_stops_when_key_missing(self) -> None:
        """Test that pagination stops when a later page omits the key."""
        page1 = MagicMock()
        page1.json.return_value = {"bank_transactions": [{"id": i} for i in range(100)]}
        page2 = MagicMock()
        page2.json.return_value = {"errors": ["rate limited"]}
        self.api.session = MagicMock()
        self.api.session.get.side_effect = [page1, page2]

        items = self.api.get_api("bank_transactions")

        assert len(items) == 100
        assert self.api.session.get.call_count == 2

    def test_get_api_non_list_response(self) -> None:
        """Test an object-shaped response (e.g. users/me) still works."""
        response = MagicMock()
        response.json.return_value = {"user": {"first_name": "Ada", "last_name": "L"}}
        self.api.session = MagicMock()
        self.api.session.get.return_value = response

        items = self.api.get_api("users/me")

        assert items[0].user["first_name"] == "Ada"

    def test_get_api_does_not_mutate_params(self) -> None:
        """Test that the caller's params dict is not modified."""
        response = MagicMock()
        response.json.return_value = {"bank_transactions": []}
        self.api.session = MagicMock()
        self.api.session.get.return_value = response

        params = {"bank_account": "x"}
        self.api.get_api("bank_transactions", params)

        assert params == {"bank_account": "x"}

    def test_put_api_success(self) -> None:
        """Test a successful PUT request."""
        self.api.session = MagicMock()
        self.api.session.put.return_value = MagicMock(status_code=200)

        self.api.put_api("http://x", "root", {"a": 1})

        self.api.session.put.assert_called_once_with(
            "http://x",
            json={"root": {"a": 1}},
        )

    def test_put_api_failure(self) -> None:
        """Test a failed PUT raises RuntimeError."""
        self.api.session = MagicMock()
        self.api.session.put.return_value = MagicMock(status_code=400, text="bad")

        with pytest.raises(RuntimeError):
            self.api.put_api("http://x", "root", {"a": 1})

    def test_post_api_success(self) -> None:
        """Test a successful POST request."""
        response = MagicMock(status_code=201)
        response.json.return_value = {"ok": True}
        self.api.session = MagicMock()
        self.api.session.post.return_value = response

        result = self.api.post_api("bank_transactions", "bank_transaction", {"a": 1})

        assert result == {"ok": True}
        self.api.session.post.assert_called_once_with(
            "https://api.freeagent.com/v2/bank_transactions",
            json={"bank_transaction": {"a": 1}},
        )

    def test_post_api_failure(self) -> None:
        """Test a failed POST raises RuntimeError."""
        self.api.session = MagicMock()
        self.api.session.post.return_value = MagicMock(status_code=500, text="boom")

        with pytest.raises(RuntimeError):
            self.api.post_api("bank_transactions", "bank_transaction", {})

    def test_post_api_waits_when_rate_limited(
        self,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Test a 429 is retried after the Retry-After delay."""
        limited = MagicMock(status_code=429, headers={"Retry-After": "60"})
        created = MagicMock(status_code=201)
        self.api.session = MagicMock()
        self.api.session.post.side_effect = [limited, created]

        with (
            patch("freeagent.base.time.sleep") as mock_sleep,
            caplog.at_level(logging.WARNING, logger="freeagent.base"),
        ):
            self.api.post_api("bank_transactions", "bank_transaction", {})

        assert "waiting 60 seconds" in caplog.messages[0]

        mock_sleep.assert_called_once_with(60)
        assert self.api.session.post.call_count == 2

    def test_post_api_gives_up_when_still_rate_limited(self) -> None:
        """Test a request that stays rate limited eventually fails."""
        limited = MagicMock(status_code=429, headers={"Retry-After": "1"}, text="")
        self.api.session = MagicMock()
        self.api.session.post.return_value = limited

        with patch("freeagent.base.time.sleep"), pytest.raises(RuntimeError):
            self.api.post_api("bank_transactions", "bank_transaction", {})

        assert self.api.session.post.call_count == 4

    @patch("freeagent.base.OAuth2Session.get")
    def test_authenticate_with_existing_token(
        self,
        mock_get: MagicMock,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Test authenticate with a stored token uses no browser flow."""
        response = MagicMock()
        response.json.return_value = {
            "user": {"first_name": "Ada", "last_name": "Lovelace"},
        }
        mock_get.return_value = response

        token = {"access_token": "abc", "refresh_token": "def"}
        save_cb = MagicMock()
        with caplog.at_level(logging.INFO, logger="freeagent.base"):
            self.api.authenticate("ident", "secret", save_cb, token)

        assert "User info: Ada Lovelace" in caplog.messages[0]

        assert self.api.session is not None
        assert self.api.session.headers["Accept"] == "application/json"
        save_cb.assert_not_called()

    def test_authenticate_loopback(self, caplog: pytest.LogCaptureFixture) -> None:
        """Test the interactive loopback callback flow exchanges the code."""
        user = MagicMock(user={"first_name": "Ada", "last_name": "Lovelace"})
        response = MagicMock(
            status_code=200,
            headers={},
            text='{"access_token": "new", "token_type": "Bearer"}',
        )
        save_cb = MagicMock()
        with (
            caplog.at_level(logging.WARNING, logger="freeagent.base"),
            patch.dict("os.environ", {"OAUTH_PORT": "8080"}),
            patch("freeagent.base.open_browser"),
            patch(
                "freeagent.base.receive_oauth_code",
                return_value="auth123",
            ) as mock_receive,
            patch(
                "freeagent.base.OAuth2Session.request",
                return_value=response,
            ) as request,
            patch.object(self.api, "get_api", return_value=[user]),
        ):
            self.api.authenticate("ident", "secret", save_cb)

        mock_receive.assert_called_once()
        sent = request.call_args.kwargs
        assert sent["url"] == "https://api.freeagent.com/v2/token_endpoint"
        assert sent["data"] == {
            "grant_type": "authorization_code",
            "code": "auth123",
            "redirect_uri": "http://localhost:8080/callback",
        }
        save_cb.assert_called_once()
        assert save_cb.call_args.args[0].get("access_token") == "new"
        assert "approve_app" in caplog.messages[0]

    def test_authenticate_loopback_honours_oauth_port(self) -> None:
        """Test that OAUTH_PORT sets the loopback port and the redirect URI."""
        user = MagicMock(user={"first_name": "Ada", "last_name": "Lovelace"})
        with (
            patch.dict("os.environ", {"OAUTH_PORT": "9000"}),
            patch("freeagent.base.open_browser"),
            patch(
                "freeagent.base.receive_oauth_code",
                return_value="auth123",
            ) as mock_receive,
            patch(
                "freeagent.base.OAuth2Session.fetch_token",
                return_value={"access_token": "new"},
            ),
            patch.object(self.api, "get_api", return_value=[user]),
        ):
            self.api.authenticate("ident", "secret", MagicMock())

        assert mock_receive.call_args.kwargs["port"] == 9000

    def test_authenticate_callback_timeout(self) -> None:
        """Test that a missing browser callback raises RuntimeError."""
        with (
            patch("freeagent.base.open_browser"),
            patch("freeagent.base.receive_oauth_code", return_value=None),
            patch.object(self.api, "get_api") as mock_get_api,
            pytest.raises(RuntimeError),
        ):
            self.api.authenticate("ident", "secret", MagicMock())
        mock_get_api.assert_not_called()

    def test_authenticate_no_credentials(self) -> None:
        """Test that missing oauth_secret and token raises ValueError."""
        with pytest.raises(ValueError, match="Need oauth_secret"):
            self.api.authenticate("ident", None, MagicMock())
