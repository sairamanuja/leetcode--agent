from __future__ import annotations

from playwright.async_api import Page

from .selectors import STATEMENT_SELECTORS


async def extract_title(page: Page) -> str:
    try:
        title = await page.locator("h1").first.inner_text(timeout=3000)
        return title.strip()
    except Exception:
        return ""


async def extract_statement(page: Page) -> str:
    for selector in STATEMENT_SELECTORS:
        try:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            text = await locator.inner_text(timeout=3000)
            if text.strip():
                return text.strip()
        except Exception:
            continue
    return ""
