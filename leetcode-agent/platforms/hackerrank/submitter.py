from __future__ import annotations

from playwright.async_api import Page

from browser import BrowserManager
from .selectors import SUBMIT_SELECTORS


async def submit_solution(browser: BrowserManager, page: Page) -> None:
    await page.bring_to_front()
    for selector in SUBMIT_SELECTORS:
        try:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            await locator.wait_for(state="visible", timeout=5000)
            await locator.click()
            await browser.settle(page, short=True)
            return
        except Exception:
            continue
    raise RuntimeError("Submit button not found; cannot auto-submit.")
