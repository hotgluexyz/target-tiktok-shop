"""TikTok Shop API request signing (HMAC-SHA256).

Implements the signature algorithm described in TikTok Shop Partner docs:
https://partner.tiktokshop.com/docv2/page/sign-your-api-request
"""

from __future__ import annotations

import hashlib
import hmac
from typing import Any, Mapping

# Excluded from the signed parameter string per TikTok Shop docs.
_EXCLUDED_PARAMS = frozenset({"sign", "access_token"})


def build_sign_message(
    path: str,
    params: Mapping[str, Any],
    app_secret: str,
    *,
    body: str | None = None,
) -> str:
    """Build the message string that is HMAC-signed.

    1. Sort query parameter names alphabetically (excluding ``sign`` and
       ``access_token``).
    2. Concatenate each sorted ``name`` + ``value``.
    3. Prepend the API path; append the raw request body when present.
    4. Prepend and append the App Secret.
    """
    filtered = {
        str(key): "" if value is None else str(value)
        for key, value in params.items()
        if key not in _EXCLUDED_PARAMS
    }
    sorted_params = "".join(f"{key}{filtered[key]}" for key in sorted(filtered))
    message = f"{path}{sorted_params}"
    if body:
        message = f"{message}{body}"
    return f"{app_secret}{message}{app_secret}"


def generate_sign(
    path: str,
    params: Mapping[str, Any],
    app_secret: str,
    *,
    body: str | None = None,
) -> str:
    """Return the lowercase hex HMAC-SHA256 signature for a request.

    Args:
        path: API path only (e.g. ``/authorization/202309/shops``), no query.
        params: Query parameters for the request. ``sign`` and ``access_token``
            are ignored if present.
        app_secret: TikTok Shop App Secret (HMAC key and message wrap).
        body: Raw request body string when signing a non-GET request; must
            match the body that will be sent exactly.
    """
    message = build_sign_message(path, params, app_secret, body=body)
    return hmac.new(
        app_secret.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
