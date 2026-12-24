"""HTTP client and sink base classes for TikTokShop."""

from __future__ import annotations

import json
import mimetypes
import time
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import unquote, urlparse

import requests
from hotglue_singer_sdk.exceptions import FatalAPIError
from hotglue_singer_sdk.target_sdk.client import HotglueBaseSink, HotglueSink

from target_tiktok_shop.auth import get_app_credentials
from target_tiktok_shop.signing import generate_sign

_SHOPS_ENDPOINT = "/authorization/202309/shops"
_IMAGE_UPLOAD_ENDPOINT = "/product/202309/images/upload"
_DEFAULT_API_URL = "https://open-api.tiktokglobalshop.com"


class TikTokShopSink(HotglueBaseSink):
    """TikTokShop base target sink class."""

    auth_state: dict[str, Any] = {}

    @property
    def base_url(self) -> str:
        """Return the API URL root, configurable via ``api_url``."""
        return self.config.get("api_url", _DEFAULT_API_URL)

    @property
    def authenticator(self) -> Any:
        authenticator_cls, auth_endpoint = self._target.access_token_support(self._target)
        return authenticator_cls(self._target, self.auth_state, auth_endpoint)

    @property
    def shop_cipher(self) -> str:
        """Return shop_cipher from config or Get Authorized Shops."""
        cached = getattr(self, "_shop_cipher", None)
        if cached:
            return cached

        configured = self.config.get("shop_cipher")
        if configured:
            self._shop_cipher = str(configured)
            return self._shop_cipher

        self._shop_cipher = self._resolve_shop_cipher()
        return self._shop_cipher

    def _resolve_shop_cipher(self) -> str:
        """Fetch authorized shops and pick cipher for configured shop_id."""
        response = self.request_api("GET", _SHOPS_ENDPOINT)
        payload = response.json()
        shops = (payload.get("data") or {}).get("shops") or []
        if not shops:
            msg = f"No authorized shops returned from {_SHOPS_ENDPOINT}: {payload}"
            raise FatalAPIError(msg)

        configured_shop_id = self.config.get("shop_id")
        if configured_shop_id:
            for shop in shops:
                if str(shop.get("id")) == str(configured_shop_id):
                    cipher = shop.get("cipher")
                    if cipher:
                        return str(cipher)
            msg = (
                f"Configured shop_id {configured_shop_id!r} not found in authorized "
                f"shops: {[shop.get('id') for shop in shops]}"
            )
            raise FatalAPIError(msg)

        cipher = shops[0].get("cipher")
        if not cipher:
            msg = f"Authorized shop response missing cipher: {payload}"
            raise FatalAPIError(msg)
        return str(cipher)

    def _signed_params(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        *,
        body: str | None = None,
    ) -> dict[str, Any]:
        """Return query params with app_key, timestamp, and sign filled in."""
        app_key, app_secret = get_app_credentials(self.config)
        signed = dict(params or {})
        signed.setdefault("app_key", app_key)
        signed.setdefault("timestamp", str(int(time.time())))
        signed["sign"] = generate_sign(
            path,
            signed,
            app_secret,
            body=body,
        )
        return signed

    def _request(
        self,
        http_method: str,
        endpoint: str,
        params: dict | None = None,
        request_data: Any = None,
        headers: dict | None = None,
        verify: bool = True,
    ) -> requests.Response:
        """Send a signed TikTok Shop request with app_key, timestamp, and sign."""
        params = dict(params or {})
        headers = dict(headers or {})
        headers.update(self.default_headers)
        headers["Content-Type"] = "application/json"

        url = self.url(endpoint)
        path = urlparse(url).path

        # Compact JSON so the signed body matches the bytes we send.
        body_str: str | None = None
        data: bytes | None = None
        if request_data is not None:
            body_str = json.dumps(
                request_data,
                separators=(",", ":"),
                ensure_ascii=False,
            )
            data = body_str.encode("utf-8")

        params = self._signed_params(path, params, body=body_str)

        response = requests.request(
            method=http_method,
            url=url,
            params=params,
            headers=headers,
            data=data,
            verify=verify,
            timeout=self.timeout,
        )
        self.validate_response(response)
        return response

    def request_multipart(
        self,
        endpoint: str,
        *,
        files: dict[str, Any],
        form_data: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> requests.Response:
        """POST a multipart/form-data request (body excluded from signature)."""
        headers = dict(self.default_headers)
        # Let requests set the multipart Content-Type with boundary.
        headers.pop("Content-Type", None)

        url = self.url(endpoint)
        path = urlparse(url).path
        signed_params = self._signed_params(path, params, body=None)

        response = requests.post(
            url,
            params=signed_params,
            headers=headers,
            data=form_data or {},
            files=files,
            timeout=self.timeout,
        )
        self.validate_response(response)
        return response

    def download_image(self, image_url: str) -> tuple[bytes, str, str]:
        """Download an image URL; return ``(content, filename, content_type)``."""
        response = requests.get(image_url, timeout=self.timeout)
        try:
            response.raise_for_status()
        except requests.HTTPError as ex:
            msg = f"Failed to download image from {image_url!r}: {ex}"
            raise FatalAPIError(msg) from ex

        content_type = (response.headers.get("Content-Type") or "image/jpeg").split(";")[
            0
        ].strip()
        filename = PurePosixPath(unquote(urlparse(image_url).path)).name or "image"
        if "." not in filename:
            extension = mimetypes.guess_extension(content_type) or ".jpg"
            filename = f"{filename}{extension}"
        return response.content, filename, content_type

    def upload_product_image(
        self,
        image_bytes: bytes,
        *,
        filename: str,
        content_type: str,
        use_case: str = "MAIN_IMAGE",
    ) -> str:
        """Upload image bytes and return the TikTok Shop image ``uri``."""
        response = self.request_multipart(
            _IMAGE_UPLOAD_ENDPOINT,
            files={
                "data": (filename, image_bytes, content_type),
            },
            form_data={"use_case": use_case},
        )
        uri = (response.json().get("data") or {}).get("uri")
        if not uri:
            msg = f"Image upload response missing uri: {response.text}"
            raise FatalAPIError(msg)
        return str(uri)

    def resolve_image_uri(self, uri: str, *, use_case: str = "MAIN_IMAGE") -> str:
        """Return a TikTok image URI, uploading first when ``uri`` is an HTTP URL."""
        if not uri:
            return uri
        if not uri.startswith(("http://", "https://")):
            return uri

        self.logger.info("Uploading product image from %s (use_case=%s)", uri, use_case)
        image_bytes, filename, content_type = self.download_image(uri)
        return self.upload_product_image(
            image_bytes,
            filename=filename,
            content_type=content_type,
            use_case=use_case,
        )

    def validate_response(self, response: requests.Response) -> None:
        """Validate HTTP status and TikTok Shop business ``code``."""
        super().validate_response(response)
        try:
            payload = response.json()
        except ValueError:
            return

        if not isinstance(payload, dict):
            return

        code = payload.get("code")
        if code not in (0, None):
            msg = (
                f"TikTok Shop API error code={code}: "
                f"{payload.get('message') or response.text}"
            )
            raise FatalAPIError(msg)


class TikTokShopRecordSink(TikTokShopSink, HotglueSink):
    """TikTokShop record target sink class."""

    name = "TikTokShopRecordSink"

    def preprocess_record(self, record: dict, context: dict) -> dict:
        return record

    def upsert_record(self, record: dict, context: dict) -> tuple[str | None, bool, dict]:
        response = self.request_api(
            "POST",
            request_data=record,
            params={"shop_cipher": self.shop_cipher},
        )
        payload = response.json()
        record_id = (payload.get("data") or {}).get("id") or payload.get("id")
        return record_id, True, {}
