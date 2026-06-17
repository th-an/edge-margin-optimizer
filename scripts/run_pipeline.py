#!/usr/bin/env python3
"""
Main CLI entry point for the Edge Margin Optimizer pipeline.

Usage:
    python -m scripts.run_pipeline

Flags:
    --scrape          Run Goose CLI scraper first (default: skip, use existing data)
    --categories      Comma-separated categories (default: outerwear,sportswear,accessories)
    --output-dir      Output directory (default: data/outputs)
    --dry-run         Plan tasks without executing sandbox
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from datetime import UTC

from src.connectors.footfall_connector import FootfallConnector
from src.connectors.pos_connector import POSConnector
from src.connectors.weather_connector import WeatherConnector
from src.engine.dispatcher import CategoryDispatcher
from src.orchestrator.result_aggregator import ResultAggregator
from src.orchestrator.task_planner import TaskPlanner
from src.output.csv_exporter import CSVExporter
from src.output.markdown_formatter import MarkdownFormatter
from src.scrapers.competitor_extractors import extract_prices
from src.scrapers.output_writer import read_jsonl, write_jsonl
from src.scrapers.playwright_engine import PlaywrightEngine
from src.shared.config_loader import load_config
from src.shared.constants import (
    COMPETITOR_PRICES_FILE,
    OUTPUTS_DIR,
)
from src.shared.logging_config import get_logger
from src.shared.models import AnalogueResult, Category
from src.vector.index_client import IndexClient

logger = get_logger("pipeline")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Edge Margin Optimizer Pipeline")
    parser.add_argument("--scrape", action="store_true", help="Run scraper before pipeline")
    parser.add_argument(
        "--categories",
        default="outerwear,sportswear,accessories",
        help="Comma-separated categories",
    )
    parser.add_argument("--output-dir", default=str(OUTPUTS_DIR), help="Output directory")
    parser.add_argument("--dry-run", action="store_true", help="Plan only, no sandbox execution")
    return parser.parse_args()


async def run_scraper() -> int:
    async with PlaywrightEngine(headless=True) as engine:
        competitors = engine.load_competitors_config()
        total = 0
        for competitor in competitors:
            for category_name in ["outerwear", "sportswear", "accessories"]:
                url = competitor["category_urls"].get(category_name)
                if not url:
                    continue
                try:
                    html = await engine.fetch_rendered(url)
                    raw_hash = engine.hash_html(html)
                    records = extract_prices(
                        competitor_name=competitor["name"],
                        category=Category(category_name),
                        html=html,
                        selectors=competitor["selectors"],
                        base_url=competitor["base_url"],
                        raw_html_hash=raw_hash,
                    )
                    write_jsonl(records, COMPETITOR_PRICES_FILE)
                    total += len(records)
                except Exception as e:
                    logger.error("scrape failed", competitor=competitor["name"], category=category_name, error=str(e))
        return total


def main() -> None:
    args = parse_args()
    config = load_config()
    categories = [Category(c.strip()) for c in args.categories.split(",")]

    if args.scrape:
        logger.info("running scraper")
        count = asyncio.run(run_scraper())
        logger.info("scraping complete", records=count)

    logger.info("loading data")
    competitor_prices = read_jsonl(COMPETITOR_PRICES_FILE)
    if not competitor_prices:
        logger.error("no competitor prices found — run with --scrape first")
        sys.exit(1)

    pos = POSConnector()
    pos_records = pos.load_all()
    weather = WeatherConnector()
    footfall = FootfallConnector()

    weather_alerts = weather.fetch_alerts(lat=config.weather.lat, lon=config.weather.lon)
    weather_desc = weather.get_weather_description(weather_alerts)
    footfall_avg = footfall.get_average_footfall()

    logger.info("querying faiss index for analogues")
    index = IndexClient()
    analogues: dict[Category, list[AnalogueResult]] = {}
    for cat in categories:
        from datetime import datetime

        from src.shared.models import AnalogueRequest
        req = AnalogueRequest(
            weather_description=weather_desc,
            footfall_avg=footfall_avg,
            month=datetime.now(UTC).month,
            category=cat,
        )
        analogues[cat] = index.find_analogues(req, k=config.vector.top_k_analogues)

    logger.info("planning tasks")
    planner = TaskPlanner()
    category_tasks = planner.plan_tasks(
        categories=categories,
        competitor_prices=competitor_prices,
        pos_records=pos_records,
        analogues=sum((analogues.get(c, []) for c in categories), []),
    )

    if not category_tasks:
        logger.error("no tasks generated — check POS data and competitor prices")
        sys.exit(1)

    dispatcher = CategoryDispatcher()
    tasks = dispatcher.build_task_data_from_category_tasks(category_tasks)

    if args.dry_run:
        for task in category_tasks:
            logger.info("dry-run task", category=task.category, skus=len(task.skus))
        return

    logger.info("dispatching parallel category pipelines", categories=len(tasks))
    results = dispatcher.dispatch(tasks)

    aggregator = ResultAggregator()
    formatted_result = {cat: r.results for cat, r in results.items()}
    category_times = {cat: r.execution_time_ms for cat, r in results.items()}
    errors = [r.error for r in results.values() if r.error]
    report = aggregator.aggregate(formatted_result, category_times, errors)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    md_path = output_dir / "recommendations.md"
    csv_path = output_dir / "markdown_prices.csv"

    formatter = MarkdownFormatter()
    md_content = formatter.format_report(report)
    md_path.write_text(md_content)
    logger.info("wrote markdown report", path=str(md_path))

    exporter = CSVExporter()
    exporter.export(list(results.values()), csv_path)

    logger.info("pipeline complete", total_revenue_impact=round(report.total_revenue_impact, 2))


if __name__ == "__main__":
    main()
