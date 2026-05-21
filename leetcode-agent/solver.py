from __future__ import annotations

import os
import time
from pathlib import Path

from google import genai
from google.genai import types

from config import AgentConfig
from utils.text import strip_markdown_code_fence


class SolverError(RuntimeError):
    pass


class LLMSolver:
    def __init__(self, config: AgentConfig) -> None:
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise SolverError("Set GEMINI_API_KEY for the Gemini SDK.")
        self.client = genai.Client(api_key=api_key)
        self.primary_model = config.llm_model
        fallback = os.getenv("LLM_FALLBACK_MODEL", "").strip()
        self.models = [self.primary_model]
        if fallback and fallback != self.primary_model:
            self.models.append(fallback)
        self.max_retries = max(1, int(os.getenv("LLM_MAX_RETRIES", "2")))
        self.timeout_seconds = float(os.getenv("LLM_TIMEOUT", "60"))
        self.prompt_template = (config.root / "prompts" / "solve.txt").read_text(
            encoding="utf-8"
        )

    def solve(
        self,
        problem_text: str,
        failure_context: str | None = None,
        prompt_template: str | None = None,
    ) -> str:
        template = prompt_template or self.prompt_template
        language = self._detect_language(template)
        prompt = template.format(problem_text=problem_text)
        if failure_context:
            prompt += (
                "\n\nPrevious submission failed. Fix the code using this failure context:\n"
                f"{failure_context.strip()}\n"
            )

        if language == "python":
            system = (
                "Return only Python code. No markdown, no comments, no explanations. "
                "Match stdin/stdout format exactly as described in the problem. "
                "Optimize for accepted submissions and handle edge cases without TLE."
            )
        else:
            system = (
                "Return only Java code. No markdown, no comments, no explanations. "
                "The code must define class Solution. Optimize for accepted "
                "submissions and handle edge cases without TLE."
            )

        last_error: Exception | None = None
        for model in self.models:
            for attempt in range(1, self.max_retries + 1):
                try:
                    response = self.client.models.generate_content(
                        model=model,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            system_instruction=system,
                            temperature=0.15,
                        ),
                    )
                    content = response.text or ""
                    code = strip_markdown_code_fence(content)
                    self._validate(code, language)
                    return code
                except Exception as exc:
                    last_error = exc
                    if attempt < self.max_retries:
                        time.sleep(1.5)
                        continue
                    break

        raise SolverError(f"LLM request failed after retries: {last_error}")

    @staticmethod
    def _detect_language(template: str) -> str:
        if "python" in template.lower():
            return "python"
        return "java"

    @staticmethod
    def _validate(code: str, language: str = "java") -> None:
        if not code.strip():
            raise SolverError("LLM returned empty code.")
        if language == "java" and "class Solution" not in code:
            raise SolverError("LLM output did not include class Solution.")


def save_candidate_solution(root: Path, slug: str, attempt: int, code: str) -> Path:
    out_dir = root / "candidate_solutions"
    out_dir.mkdir(parents=True, exist_ok=True)
    ext = "java" if "class Solution" in code else "py"
    path = out_dir / f"{slug}.attempt{attempt}.{ext}"
    path.write_text(code.rstrip() + "\n", encoding="utf-8")
    return path

