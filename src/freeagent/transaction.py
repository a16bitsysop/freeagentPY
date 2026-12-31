"""Class for getting freeagent transactions."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import FreeAgent


class TransactionAPI:  # pylint: disable=too-few-public-methods
    """The TransactionAPI class."""

    def __init__(self, parent: FreeAgent) -> None:
        """
        Initialize the class.

        :param parent: the main FreeAgent instance
        """
        self.parent = parent  # the main FreeAgent instance

    def get_transactions(
        self,
        nominal_code: str,
        start_date: str,
        end_date: str,
    ) -> list[Any]:
        """
        Get transactions for a given category nominal code and date range.

        :param nominal_code: The nominal code of the category.
        :param start_date: Start date of the date range (YYYY-MM-DD).
        :param end_date: End date of the date range (YYYY-MM-DD).

        :return: A list of Transaction objects.
        """
        params = {
            "nominal_code": nominal_code,
            "from_date": start_date,
            "to_date": end_date,
        }

        return self.parent.get_api("accounting/transactions", params)
