"""TikTokShop target sink class, which handles writing streams."""

from __future__ import annotations

from copy import deepcopy

from target_tiktok_shop.client import TikTokShopRecordSink


class ProductsSink(TikTokShopRecordSink):
    """Create products via ``POST /product/202309/products``."""

    name = "Products"
    endpoint = "/product/202309/products"

    def preprocess_record(self, record: dict, context: dict) -> dict:
        """Upload remote main images and replace URIs with TikTok Shop URIs."""
        processed = deepcopy(record)
        main_images = processed.get("main_images")
        if not isinstance(main_images, list):
            return processed

        uploaded: dict[str, str] = {}
        for image in main_images:
            if not isinstance(image, dict):
                continue
            source_uri = image.get("uri")
            if not isinstance(source_uri, str) or not source_uri:
                continue
            if source_uri not in uploaded:
                uploaded[source_uri] = self.resolve_image_uri(
                    source_uri,
                    use_case="MAIN_IMAGE",
                )
            image["uri"] = uploaded[source_uri]

        return processed

    def upsert_record(self, record: dict, context: dict) -> tuple[str | None, bool, dict]:
        """POST the product payload and return the created product_id."""
        response = self.request_api(
            "POST",
            request_data=record,
            params={"shop_cipher": self.shop_cipher},
        )
        payload = response.json()
        product_id = (payload.get("data") or {}).get("product_id")
        return product_id, True, {}
