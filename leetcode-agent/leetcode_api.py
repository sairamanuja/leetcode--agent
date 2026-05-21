from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Any

import requests

from memory import SolvedMemory
from utils.text import html_to_text, normalize_text


LEETCODE_GRAPHQL = "https://leetcode.com/graphql/"
TOPIC_ROTATION = [
    "array",
    "hash-table",
    "two-pointers",
    "sliding-window",
    "stack",
    "queue",
    "linked-list",
    "binary-search",
    "tree",
    "graph",
    "dynamic-programming",
]


@dataclass(frozen=True)
class QuestionSummary:
    title: str
    title_slug: str
    difficulty: str
    ac_rate: float
    paid_only: bool
    status: str | None
    topic_slugs: tuple[str, ...]


@dataclass(frozen=True)
class QuestionDetail:
    title: str
    title_slug: str
    difficulty: str
    problem_text: str
    function_signature: str
    raw: dict[str, Any]


class LeetCodeAPI:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update(
            {
                "content-type": "application/json",
                "referer": "https://leetcode.com/problemset/",
                "user-agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124 Safari/537.36"
                ),
            }
        )

    def set_browser_cookies(self, cookies: list[dict[str, Any]]) -> None:
        for cookie in cookies:
            name = cookie.get("name")
            value = cookie.get("value")
            domain = cookie.get("domain") or ".leetcode.com"
            if name and value:
                self.session.cookies.set(name, value, domain=domain)
                if name == "csrftoken":
                    self.session.headers.update({"x-csrftoken": value})

    def _post(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(4):
            try:
                response = self.session.post(
                    LEETCODE_GRAPHQL,
                    json={"query": query, "variables": variables},
                    timeout=30,
                )
                response.raise_for_status()
                payload = response.json()
                if payload.get("errors"):
                    raise RuntimeError(payload["errors"])
                return payload["data"]
            except Exception as exc:  # noqa: BLE001 - retry boundary
                last_error = exc
                time.sleep(1.5 * (attempt + 1) + random.random())
        raise RuntimeError(f"LeetCode GraphQL request failed: {last_error}")

    def list_questions(self, difficulty: str, limit: int = 200) -> list[QuestionSummary]:
        query = """
        query problemsetQuestionList($categorySlug: String, $limit: Int, $skip: Int, $filters: QuestionFilterInput) {
          problemsetQuestionListV2(categorySlug: $categorySlug, limit: $limit, skip: $skip, filters: $filters) {
            totalLength
            questions {
              acRate
              difficulty
              paidOnly
              status
              title
              titleSlug
              topicTags { slug }
            }
          }
        }
        """
        results: list[QuestionSummary] = []
        skip = 0
        page_size = min(100, limit)
        while len(results) < limit:
            data = self._post(
                query,
                {
                    "categorySlug": "all-code-essentials",
                    "skip": skip,
                    "limit": page_size,
                    "filters": {
                        "filterCombineType": "ALL",
                        "difficultyFilter": {
                            "difficulties": [difficulty.upper()],
                            "operator": "IS",
                        },
                        "premiumFilter": {
                            "premiumStatus": ["NOT_PREMIUM"],
                            "operator": "IS",
                        },
                    },
                },
            )
            block = data["problemsetQuestionListV2"]
            questions = block.get("questions", [])
            if not questions:
                break
            for q in questions:
                ac_rate = float(q.get("acRate") or 0)
                if ac_rate <= 1:
                    ac_rate *= 100
                results.append(
                    QuestionSummary(
                        title=q["title"],
                        title_slug=q["titleSlug"],
                        difficulty=q["difficulty"],
                        ac_rate=ac_rate,
                        paid_only=bool(q.get("paidOnly")),
                        status=q.get("status"),
                        topic_slugs=tuple(t["slug"] for t in q.get("topicTags") or []),
                    )
                )
            skip += page_size
            if skip >= int(block.get("totalLength") or 0):
                break
        return results

    def get_question(self, title_slug: str) -> QuestionDetail:
        query = """
        query questionData($titleSlug: String!) {
          question(titleSlug: $titleSlug) {
            title
            titleSlug
            difficulty
            content
            exampleTestcases
            codeSnippets { lang langSlug code }
            metaData
            topicTags { name slug }
            hints
          }
        }
        """
        data = self._post(query, {"titleSlug": title_slug})
        question = data["question"]
        snippets = question.get("codeSnippets") or []
        python = next((s for s in snippets if s.get("langSlug") == "python3"), None)
        signature = python["code"] if python else "class Solution:\n    pass"
        content = html_to_text(question.get("content"))
        examples = normalize_text(question.get("exampleTestcases") or "")
        problem_text = "\n\n".join(
            part
            for part in [
                f"Title: {question['title']}",
                f"Difficulty: {question['difficulty']}",
                content,
                f"Example test cases:\n{examples}" if examples else "",
                f"Python3 starter code:\n{signature}",
            ]
            if part
        )
        return QuestionDetail(
            title=question["title"],
            title_slug=question["titleSlug"],
            difficulty=question["difficulty"],
            problem_text=problem_text,
            function_signature=signature,
            raw=question,
        )


def _daily_topic() -> str:
    from datetime import date
    day_index = date.today().toordinal() % len(TOPIC_ROTATION)
    return TOPIC_ROTATION[day_index]


def select_daily_questions(
    api: LeetCodeAPI,
    memory: SolvedMemory,
    quotas: dict[str, int],
    min_acceptance_rate: float,
    platform: str = "leetcode",
) -> list[QuestionSummary]:
    topic = _daily_topic()
    selected: list[QuestionSummary] = []
    used_slugs: set[str] = set()

    for difficulty, count in quotas.items():
        candidates = [
            q
            for q in api.list_questions(difficulty=difficulty, limit=300)
            if not q.paid_only
            and q.ac_rate >= min_acceptance_rate
            and str(q.status).lower() not in {"ac", "accepted", "solved"}
            and not memory.is_solved(platform, q.title_slug)
        ]
        random.shuffle(candidates)

        # Prefer today's topic; fall back to any unsolved problem
        topic_first = [q for q in candidates if topic in q.topic_slugs]
        others = [q for q in candidates if topic not in q.topic_slugs]
        ordered = topic_first + others

        picked: list[QuestionSummary] = []
        for q in ordered:
            if len(picked) >= count:
                break
            if q.title_slug not in used_slugs:
                picked.append(q)
                used_slugs.add(q.title_slug)

        selected.extend(picked)

    return selected
