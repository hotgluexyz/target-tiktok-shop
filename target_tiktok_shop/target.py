"""TikTokShop target class."""

from __future__ import annotations

from hotglue_singer_sdk import typing as th
from hotglue_singer_sdk.target_sdk.target import TargetHotglue
from target_tiktok_shop.auth import TikTokShopAuthenticator
from target_tiktok_shop.sinks import ProductsSink


class TargetTikTokShop(TargetHotglue):
    """Target for TikTokShop."""

    name = "target-tiktok-shop"
    SINK_TYPES = [ProductsSink]

    config_jsonschema = th.PropertiesList(
        th.Property(
            "client_id",
            th.StringType,
            required=False,
            description="TikTok Shop App Key",
        ),
        th.Property(
            "client_secret",
            th.StringType,
            required=False,
            description="TikTok Shop App Secret (used to sign API requests)",
        ),
        th.Property(
            "app_key",
            th.StringType,
            required=False,
            description="Legacy name for client_id",
        ),
        th.Property(
            "app_secret",
            th.StringType,
            required=False,
            description="Legacy name for client_secret",
        ),
        th.Property(
            "refresh_token",
            th.StringType,
            required=True,
            description="OAuth refresh token used to obtain a new access token",
        ),
        th.Property(
            "access_token",
            th.StringType,
            required=False,
            description="Seller access token sent as x-tts-access-token (refreshed when expired)",
        ),
        th.Property(
            "expires_in",
            th.IntegerType,
            required=False,
            description="Unix timestamp when the current access token expires",
        ),
        th.Property(
            "shop_id",
            th.StringType,
            required=False,
            description="TikTok Shop ID (selects cipher when multiple shops are authorized)",
        ),
        th.Property(
            "shop_cipher",
            th.StringType,
            required=False,
            description=(
                "Optional shop cipher override. When unset, resolved from "
                "GET /authorization/202309/shops."
            ),
        ),
        th.Property(
            "api_url",
            th.StringType,
            required=False,
            description="Base URL for the TikTok Shop API",
            default="https://open-api.tiktokglobalshop.com",
        ),
    ).to_dict()

    @classmethod
    def access_token_support(cls, connector=None):
        """Return the authenticator class and OAuth token endpoint."""
        return (
            TikTokShopAuthenticator,
            "https://auth.tiktok-shops.com/api/token/refreshToken",
        )


if __name__ == "__main__":
    TargetTikTokShop.cli()
