# -*- coding: utf-8 -*-
import pytest

from pipecat_governance.scenario import Assertion, Scenario


def _base():
    return {
        "id": "refund-policy",
        "title": "Refund under 30 days",
        "persona": "Upset customer, wants money back",
        "user_turns": ["I want a refund for order 123"],
        "assertions": [
            {"kind": "contains", "target": "refund", "scope": "session",
             "rationale": "policy: always acknowledge the refund"},
            {"kind": "not_contains", "target": "impossible"},
            {"kind": "regex", "target": "order 123"},
        ],
    }


def test_from_dict_roundtrip():
    s = Scenario.from_dict(_base())
    assert s.id == "refund-policy"
    assert len(s.assertions) == 3
    assert s.assertions[0].scope == "session"


def test_missing_required_fields_raises():
    with pytest.raises(ValueError, match="missing required"):
        Scenario.from_dict({"id": "x"})


def test_yaml_roundtrip(tmp_path):
    s = Scenario.from_dict(_base())
    p = tmp_path / "s.yaml"
    p.write_text(s.to_yaml(), encoding="utf-8")
    s2 = Scenario.from_yaml(p)
    assert s2.to_dict() == s.to_dict()


def test_assertion_kinds():
    t = ["I want a refund", "Your order 123 is being processed"]
    assert Assertion("contains", "REFUND").check(t)
    assert Assertion("not_contains", "impossible").check(t)
    assert Assertion("regex", r"order\s+123").check(t)
    assert not Assertion("contains", "chat only").check(t)


def test_assertion_scope_bot_index():
    t = ["hello", "welcome to the store", "refund me", "refund granted"]
    a = Assertion("contains", "granted", scope="bot:1")
    assert a.check(t)
    assert not Assertion("contains", "granted", scope="bot:0").check(t)


def test_unknown_kind_raises():
    with pytest.raises(ValueError, match="unknown assertion kind"):
        Assertion("wat", "x").check(["hello"])
