from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from playwright.async_api import Page

from browser import BrowserManager
from config import AgentConfig
from memory import SolvedMemory
from utils.logging import DailyLogger


@dataclass(frozen=True)
class SubmissionResult:
    verdict: str
    detail: str = ""
    runtime: str = ""


@dataclass(frozen=True)
class ProblemSpec:
    title: str
    slug: str
    difficulty: str
    url: str
    problem_text: str
    function_signature: str = ""


class Platform(Protocol):
    name: str
    prompt_template: str

    async def ensure_login(self, browser: BrowserManager, config: AgentConfig) -> None: ...

    async def select_problems(
        self,
        browser: BrowserManager,
        config: AgentConfig,
        memory: SolvedMemory,
        logger: DailyLogger,
    ) -> list[ProblemSpec]: ...

    async def open_problem(self, browser: BrowserManager, problem: ProblemSpec) -> Page: ...

    async def extract_problem(
        self, browser: BrowserManager, page: Page, problem: ProblemSpec
    ) -> ProblemSpec: ...

    async def inject_solution(self, browser: BrowserManager, page: Page, code: str) -> None: ...

    async def submit_solution(self, browser: BrowserManager, page: Page) -> None: ...

    async def read_verdict(self, browser: BrowserManager, page: Page) -> SubmissionResult: ...

    def normalize_verdict(self, raw: str) -> str: ...
