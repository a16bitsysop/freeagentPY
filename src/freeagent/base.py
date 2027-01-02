"""Base class the other class inherit from."""

from __future__ import annotations

import logging
import secrets
import time
from typing import TYPE_CHECKING, Any
from webbrowser import open as open_browser

from requests_oauthlib import OAuth2Session

from .oauth_callback import callback_port, receive_oauth_code, redirect_uri
from .utils import (
    log_or_print,
    make_dataclass_from_dict,
    serialize_for_api,
    singularize,
)

if TYPE_CHECKING:
    from collections.abc import Callable

DEFAULT_API_BASE_URL = "https://api.freeagent.com/v2/"
OAUTH_CALLBACK_PATH = "/callback"
MAX_RATE_LIMIT_RETRIES = 3
HTTP_OK = 200
HTTP_CREATED = 201
HTTP_TOO_MANY_REQUESTS = 429

logger = logging.getLogger(__name__)


class FreeAgentBase:
    """Common functions used in other classes."""

    def __init__(
        self,
        api_base_url: str = DEFAULT_API_BASE_URL,
    ) -> None:
        """
        Initialize the base class.

        :param api_base_url: the url to use for requests, defaults to normal but can be
            changed to sandbox
        """
        self.api_base_url = api_base_url
        self.session: OAuth2Session | None = None

    # pylint: disable=too-many-locals
    def authenticate(
        self,
        oauth_ident: str,
        oauth_secret: str,
        save_token_cb: Callable[[Any], None],
        token: dict[str, Any] | None = None,
    ) -> None:
        """
        Authenticate with the freeagent API.

        :param oauth_ident: oauth identifier from the freeagent dev dashboard
        :param oauth_secret: oauth secret from the freeagent dev dashboard
        :param save_token_cb: function to call when the token is refreshed to save it
        :param token: initial token, or None

        :raises RuntimeError: if the browser callback is not received in time
        :raises ValueError: if neither oauth_secret nor token is provided
        """
        token_url = self.api_base_url + "token_endpoint"
        port = callback_port()
        callback_uri = redirect_uri(port=port, callback_path=OAUTH_CALLBACK_PATH)
        state = secrets.token_urlsafe(32)

        extra = {"client_id": oauth_ident, "client_secret": oauth_secret}

        if token:
            oauth = OAuth2Session(
                oauth_ident,
                token=token,
                redirect_uri=callback_uri,
                auto_refresh_url=token_url,
                auto_refresh_kwargs=extra,
                token_updater=save_token_cb,
            )
        elif oauth_secret:
            oauth = OAuth2Session(
                oauth_ident,
                redirect_uri=callback_uri,
                scope=[self.api_base_url],
            )
            auth_url, _ = oauth.authorization_url(
                self.api_base_url + "approve_app",
                state=state,
            )
            # warning so it is still shown if the application has not set up logging
            logger.warning("🔐 Open this URL and authorise the app: %s", auth_url)
            open_browser(auth_url)

            auth_code = receive_oauth_code(state, port=port)
            if auth_code is None:
                message = (
                    "No browser callback received. Check that the redirect URI "
                    f"{callback_uri} is registered for this app and that the "
                    "browser returned to localhost."
                )
                raise RuntimeError(message)

            # The code is exchanged directly, as oauthlib refuses to parse an
            # authorization response that is not https and a loopback redirect
            # is http by design. receive_oauth_code has already checked state.
            token = oauth.fetch_token(
                token_url,
                code=auth_code,
                client_secret=oauth_secret,
            )
            save_token_cb(token)
        else:
            message = "Need oauth_secret, or oauth_token"
            raise ValueError(message)

        self.session = oauth
        self.session.headers.update(
            {
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )

        # Get user info and log it
        user_info = self.get_api("users/me")
        first_name = user_info[0].user["first_name"]
        last_name = user_info[0].user["last_name"]
        log_or_print(
            logger,
            "✅ Authenticated with FreeAgent! User info: %s %s\n",
            first_name,
            last_name,
        )

    def _request(self, method: str, url: str, **kwargs: Any) -> Any:  # noqa: ANN401
        """
        Send a request, waiting as long as freeagent asks when rate limited.

        :param method: session method to call: get, put or post
        :param url: complete url for the request

        :return: the response, still a 429 if the retries ran out
        """
        send = getattr(self.session, method)
        response = send(url, **kwargs)
        for _ in range(MAX_RATE_LIMIT_RETRIES):
            if response.status_code != HTTP_TOO_MANY_REQUESTS:
                break
            delay = int(response.headers["Retry-After"])
            logger.warning("⏳ FreeAgent rate limit reached, waiting %s seconds", delay)
            time.sleep(delay)
            response = send(url, **kwargs)
        return response

    def serialize_for_api(self, obj: Any) -> dict[str, Any]:  # noqa: ANN401
        """
        Convert dataclasses or dicts into plain API-compatible dicts.

        Decimal, date and datetime values become strings.

        :param obj: dataclass or dict to convert

        :return: API-compatible dict
        """
        return serialize_for_api(obj)

    def get_api(self, endpoint: str, params: dict[str, Any] | None = None) -> list[Any]:
        """
        Perform an API get request, handling pagination.

        :param endpoint: end part of the endpoint URL
        :param params: dict of "Name": Value entries for request to process into URL

        :return: A list of dataclass instances
        """
        if params is None:
            params = {}
        params = dict(params)

        per_page = 100
        params["per_page"] = per_page
        params["page"] = 1

        response = self._request("get", self.api_base_url + endpoint, params=params)
        response.raise_for_status()
        json_data = response.json()

        key = endpoint.rsplit("/", maxsplit=1)[-1]
        class_name = singularize(key)

        if not isinstance(json_data, dict) or key not in json_data:
            return [make_dataclass_from_dict(class_name, json_data)]

        if isinstance(json_data[key], dict):
            return [make_dataclass_from_dict(class_name, json_data[key])]

        items = [
            make_dataclass_from_dict(class_name, item)
            for item in json_data.get(key, [])
        ]

        if len(items) == per_page:
            page = 2
            while True:
                params["page"] = page
                response = self._request(
                    "get",
                    self.api_base_url + endpoint,
                    params=params,
                )
                response.raise_for_status()
                json_data = response.json()

                if key in json_data:
                    current_items = json_data[key]
                    items.extend(
                        [
                            make_dataclass_from_dict(class_name, item)
                            for item in current_items
                        ],
                    )

                    if len(current_items) < per_page:
                        break
                else:
                    break

                page += 1

        return items

    def put_api(self, url: str, root: str, updates: Any) -> None:  # noqa: ANN401
        """
        Perform an API put request.

        :param url: complete url for put request
        :param root: first part of payload
        :param updates: second part of payload

        :raises RuntimeError: if put request fails
        """
        payload = {root: updates}
        response = self._request("put", url, json=payload)
        if response.status_code != HTTP_OK:
            message = f"PUT failed {response.status_code}: {response.text}"
            raise RuntimeError(message)

    def post_api(
        self,
        endpoint: str,
        root: str,
        payload: Any,  # noqa: ANN401
    ) -> dict[str, Any]:
        """
        Perform an API post request.

        :param endpoint: end part of url endpoint
        :param root: first part of payload
        :param payload: second part of payload

        :raises RuntimeError: if post request fails
        """
        data = {root: payload}
        response = self._request("post", self.api_base_url + endpoint, json=data)
        if response.status_code not in (HTTP_OK, HTTP_CREATED):
            message = f"POST failed {response.status_code}: {response.text}"
            raise RuntimeError(message)
        result: dict[str, Any] = response.json()
        return result
