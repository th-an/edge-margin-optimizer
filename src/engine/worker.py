from __future__ import annotations

import time
from typing import Any

from ..connectors.pos_connector import POSConnector
from ..orchestrator.agent import MarkdownOptimizerAgent
from ..shared.config_loader import get_config
from ..shared.logging_config import get_logger
from ..shared.models import (
    AnalogueResult,
    Category,
    CompetitorPrice,
    POSRecord,
)
from ..vector.index_client import IndexClient

logger = get_logger(__name__)


def run_category_pipeline(
    category: Category,
    pos_records: list[dict[str, Any]],
    competitor_prices: list[dict[str, Any]],
    analogues_data: list[dict[str, Any]],
    index_host: str = "127.0.0.1",
    index_port: int = 8765,
) -> dict[str, Any]:
    start = time.monotonic()

    pos_records_parsed = [POSRecord(**r) for r in pos_records]
    competitor_prices_parsed = [CompetitorPrice(**c) for c in competitor_prices]
    analogues_parsed = [AnalogueResult(**a) for a in analogues_data]

    try:
        config = get_config()
        index_client = IndexClient(host=index_host, port=index_port)
        agent = MarkdownOptimizerAgent(
            index_client=index_client,
            pos_connector=POSConnector(),
        )
        agent.load_competitor_prices(competitor_prices_parsed)

        results = agent.run_category(category, pos_records_parsed, analogues_parsed)

        elapsed_ms = (time.monotonic() - start) * 1000
        aggregated_revenue = sum(r.revenue_impact for r in results)

        index_client.close()

        return {
            "category": category.value,
            "results": [r.model_dump() for r in results],
            "aggregated_revenue_impact": aggregated_revenue,
            "execution_time_ms": elapsed_ms,
            "error": None,
        }
    except Exception as e:
        elapsed_ms = (time.monotonic() - start) * 1000
        logger.error("category pipeline failed", category=category, error=str(e))
        return {
            "category": category.value,
            "results": [],
            "aggregated_revenue_impact": 0.0,
            "execution_time_ms": elapsed_ms,
            "error": str(e),
        }
