from __future__ import annotations

import re

from bs4 import BeautifulSoup

from ..shared.logging_config import get_logger
from ..shared.models import Category, CompetitorPrice

logger = get_logger(__name__)


def extract_prices(
    competitor_name: str,
    category: Category,
    html: str,
    selectors: dict[str, str],
    base_url: str,
    raw_html_hash: str,
) -> list[CompetitorPrice]:
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select(selectors["product_card"])
    results: list[CompetitorPrice] = []

    for card in cards:
        try:
            name_el = card.select_one(selectors["product_name"])
            price_el = card.select_one(selectors["price"])
            if not name_el or not price_el:
                continue

            product_name = name_el.get_text(strip=True)
            price_text = re.sub(r"[^\d.]", "", price_el.get_text(strip=True))
            if not price_text:
                continue

            price = float(price_text)
            sku = _derive_sku(competitor_name, product_name)

            results.append(
                CompetitorPrice(
                    competitor_name=competitor_name,
                    product_name=product_name,
                    sku=sku,
                    category=category,
                    price=price,
                    url=f"{base_url}#sku={sku}",
                    raw_html_hash=raw_html_hash,
                )
            )
        except Exception:
            logger.warning("failed to extract product from card", competitor=competitor_name)
            continue

    logger.info("extracted prices", competitor=competitor_name, count=len(results))
    return results


def _derive_sku(competitor_name: str, product_name: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "-", product_name.lower().strip()).strip("-")
    return f"{competitor_name.lower()}-{normalized}"
