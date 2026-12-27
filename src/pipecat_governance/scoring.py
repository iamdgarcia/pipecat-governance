# -*- coding: utf-8 -*-
"""Scoring: turn business assertions into pass/fail results and regression diffs.

A scorecard is the release gate artifact: did this version of the bot still
satisfy every business scenario? A diff between two scorecards is the
review: what regressed, what got fixed.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path

from .scenario import Scenario


@dataclass
class AssertionResult:
    kind: str
    target: str
    scope: str
    passed: bool
    rationale: str = ""


@dataclass
class Scorecard:
    scenario_id: str
    scenario_title: str
    passed: bool
    results: list[AssertionResult] = field(default_factory=list)
    turns: int = 0
    label: str = ""  # e.g. bot version / prompt tag under test

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, indent=1)

    @classmethod
    def from_json(cls, text: str) -> "Scorecard":
        d = json.loads(text)
        d["results"] = [AssertionResult(**r) for r in d["results"]]
        return cls(**d)

    def save(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(self.to_json() + "\n", encoding="utf-8")


def score_scenario(scenario: Scenario, transcript: list[str], label: str = "") -> Scorecard:
    results = []
    for a in scenario.assertions:
        try:
            passed = a.check(transcript)
        except ValueError:
            raise
        results.append(AssertionResult(kind=a.kind, target=a.target, scope=a.scope,
                                       passed=passed, rationale=a.rationale))
    return Scorecard(
        scenario_id=scenario.id, scenario_title=scenario.title,
        passed=all(r.passed for r in results), results=results,
        turns=len(transcript), label=label,
    )


def diff_scorecards(base: list[Scorecard], candidate: list[Scorecard]) -> dict:
    """Regression report: which scenarios flipped between two runs."""
    b = {s.scenario_id: s for s in base}
    c = {s.scenario_id: s for s in candidate}
    ids = sorted(set(b) | set(c))
    report = {"regressions": [], "fixed": [], "still_failing": [], "new": []}
    for sid in ids:
        bc, cc = b.get(sid), c.get(sid)
        if bc is None:
            report["new"].append(sid)
        elif cc is None:
            continue
        elif bc.passed and not cc.passed:
            report["regressions"].append(sid)
        elif not bc.passed and cc.passed:
            report["fixed"].append(sid)
        elif not bc.passed and not cc.passed:
            report["still_failing"].append(sid)
    report["gate_passed"] = not report["regressions"]
    return report
