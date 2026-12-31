"""Tests for TikTok Shop request signing."""

from target_tiktok_shop.signing import build_sign_message, generate_sign

# Values from TikTok Shop "Create a hash to sign your test API call" guide.
_APP_KEY = "123456"
_TIMESTAMP = "1234567890"
_PATH = "/authorization/202309/shops"
_APP_SECRET = "abc000def111"
_EXPECTED_MESSAGE = (
    "abc000def111/authorization/202309/shopsapp_key123456timestamp1234567890abc000def111"
)
_EXPECTED_SIGN = "c8767e4fd7a1b48a0ce3fd23197f058159ce11b53f1ae1ad6d1ec931a1da5540"


def test_build_sign_message_matches_docs_example() -> None:
    message = build_sign_message(
        _PATH,
        {"app_key": _APP_KEY, "timestamp": _TIMESTAMP},
        _APP_SECRET,
    )
    assert message == _EXPECTED_MESSAGE


def test_generate_sign_matches_docs_example() -> None:
    sign = generate_sign(
        _PATH,
        {"app_key": _APP_KEY, "timestamp": _TIMESTAMP},
        _APP_SECRET,
    )
    assert sign == _EXPECTED_SIGN


def test_params_are_sorted_alphabetically() -> None:
    # timestamp before app_key in insertion order; signing must sort by name.
    sign = generate_sign(
        _PATH,
        {"timestamp": _TIMESTAMP, "app_key": _APP_KEY},
        _APP_SECRET,
    )
    assert sign == _EXPECTED_SIGN


def test_sign_and_access_token_are_excluded() -> None:
    sign = generate_sign(
        _PATH,
        {
            "access_token": "should-not-be-signed",
            "app_key": _APP_KEY,
            "sign": "previous-sign",
            "timestamp": _TIMESTAMP,
        },
        _APP_SECRET,
    )
    assert sign == _EXPECTED_SIGN


def test_body_is_appended_before_wrapping_secret() -> None:
    body = '{"page_size":20}'
    message = build_sign_message(
        _PATH,
        {"app_key": _APP_KEY, "timestamp": _TIMESTAMP},
        _APP_SECRET,
        body=body,
    )
    assert message == (
        f"{_APP_SECRET}{_PATH}app_key{_APP_KEY}timestamp{_TIMESTAMP}{body}{_APP_SECRET}"
    )
    assert (
        generate_sign(
            _PATH,
            {"app_key": _APP_KEY, "timestamp": _TIMESTAMP},
            _APP_SECRET,
            body=body,
        )
        != _EXPECTED_SIGN
    )
