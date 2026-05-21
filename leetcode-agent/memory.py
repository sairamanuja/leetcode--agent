from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class SolvedMemory:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._data: dict[str, dict[str, bool]] = {}
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            self._data = {}
            self.save()
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            backup = self.path.with_suffix(".json.bak")
            backup.write_text(self.path.read_text(encoding="utf-8"), encoding="utf-8")
            raw = {}
        if isinstance(raw, dict) and raw and all(isinstance(v, bool) for v in raw.values()):
            self._data = {"leetcode": {str(k): bool(v) for k, v in raw.items()}, "hackerrank": {}}
        else:
            leetcode = {
                str(k): bool(v)
                for k, v in (raw.get("leetcode") or {}).items()
                if isinstance(v, bool)
            }
            hackerrank = {
                str(k): bool(v)
                for k, v in (raw.get("hackerrank") or {}).items()
                if isinstance(v, bool)
            }
            self._data = {"leetcode": leetcode, "hackerrank": hackerrank}

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        tmp.replace(self.path)

    def is_solved(self, platform: str, title_slug: str) -> bool:
        return self._data.get(platform, {}).get(title_slug, False)

    def mark_solved(self, platform: str, title_slug: str) -> None:
        self._data.setdefault(platform, {})[title_slug] = True
        self.save()

    def as_dict(self) -> dict[str, Any]:
        return {k: dict(v) for k, v in self._data.items()}

