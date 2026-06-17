from __future__ import annotations

import csv
from pathlib import Path

from ..shared.logging_config import get_logger
from ..shared.models import OptimizationResult

logger = get_logger(__name__)


class CSVExporter:
    def export(self, results: list[OptimizationResult], output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "category", "sku", "current_price", "competitor_avg_price",
                "price_elasticity", "optimal_price", "optimal_markdown_pct",
                "forecasted_quantity", "revenue_impact", "confidence",
            ])
            for opt_result in results:
                for r in opt_result.results:
                    writer.writerow([
                        opt_result.category.value,
                        r.sku,
                        r.current_price,
                        r.competitor_avg_price,
                        r.price_elasticity,
                        r.optimal_price,
                        r.optimal_markdown_pct,
                        r.forecasted_quantity,
                        r.revenue_impact,
                        r.confidence,
                    ])

        logger.info("exported csv", path=str(output_path), rows=sum(len(r.results) for r in results))
