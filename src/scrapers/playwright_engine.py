from __future__ import annotations

import asyncio
import hashlib

import yaml
from playwright.async_api import Browser, BrowserContext, Page, async_playwright

from ..shared.constants import COMPETITORS_PATH
from ..shared.exceptions import ScraperError
from ..shared.logging_config import get_logger

logger = get_logger(__name__)


class PlaywrightEngine:
    def __init__(self, headless: bool = True, timeout_ms: int = 30000) -> None:
        self.headless = headless
        self.timeout_ms = timeout_ms
        self._playwright = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None

    async def __aenter__(self) -> PlaywrightEngine:
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=self.headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
            ],
        )
        self._context = await self._browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1920, "height": 1080},
        )
        await self._context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        return self

    async def __aexit__(self, *args: object) -> None:
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def fetch_rendered(self, url: str, wait_for: str | None = None) -> str:
        if not self._context:
            raise ScraperError("PlaywrightEngine not started — use async with")
        page: Page = await self._context.new_page()
        try:
            await page.goto(url, wait_until="networkidle", timeout=self.timeout_ms)
            if wait_for:
                await page.wait_for_selector(wait_for, timeout=self.timeout_ms)
            await asyncio.sleep(1.5)
            html = await page.content()
            return html
        except Exception as e:
            logger.error("failed to fetch page", url=url, error=str(e))
            raise ScraperError(f"Failed to fetch {url}: {e}") from e
        finally:
            await page.close()

    @staticmethod
    def hash_html(html: str) -> str:
        return hashlib.sha256(html.encode()).hexdigest()

    @staticmethod
    def load_competitors_config() -> list[dict]:
        with open(COMPETITORS_PATH) as f:
            data = yaml.safe_load(f)
        return data.get("competitors", [])
