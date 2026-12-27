# -*- coding: utf-8 -*-
"""Evaluation scenario: the versionable business artifact.

A scenario captures one business situation worth testing forever:
who the user is, what they do turn by turn, and the policy assertions
the bot must satisfy. Scenarios are YAML so non-developers can read
and review them.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError as e:  # pragma: no cover
    raise ImportError("pipecat-governance needs PyYAML: pip install pyyaml") from e

REQUIRED = ("id", "title", "persona", "user_turns", "assertions")


@dataclass
class Assertion:
    """One checkable business expectation.

    kind: "contains" | "not_contains" | "regex"
    target: text pattern to look for in bot replies
    scope: "session" (whole transcript) or a turn index (0-based)
    rationale: why the business cares (shown in scorecards)
    """

    kind: str
    target: str
    scope: str = "session"
    rationale: str = ""

    def check(self, transcript: list[str]) -> bool:
        text = " ".join(transcript) if self.scope == "session" else _turn(transcript, self.scope)
        if self.kind == "contains":
            return self.target.lower() in text.lower()
        if self.kind == "not_contains":
            return self.target.lower() not in text.lower()
        if self.kind == "regex":
            return re.search(self.target, text, re.IGNORECASE) is not None
        raise ValueError(f"unknown assertion kind: {self.kind}")


def _turn(transcript: list[str], scope: str) -> str:
    if scope.startswith("bot:"):
        idx = int(scope[4:])
        bots = transcript[1::2]
        return bots[idx] if idx < len(bots) else ""
    idx = int(scope)
    return transcript[idx] if idx < len(transcript) else ""


@dataclass
class Scenario:
    id: str
    title: str
    persona: str
    user_turns: list[str]
    assertions: list[Assertion] = field(default_factory=list)
    description: str = ""
    tags: list[str] = field(default_factory=list)
    source: str = ""  # provenance: session id / reviewer that created it

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Scenario":
        missing = [k for k in REQUIRED if k not in d]
        if missing:
            raise ValueError(f"scenario missing required fields: {missing}")
        assertions = []
        for a in d.get("assertions") or []:
            if isinstance(a, str):
                a = {"kind": "contains", "target": a}
            assertions.append(Assertion(**a))
        return cls(
            id=d["id"], title=d["title"], persona=d["persona"],
            user_turns=list(d["user_turns"]), assertions=assertions,
            description=d.get("description", ""),
            tags=list(d.get("tags") or []), source=d.get("source", ""),
        )

    @classmethod
    def from_yaml(cls, path: str | Path) -> "Scenario":
        d = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        return cls.from_dict(d)

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": self.id, "title": self.title, "persona": self.persona,
            "user_turns": self.user_turns,
            "assertions": [vars(a) for a in self.assertions],
            "tags": self.tags,
        }
        if self.description:
            out["description"] = self.description
        if self.source:
            out["source"] = self.source
        return out

    def to_yaml(self) -> str:
        return yaml.safe_dump(self.to_dict(), sort_keys=False, allow_unicode=True)
