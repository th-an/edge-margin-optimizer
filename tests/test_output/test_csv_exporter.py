from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from src.output.csv_exporter import CSVExporter
from src.shared.models import Category, OptimizationResult


class TestCSVExporter:
    @pytest.fixture
    def exporter(self):
        return CSVExporter()

    @pytest.fixture
    def sample_results(self, sample_elasticity_outputs):
        return [
            OptimizationResult(
                category=Category.OUTERWEAR,
                results=[eo for eo in sample_elasticity_outputs if eo.category == Category.OUTERWEAR],
                aggregated_revenue_impact=420.0,
                execution_time_ms=150.0,
            ),
            OptimizationResult(
                category=Category.SPORTSWEAR,
                results=[eo for eo in sample_elasticity_outputs if eo.category == Category.SPORTSWEAR],
                aggregated_revenue_impact=-150.0,
                execution_time_ms=120.0,
            ),
        ]

    def test_export_creates_csv(self, exporter, sample_results):
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
            tmp_path = Path(f.name)

        try:
            exporter.export(sample_results, tmp_path)
            assert tmp_path.exists()

            content = tmp_path.read_text()
            assert "category" in content
            assert "sku" in content
            assert "OUTER-001" in content
            assert "SPORT-001" in content
            assert "outerwear" in content
            assert "sportswear" in content
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_export_empty_results(self, exporter):
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
            tmp_path = Path(f.name)

        try:
            results = [OptimizationResult(
                category=Category.ACCESSORIES,
                results=[],
                aggregated_revenue_impact=0.0,
                execution_time_ms=0.0,
            )]
            exporter.export(results, tmp_path)
            content = tmp_path.read_text()
            lines = content.strip().split("\n")
            assert len(lines) == 1  # header only
        finally:
            tmp_path.unlink(missing_ok=True)
