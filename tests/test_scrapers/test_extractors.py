from __future__ import annotations

from src.scrapers.competitor_extractors import extract_prices
from src.shared.models import Category

COMPETITOR_A_HTML = """
<html>
<body>
<div class="product-tile">
  <span class="product-name">Winter Jacket Pro</span>
  <span class="sales-price"><span class="value">$89.99</span></span>
  <span class="original-price"><span class="value">$129.99</span></span>
</div>
<div class="product-tile">
  <span class="product-name">Down Parka</span>
  <span class="sales-price"><span class="value">$149.99</span></span>
</div>
</body>
</html>
"""

SELECTORS_A = {
    "product_card": ".product-tile",
    "product_name": ".product-name",
    "price": ".sales-price .value",
    "original_price": ".original-price .value",
}


class TestCompetitorExtractors:
    def test_extract_prices_from_valid_html(self):
        results = extract_prices(
            competitor_name="CompetitorA",
            category=Category.OUTERWEAR,
            html=COMPETITOR_A_HTML,
            selectors=SELECTORS_A,
            base_url="https://competitora.com",
            raw_html_hash="abc123",
        )
        assert len(results) == 2
        assert results[0].product_name == "Winter Jacket Pro"
        assert results[0].price == 89.99
        assert results[1].product_name == "Down Parka"
        assert results[1].price == 149.99
        assert all(r.category == Category.OUTERWEAR for r in results)
        assert all(r.competitor_name == "CompetitorA" for r in results)

    def test_extract_prices_empty_html(self):
        results = extract_prices(
            competitor_name="Test",
            category=Category.ACCESSORIES,
            html="<html></html>",
            selectors=SELECTORS_A,
            base_url="https://test.com",
            raw_html_hash="empty",
        )
        assert len(results) == 0

    def test_extract_prices_missing_name(self):
        html = '<div class="product-tile"><span class="sales-price"><span class="value">$10</span></span></div>'
        results = extract_prices(
            competitor_name="Test",
            category=Category.SPORTSWEAR,
            html=html,
            selectors=SELECTORS_A,
            base_url="https://test.com",
            raw_html_hash="no-name",
        )
        assert len(results) == 0

    def test_sku_derivation(self):
        results = extract_prices(
            competitor_name="CompX",
            category=Category.OUTERWEAR,
            html=COMPETITOR_A_HTML,
            selectors=SELECTORS_A,
            base_url="https://compx.com",
            raw_html_hash="sku-test",
        )
        assert results[0].sku.startswith("compx-")
        assert "winter-jacket-pro" in results[0].sku
