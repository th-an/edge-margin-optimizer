from __future__ import annotations

import pydantic
import pytest

from src.shared.models import (
    AnalogueResult,
    Category,
    CompetitorPrice,
    ElasticityOutput,
    PipelineReport,
    POSRecord,
)


class TestCategoryEnum:
    def test_category_values(self):
        assert Category.OUTERWEAR == "outerwear"
        assert Category.SPORTSWEAR == "sportswear"
        assert Category.ACCESSORIES == "accessories"

    def test_category_from_string(self):
        assert Category("outerwear") == Category.OUTERWEAR


class TestCompetitorPrice:
    def test_create_valid(self):
        cp = CompetitorPrice(
            competitor_name="TestCo",
            product_name="Test Product",
            sku="TST-001",
            category=Category.OUTERWEAR,
            price=49.99,
            url="https://test.com",
        )
        assert cp.competitor_name == "TestCo"
        assert cp.price == 49.99
        assert cp.currency == "USD"

    def test_negative_price_raises(self):
        with pytest.raises(pydantic.ValidationError):
            CompetitorPrice(
                competitor_name="TestCo",
                product_name="Test",
                sku="T-1",
                category=Category.OUTERWEAR,
                price=-1.0,
                url="https://test.com",
            )

    def test_serialize_deserialize(self, sample_competitor_prices):
        cp = sample_competitor_prices[0]
        json_str = cp.model_dump_json()
        restored = CompetitorPrice.model_validate_json(json_str)
        assert restored.price == cp.price
        assert restored.sku == cp.sku


class TestPOSRecord:
    def test_create_valid(self):
        pr = POSRecord(
            sku="TST-001",
            product_name="Test",
            category=Category.ACCESSORIES,
            current_price=19.99,
            current_quantity_sold=50,
            cost_price=8.00,
            historical_avg_daily_sales=3.5,
            stock_on_hand=100,
        )
        assert pr.stock_on_hand == 100

    def test_zero_values_allowed(self):
        pr = POSRecord(
            sku="Z-1",
            product_name="Zero Item",
            category=Category.SPORTSWEAR,
            current_price=0.0,
            current_quantity_sold=0,
            cost_price=0.0,
            historical_avg_daily_sales=0.0,
            stock_on_hand=0,
        )
        assert pr.current_price == 0.0


class TestAnalogueResult:
    def test_similarity_range(self):
        ar = AnalogueResult(
            date="2024-01-01",
            weather_description="sunny",
            footfall_avg=500.0,
            markdown_pct=10.0,
            elasticity_observed=-0.5,
            revenue_impact=5000.0,
            category=Category.OUTERWEAR,
            similarity_score=0.5,
        )
        assert isinstance(ar.similarity_score, float)


class TestElasticityOutput:
    def test_create_valid(self):
        eo = ElasticityOutput(
            sku="T-1",
            category=Category.SPORTSWEAR,
            current_price=100.0,
            competitor_avg_price=90.0,
            price_elasticity=-1.5,
            optimal_price=85.0,
            optimal_markdown_pct=15.0,
            forecasted_quantity=20,
            revenue_impact=500.0,
            confidence=0.8,
        )
        assert 0 <= eo.confidence <= 1

    def test_confidence_outside_range_raises(self):
        with pytest.raises(pydantic.ValidationError):
            ElasticityOutput(
                sku="T-1",
                category=Category.SPORTSWEAR,
                current_price=100.0,
                competitor_avg_price=90.0,
                price_elasticity=-1.5,
                optimal_price=85.0,
                optimal_markdown_pct=15.0,
                forecasted_quantity=20,
                revenue_impact=500.0,
                confidence=1.5,
            )


class TestPipelineReport:
    def test_error_tracking(self):
        report = PipelineReport(
            results=[],
            total_revenue_impact=0.0,
            errors=["scraper timeout", "pos connection lost"],
        )
        assert len(report.errors) == 2
