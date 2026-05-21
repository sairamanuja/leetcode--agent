from __future__ import annotations

import re
from html import unescape

from bs4 import BeautifulSoup


def html_to_text(html: str | None) -> str:
    if not html:
        return ""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    text = soup.get_text("\n")
    return normalize_text(text)


def normalize_text(text: str) -> str:
    text = unescape(text or "")
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def strip_markdown_code_fence(text: str) -> str:
    cleaned = (text or "").strip()
    fence = re.fullmatch(r"```\w*\s*(.*?)```", cleaned, flags=re.S | re.I)
    if fence:
        return fence.group(1).strip()
    cleaned = re.sub(r"^```\w*\s*", "", cleaned, flags=re.I).strip()
    cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    return cleaned

