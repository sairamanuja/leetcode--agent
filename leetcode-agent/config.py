from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parent


def _bool_env(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _split_env(name: str, default: str = "") -> list[str]:
    raw = os.getenv(name, default)
    if not raw:
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


@dataclass(frozen=True)
class AgentConfig:
    root: Path
    openai_api_key: str | None
    openai_base_url: str | None
    llm_model: str
    headless: bool
    daily_target: int
    max_retries_per_problem: int
    min_acceptance_rate: float
    login_wait_seconds: int
    browser_channel: str
    chrome_profile_directory: str | None
    browser_user_data_dir: Path
    cdp_url: str
    platform: str
    hackerrank_domains: list[str]
    hackerrank_subdomains: list[str]
    hackerrank_problem_urls: list[str]
    hackerrank_max_per_subdomain: int
    hackerrank_daily_target: int
    memory_file: Path
    log_dir: Path
    require_manual_submit: bool = True
    quotas: dict[str, int] | None = None

    @staticmethod
    def load() -> "AgentConfig":
        load_dotenv(ROOT / ".env")

        browser_dir = Path(os.getenv("BROWSER_USER_DATA_DIR", "~/.config/google-chrome-automation"))
        browser_dir = browser_dir.expanduser()
        memory_file = Path(os.getenv("MEMORY_FILE", "memory.json"))
        memory_file = memory_file.expanduser()
        log_dir = Path(os.getenv("LOG_DIR", "logs"))
        log_dir = log_dir.expanduser()

        quotas = {"Easy": 1, "Medium": 5, "Hard": 5}

        return AgentConfig(
            root=ROOT,
            openai_api_key=os.getenv("OPENAI_API_KEY") or None,
            openai_base_url=os.getenv("OPENAI_BASE_URL") or None,
            llm_model=os.getenv("LLM_MODEL", "gemini-2.0-flash"),
            headless=_bool_env("HEADLESS", False),
            daily_target=int(os.getenv("DAILY_TARGET", "11")),
            max_retries_per_problem=int(os.getenv("MAX_RETRIES_PER_PROBLEM", "3")),
            min_acceptance_rate=float(os.getenv("MIN_ACCEPTANCE_RATE", "40")),
            login_wait_seconds=int(os.getenv("LOGIN_WAIT_SECONDS", "300")),
            browser_channel=os.getenv("BROWSER_CHANNEL", "chrome").strip().lower(),
            chrome_profile_directory=os.getenv("CHROME_PROFILE_DIRECTORY", "Default") or None,
            browser_user_data_dir=(ROOT / browser_dir).resolve()
            if not browser_dir.is_absolute()
            else browser_dir,
            cdp_url=os.getenv("CDP_URL", "http://localhost:9222").strip(),
            platform=os.getenv("PLATFORM", "leetcode").strip().lower(),
            hackerrank_domains=_split_env("HACKERRANK_DOMAINS", "algorithms"),
            hackerrank_subdomains=_split_env(
                "HACKERRANK_SUBDOMAINS",
                "warmup,implementation,strings,sorting,search",
            ),
            hackerrank_problem_urls=_split_env("HACKERRANK_PROBLEM_URLS", ""),
            hackerrank_max_per_subdomain=int(
                os.getenv("HACKERRANK_MAX_PER_SUBDOMAIN", "20")
            ),
            hackerrank_daily_target=int(os.getenv("HACKERRANK_DAILY_TARGET", "5")),
            memory_file=(ROOT / memory_file).resolve()
            if not memory_file.is_absolute()
            else memory_file,
            log_dir=(ROOT / log_dir).resolve() if not log_dir.is_absolute() else log_dir,
            require_manual_submit=_bool_env("REQUIRE_MANUAL_SUBMIT", True),
            quotas=quotas,
        )
