from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from typing import Any

from ..shared.config_loader import get_config
from ..shared.logging_config import get_logger
from ..shared.models import (
    AnalogueResult,
    Category,
    CategoryTask,
    CompetitorPrice,
    ElasticityOutput,
    OptimizationResult,
    POSRecord,
)
from .supervisor import CategorySupervisor
from .worker import run_category_pipeline

logger = get_logger(__name__)


class CategoryDispatcher:
    def __init__(self, max_workers: int | None = None) -> None:
        config = get_config()
        self.max_workers = max_workers or config.engine.max_workers or os.cpu_count() or 3
        self.supervisor = CategorySupervisor()

    def dispatch(
        self,
        tasks: dict[Category, dict[str, Any]],
        index_host: str | None = None,
        index_port: int | None = None,
    ) -> dict[Category, OptimizationResult]:
        config = get_config()
        index_host = index_host or config.vector.index_host
        index_port = index_port or config.vector.index_port
        results: dict[Category, OptimizationResult] = {}
        errors: list[str] = []

        with ProcessPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(
                    self.supervisor.run_with_timeout,
                    run_category_pipeline,
                    category,
                    task_data["pos_records"],
                    task_data["competitor_prices"],
                    task_data["analogues"],
                    index_host,
                    index_port,
                ): category
                for category, task_data in tasks.items()
            }

            for future in as_completed(futures):
                category = futures[future]
                try:
                    raw = future.result()
                    if raw.get("error"):
                        errors.append(f"{category}: {raw['error']}")

                    elasticity_outputs = [
                        ElasticityOutput(**r) for r in raw.get("results", [])
                    ]

                    results[category] = OptimizationResult(
                        category=category,
                        results=elasticity_outputs,
                        aggregated_revenue_impact=raw.get("aggregated_revenue_impact", 0.0),
                        execution_time_ms=raw.get("execution_time_ms", 0.0),
                        error=raw.get("error"),
                    )
                    logger.info(
                        "category dispatched",
                        category=category,
                        success=raw.get("error") is None,
                        execution_time_ms=round(raw.get("execution_time_ms", 0.0)),
                    )
                except Exception as e:
                    logger.error("dispatch failed", category=category, error=str(e))
                    errors.append(f"{category}: {e}")
                    results[category] = OptimizationResult(
                        category=category,
                        results=[],
                        aggregated_revenue_impact=0.0,
                        execution_time_ms=0.0,
                        error=str(e),
                    )

        if errors:
            logger.warning("dispatch completed with errors", errors=len(errors))

        return results

    def build_task_data(
        self,
        pos_records: list[POSRecord],
        competitor_prices: list[CompetitorPrice],
        analogues: list[AnalogueResult],
    ) -> dict[Category, dict[str, Any]]:
        tasks: dict[Category, dict[str, Any]] = {}

        for category in Category:
            cat_pos = [r.model_dump() for r in pos_records if r.category == category]
            cat_competitors = [c.model_dump() for c in competitor_prices if c.category == category]
            cat_analogues = [a.model_dump() for a in analogues if a.category == category]

            if not cat_pos:
                continue

            tasks[category] = {
                "pos_records": cat_pos,
                "competitor_prices": cat_competitors,
                "analogues": cat_analogues,
            }

        return tasks

    def build_task_data_from_category_tasks(
        self, category_tasks: list[CategoryTask]
    ) -> dict[Category, dict[str, Any]]:
        tasks: dict[Category, dict[str, Any]] = {}

        for task in category_tasks:
            tasks[task.category] = {
                "pos_records": [r.model_dump() for r in task.pos_records],
                "competitor_prices": [c.model_dump() for c in task.competitor_prices],
                "analogues": [a.model_dump() for a in task.analogues],
            }

        return tasks
