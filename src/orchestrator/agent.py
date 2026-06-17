from __future__ import annotations

import csv
import io
import json
import os
import re

from smolagents import CodeAgent, LiteLLMModel, Tool

from ..connectors.pos_connector import POSConnector
from ..sandbox.e2b_executor import E2BExecutor
from ..sandbox.validator import SandboxValidator
from ..shared.config_loader import get_config
from ..shared.exceptions import SandboxValidationError
from ..shared.logging_config import get_logger
from ..shared.models import (
    AnalogueRequest,
    AnalogueResult,
    Category,
    CompetitorPrice,
    ElasticityOutput,
    POSRecord,
)
from ..vector.index_client import IndexClient
from .elasticity_builder import ElasticityScriptBuilder
from .prompt_templates import SYSTEM_PROMPT

logger = get_logger(__name__)


class CompetitorPricesTool(Tool):
    name = "get_competitor_prices"
    description = "Get scraped competitor prices for a product category. Returns formatted price data."
    inputs = {"category": {"type": "string", "description": "Product category name"}}
    output_type = "string"

    def __init__(self, agent_instance: MarkdownOptimizerAgent, **kwargs):
        super().__init__(**kwargs)
        self._agent = agent_instance

    def forward(self, category: str) -> str:
        return self._agent._tool_competitor_prices(category)


class POSDataTool(Tool):
    name = "get_pos_data"
    description = "Get current POS data including prices, sales, and stock for a category."
    inputs = {"category": {"type": "string", "description": "Product category name"}}
    output_type = "string"

    def __init__(self, agent_instance: MarkdownOptimizerAgent, **kwargs):
        super().__init__(**kwargs)
        self._agent = agent_instance

    def forward(self, category: str) -> str:
        return self._agent._tool_pos_data(category)


class AnaloguesTool(Tool):
    name = "get_weather_analogues"
    description = "Query FAISS index for historical markdown analogues matching current conditions."
    inputs = {
        "weather_desc": {"type": "string", "description": "Weather description"},
        "footfall": {"type": "number", "description": "Average footfall"},
        "category": {"type": "string", "description": "Product category"},
        "month": {"type": "integer", "description": "Month number (1-12)"},
    }
    output_type = "string"

    def __init__(self, agent_instance: MarkdownOptimizerAgent, **kwargs):
        super().__init__(**kwargs)
        self._agent = agent_instance

    def forward(self, weather_desc: str, footfall: float, category: str, month: int) -> str:
        return self._agent._tool_analogues(weather_desc, footfall, category, month)


class ExecuteSandboxTool(Tool):
    name = "execute_sandbox"
    description = "Execute a Python script in an isolated E2B sandbox with input CSV data. Returns JSON results."
    inputs = {
        "script_code": {"type": "string", "description": "Python script code to execute"},
        "csv_data": {"type": "string", "description": "CSV data to pass as input"},
    }
    output_type = "string"

    def __init__(self, agent_instance: MarkdownOptimizerAgent, **kwargs):
        super().__init__(**kwargs)
        self._agent = agent_instance

    def forward(self, script_code: str, csv_data: str) -> str:
        return self._agent._tool_execute_sandbox(script_code, csv_data)


