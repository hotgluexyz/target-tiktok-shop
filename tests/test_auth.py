"""Tests for the app credentials used in signed requests."""

from __future__ import annotations

import time
from unittest.mock import MagicMock, patch

import pytest
from hotglue_etl_exceptions import InvalidCredentialsError

from target_tiktok_shop.signing import generate_sign
from target_tiktok_shop.sinks import ProductsSink
from target_tiktok_shop.target import TargetTikTokShop

OAUTH = {"client_id": "oauth-key", "client_secret": "oauth-secret"}
LEGACY = {"app_key": "legacy-key", "app_secret": "legacy-secret"}
SHOPS_PATH = "/authorization/202309/shops"


def _request_shops(credentials: dict) -> dict:
    config = {
        **credentials,
        "refresh_token": "rt",
        "access_token": "at",
        "expires_in": int(time.time()) + 3600,
    }
    sink = ProductsSink(TargetTikTokShop(config=config), "Products", {"properties": {}}, ["id"])
    response = MagicMock(status_code=200)
    response.json.return_value = {"code": 0, "data": {}}
    with patch("requests.request", return_value=response) as request:
        sink.request_api("GET", SHOPS_PATH)
    return request.call_args.kwargs["params"]


@pytest.mark.parametrize(
    ("credentials", "expected_key", "expected_secret"),
    [
        (OAUTH, "oauth-key", "oauth-secret"),
        (LEGACY, "legacy-key", "legacy-secret"),
        ({**LEGACY, **OAUTH}, "oauth-key", "oauth-secret"),
        ({**LEGACY, "client_id": "oauth-key"}, "legacy-key", "legacy-secret"),
    ],
)
def test_requests_are_signed_with_one_credential_pair(
    credentials: dict, expected_key: str, expected_secret: str
) -> None:
    params = _request_shops(credentials)

    assert params["app_key"] == expected_key
    assert params["sign"] == generate_sign(SHOPS_PATH, params, expected_secret)


def test_incomplete_credentials_raise_a_clear_error() -> None:
    with pytest.raises(InvalidCredentialsError, match="client_id and client_secret"):
        _request_shops({"app_key": "legacy-key", "client_secret": "oauth-secret"})
