from fastapi.testclient import TestClient

from pipecat_governance.server import create_app

SCEN = {
    "id": "refund-policy", "title": "Refund under 30 days",
    "persona": "upset customer",
    "user_turns": ["I want a refund for order 123"],
    "assertions": [{"kind": "contains", "target": "refund",
                    "rationale": "acknowledge the request"}],
}


def _client(tmp_path):
    return TestClient(create_app(str(tmp_path / "gov.db")))


def test_full_governance_loop(tmp_path):
    c = _client(tmp_path)
    # 1) agent ingests a session (JSONL, exactly what GovernanceObserver posts)
    r = c.post("/ingest", content="\n".join([
        '{"type":"session_start","session_id":"s-1","meta":{"persona":"upset customer","label":"v1"}}',
        '{"type":"user_turn","session_id":"s-1","idx":0,"text":"I want a refund"}',
        '{"type":"bot_turn","session_id":"s-1","idx":1,"text":"your refund is processed"}',
        '{"type":"session_end","session_id":"s-1"}',
    ]), headers={"Content-Type": "application/x-ndjson"})
    assert r.status_code == 200 and r.json()["count"] == 4
    # 2) console lists it, detail has the transcript
    assert any(s["id"] == "s-1" for s in c.get("/api/sessions").json())
    s = c.get("/api/sessions/s-1").json()
    assert s["status"] == "closed" and len(s["events"]) == 4
    # 3) business feedback on the bot turn
    r = c.post("/api/sessions/s-1/feedback", json={"turn_idx": 1, "tag": "tone",
                                                   "comment": "too dry"})
    assert r.status_code == 200
    # 4) promote to scenario
    r = c.post("/api/scenarios", json={**SCEN, "source_session": "s-1"})
    assert r.status_code == 200
    rows = c.get("/api/scenarios").json()
    assert rows[0]["id"] == "refund-policy" and rows[0]["source_session"] == "s-1"
    assert "refund" in rows[0]["yaml"]  # stored as YAML
    # 5) queue a run; runner claims and reports
    r = c.post("/api/runs", json={"scenario_ids": ["refund-policy"], "label": "v1"})
    rid = r.json()["id"]
    nxt = c.get("/api/runs/next")
    assert nxt.status_code == 200 and nxt.json()["run"]["id"] == rid
    assert nxt.json()["scenarios"][0]["id"] == "refund-policy"
    assert c.get("/api/runs/next").status_code == 204  # no double claim
    # 6) scorecard: bot passes -> run done, gate passed (first run = new coverage)
    card = {"scenario_id": "refund-policy", "passed": True, "label": "v1",
            "results": [{"kind": "contains", "target": "refund", "scope": "session",
                         "passed": True, "rationale": ""}], "turns": 2}
    assert c.post(f"/api/runs/{rid}/scorecards", json=card).status_code == 200
    rep = c.get(f"/api/runs/{rid}").json()
    assert rep["run"]["status"] == "done" and rep["diff"]["gate_passed"] is True
    assert rep["diff"]["new"] == ["refund-policy"]


def test_regression_diff_flips_gate(tmp_path):
    c = _client(tmp_path)
    c.post("/api/scenarios", json=SCEN)
    c.post("/ingest", content='{"type":"session_start","session_id":"s-2"}',
           headers={"Content-Type": "application/x-ndjson"})
    ok = {"scenario_id": "refund-policy", "passed": True, "label": "v1", "results": [], "turns": 1}
    bad = {"scenario_id": "refund-policy", "passed": False, "label": "v2", "results": [], "turns": 1}
    for label, card in (("v1", ok), ("v2", bad)):
        rid = c.post("/api/runs", json={"scenario_ids": ["refund-policy"], "label": label}).json()["id"]
        c.get("/api/runs/next")
        c.post(f"/api/runs/{rid}/scorecards", json=card)
    rep = c.get(f"/api/runs/{rid}").json()
    assert rep["diff"]["regressions"] == ["refund-policy"]
    assert rep["diff"]["gate_passed"] is False


def test_invalid_scenario_rejected(tmp_path):
    c = _client(tmp_path)
    r = c.post("/api/scenarios", json={"yaml": '{"id": "x"}'})  # missing required
    assert r.status_code == 422
