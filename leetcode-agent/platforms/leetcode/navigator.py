from __future__ import annotations

from playwright.async_api import Page

from .selectors import AVATAR_SELECTORS


async def has_avatar(page: Page) -> bool:
    for selector in AVATAR_SELECTORS:
        try:
            locator = page.locator(selector).first
            if await locator.count() == 0:
                continue
            if await locator.is_visible():
                return True
        except Exception:
            continue
    return False
