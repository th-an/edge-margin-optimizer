from __future__ import annotations

from ..shared.logging_config import get_logger
from ..shared.models import (
    AnalogueResult,
    Category,
    CategoryTask,
    CompetitorPrice,
    POSRecord,
)

logger = get_logger(__name__)


class TaskPlanner:
    def plan_tasks(
        self,
        categories: list[Category],
        competitor_prices: list[CompetitorPrice],
        pos_records: list[POSRecord],
        analogues: list[AnalogueResult],
    ) -> list[CategoryTask]:
        tasks: list[CategoryTask] = []
        for category in categories:
            cat_competitors = [p for p in competitor_prices if p.category == category]
            cat_pos = [p for p in pos_records if p.category == category]
            cat_analogues = [a for a in analogues if a.category == category]

            if not cat_pos:
                logger.warning("no POS data for category, skipping", category=category)
                continue

            task = CategoryTask(
                category=category,
                skus=[p.sku for p in cat_pos],
                competitor_prices=cat_competitors,
                pos_records=cat_pos,
                analogues=cat_analogues,
            )
            tasks.append(task)

        logger.info("planned tasks", categories=len(tasks), total_skus=sum(len(t.skus) for t in tasks))
        return tasks
