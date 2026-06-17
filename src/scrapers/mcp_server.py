#!/usr/bin/env python3
"""Goose CLI MCP Extension: Edge Pricing Scraper.

Registers as an MCP server that Goose CLI can invoke.
Exposes a single tool: scrape_competitor_prices.
All scraped data stays on-premises — no cloud storage.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from ..scrapers.competitor_extractors import extract_prices
from ..scrapers.output_writer import write_jsonl
from ..scrapers.playwright_engine import PlaywrightEngine
from ..shared.constants import COMPETITOR_PRICES_FILE
from ..shared.logging_config import get_logger

logger = get_logger(__name__)

server = Server("edge-pricing-scraper")


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="scrape_competitor_prices",
            description=(
                "Scrape competitor e-commerce sites for current prices using local "
                "Playwright. Extracts product names, prices, and categories. "
                "Writes results to on-prem JSONL file. No cloud calls."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "categories": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Product categories to scrape (outerwear, sportswear, accessories)",
                    },
                    "output_path": {
                        "type": "string",
                        "description": "Path for JSONL output file",
                    },
                },
            },
        )
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    if name != "scrape_competitor_prices":
        return [TextContent(type="text", text=f"Unknown tool: {name}")]

    categories = arguments.get("categories", ["outerwear", "sportswear", "accessories"])
    output_path = Path(arguments.get("output_path", str(COMPETITOR_PRICES_FILE)))

    all_records = 0
    async with PlaywrightEngine(headless=True) as engine:
        competitors = engine.load_competitors_config()
        for competitor in competitors:
            for category_name in categories:
                url = competitor["category_urls"].get(category_name)
                if not url:
                    continue

                logger.info("scraping competitor", competitor=competitor["name"], category=category_name)
                try:
                    html = await engine.fetch_rendered(url)
                    raw_hash = engine.hash_html(html)
                    records = extract_prices(
                        competitor_name=competitor["name"],
                        category=category_name,
                        html=html,
                        selectors=competitor["selectors"],
                        base_url=competitor["base_url"],
                        raw_html_hash=raw_hash,
                    )
                    write_jsonl(records, output_path)
                    all_records += len(records)
                except Exception as e:
                    logger.error(
                        "scrape failed",
                        competitor=competitor["name"],
                        category=category_name,
                        error=str(e),
                    )

    return [TextContent(
        type="text",
        text=f"Scraping complete. {all_records} prices written to {output_path}",
    )]


def main() -> None:
    asyncio.run(stdio_server(server))


if __name__ == "__main__":
    main()
