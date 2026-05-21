from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass
class ProblemRun:
    platform: str
    title: str
    slug: str
    difficulty: str
    verdict: str
    attempts: int
    runtime: str = ""
    note: str = ""
    model: str = ""


class DailyLogger:
    def __init__(self, log_dir: Path) -> None:
        self.log_dir = log_dir
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.log_dir / f"{datetime.now().date().isoformat()}.txt"

    def line(self, message: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(f"[{stamp}] {message}\n")

    def problem(self, run: ProblemRun) -> None:
        parts = [
            f"platform={run.platform}",
            f"problem={run.title}",
            f"slug={run.slug}",
            f"difficulty={run.difficulty}",
            f"verdict={run.verdict}",
            f"attempts={run.attempts}",
        ]
        if run.model:
            parts.append(f"model={run.model}")
        if run.runtime:
            parts.append(f"runtime={run.runtime}")
        if run.note:
            parts.append(f"note={run.note}")
        self.line(" | ".join(parts))

