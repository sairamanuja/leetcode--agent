from __future__ import annotations

import asyncio
import random
from typing import Iterable

from playwright.async_api import Browser, BrowserContext, Error, Page, Playwright, async_playwright

from config import AgentConfig


class BrowserManager:
    def __init__(self, config: AgentConfig) -> None:
        self.config = config
        self.playwright: Playwright | None = None
        self.browser: Browser | None = None
        self.context: BrowserContext | None = None

    async def __aenter__(self) -> "BrowserManager":
        if not self.context:
            await self.start()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:  # type: ignore[no-untyped-def]
        await self.close()

    async def start(self) -> None:
        self.playwright = await async_playwright().start()
        if self.config.headless:
            raise RuntimeError("HEADLESS must be false for manual login and Cloudflare verification.")
        if self.config.browser_channel != "chrome":
            raise RuntimeError("BROWSER_CHANNEL must be set to chrome for this setup.")
        try:
            self.browser = await self.playwright.chromium.connect_over_cdp(self.config.cdp_url)
        except Error as exc:
            if self.playwright:
                await self.playwright.stop()
                self.playwright = None
            raise RuntimeError(
                "Failed to connect to Chrome over CDP. Launch Chrome with remote debugging "
                "(see launch_chrome.sh) and ensure the CDP URL is reachable."
            ) from exc
        if not self.browser.contexts:
            raise RuntimeError(
                "No browser contexts found. Ensure Chrome was launched with a user profile and "
                "has at least one window open."
            )
        self.context = self.browser.contexts[0]

    async def close(self) -> None:
        self.context = None
        if self.browser:
            try:
                await self.browser.close()
            except Exception:
                pass
            self.browser = None
        if self.playwright:
            await self.playwright.stop()
            self.playwright = None

    async def new_page(self) -> Page:
        context = self._context()
        return await context.new_page()

    async def cookies(self, url: str) -> list[dict]:
        return await self._context().cookies(url)

    async def grant_permissions(self, origin: str, permissions: Iterable[str]) -> None:
        await self._context().grant_permissions(list(permissions), origin=origin)

    async def settle(self, page: Page, short: bool = False) -> None:
        try:
            await page.wait_for_load_state("networkidle", timeout=15_000 if short else 30_000)
        except Exception:
            pass
        await asyncio.sleep(0.8 if short else 1.5)

    async def body_text(self, page: Page) -> str:
        try:
            return await page.locator("body").inner_text(timeout=5000)
        except Exception:
            return ""

    async def human_delay(self, min_ms: int = 120, max_ms: int = 420) -> None:
        await asyncio.sleep(random.uniform(min_ms, max_ms) / 1000)

    async def human_scroll(self, page: Page, steps: int = 4) -> None:
        for _ in range(steps):
            await page.mouse.wheel(0, random.randint(200, 500))
            await self.human_delay(120, 280)

    async def focus_editor(self, page: Page, selector: str = ".monaco-editor") -> None:
        editor = page.locator(selector).first
        await editor.wait_for(state="visible", timeout=45_000)
        await editor.scroll_into_view_if_needed()
        await editor.click(position={"x": 120, "y": 120})
        await page.keyboard.press("Control+A")

    async def set_monaco_value(self, page: Page, code: str) -> bool:
        try:
            await page.wait_for_function(
                "() => window.monaco && window.monaco.editor && window.monaco.editor.getModels().length > 0",
                timeout=5000,
            )
            updated = await page.evaluate(
                """
                (text) => {
                    const models = window.monaco?.editor?.getModels?.() || [];
                    if (!models.length) return false;
                    models[0].setValue(text);
                    return true;
                }
                """,
                code,
            )
            return bool(updated)
        except Exception:
            return False

    async def type_into_editor(self, page: Page, code: str) -> None:
        await page.keyboard.insert_text(code)

    def _context(self) -> BrowserContext:
        if not self.context:
            raise RuntimeError("Browser context has not been started.")
        return self.context
