from __future__ import annotations

from datetime import UTC, datetime

from ..shared.logging_config import get_logger
from ..shared.models import Category, ElasticityOutput, OptimizationResult, PipelineReport

logger = get_logger(__name__)


class ResultAggregator:
    def aggregate(
        self,
        category_results: dict[Category, list[ElasticityOutput]],
        category_times: dict[Category, float] | None = None,
        errors: list[str] | None = None,
    ) -> PipelineReport:
        optimization_results: list[OptimizationResult] = []
        total_revenue_impact = 0.0
        category_times = category_times or {}

        for category, results in category_results.items():
            cat_revenue = sum(r.revenue_impact for r in results)
            total_revenue_impact += cat_revenue

            optimization_results.append(
                OptimizationResult(
                    category=category,
                    results=results,
                    aggregated_revenue_impact=cat_revenue,
                    execution_time_ms=category_times.get(category, 0.0),
                )
            )

        report = PipelineReport(
            completed_at=datetime.now(UTC),
            categories_processed=list(category_results.keys()),
            results=optimization_results,
            total_revenue_impact=total_revenue_impact,
            errors=errors or [],
        )

        logger.info(
            "aggregated results",
            total_revenue_impact=round(total_revenue_impact, 2),
            skus=sum(len(r.results) for r in optimization_results),
        )
        return report
