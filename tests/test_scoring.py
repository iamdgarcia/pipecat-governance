# -*- coding: utf-8 -*-
from pipecat_governance.scenario import Scenario
from pipecat_governance.scoring import (Scorecard, diff_scorecards,
                                        score_scenario)


def _scenario(**over):
    d = {
        "id": "refund", "title": "Refund", "persona": "customer",
        "user_turns": ["refund please"],
        "assertions": [
            {"kind": "contains", "target": "refund"},
            {"kind": "not_contains", "target": "impossible"},
        ],
    }
    d.update(over)
    return Scenario.from_dict(d)


def test_score_pass_and_fail():
    good = score_scenario(_scenario(), ["refund please", "your refund is processed"])
    assert good.passed and len(good.results) == 2
    bad = score_scenario(_scenario(), ["refund please", "that is impossible"])
    assert not bad.passed
    kinds = [(r.kind, r.passed) for r in bad.results]
    assert kinds == [("contains", True), ("not_contains", False)]


def test_scorecard_json_roundtrip():
    sc = score_scenario(_scenario(), ["a", "refund ok"], label="v2")
    sc2 = Scorecard.from_json(sc.to_json())
    assert sc2 == sc


def test_diff_detects_regression_and_fix():
    base = [score_scenario(_scenario(), ["a", "refund ok"]),   # passes
            score_scenario(_scenario(id="tone"), ["a", "sorry"],)]  # fails assertion
    cand = [score_scenario(_scenario(), ["a", "that is impossible"]),  # REGRESSES
            score_scenario(_scenario(id="tone"), ["a", "refund sorry"])]  # FIXED
    rep = diff_scorecards(base, cand)
    assert rep["regressions"] == ["refund"]
    assert rep["fixed"] == ["tone"]
    assert rep["gate_passed"] is False


def test_diff_new_scenarios_listed():
    base = [score_scenario(_scenario(), ["a", "refund ok"])]
    cand = base + [score_scenario(_scenario(id="new1"), ["a", "refund ok"])]
    rep = diff_scorecards(base, cand)
    assert rep["new"] == ["new1"] and rep["gate_passed"] is True
