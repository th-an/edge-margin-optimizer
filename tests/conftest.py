from __future__ import annotations

import pytest

from src.shared.models import (
    AnalogueResult,
    Category,
    CompetitorPrice,
    ElasticityOutput,
    POSRecord,
    WeatherAlert,
)


@pytest.fixture
def sample_competitor_prices() -> list[CompetitorPrice]:
    return [
        CompetitorPrice(
            competitor_name="CompetitorA",
            product_name="Winter Jacket Pro",
            sku="OUTER-001",
            category=Category.OUTERWEAR,
            price=89.99,
            url="https://competitora.com/jacket",
        ),
        CompetitorPrice(
            competitor_name="CompetitorB",
            product_name="Winter Jacket Pro",
            sku="OUTER-001",
            category=Category.OUTERWEAR,
            price=94.99,
            url="https://competitorb.com/jacket",
        ),
        CompetitorPrice(
            competitor_name="CompetitorA",
            product_name="Running Shoes X",
            sku="SPORT-001",
            category=Category.SPORTSWEAR,
            price=129.99,
            url="https://competitora.com/shoes",
        ),
    ]


@pytest.fixture
def sample_pos_records() -> list[POSRecord]:
    return [
        POSRecord(
            sku="OUTER-001",
            product_name="Winter Jacket Pro",
            category=Category.OUTERWEAR,
            current_price=99.99,
            current_quantity_sold=150,
            cost_price=45.00,
            historical_avg_daily_sales=12.5,
            stock_on_hand=200,
        ),
        POSRecord(
            sku="OUTER-002",
            product_name="Raincoat Elite",
            category=Category.OUTERWEAR,
            current_price=79.99,
            current_quantity_sold=80,
            cost_price=30.00,
            historical_avg_daily_sales=6.2,
            stock_on_hand=120,
        ),
        POSRecord(
            sku="SPORT-001",
            product_name="Running Shoes X",
            category=Category.SPORTSWEAR,
            current_price=139.99,
            current_quantity_sold=200,
            cost_price=60.00,
            historical_avg_daily_sales=18.0,
            stock_on_hand=300,
        ),
    ]


@pytest.fixture
def sample_analogues() -> list[AnalogueResult]:
    return [
        AnalogueResult(
            date="2023-04-12",
            weather_description="heavy rain, cold temperatures",
            footfall_avg=320.0,
            markdown_pct=22.5,
            elasticity_observed=-1.8,
            revenue_impact=4230.0,
            category=Category.OUTERWEAR,
            similarity_score=0.85,
        ),
        AnalogueResult(
            date="2024-03-08",
            weather_description="moderate rain, mild",
            footfall_avg=410.0,
            markdown_pct=15.0,
            elasticity_observed=-1.2,
            revenue_impact=3100.0,
            category=Category.OUTERWEAR,
            similarity_score=0.72,
        ),
    ]


@pytest.fixture
def sample_weather_alert() -> WeatherAlert:
    return WeatherAlert(
        alert_id="WA-001",
        region="northeast",
        description="Heavy rain expected throughout the weekend with possible flooding",
        severity="moderate",
        precipitation_mm=25.0,
        temperature_c=12.0,
        wind_speed_kmh=30.0,
        issued_at="2026-06-15T00:00:00Z",
        valid_until="2026-06-17T00:00:00Z",
    )


@pytest.fixture
def sample_elasticity_outputs() -> list[ElasticityOutput]:
    return [
        ElasticityOutput(
            sku="OUTER-001",
            category=Category.OUTERWEAR,
            current_price=99.99,
            competitor_avg_price=92.49,
            price_elasticity=-1.5,
            optimal_price=89.99,
            optimal_markdown_pct=10.0,
            forecasted_quantity=18,
            revenue_impact=420.0,
            confidence=0.75,
        ),
        ElasticityOutput(
            sku="SPORT-001",
            category=Category.SPORTSWEAR,
            current_price=139.99,
            competitor_avg_price=129.99,
            price_elasticity=-1.2,
            optimal_price=125.99,
            optimal_markdown_pct=10.0,
            forecasted_quantity=22,
            revenue_impact=-150.0,
            confidence=0.60,
        ),
    ]
