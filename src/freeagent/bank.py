"""The BankAPI class, which retrieves information about bank accounts on freeagent."""

from __future__ import annotations

import logging
from base64 import b64encode
from typing import TYPE_CHECKING, Any

from rich.console import Console
from rich.table import Table

from .payload import ExplanationPayload, UpdatePayload
from .utils import log_or_print, serialize_for_api

if TYPE_CHECKING:
    from pathlib import Path

    from . import FreeAgent

logger = logging.getLogger(__name__)


class BankAPI:
    """Retrieve information about bank accounts on freeagent."""

    def __init__(self, parent: FreeAgent) -> None:
        """
        Initialize the BankAPI class.

        :param parent: the main FreeAgent instance
        """
        self.parent = parent  # the main FreeAgent instance

    def _check_file_size(self, path: Path) -> int:
        """
        Check the file size for attaching files to explanations.

        :param path: pathlike Path of the file to check

        :return: filesize in bytes
        :raises ValueError: if the filesize is larger than 5MB (freeagent limit)
        """
        max_attachment_size = 5 * 1024 * 1024  # 5 MB
        size = path.stat().st_size
        if size > max_attachment_size:
            message = f"Attachment too large ({size} bytes). Max allowed is 5 MB."
            raise ValueError(message)
        return size

    def _encode_file_base64(self, path: Path) -> str:
        """
        Encode the passed file as base64 after checking size.

        :param path: pathlike Path of the file to encode

        :return: string of the encoded file
        """
        self._check_file_size(path)
        with path.open("rb") as f:
            return b64encode(f.read()).decode("utf-8")

    def _get_filetype(self, filename: Path) -> str:
        """
        Guess the filetype based on dot extension of name.

        :param filename: pathlike Path of the file to guess

        :return: string of the filetype
        :raises ValueError: if file is not a type supported by freeagent
        """
        allowed_types = {
            ".pdf": "application/x-pdf",
            ".png": "image/x-png",
            ".jpeg": "image/jpeg",
            ".jpg": "image/jpeg",
            ".gif": "image/gif",
        }
        # Guess FreeAgent content type
        content_type = allowed_types.get(filename.suffix.lower())
        if not content_type:
            message = f"Unsupported file type for FreeAgent: {filename.suffix}"
            raise ValueError(message)

        return content_type

    def _attachment_data(
        self,
        path: Path,
        description: str | None = None,
    ) -> dict[str, str]:
        """
        Build the attachment entry freeagent expects for a file.

        :param path: path of the file to attach
        :param description: optional description to use for the file on freeagent

        :return: dict of the attachment
        """
        return {
            "data": self._encode_file_base64(path),
            "file_name": path.name,
            "content_type": self._get_filetype(path),
            "description": description or "Attachment",
        }

    def _upload_attachment(self, url: str, attachment: dict[str, str]) -> None:
        """
        Upload an attachment to an existing explanation on freeagent.

        :param url: url of the bank transaction explanation
        :param attachment: dict of the attachment
        """
        endpoint = url.removeprefix(self.parent.api_base_url)
        self.parent.post_api(f"{endpoint}/attachments", "attachments", [attachment])

    def add_attachment(
        self,
        url: str,
        path: Path,
        description: str | None = None,
    ) -> None:
        """
        Attach a file to an explanation which is already on freeagent.

        :param url: url attribute of the bank transaction explanation
        :param path: path of the file to attach
        :param description: optional description to use for the file on freeagent
        """
        self._upload_attachment(url, self._attachment_data(path, description))

    def attach_file_to_explanation(
        self,
        payload: ExplanationPayload,
        path: Path,
        description: str | None = None,
    ) -> None:
        """
        Attach a file to an existing ExplanationPayload.

        freeagent supports:

        - image/x-png
        - image/jpeg
        - image/jpg
        - image/gif
        - application/x-pdf

        :param payload: ExplanationPayload to add the file to
        :param path: path of the file to attach
        :param description: optional description to use for the file on freeagent
        """
        payload.attachment = self._attachment_data(path, description)

    def explain_transaction(
        self,
        tx_obj: ExplanationPayload,
        printout: bool = True,
        dryrun: bool = False,
    ) -> None:
        """
        Post the explanation to freeagent in the passed ExplanationPayload tx_obj.

        :param tx_obj: ExplanationPayload to use
        :param printout: Log the description and gross value
        :param dryrun: if True then do not post to freeagent, only log details
        """
        json_data = serialize_for_api(tx_obj)
        # attachments are ignored here, they have their own endpoint
        attachment = json_data.pop("attachment", None)

        if printout:
            log_or_print(
                logger,
                "%s %s",
                json_data.get("description"),
                json_data.get("gross_value"),
            )
        if not dryrun:
            response = self.parent.post_api(
                "bank_transaction_explanations",
                "bank_transaction_explanation",
                json_data,
            )
            if attachment:
                url = response["bank_transaction_explanation"]["url"]
                self._upload_attachment(url, attachment)

    def explain_update(
        self,
        url: str,
        tx_obj: ExplanationPayload,
        printout: bool = True,
        dryrun: bool = False,
    ) -> None:
        """
        Update an existing explanation on freeagent with the passed url.

        :param url: url attribute of the bank transaction explanation to change
        :param tx_obj: ExplanationPayload to use for updating the explanation
        :param printout: Log the description and gross value
        :param dryrun: if True then do not post to freeagent, only log details
        """
        json_data = serialize_for_api(tx_obj)
        attachment = json_data.pop("attachment", None)

        if printout:
            log_or_print(
                logger,
                "%s %s",
                json_data.get("description"),
                json_data.get("gross_value"),
            )
        if not dryrun:
            self.parent.put_api(url, "bank_transaction_explanation", json_data)
            if attachment:
                self._upload_attachment(url, attachment)

    def _transaction_account_name(self, url: str) -> str:
        """
        Return the name of the bank account holding a bank transaction.

        :param url: url of the bank transaction

        :return: name of the bank account
        """
        bank_tx = self.parent.get_api(url.removeprefix(self.parent.api_base_url))
        bank_uri = bank_tx[0].bank_transaction["bank_account"]
        return self.parent.bank_account.get_name_by_uri(bank_uri)

    def explain_list(
        self,
        items: list[ExplanationPayload | UpdatePayload],
        dryrun: bool = False,
        separator: str | None = None,
    ) -> None:
        """
        Iterate through a list of UpdatePayload or ExplanationPayload.

        Calls explain_update or explain_transaction for each item.

        :param items: list of UpdatePayload or ExplanationPayload objects
        :param dryrun: if True then do not post to freeagent, only print details
        :param separator: optional string to replace with newlines in description
            for table output
        """
        table = Table(title="Explanation for transaction")
        table.add_column("Date", style="cyan", no_wrap=True)
        table.add_column("Description", style="magenta")
        table.add_column("Amount", justify="right", style="green")
        table.add_column("Category", style="yellow")
        table.add_column("Type", style="blue")

        # new items usually share one bank transaction, so only look each up once
        account_names: dict[str, str] = {}

        for item in items:
            if isinstance(item, UpdatePayload):
                payload = item.payload
                desc = "Update"
                bank = self.parent.get_api(
                    item.url.removeprefix(self.parent.api_base_url),
                )
                update = self.parent.bank_account.get_name_by_uri(
                    bank[0].bank_transaction_explanation["bank_account"],
                )
                table.title = f"Explanation for {update} transaction"
                self.explain_update(item.url, payload, printout=False, dryrun=dryrun)

            elif isinstance(item, ExplanationPayload):
                payload = item
                desc = "New"
                if payload.bank_transaction:
                    if payload.bank_transaction not in account_names:
                        account_names[payload.bank_transaction] = (
                            self._transaction_account_name(payload.bank_transaction)
                        )
                    update = account_names[payload.bank_transaction]
                    table.title = f"Explanation for {update} transaction"
                self.explain_transaction(item, printout=False, dryrun=dryrun)

            else:
                # The item is of an unknown type, not an argument of the wrong type
                message = f"Unknown item type: {type(item)}"
                raise ValueError(message)  # noqa: TRY004

            if getattr(payload, "transfer_bank_account", None):
                category_display = "Transfer"
            else:
                category_display = self.parent.category.get_nominal_name(
                    payload.nominal_code,
                )
            description = (
                (payload.description or "").replace(separator, "\n")
                if separator
                else payload.description
            )
            table.add_row(
                str(payload.dated_on),
                description,
                str(payload.gross_value),
                category_display,
                desc,
            )
        console = Console()
        console.print(table)

    def get_unexplained_transactions(self, account_id: str) -> list[Any]:
        """
        Return the unexplained transactions for the bank account with id of account_id.

        :param account_id: account id to use, or the whole url

        :return: list of the unexplained transactions
        """
        if not account_id.startswith("http"):
            account_id = f"{self.parent.api_base_url}bank_accounts/{account_id}"

        params = {"bank_account": account_id, "view": "unexplained"}
        return self.parent.get_api("bank_transactions", params)
