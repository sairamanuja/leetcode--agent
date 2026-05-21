from __future__ import annotations

from playwright.async_api import Page

from .selectors import AVATAR_SELECTORS


async def is_logged_in(page: Page) -> bool:
    url = page.url
    if "/auth/login" in url:
        return False
    for selector in AVATAR_SELECTORS:
        try:
            locator = page.locator(selector).first
            if await locator.count() and await locator.is_visible():
                return True
        except Exception:
            continue
    # Fallback: if on dashboard/practice/profile page, assume logged in
    logged_in_paths = ("/dashboard", "/domains/", "/challenges/", "/profile/", "/interview/")
    if any(p in url for p in logged_in_paths):
        return True
    return False
