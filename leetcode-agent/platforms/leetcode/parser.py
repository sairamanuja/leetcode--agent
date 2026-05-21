from __future__ import annotations

import re
from typing import Iterable


def extract_runtime(body: str) -> str:
    match = re.search(r"Runtime\s+(\d+\s*ms)", body, flags=re.I)
    return match.group(1) if match else ""


def extract_failure_context(body: str, verdict: str) -> str:
    if verdict == "Accepted":
        return ""
    markers: Iterable[str] = (
        verdict,
        "Input",
        "Output",
        "Expected",
        "Stdout",
        "Last executed input",
    )
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    interesting: list[str] = []
    for idx, line in enumerate(lines):
        if any(marker.lower() in line.lower() for marker in markers):
            interesting.extend(lines[max(0, idx - 1) : idx + 8])
    if not interesting:
        return body[:2000]
    deduped = list(dict.fromkeys(interesting))
    return "\n".join(deduped)[:3000]
