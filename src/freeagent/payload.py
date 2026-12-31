"""Payload dataclasses used by this module."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from datetime import date
    from decimal import Decimal


@dataclass
class ExplanationPayload:
    """dataclass used to store data for functions."""

    nominal_code: str  # Required
    dated_on: date  # Required
    gross_value: Decimal  # Required
    description: str | None = None  # Optional
    bank_transaction: str | None = None  # Required for new explanations
    attachment: dict[str, str] | None = None
    transfer_bank_account: str | None = None


@dataclass
class UpdatePayload:
    """dataclass used for updating an existing explanation."""

    url: str
    payload: ExplanationPayload
