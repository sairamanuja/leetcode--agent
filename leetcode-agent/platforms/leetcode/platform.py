from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from playwright.async_api import Page

from browser import BrowserManager
from config import AgentConfig
from leetcode_api import LeetCodeAPI, QuestionSummary, select_daily_questions, _daily_topic
from memory import SolvedMemory
from platforms.base import ProblemSpec, SubmissionResult
from utils.logging import DailyLogger

from . import parser
from .navigator import has_avatar
from .submitter import submit_solution
from .verdicts import VERDICTS


class LeetCodePlatform:
    name = "leetcode"

    def __init__(self, config: AgentConfig) -> None:
        self.config = config
        self.api = LeetCodeAPI()
        self.page: Page | None = None
        self.prompt_template = self._load_prompt(config.root)

    async def ensure_login(self, browser: BrowserManager, config: AgentConfig) -> None:
        page = await self._get_page(browser)
        await browser.grant_permissions("https://leetcode.com", ["clipboard-read", "clipboard-write"])
        await page.goto("https://leetcode.com/problemset/", wait_until="domcontentloaded")
        await browser.settle(page)
        if await self._is_logged_in(browser, page):
            self.api.set_browser_cookies(await browser.cookies("https://leetcode.com"))
            return

        print(
            "\nLeetCode login is required. A Chrome window is open.\n"
            "Log in manually and complete any CAPTCHA/MFA yourself."
        )
        await page.goto("https://leetcode.com/accounts/login/", wait_until="domcontentloaded")
        await browser.settle(page)
        if sys.stdin.isatty():
            print("Press Enter here after login.")
            await asyncio.to_thread(input)
        else:
            print(
                f"Waiting up to {config.login_wait_seconds} seconds for the session cookie."
            )
            await self._wait_for_login(browser, page, config.login_wait_seconds)
        await page.goto("https://leetcode.com/problemset/", wait_until="domcontentloaded")
        await browser.settle(page)
        if not await self._is_logged_in(browser, page):
            raise RuntimeError("Login was not detected; LEETCODE_SESSION cookie is missing.")
        self.api.set_browser_cookies(await browser.cookies("https://leetcode.com"))

    async def select_problems(
        self,
        browser: BrowserManager,
        config: AgentConfig,
        memory: SolvedMemory,
        logger: DailyLogger,
    ) -> list[ProblemSpec]:
        topic = _daily_topic()
        logger.line(f"daily_topic={topic}")
        print(f"Today's topic: {topic}")
        selected = select_daily_questions(
            api=self.api,
            memory=memory,
            quotas=config.quotas or {"Easy": 1, "Medium": 4, "Hard": 4},
            min_acceptance_rate=config.min_acceptance_rate,
            platform=self.name,
        )[: config.daily_target]
        logger.line(
            "selected "
            + ", ".join(
                f"{q.title_slug}:{q.difficulty}:{q.ac_rate:.1f}" for q in selected
            )
        )
        return [self._summary_to_spec(q) for q in selected]

    async def open_problem(self, browser: BrowserManager, problem: ProblemSpec) -> Page:
        page = await self._get_page(browser)
        await page.bring_to_front()
        await page.goto(problem.url, wait_until="domcontentloaded", timeout=60_000)
        await browser.settle(page)
        await browser.human_delay()
        await self._try_select_java(page)
        return page

    async def extract_problem(
        self, browser: BrowserManager, page: Page, problem: ProblemSpec
    ) -> ProblemSpec:
        detail = self.api.get_question(problem.slug)
        return ProblemSpec(
            title=detail.title,
            slug=detail.title_slug,
            difficulty=detail.difficulty,
            url=problem.url,
            problem_text=detail.problem_text,
            function_signature=detail.function_signature,
        )

    async def inject_solution(self, browser: BrowserManager, page: Page, code: str) -> None:
        await page.bring_to_front()
        await browser.focus_editor(page)
        if not await browser.set_monaco_value(page, code):
            await browser.type_into_editor(page, code)

    async def submit_solution(self, browser: BrowserManager, page: Page) -> None:
        await submit_solution(browser, page)

    async def read_verdict(self, browser: BrowserManager, page: Page) -> SubmissionResult:
        deadline = asyncio.get_running_loop().time() + 120
        while asyncio.get_running_loop().time() < deadline:
            body = await browser.body_text(page)
            for verdict in VERDICTS:
                if verdict in body:
                    return SubmissionResult(
                        verdict=verdict,
                        detail=parser.extract_failure_context(body, verdict),
                        runtime=parser.extract_runtime(body),
                    )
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
            "ce": "Compile Error",
            "compile": "Compile Error",
            "compile error": "Compile Error",
            "mle": "Memory Limit Exceeded",
            "memory": "Memory Limit Exceeded",
            "memory limit exceeded": "Memory Limit Exceeded",
            "skip": "Skipped",
            "s": "Skipped",
        }
        return mapping.get(value, "Unknown")

    def _summary_to_spec(self, summary: QuestionSummary) -> ProblemSpec:
        return ProblemSpec(
            title=summary.title,
            slug=summary.title_slug,
            difficulty=summary.difficulty,
            url=f"https://leetcode.com/problems/{summary.title_slug}/",
            problem_text="",
        )

    async def _get_page(self, browser: BrowserManager) -> Page:
        if not self.page:
            self.page = await browser.new_page()
        return self.page

    async def _has_session_cookie(self, browser: BrowserManager) -> bool:
        cookies = await browser.cookies("https://leetcode.com")
        return any(c.get("name") == "LEETCODE_SESSION" and c.get("value") for c in cookies)

    async def _is_logged_in(self, browser: BrowserManager, page: Page) -> bool:
        if await self._has_session_cookie(browser) and "/accounts/login" not in page.url:
            return True
        return await has_avatar(page)

    async def _wait_for_login(
        self, browser: BrowserManager, page: Page, timeout_seconds: int
    ) -> None:
        deadline = asyncio.get_running_loop().time() + timeout_seconds
        while asyncio.get_running_loop().time() < deadline:
            if await self._is_logged_in(browser, page):
                return
            await asyncio.sleep(2)
        raise RuntimeError("Timed out waiting for LeetCode login to complete.")

    async def _try_select_java(self, page: Page) -> None:
        await page.wait_for_timeout(2000)

        # Selectors that point to the current-language button/label
        triggers = [
            "[data-cy='lang-select']",
            "button:has-text('Python3')",
            "button:has-text('Python')",
            "button:has-text('C++')",
            "button:has-text('JavaScript')",
            "button:has-text('TypeScript')",
            # catch-all: any button in the toolbar whose text is a language name
            ".relative button",
        ]
        for selector in triggers:
            try:
                locator = page.locator(selector).first
                if await locator.count() == 0:
                    continue
                text = (await locator.inner_text(timeout=2000)).strip()
                if "Java" in text and "JavaScript" not in text:
                    return  # already Java
                await locator.click(timeout=3000)
                await page.wait_for_timeout(600)

                # Find "Java" in the opened dropdown — exclude "JavaScript"
                all_opts = page.get_by_role("option")
                count = await all_opts.count()
                for i in range(count):
                    opt_text = (await all_opts.nth(i).inner_text(timeout=1000)).strip()
                    if opt_text == "Java":
                        await all_opts.nth(i).click(timeout=3000)
                        await page.wait_for_timeout(1000)
                        return

                # Fallback: look for list items containing exactly "Java"
                for item_sel in ("li:has-text('Java')", "[role='menuitem']:has-text('Java')"):
                    items = page.locator(item_sel)
                    n = await items.count()
                    for i in range(n):
                        t = (await items.nth(i).inner_text(timeout=1000)).strip()
                        if t == "Java":
                            await items.nth(i).click(timeout=3000)
                            await page.wait_for_timeout(1000)
                            return
                return
            except Exception:
                continue

    @staticmethod
    def _load_prompt(root: Path) -> str:
        leet_prompt = root / "prompts" / "leetcode_solve.txt"
        if leet_prompt.exists():
            return leet_prompt.read_text(encoding="utf-8")
        return (root / "prompts" / "solve.txt").read_text(encoding="utf-8")
