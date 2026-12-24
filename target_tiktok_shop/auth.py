"""Authentication helpers for TikTokShop."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

import requests
from hotglue_etl_exceptions import InvalidCredentialsError
from hotglue_singer_sdk.target_sdk.auth import OAuthAuthenticator

if TYPE_CHECKING:
    from collections.abc import Mapping

# Absolute Unix expiry timestamps are well above this; relative TTLs are not.
_ABSOLUTE_EXPIRY_THRESHOLD = 1_000_000_000
# Refresh this many seconds before the absolute expiry.
_TOKEN_EXPIRY_SKEW_SECONDS = 120


def get_app_credentials(config: Mapping[str, Any]) -> tuple[str, str]:
    """Return the app key and secret, preferring the names Hotglue saves after OAuth."""
    for key_name, secret_name in (("client_id", "client_secret"), ("app_key", "app_secret")):
        if config.get(key_name) and config.get(secret_name):
            return config[key_name], config[secret_name]
    msg = (
        "Missing TikTok Shop app credentials: set client_id and client_secret, "
        "or app_key and app_secret."
    )
    raise InvalidCredentialsError(msg)


class TikTokShopAuthenticator(OAuthAuthenticator):
    """OAuth refresh-token authenticator for TikTok Shop.

    Refreshes via ``GET /api/v2/token/refresh`` and attaches the seller
    access token as ``x-tts-access-token`` (not a Bearer header).
    """

    def __init__(
        self,
        target: Any,
        state: dict[str, Any],
        auth_endpoint: str | None = None,
    ) -> None:
        """Initialize the authenticator.

        Args:
            target: The Singer target instance.
            state: Authentication state.
            auth_endpoint: Token endpoint URL (from ``target.access_token_support``).
        """
        super().__init__(target, state, auth_endpoint=auth_endpoint)

    @property
    def oauth_request_body(self) -> dict:
        """Query params for ``GET /api/v2/token/refresh``."""
        refresh_token = self._config.get("refresh_token")
        if not refresh_token:
            msg = "Missing refresh_token in config; cannot refresh TikTok Shop access token."
            raise InvalidCredentialsError(msg)
        app_key, app_secret = get_app_credentials(self._config)
        return {
            "app_key": app_key,
            "app_secret": app_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }

    @property
    def auth_headers(self) -> dict:
        """Attach the seller access token as ``x-tts-access-token``."""
        if not self.is_token_valid():
            self.update_access_token()
        return {"x-tts-access-token": self._config.get("access_token")}

    def is_token_valid(self) -> bool:
        """Return whether the cached access token is still usable."""
        access_token = self._config.get("access_token")
        expires_in = self._config.get("expires_in")
        if not access_token or expires_in is None:
            return False
        now = round(datetime.now(tz=timezone.utc).timestamp())
        return int(expires_in) - now >= _TOKEN_EXPIRY_SKEW_SECONDS

    def _update_access_token_locally(self) -> None:
        """Refresh tokens using TikTok Shop's v2 token endpoint."""
        self.logger.info(
            "OAuth request - endpoint: %s, grant_type: refresh_token",
            self._auth_endpoint,
        )
        try:
            token_response = requests.get(
                self._auth_endpoint,
                params=self.oauth_request_body,
                timeout=30,
            )
        except requests.RequestException:
            # The original error includes the URL, which contains the app secret.
            msg = "Unable to reach the TikTok Shop token endpoint."
            raise requests.ConnectionError(msg) from None

        if not token_response.ok:
            self.state.update({"auth_error_response": token_response.text})
            msg = (
                f"Failed OAuth login, HTTP status {token_response.status_code}, "
                f"response was '{token_response.text}'."
            )
            raise InvalidCredentialsError(msg)

        token_json = token_response.json()
        if token_json.get("code") not in (0, None):
            self.state.update({"auth_error_response": token_json})
            msg = f"Failed OAuth login, response was '{token_response.text}'."
            raise InvalidCredentialsError(msg)

        data = token_json.get("data") or token_json
        access_token = data.get("access_token")
        if not access_token:
            msg = f"OAuth response missing access_token: '{token_response.text}'."
            raise InvalidCredentialsError(msg)

        self.logger.info("OAuth authorization attempt was successful.")
        self.access_token = access_token
        self._config["access_token"] = access_token

        now = round(datetime.now(tz=timezone.utc).timestamp())
        expires = data.get("access_token_expire_in", data.get("expires_in"))
        if expires is None:
            self._config["expires_in"] = None
        else:
            expires_int = int(expires)
            # TikTok returns an absolute Unix expiry; standard OAuth uses relative seconds.
            if expires_int < _ABSOLUTE_EXPIRY_THRESHOLD:
                self._config["expires_in"] = expires_int + now
            else:
                self._config["expires_in"] = expires_int

        if data.get("refresh_token"):
            self.logger.info("OAuth refresh token was rotated and persisted.")
            self._config["refresh_token"] = data["refresh_token"]

        if self._config_file_path:
            with Path(self._config_file_path).open("w", encoding="utf-8") as outfile:
                json.dump(self._config, outfile, indent=4)
