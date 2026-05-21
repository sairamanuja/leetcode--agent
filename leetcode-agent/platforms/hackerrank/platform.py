from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from urllib.parse import urljoin

from playwright.async_api import Page

from browser import BrowserManager
from config import AgentConfig
from memory import SolvedMemory
from platforms.base import ProblemSpec, SubmissionResult
from utils.logging import DailyLogger

from .navigator import is_logged_in
from .parser import extract_statement, extract_title
from .selectors import (
    DASHBOARD_URL,
    EDITOR_SELECTORS,
    LOGIN_URL,
    VERDICT_SELECTORS,
)
from .submitter import submit_solution
from .verdicts import VERDICT_MAP, VERDICTS


class HackerRankPlatform:
    name = "hackerrank"

    def __init__(self, config: AgentConfig) -> None:
        self.config = config
        self.page: Page | None = None
        self.prompt_template = self._load_prompt(config.root)

    async def ensure_login(self, browser: BrowserManager, config: AgentConfig) -> None:
        page = await self._get_page(browser)
        await page.goto(DASHBOARD_URL, wait_until="domcontentloaded")
        await browser.settle(page)
        if await is_logged_in(page):
            return

        print(
            "\nHackerRank login is required. A Chrome window is open.\n"
            "Log in manually and complete any CAPTCHA/MFA yourself."
        )
        await page.goto(LOGIN_URL, wait_until="domcontentloaded")
        await browser.settle(page)
        if sys.stdin.isatty():
            print("Press Enter here after login.")
            await asyncio.to_thread(input)
        else:
            await self._wait_for_login(page, config.login_wait_seconds)
        await page.goto(DASHBOARD_URL, wait_until="domcontentloaded")
        await browser.settle(page)
        if not await is_logged_in(page):
            raise RuntimeError("Login was not detected; HackerRank session is missing.")

    async def select_problems(
        self,
        browser: BrowserManager,
        config: AgentConfig,
        memory: SolvedMemory,
        logger: DailyLogger,
    ) -> list[ProblemSpec]:
        urls = []
        if config.hackerrank_problem_urls:
            urls = list(config.hackerrank_problem_urls)
        else:
            page = await self._get_page(browser)
            for domain in config.hackerrank_domains:
                # HackerRank is a React SPA — URL query params don't apply filters.
                # Navigate to the base domain page, then click each subdomain checkbox.
                list_url = f"https://www.hackerrank.com/domains/{domain}"
                try:
                    await page.goto(list_url, wait_until="domcontentloaded", timeout=60_000)
                except Exception:
                    pass
                await browser.settle(page)

                # Click each subdomain checkbox in the sidebar filter panel
                for subdomain in config.hackerrank_subdomains:
                    label = subdomain.replace("-", " ").title()  # "warmup" → "Warmup"
                    try:
                        cb = page.get_by_text(label, exact=True).first
                        if await cb.count() and await cb.is_visible():
                            await cb.click(timeout=3000)
                            await page.wait_for_timeout(800)
                    except Exception:
                        pass

                # Wait for filtered results to render
                await browser.settle(page, short=True)
                try:
                    await page.wait_for_selector("a[href*='/challenges/']", timeout=15_000)
                except Exception:
                    pass

                # Scroll to trigger lazy-load
                await browser.human_scroll(page, steps=12)
                await browser.settle(page, short=True)

                anchors = page.locator("a[href*='/challenges/']")
                count = await anchors.count()
                for idx in range(min(count, config.hackerrank_max_per_subdomain)):
                    href = await anchors.nth(idx).get_attribute("href")
                    if not href or "/challenges/" not in href:
                        continue
                    if any(x in href for x in ("/editorial", "/leaderboard", "/discussions", "/forum")):
                        continue
                    url = href if href.startswith("http") else urljoin("https://www.hackerrank.com", href)
                    urls.append(url)
        deduped = []
        seen = set()
        for url in urls:
            slug = self._slug_from_url(url)
            if not slug or slug in seen or memory.is_solved(self.name, slug):
                continue
            seen.add(slug)
            deduped.append(
                ProblemSpec(
                    title=slug.replace("-", " ").title(),
                    slug=slug,
                    difficulty="Unknown",
                    url=url,
                    problem_text="",
                )
            )
            if len(deduped) >= config.hackerrank_daily_target:
                break
        logger.line(
            "selected " + ", ".join(f"{p.slug}:{p.difficulty}" for p in deduped)
        )
        return deduped

    async def open_problem(self, browser: BrowserManager, problem: ProblemSpec) -> Page:
        page = await self._get_page(browser)
        await page.bring_to_front()
        await page.goto(problem.url, wait_until="domcontentloaded", timeout=60_000)
        await browser.settle(page)
        await browser.human_delay()
        await self._select_python3(page)
        return page

    async def extract_problem(
        self, browser: BrowserManager, page: Page, problem: ProblemSpec
    ) -> ProblemSpec:
        title = await extract_title(page) or problem.title
        statement = await extract_statement(page)
        problem_text = "\n\n".join(part for part in [title, statement] if part)
        return ProblemSpec(
            title=title,
            slug=problem.slug,
            difficulty=problem.difficulty,
            url=problem.url,
            problem_text=problem_text,
            function_signature="",
        )

    async def inject_solution(self, browser: BrowserManager, page: Page, code: str) -> None:
        await page.bring_to_front()
        await browser.focus_editor(page, selector=EDITOR_SELECTORS[0])
        if not await browser.set_monaco_value(page, code):
            await browser.type_into_editor(page, code)

    async def submit_solution(self, browser: BrowserManager, page: Page) -> None:
        await submit_solution(browser, page)

    async def read_verdict(self, browser: BrowserManager, page: Page) -> SubmissionResult:
        deadline = asyncio.get_running_loop().time() + 180
        while asyncio.get_running_loop().time() < deadline:
            body = await browser.body_text(page)
            for verdict in VERDICTS:
                if verdict in body:
                    canonical = VERDICT_MAP.get(verdict, verdict)
                    return SubmissionResult(verdict=canonical, detail="", runtime="")
            await asyncio.sleep(2)
        return SubmissionResult(
            verdict="Unknown",
            detail="Timed out waiting for verdict after submission.",
        )

    def normalize_verdict(self, raw: str) -> str:
        value = raw.strip().lower()
        mapping = {
            "a": "Accepted",
            "ac": "Accepted",
            "accepted": "Accepted",
            "wa": "Wrong Answer",
            "wrong": "Wrong Answer",
            "wrong answer": "Wrong Answer",
            "re": "Runtime Error",
            "runtime": "Runtime Error",
            "runtime error": "Runtime Error",
            "tle": "Time Limit Exceeded",
            "time limit": "Time Limit Exceeded",
            "time limit exceeded": "Time Limit Exceeded",
            "ce": "Compilation Error",
            "compile": "Compilation Error",
            "compile error": "Compilation Error",
            "skip": "Skipped",
            "s": "Skipped",
        }
        return mapping.get(value, "Unknown")

    async def _get_page(self, browser: BrowserManager) -> Page:
        if not self.page:
            self.page = await browser.new_page()
        return self.page

    async def _is_logged_in(self, page: Page) -> bool:
        return await is_logged_in(page)

    async def _wait_for_login(self, page: Page, timeout_seconds: int) -> None:
        deadline = asyncio.get_running_loop().time() + timeout_seconds
        while asyncio.get_running_loop().time() < deadline:
            if await self._is_logged_in(page):
                return
            await asyncio.sleep(2)
        raise RuntimeError("Timed out waiting for HackerRank login to complete.")

    async def _select_python3(self, page: Page) -> None:
        await page.wait_for_timeout(2000)

        # 1. Native <select> — fastest path
        for sel in ("select[name='language']", "select[data-attr2='language']", "select"):
            try:
                el = page.locator(sel).first
                if not await el.count():
                    continue
                options = await page.eval_on_selector(
                    sel,
                    "el => Array.from(el.options).map(o => ({v: o.value, t: o.text}))",
                )
                py3 = next(
                    (o for o in options if "python 3" in o["t"].lower() or "python3" in o["t"].lower()),
                    None,
                )
                if py3:
                    await el.select_option(value=py3["v"])
                    await page.wait_for_timeout(800)
                    return
            except Exception:
                continue

        # 2. Open the dropdown by clicking the current-language trigger
        # Try React-Select class-based triggers first
        opened = False
        for sel in (
            ".Select-control",
            ".Select-value",
            ".Select-value-label",
            "[class*='Select-control']",
            "[class*='language-select']",
            "[class*='languageDropdown']",
            "[data-attr2='language']",
        ):
            try:
                el = page.locator(sel).first
                if not await el.count() or not await el.is_visible():
                    continue
                await el.click(timeout=3000)
                await page.wait_for_timeout(600)
                opened = True
                break
            except Exception:
                continue

        # Fall back to clicking whichever language text is currently visible
        if not opened:
            for lang_text in (
                "C++11", "C++14", "C++17", "C++20", "C", "C#", "Clojure",
                "Java", "Java 8", "Java 15", "Java 21",
                "Python", "Python 2", "PyPy",
                "Ruby", "Swift", "Go", "Scala", "Kotlin",
                "JavaScript", "TypeScript", "PHP", "Perl", "Erlang", "OCaml",
            ):
                try:
                    el = page.get_by_text(lang_text, exact=True).first
                    if await el.count() and await el.is_visible():
                        await el.click(timeout=2000)
                        await page.wait_for_timeout(600)
                        opened = True
                        break
                except Exception:
                    continue

        if opened:
            # 3a. Find Python 3 by exact text
            for label in ("Python 3", "Python3", "python3"):
                try:
                    opt = page.get_by_text(label, exact=True).first
                    if await opt.count() and await opt.is_visible():
                        await opt.click(timeout=3000)
                        await page.wait_for_timeout(800)
                        return
                except Exception:
                    continue

            # 3b. Scan by role
            for role in ("option", "menuitem"):
                try:
                    opts = page.get_by_role(role)
                    count = await opts.count()
                    for i in range(count):
                        text = (await opts.nth(i).inner_text(timeout=1000)).strip()
                        if "python 3" in text.lower():
                            await opts.nth(i).click(timeout=3000)
                            await page.wait_for_timeout(800)
                            return
                except Exception:
                    continue

            # 3c. React-Select option elements
            try:
                opts = page.locator(".Select-option, [class*='Select-option']")
                count = await opts.count()
                for i in range(count):
                    text = (await opts.nth(i).inner_text(timeout=1000)).strip()
                    if "python 3" in text.lower():
                        await opts.nth(i).click(timeout=3000)
                        await page.wait_for_timeout(800)
                        return
            except Exception:
                pass

        # 4. JavaScript fallback — force native select value + fire change event
        try:
            await page.evaluate("""
                () => {
                    const sel = document.querySelector('select');
                    if (!sel) return;
                    const opt = Array.from(sel.options).find(
                        o => o.text.toLowerCase().includes('python 3') || o.text.toLowerCase().includes('python3')
                    );
                    if (!opt) return;
                    sel.value = opt.value;
                    ['change', 'input'].forEach(ev =>
                        sel.dispatchEvent(new Event(ev, { bubbles: true }))
                    );
                }
            """)
            await page.wait_for_timeout(800)
        except Exception:
            pass

    @staticmethod
    def _slug_from_url(url: str) -> str:
        if "/challenges/" not in url:
            return ""
        slug = url.split("/challenges/")[-1].split("/")[0]
        return slug.strip()

    @staticmethod
    def _load_prompt(root: Path) -> str:
        prompt = root / "prompts" / "hackerrank_solve.txt"
        return prompt.read_text(encoding="utf-8")
