from __future__ import annotations

import csv
import io
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from ..shared.config_loader import get_config
from ..shared.logging_config import get_logger
from ..shared.models import Category

logger = get_logger(__name__)

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "sandbox" / "script_templates"


class ElasticityScriptBuilder:
    def __init__(self) -> None:
        self.jinja_env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)))

    def build_elasticity_script(
        self,
        category: Category,
        min_margin_pct: float | None = None,
        max_markdown_pct: float | None = None,
        grid_steps: int = 20,
    ) -> str:
        config = get_config()
        
        # Use category-specific config if available
        if min_margin_pct is None:
            for cat_def in config.categories:
                if cat_def.name == category.value:
                    min_margin_pct = cat_def.margin_threshold_pct / 100.0
                    break
        
        # Fall back to global config
        if min_margin_pct is None:
            min_margin_pct = config.elasticity.min_markdown_pct / 100.0
        if max_markdown_pct is None:
            max_markdown_pct = config.elasticity.max_markdown_pct / 100.0

        template = self.jinja_env.get_template("optimization.py.j2")
        script = template.render(
            min_margin_pct=min_margin_pct,
            max_markdown_pct=max_markdown_pct,
            grid_steps=grid_steps,
        )
        
        logger.debug(
            "built optimization script",
            category=category.value,
            min_margin_pct=min_margin_pct,
            max_markdown_pct=max_markdown_pct,
            grid_steps=grid_steps,
        )
        return script


def build_category_input_csv(
    sku: str,
    current_price: float,
    competitor_avg_price: float,
    daily_sales: float,
    cost_price: float,
    stock_on_hand: int,
    analogue_elasticity: float,
) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "sku", "current_price", "competitor_avg_price",
        "daily_sales", "cost_price", "stock_on_hand", "analogue_elasticity",
    ])
    writer.writerow([
        sku, current_price, competitor_avg_price,
        daily_sales, cost_price, stock_on_hand, analogue_elasticity,
    ])
    return output.getvalue()
