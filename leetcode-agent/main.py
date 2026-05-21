from __future__ import annotations

import argparse
import asyncio
import sys
import traceback
from datetime import datetime

from browser import BrowserManager
from config import AgentConfig
from memory import SolvedMemory
from platforms import Platform
from platforms.hackerrank import HackerRankPlatform
from platforms.leetcode import LeetCodePlatform
from solver import LLMSolver, SolverError, save_candidate_solution
from utils.logging import DailyLogger, ProblemRun


ACCEPTED = "Accepted"


def _load_platform(config: AgentConfig) -> Platform:
    if config.platform == "hackerrank":
        return HackerRankPlatform(config)
    return LeetCodePlatform(config)


async def solve_problem(
    browser: BrowserManager,
    solver: LLMSolver,
    platform: Platform,
    memory: SolvedMemory,
    logger: DailyLogger,
    config: AgentConfig,
    problem,
) -> str:
    failure_context: str | None = None
    last_verdict = "Skipped"
    result = None

    page = await platform.open_problem(browser, problem)
    detailed = await platform.extract_problem(browser, page, problem)

    for attempt in range(1, config.max_retries_per_problem + 1):
        try:
            logger.line(
                f"llm_start platform={platform.name} slug={problem.slug} attempt={attempt} model={config.llm_model}"
            )
            code = solver.solve(
                detailed.problem_text,
                failure_context=failure_context,
                prompt_template=platform.prompt_template,
            )
            logger.line(
                f"llm_done platform={platform.name} slug={problem.slug} attempt={attempt} chars={len(code)}"
            )
            candidate_path = save_candidate_solution(
                config.root, problem.slug, attempt, code
            )
            logger.line(
                f"candidate_saved platform={platform.name} slug={problem.slug} attempt={attempt} path={candidate_path}"
            )

            await platform.inject_solution(browser, page, code)
            if config.require_manual_submit:
                print(
                    f"\nPrepared {problem.slug} attempt {attempt} in the browser."
                    "\nReview it, click Submit manually, then enter the verdict shown by the platform."
                )
                if not sys.stdin.isatty():
                    last_verdict = "Skipped"
                else:
                    verdict_raw = await asyncio.to_thread(
                        input,
                        "Verdict [accepted/wrong/runtime/tle/compile/mle/skip/unknown]: ",
                    )
                    last_verdict = platform.normalize_verdict(verdict_raw)
                    if last_verdict == "Unknown":
                        result = await platform.read_verdict(browser, page)
                        last_verdict = result.verdict
            else:
                await platform.submit_solution(browser, page)
                result = await platform.read_verdict(browser, page)
                last_verdict = result.verdict

            logger.problem(
                ProblemRun(
                    platform=platform.name,
                    title=detailed.title,
                    slug=detailed.slug,
                    difficulty=detailed.difficulty,
                    verdict=last_verdict,
                    attempts=attempt,
                    runtime=getattr(result, "runtime", "") if result else "",
                    note=(getattr(result, "detail", "") or "")[:350] if result else "",
                    model=config.llm_model,
                )
            )

            if last_verdict == ACCEPTED:
                memory.mark_solved(platform.name, detailed.slug)
                return last_verdict

            failure_context = getattr(result, "detail", "") or last_verdict
            await asyncio.sleep(5)
        except SolverError as exc:
            failure_context = f"Previous generated code was invalid: {exc}"
            last_verdict = "Generation Error"
            logger.line(
                f"generation_error platform={platform.name} slug={problem.slug} attempt={attempt} error={exc}"
            )
        except Exception as exc:  # noqa: BLE001 - keep daily cycle alive
            failure_context = f"Automation error: {exc}"
            last_verdict = "Automation Error"
            logger.line(
                f"automation_error platform={platform.name} slug={problem.slug} attempt={attempt} error={exc}"
            )
            logger.line(traceback.format_exc())

    return last_verdict


async def run(platform_arg: str | None) -> int:
    config = AgentConfig.load()
    if platform_arg:
        config = AgentConfig(**{**config.__dict__, "platform": platform_arg})
    logger = DailyLogger(config.log_dir)
    logger.line(
        f"run_started at={datetime.now().isoformat(timespec='seconds')} platform={config.platform}"
    )

    memory = SolvedMemory(config.memory_file)
    try:
        solver = LLMSolver(config)
    except SolverError as exc:
        logger.line(f"startup_blocked reason={exc}")
        print(f"Startup blocked: {exc}")
        print(f"Create/edit {config.root / '.env'} with LLM settings.")
        return 2

    attempted = 0
    accepted = 0
    platform = _load_platform(config)

    try:
        browser_cm = BrowserManager(config)
        await browser_cm.start()
    except RuntimeError as exc:
        logger.line(f"browser_start_blocked reason={exc}")
        print(f"Browser start blocked: {exc}")
        return 4

    async with browser_cm as browser:
        try:
            await platform.ensure_login(browser, config)
        except RuntimeError as exc:
            logger.line(f"login_blocked reason={exc}")
            print(f"Login required: {exc}")
            print("Run again from a normal terminal, log in in the Chrome window, then continue.")
            return 3

        if not sys.stdin.isatty() and config.require_manual_submit:
            logger.line("startup_blocked reason=non_interactive_stdin")
            print("Startup blocked: run from a normal terminal so verdict prompts can be answered.")
            return 5

        selected = await platform.select_problems(browser, config, memory, logger)
        if not selected:
            logger.line("no_questions_selected")
            print("No eligible unsolved questions were selected.")
            return 1

        for problem in selected:
            attempted += 1
            print(
                f"\n[{attempted}/{len(selected)}] {problem.title} "
                f"({problem.difficulty})"
            )
            verdict = await solve_problem(
                browser=browser,
                solver=solver,
                platform=platform,
                memory=memory,
                logger=logger,
                config=config,
                problem=problem,
            )
            if verdict == ACCEPTED:
                accepted += 1
            await asyncio.sleep(8)

    logger.line(f"run_finished attempted={attempted} accepted={accepted}")
    print(f"\nDone. Attempted {attempted}; accepted {accepted}. Log: {logger.path}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--platform", choices=["leetcode", "hackerrank"], default=None)
    args = parser.parse_args()
    try:
        raise SystemExit(asyncio.run(run(args.platform)))
    except KeyboardInterrupt:
        print("\nInterrupted cleanly.")
        raise SystemExit(130)


if __name__ == "__main__":
    main()
