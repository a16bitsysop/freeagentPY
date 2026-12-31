"""Get freeagent categories, which are cached after the first run."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .utils import list_to_dataclasses

if TYPE_CHECKING:
    from . import FreeAgent


class CategoryAPI:
    """The CategoryAPI class."""

    def __init__(self, parent: FreeAgent) -> None:
        """Initialize the class."""
        self.parent = parent  # the main FreeAgent instance
        self._categories: list[Any] | None = None

    @property
    def categories(self) -> list[Any]:
        """Property to lazy load categories."""
        if self._categories is None:
            response = self.parent.get_api("categories")
            if not response:
                return []

            container = response[0]
            categories: list[Any] = []
            for value in vars(container).values():
                if isinstance(value, list):
                    categories.extend(list_to_dataclasses("Category", value))
            self._categories = categories
        return self._categories

    @categories.setter
    def categories(self, value: list[Any]) -> None:
        """Setter for categories."""
        self._categories = value

    def get_desc_id(self, description: str) -> str:
        """
        Return the category id url for passed category name.

        :param description: name of category to find

        :return: id url of the category
        :raises ValueError: if category not found
        """
        for cat in self.categories:
            if description.lower() in cat.description.lower():
                url: str = cat.url
                return url
        message = f"Category with description '{description}' not found."
        raise ValueError(message)

    def get_desc_nominal_code(self, description: str) -> str:
        """
        Return the nominal code for a given category description.

        :param description: The description of the category

        :return: The nominal code of the category
        :raises ValueError: if category not found
        """
        for cat in self.categories:
            if description.lower() in cat.description.lower():
                nominal_code: str = cat.nominal_code
                return nominal_code
        message = f"Category with description '{description}' not found."
        raise ValueError(message)

    def get_nominal_code_id(self, nominal_code: int | str) -> str:
        """
        Get category id url from nominal code.

        :param nominal_code: nominal code of category to find

        :return: id url of the category
        :raises ValueError: if category not found
        """
        for cat in self.categories:
            if str(nominal_code) == cat.nominal_code:
                url: str = cat.url
                return url
        message = f"Category with nominal code '{nominal_code}' not found."
        raise ValueError(message)

    def get_nominal_name(self, nominal_code: int | str) -> str:
        """
        Get category name from nominal code.

        :param nominal_code: nominal code of category to find

        :return: name (description) of the category
        :raises ValueError: if category not found
        """
        for cat in self.categories:
            if str(nominal_code) == cat.nominal_code:
                name: str = cat.description
                return name
        message = f"Category with nominal code '{nominal_code}' not found."
        raise ValueError(message)