class MarkdownOptimizerAgent:
    def __init__(
        self,
        index_client: IndexClient | None = None,
        pos_connector: POSConnector | None = None,
        e2b_executor: E2BExecutor | None = None,
    ) -> None:
        self.index_client = index_client or IndexClient()
        self.pos_connector = pos_connector or POSConnector()
        self.e2b_executor = e2b_executor or E2BExecutor()
        self.script_builder = ElasticityScriptBuilder()
        self.validator = SandboxValidator()
        self._competitor_prices: list[CompetitorPrice] = []
        self._agent: CodeAgent | None = None

    def load_competitor_prices(self, prices: list[CompetitorPrice]) -> None:
        self._competitor_prices = prices

    def build_agent(self, model: object | None = None) -> CodeAgent:
        config = get_config()
        if model is None:
            api_key = os.environ.get(config.agent.api_key_env, "")
            if api_key:
                model = LiteLLMModel(
                    model_id=config.agent.model_id,
                    api_key=api_key,
                )
            else:
                logger.warning("no ANTHROPIC_API_KEY set — agent will use fallback pipeline")
                self._agent = None
                return None

        agent = CodeAgent(
            tools=[
                CompetitorPricesTool(self),
                POSDataTool(self),
                AnaloguesTool(self),
                ExecuteSandboxTool(self),
            ],
            model=model,
            max_steps=config.agent.max_steps,
        )
        self._agent = agent
        return agent

    def _tool_competitor_prices(self, category: str) -> str:
        cat = Category(category)
        filtered = [p for p in self._competitor_prices if p.category == cat]
        if not filtered:
            return f"No competitor prices available for {category}"
        return "\n".join(
            f"{p.competitor_name} | {p.product_name} | ${p.price:.2f} | {p.url}"
            for p in filtered[:100]
        )

    def _tool_pos_data(self, category: str) -> str:
        cat = Category(category)
        records = self.pos_connector.load_by_category(cat)
        if not records:
            return f"No POS data available for {category}"
        return "\n".join(
            f"{r.sku} | price=${r.current_price:.2f} | "
            f"daily_sales={r.historical_avg_daily_sales:.1f} | "
            f"stock={r.stock_on_hand} | cost=${r.cost_price:.2f}"
            for r in records[:200]
        )

    def _tool_analogues(self, weather_desc: str, footfall: float, category: str, month: int) -> str:
        req = AnalogueRequest(
            weather_description=weather_desc,
            footfall_avg=footfall,
            month=month,
            category=Category(category),
        )
        analogues = self.index_client.find_analogues(req, k=5)
        if not analogues:
            return "No historical analogues found — using default elasticity of -1.5"
        return "\n".join(
            f"Date: {a.date} | Weather: {a.weather_description} | "
            f"Footfall: {a.footfall_avg:.0f} | Markdown: {a.markdown_pct:.1f}% | "
            f"Elasticity: {a.elasticity_observed:.2f} | Revenue: ${a.revenue_impact:,.0f}"
            for a in analogues
        )

    def _tool_execute_sandbox(self, script_code: str, csv_data: str) -> str:
        self._check_injection(script_code)
        raw_output = self.e2b_executor.execute(script_code, csv_data)
        return raw_output

    def run_category(
        self,
        category: Category,
        pos_records: list[POSRecord],
        analogues: list[AnalogueResult],
    ) -> list[ElasticityOutput]:
        config = get_config()
        competitor_prices = [p for p in self._competitor_prices if p.category == category]

        if self._agent is None:
            self.build_agent()

        if self._agent is not None:
            try:
                return self._run_with_agent(category, pos_records, analogues, competitor_prices)
            except Exception as e:
                logger.warning("agent execution failed, falling back to direct pipeline", error=str(e))

        return self._run_direct_pipeline(category, pos_records, analogues, competitor_prices, config)

    def _run_with_agent(
        self,
        category: Category,
        pos_records: list[POSRecord],
        analogues: list[AnalogueResult],
        competitor_prices: list[CompetitorPrice],
    ) -> list[ElasticityOutput]:
        config = get_config()
        month = analogues[0].date.split("-")[1] if analogues else "6"
        try:
            month_int = int(month)
        except (ValueError, IndexError):
            month_int = 6

        # Get category-specific config
        category_config = None
        for cat_def in config.categories:
            if cat_def.name == category.value:
                category_config = cat_def
                break

        elasticity_info = ""
        if category_config:
            elasticity_info = (
                f"Category elasticity range: {category_config.typical_elasticity_range[0]} "
                f"to {category_config.typical_elasticity_range[1]}. "
                f"Margin threshold: {category_config.margin_threshold_pct}%."
            )

        # Build input CSV for the agent
        avg_elasticity = self._compute_avg_elasticity(analogues)
        csv_data = self._build_input_csv(pos_records, competitor_prices, avg_elasticity)

        task = f"""Analyze pricing for the {category.value} category and compute optimal markdowns.

Data summary:
- {len(pos_records)} SKUs with POS data
- {len(competitor_prices)} competitor prices
- {len(analogues)} historical analogues
{elasticity_info}

Input CSV data is provided below. Use your tools to gather additional data if needed, then use execute_sandbox to run the optimization.

The script should:
1. Read the input CSV
2. Compute optimal prices using grid-search margin optimization
3. Output JSON with per-SKU results

The script must output JSON with key "results" containing objects with:
sku, current_price, competitor_avg_price, price_elasticity, optimal_price,
optimal_markdown_pct, forecasted_quantity, revenue_impact, confidence

Input CSV:
{csv_data}
"""
        logger.info("running CodeAgent for category", category=category.value)
        agent_result = self._agent.run(task)
        logger.info("CodeAgent completed analysis", category=category.value)

        # Parse agent result for elasticity suggestions
        agent_elasticity = None
        if agent_result and isinstance(agent_result, str):
            match = re.search(r"elasticity[:\s]+(-?\d+\.?\d*)", agent_result, re.IGNORECASE)
            if match:
                try:
                    agent_elasticity = float(match.group(1))
                    if category_config:
                        e_range = category_config.typical_elasticity_range
                        if not (e_range[0] <= agent_elasticity <= e_range[1]):
                            logger.warning(
                                "agent elasticity outside category range, clamping",
                                agent_value=agent_elasticity,
                                range=e_range,
                            )
                            agent_elasticity = max(e_range[0], min(e_range[1], agent_elasticity))
                    logger.info("using agent-suggested elasticity", value=agent_elasticity)
                except (ValueError, IndexError):
                    pass

        # If agent didn't provide elasticity, use computed average
        if agent_elasticity is None:
            avg_elasticity = self._compute_avg_elasticity(analogues)
        else:
            avg_elasticity = agent_elasticity

        # Get margin threshold from category config
        min_margin_pct = 0.05
        if category_config:
            min_margin_pct = category_config.margin_threshold_pct / 100.0

        # Build final CSV and script
        csv_data = self._build_input_csv(pos_records, competitor_prices, avg_elasticity)
        script_code = self.script_builder.build_elasticity_script(
            category, min_margin_pct=min_margin_pct
        )

        self._check_injection(str(competitor_prices))

        raw_output = self.e2b_executor.execute(script_code, csv_data)
        results = self.validator.validate_elasticity_output(raw_output, category)

        logger.info(
            "category optimization complete via agent",
            category=category,
            skus=len(results),
            avg_elasticity=round(avg_elasticity, 2),
            agent_used=agent_elasticity is not None,
        )
        return results

    def _run_direct_pipeline(
        self,
        category: Category,
        pos_records: list[POSRecord],
        analogues: list[AnalogueResult],
        competitor_prices: list[CompetitorPrice],
        config,
    ) -> list[ElasticityOutput]:
        # Get category-specific config from categories.yaml
        category_config = None
        for cat_def in config.categories:
            if cat_def.name == category.value:
                category_config = cat_def
                break

        # Use category-specific elasticity range if available
        if category_config and analogues:
            elasticity_range = category_config.typical_elasticity_range
            valid = [
                a.elasticity_observed
                for a in analogues
                if elasticity_range[0] <= a.elasticity_observed <= elasticity_range[1]
            ]
            avg_elasticity = sum(valid) / len(valid) if valid else config.elasticity.default_elasticity
        else:
            avg_elasticity = self._compute_avg_elasticity(analogues)
            if not analogues:
                avg_elasticity = config.elasticity.default_elasticity

        # Use category-specific margin threshold if available
        min_margin_pct = 0.05  # default
        if category_config:
            min_margin_pct = category_config.margin_threshold_pct / 100.0

        csv_data = self._build_input_csv(pos_records, competitor_prices, avg_elasticity)
        script_code = self.script_builder.build_elasticity_script(
            category, min_margin_pct=min_margin_pct
        )

        self._check_injection(str(competitor_prices))

        raw_output = self.e2b_executor.execute(script_code, csv_data)
        results = self.validator.validate_elasticity_output(raw_output, category)

        logger.info(
            "category optimization complete",
            category=category,
            skus=len(results),
            avg_elasticity=round(avg_elasticity, 2),
            min_margin_pct=min_margin_pct,
        )
        return results

    def _check_injection(self, content: str) -> None:
        if self.validator.check_injection_attempt(content):
            raise SandboxValidationError(
                "Potential code injection detected in competitor price data"
            )

    def _compute_avg_elasticity(self, analogues: list[AnalogueResult]) -> float:
        if not analogues:
            return get_config().elasticity.default_elasticity
        valid = [a.elasticity_observed for a in analogues if a.elasticity_observed < 0]
        if not valid:
            return get_config().elasticity.default_elasticity
        return sum(valid) / len(valid)

    def _build_input_csv(
        self,
        pos_records: list[POSRecord],
        competitor_prices: list[CompetitorPrice],
        avg_elasticity: float,
    ) -> str:
        competitor_map: dict[str, list[float]] = {}
        for cp in competitor_prices:
            competitor_map.setdefault(cp.sku, []).append(cp.price)

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "sku", "current_price", "competitor_avg_price",
            "daily_sales", "cost_price", "stock_on_hand",
            "analogue_elasticity",
        ])

        for pr in pos_records:
            comp_prices = competitor_map.get(pr.sku, [])
            comp_avg = sum(comp_prices) / len(comp_prices) if comp_prices else pr.current_price
            writer.writerow([
                pr.sku,
                pr.current_price,
                round(comp_avg, 2),
                pr.historical_avg_daily_sales,
                pr.cost_price,
                pr.stock_on_hand,
                avg_elasticity,
            ])

        return output.getvalue()
