"""Integration test — Full pipeline with synthetic data without external deps."""

from __future__ import annotations

import pytest

from src.orchestrator.result_aggregator import ResultAggregator
from src.orchestrator.task_planner import TaskPlanner
from src.output.csv_exporter import CSVExporter
from src.output.markdown_formatter import MarkdownFormatter
from src.shared.models import (
    AnalogueResult,
    Category,
    CompetitorPrice,
    ElasticityOutput,
    OptimizationResult,
    PipelineReport,
    POSRecord,
)


class TestPipelineIntegration:
    @pytest.fixture
    def competitor_prices(self):
        return [
            CompetitorPrice(
                competitor_name="CompA",
                product_name="Jacket",
                sku="OUT-1",
                category=Category.OUTERWEAR,
                price=89.99,
                url="https://a.com/j",
            ),
            CompetitorPrice(
                competitor_name="CompA",
                product_name="Shoes",
                sku="SPT-1",
                category=Category.SPORTSWEAR,
                price=119.99,
                url="https://a.com/s",
            ),
            CompetitorPrice(
                competitor_name="CompA",
                product_name="Hat",
                sku="ACC-1",
                category=Category.ACCESSORIES,
                price=24.99,
                url="https://a.com/h",
            ),
        ]

    @pytest.fixture
    def pos_records(self):
        return [
            POSRecord(
                sku="OUT-1", product_name="Jacket", category=Category.OUTERWEAR,
                current_price=99.99, current_quantity_sold=100,
                cost_price=45.00, historical_avg_daily_sales=10.0, stock_on_hand=250,
            ),
            POSRecord(
                sku="SPT-1", product_name="Shoes", category=Category.SPORTSWEAR,
                current_price=129.99, current_quantity_sold=150,
                cost_price=55.00, historical_avg_daily_sales=15.0, stock_on_hand=300,
            ),
            POSRecord(
                sku="ACC-1", product_name="Hat", category=Category.ACCESSORIES,
                current_price=29.99, current_quantity_sold=80,
                cost_price=10.00, historical_avg_daily_sales=8.0, stock_on_hand=100,
            ),
        ]

    @pytest.fixture
    def analogues(self):
        return [
            AnalogueResult(
                date="2024-06-01", weather_description="rainy", footfall_avg=350.0,
                markdown_pct=18.0, elasticity_observed=-1.5, revenue_impact=4000.0,
                category=Category.OUTERWEAR, similarity_score=0.85,
            ),
        ]

    def test_task_planning_produces_tasks(self, competitor_prices, pos_records, analogues):
        planner = TaskPlanner()
        tasks = planner.plan_tasks(
            categories=list(Category),
            competitor_prices=competitor_prices,
            pos_records=pos_records,
            analogues=analogues,
        )
        assert len(tasks) == 3

    def test_result_aggregation(self):
        results = {
            Category.OUTERWEAR: [
                ElasticityOutput(
                    sku="OUT-1", category=Category.OUTERWEAR, current_price=99.99,
                    competitor_avg_price=89.99, price_elasticity=-1.5,
                    optimal_price=85.00, optimal_markdown_pct=15.0,
                    forecasted_quantity=15, revenue_impact=300.0, confidence=0.8,
                )
            ],
            Category.SPORTSWEAR: [
                ElasticityOutput(
                    sku="SPT-1", category=Category.SPORTSWEAR, current_price=129.99,
                    competitor_avg_price=119.99, price_elasticity=-1.2,
                    optimal_price=115.00, optimal_markdown_pct=11.5,
                    forecasted_quantity=18, revenue_impact=200.0, confidence=0.7,
                )
            ],
        }
        aggregator = ResultAggregator()
        report = aggregator.aggregate(results)
        assert report.total_revenue_impact == 500.0
        assert len(report.results) == 2
        assert report.completed_at is not None

    def test_end_to_end_output_generation(self, tmp_path):
        report = PipelineReport(
            categories_processed=[Category.OUTERWEAR, Category.SPORTSWEAR],
            results=[
                OptimizationResult(
                    category=Category.OUTERWEAR,
                    results=[
                        ElasticityOutput(
                            sku="OUT-1", category=Category.OUTERWEAR, current_price=99.99,
                            competitor_avg_price=89.99, price_elasticity=-1.5,
                            optimal_price=85.00, optimal_markdown_pct=15.0,
                            forecasted_quantity=15, revenue_impact=300.0, confidence=0.8,
                        )
                    ],
                    aggregated_revenue_impact=300.0,
                    execution_time_ms=100.0,
                ),
            ],
            total_revenue_impact=300.0,
        )

        md_path = tmp_path / "recommendations.md"
        csv_path = tmp_path / "prices.csv"

        formatter = MarkdownFormatter()
        md_path.write_text(formatter.format_report(report))
        assert md_path.exists()
        assert "OUT-1" in md_path.read_text()

        exporter = CSVExporter()
        exporter.export([report.results[0]], csv_path)
        assert csv_path.exists()
        content = csv_path.read_text()
        assert "OUT-1" in content
        assert "85.0" in content

    def test_pipeline_handles_empty_data_gracefully(self):
        planner = TaskPlanner()
        tasks = planner.plan_tasks(
            categories=list(Category),
            competitor_prices=[],
            pos_records=[],
            analogues=[],
        )
        assert tasks == []

        aggregator = ResultAggregator()
        report = aggregator.aggregate({})
        assert report.total_revenue_impact == 0.0
        assert report.results == []
