# target-tiktok-shop

`target-tiktok-shop` is a Singer target for **TikTokShop**, built with the [Hotglue Singer SDK](https://github.com/hotgluexyz/HotglueSingerSDK) (`TargetHotglue`, HTTP sinks, SDK authenticators).

This project was generated from the Hotglue target cookiecutter with:

| Option | Value |
|--------|--------|
| `auth_method` | `OAuth2` |
| `sinks` | `Products | record` |
| `base_url` | `https://open-api.tiktokglobalshop.com` |

## Project layout

| Path | Role |
|------|------|
| `target_tiktok_shop/target.py` | `TargetTikTokShop` — config schema, `SINK_TYPES`, optional `default_sink_class` and `access_token_support` |
| `target_tiktok_shop/client.py` | `TikTokShopSink` base class, `RecordSink` / `BatchSink` stubs, `authenticator` |
| `target_tiktok_shop/sinks.py` | Per-stream sink classes (`FallbackSink` or named `*Sink` classes) |
| `target_tiktok_shop/auth.py` | Present only when generated with **OAuth2** (removed by cookiecutter hook otherwise) |
| `.secrets/config.json` | Sample config matching your `auth_method` |

## Configuration

Settings are defined in `config_jsonschema` on `TargetTikTokShop` in `target_tiktok_shop/target.py`.

| Setting | Type | Required | Default | Description |
|---------|------|----------|---------|-------------|
| `client_id` | string | yes* | — | TikTok Shop App Key |
| `client_secret` | string | yes* | — | TikTok Shop App Secret (signs requests). Sensitive. |
| `app_key` | string | no | — | Legacy name for `client_id` |
| `app_secret` | string | no | — | Legacy name for `client_secret`. Sensitive. |
| `refresh_token` | string | yes | — | OAuth refresh token. Sensitive. |
| `access_token` | string | no | — | Seller access token (`x-tts-access-token`); refreshed when expired. Sensitive. |
| `expires_in` | integer | no | — | Unix timestamp when the current access token expires |
| `shop_id` | string | no | — | TikTok Shop ID (selects cipher when multiple shops are authorized) |
| `shop_cipher` | string | no | — | Optional shop cipher override; otherwise from Get Authorized Shops |
| `api_url` | string | no | `https://open-api.tiktokglobalshop.com` | Base URL for the API |

\* Existing configs can use `app_key` and `app_secret` instead. When both pairs are set, `client_id` and `client_secret` are used.

Inspect the live schema:

```bash
target-tiktok-shop --about
target-tiktok-shop --about --format=markdown
```

Local secrets: edit `.secrets/config.json`.

## Authentication

Token refresh uses `POST https://auth.tiktok-shops.com/api/token/refreshToken` with a JSON body (`app_key`, `app_secret`, `refresh_token`, `grant_type`). API requests send the seller token as `x-tts-access-token` (see `TikTokShopAuthenticator` in `auth.py`).

HTTP calls use `base_url` on `TikTokShopSink` (`https://open-api.tiktokglobalshop.com` unless you change it in `client.py`).

## Sinks

Sinks are declared at scaffold time as `StreamName | record` or `StreamName | batch`, comma-separated.

Generated with: `Products | record`
**Named sinks:** `sinks.py` defines one class per stream; `target.py` registers them in `SINK_TYPES`. Implement `endpoint` (and request logic) per sink in `sinks.py` / overrides on `client.py` bases.

Shared HTTP behavior lives in `client.py` (`TikTokShopRecordSink` / `TikTokShopBatchSink` as generated).

## Usage

```bash
target-tiktok-shop --version
target-tiktok-shop --help
tap-smoke-test | target-tiktok-shop --config /path/to/config.json
```

## Developer setup

Prerequisites: Python 3.10+, [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
uv run target-tiktok-shop --help
tox -e lint    # ruff check + format
```

For implementation notes and conventions, see `AGENTS.md` (or `CLAUDE.md` if that was selected at generation).

## References

- [Hotglue Singer SDK](https://github.com/hotgluexyz/HotglueSingerSDK)
