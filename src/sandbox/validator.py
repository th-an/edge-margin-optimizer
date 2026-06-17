from __future__ import annotations

import json
import re

from ..shared.exceptions import SandboxValidationError
from ..shared.logging_config import get_logger
from ..shared.models import Category, ElasticityOutput

logger = get_logger(__name__)


class SandboxValidator:
    def validate_elasticity_output(
        self, raw_json: str, category: Category
    ) -> list[ElasticityOutput]:
        try:
            data = json.loads(raw_json)
        except json.JSONDecodeError as e:
            raise SandboxValidationError(f"Invalid JSON from sandbox: {e}") from e

        if not isinstance(data, dict) or "results" not in data:
            raise SandboxValidationError("Sandbox output missing 'results' key")

        results: list[ElasticityOutput] = []
        for item in data["results"]:
            try:
                result = ElasticityOutput(
                    sku=item["sku"],
                    category=category,
                    current_price=float(item["current_price"]),
                    competitor_avg_price=float(item["competitor_avg_price"]),
                    price_elasticity=float(item["price_elasticity"]),
                    optimal_price=float(item["optimal_price"]),
                    optimal_markdown_pct=float(item["optimal_markdown_pct"]),
                    forecasted_quantity=int(item["forecasted_quantity"]),
                    revenue_impact=float(item["revenue_impact"]),
                    confidence=float(item.get("confidence", 0.5)),
                )
                results.append(result)
            except (KeyError, ValueError) as e:
                logger.warning("skipping invalid sandbox result", sku=item.get("sku", "unknown"), error=str(e))
                continue

        if not results:
            raise SandboxValidationError("No valid results in sandbox output")

        return results

    def check_injection_attempt(self, html_content: str) -> bool:
        patterns = [
            r"import\s+os\b",
            r"import\s+subprocess\b",
            r"import\s+socket\b",
            r"import\s+shutil\b",
            r"os\.system\s*\(",
            r"subprocess\.(call|run|Popen)\s*\(",
            r"__import__\s*\(",
            r"exec\s*\(",
            r"eval\s*\(",
            r"compile\s*\(",
        ]
        for pattern in patterns:
            if re.search(pattern, html_content):
                logger.warning("potential injection detected in raw html", pattern=pattern)
                return True
        return False
