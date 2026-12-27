"""End-to-end: eval CLI pulls a queued run and reports through the console."""
import httpx
from fastapi.testclient import TestClient

from pipecat_governance.eval import run_one
from pipecat_governance.server import create_app


class EchoAdapter:
    """PipelineAdapter over a canned bot: the shape real adapters copy."""

    def __init__(self, replies=None):
        self.replies = list(replies or ["your refund is processed"])

    def start_session(self, scenario): ...
    def send_user_turn(self, text: str) -> str:
        return self.replies.pop(0) if self.replies else ""
    def end_session(self): ...


class _Shim:
    """httpx.Client facade over TestClient; records the queued run id."""

    def __init__(self, c: TestClient):
        self._c = c
        self.run_id = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get(self, path, **kw):
        r = self._c.get(path)
        return r

    def post(self, path, **kw):
        r = self._c.post(path, **kw)
        if path == "/api/runs" and r.status_code == 200:
            self.run_id = r.json()["id"]
        return r


def test_eval_run_one_reports_gate(tmp_path, monkeypatch):
    c = TestClient(create_app(str(tmp_path / "gov.db")))
    shim = _Shim(c)
    monkeypatch.setattr(httpx, "Client", lambda timeout=30, verify=True, **kw: shim)
    scen = {"id": "refund", "title": "Refund", "persona": "customer",
            "user_turns": ["refund please"],
            "assertions": [{"kind": "contains", "target": "refund"}]}
    c.post("/api/scenarios", json=scen)
    rid = c.post("/api/runs", json={"scenario_ids": ["refund"], "label": "v1"}).json()["id"]

    assert run_one("http://fake", EchoAdapter(), label="v1") is True

    rep = c.get(f"/api/runs/{rid}").json()
    assert rep["run"]["status"] == "done"
    assert rep["scorecards"][0]["passed"] is True
    assert rep["diff"]["new"] == ["refund"] and rep["diff"]["gate_passed"] is True
    assert run_one("http://fake", EchoAdapter(), label="v1") is False  # queue empty
