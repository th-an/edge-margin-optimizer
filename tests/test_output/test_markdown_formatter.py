from __future__ import annotations

import pytest

from src.output.markdown_formatter import MarkdownFormatter
from src.shared.models import Category, OptimizationResult, PipelineReport


class TestMarkdownFormatter:
    @pytest.fixture
    def formatter(self):
        return MarkdownFormatter()

    @pytest.fixture
    def sample_report(self, sample_elasticity_outputs):
        outerwear = [eo for eo in sample_elasticity_outputs if eo.category == Category.OUTERWEAR]
        sportswear = [eo for eo in sample_elasticity_outputs if eo.category == Category.SPORTSWEAR]

        return PipelineReport(
            categories_processed=[Category.OUTERWEAR, Category.SPORTSWEAR],
            results=[
                OptimizationResult(
                    category=Category.OUTERWEAR,
                    results=outerwear,
                    aggregated_revenue_impact=420.0,
                    execution_time_ms=150.0,
                ),
                OptimizationResult(
                    category=Category.SPORTSWEAR,
                    results=sportswear,
                    aggregated_revenue_impact=-150.0,
                    execution_time_ms=120.0,
                ),
            ],
            total_revenue_impact=270.0,
        )

    def test_format_report_contains_headers(self, formatter, sample_report):
        md = formatter.format_report(sample_report)
        assert "# Edge Margin Optimizer" in md
        assert "Outerwear" in md
        assert "Sportswear" in md

    def test_format_report_contains_sku_data(self, formatter, sample_report):
        md = formatter.format_report(sample_report)
        assert "OUTER-001" in md
        assert "SPORT-001" in md
        assert "$420.00" in md

    def test_format_report_contains_total_impact(self, formatter, sample_report):
        md = formatter.format_report(sample_report)
        assert "$270.00" in md

    def test_format_report_with_errors(self, formatter):
        report = PipelineReport(
            results=[
                OptimizationResult(
                    category=Category.OUTERWEAR,
                    results=[],
                    aggregated_revenue_impact=0.0,
                    execution_time_ms=0.0,
                    error="sandbox timeout",
                ),
            ],
            total_revenue_impact=0.0,
            errors=["sandbox timeout"],
        )
        md = formatter.format_report(report)
        assert "sandbox timeout" in md
        assert "⚠️" in md

    def test_format_category_summary(self, formatter, sample_elasticity_outputs):
        outerwear = [eo for eo in sample_elasticity_outputs if eo.category == Category.OUTERWEAR]
        result = OptimizationResult(
            category=Category.OUTERWEAR,
            results=outerwear,
            aggregated_revenue_impact=420.0,
            execution_time_ms=150.0,
        )
        md = formatter.format_category_summary(result)
        assert "Outerwear" in md
        assert "OUTER-001" in md
        assert "$420.00" in md
