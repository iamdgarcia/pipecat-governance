# -*- coding: utf-8 -*-
from pipecat_governance.runner import GovernanceRunner
from pipecat_governance.scenario import Scenario
from pipecat_governance.trace import load_trace, EVENT_SESSION_END


class FakeAdapter:
    """Minimal PipelineAdapter over a canned bot: swap for your PipelineTask."""

    def __init__(self, replies: list[str]):
        self.replies = list(replies)
        self.calls: list[str] = []

    def start_session(self, scenario):
        self.calls.append("start")

    def send_user_turn(self, text: str) -> str:
        self.calls.append(text)
        return self.replies.pop(0) if self.replies else ""

    def end_session(self):
        self.calls.append("end")


def _scenario():
    return Scenario.from_dict({
        "id": "echo", "title": "Echo", "persona": "tester",
        "user_turns": ["one", "two"],
        "assertions": ["two"],
    })


def test_run_scenario_writes_trace_and_returns_transcript(tmp_path):
    adapter = FakeAdapter(["ONE", "TWO"])
    r = GovernanceRunner(adapter, traces_dir=tmp_path)
    res = r.run_scenario(_scenario(), label="v1")
    assert res.transcript == ["one", "ONE", "two", "TWO"]
    assert adapter.calls[0] == "start" and adapter.calls[-1] == "end"
    evs = load_trace(res.trace_path)
    assert evs[0].type == "session_start" and evs[-1].type == EVENT_SESSION_END
    assert len([e for e in evs if e.type == "bot_turn"]) == 2
    assert evs[0].meta["label"] == "v1"


def test_session_id_carries_scenario_and_label(tmp_path):
    res = GovernanceRunner(FakeAdapter([]), traces_dir=tmp_path).run_scenario(
        _scenario(), label="v2")
    assert res.session_id.startswith("echo-v2-")
