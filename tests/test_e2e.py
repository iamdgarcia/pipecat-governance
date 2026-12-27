# -*- coding: utf-8 -*-
"""Full loop, no mocks in the critical chain: a REAL pipecat PipelineTask runs
in a real event loop; its GovernanceObserver posts to a REAL HTTP console;
business feedback becomes a scenario; the eval runner executes it through a
real PipecatAdapter; the release gate lands in the console.
"""
import json
import threading
import time
import urllib.request

import httpx
import pytest
import uvicorn

pipecat = pytest.importorskip("pipecat")

from pipecat.pipeline.pipeline import Pipeline  # noqa: E402
from pipecat.pipeline.task import PipelineTask  # noqa: E402

from pipecat_governance.eval import run_one  # noqa: E402
from pipecat_governance.observer import GovernanceObserver  # noqa: E402
from pipecat_governance.pipecat_adapter import PipecatAdapter, ScriptedBot, TextTurnCollector  # noqa: E402
from pipecat_governance.scenario import Scenario  # noqa: E402
from pipecat_governance.server import create_app  # noqa: E402

REPLIES = ["Your refund is processed. Anything else?",
           "I can help with the order status."]


def _free_port():
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture()
def console(tmp_path, monkeypatch):
    # some CI/dev environments ship a stale SSL_CERT_FILE that breaks httpx
    # even for plain http; point it at certifi's bundle for the test process
    try:
        import certifi
        monkeypatch.setenv("SSL_CERT_FILE", certifi.where())
    except ImportError:
        pass
    port = _free_port()
    app = create_app(str(tmp_path / "gov.db"))
    cfg = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(cfg)
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    for _ in range(50):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/config", timeout=1)
            break
        except Exception:
            time.sleep(0.2)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    th.join(timeout=5)


def _factory(port, replies=REPLIES):
    """Builds the eval pipeline: scripted bot (stands where LLM+TTS would),
    collector, and the observer shipping sessions to the console."""
    bot = ScriptedBot(list(replies))
    collector = TextTurnCollector()
    obs = GovernanceObserver(url=f"{port}/ingest", bot_id="support-bot", label="e2e")
    return PipelineTask(Pipeline([bot, collector]), observers=[obs])


def test_full_governance_loop_e2e(console):
    # ---- 1) a real conversation flows: pipeline -> observer -> console ----
    scen_seed = Scenario.from_dict({
        "id": "warmup", "title": "Warmup", "persona": "upset customer",
        "user_turns": ["warmup"], "assertions": [],
    })
    adapter = PipecatAdapter(lambda: _factory(console))
    adapter.start_session(scen_seed)
    reply = adapter.send_user_turn("I want a refund for order 123")
    assert reply == "Your refund is processed. Anything else?"
    adapter.send_user_turn("and the order status?")
    adapter.end_session()

    sess = [s for s in _get(console, "/api/sessions") if s["bot_id"] == "support-bot"]
    assert len(sess) == 1
    sid = sess[0]["id"]
    detail = _get(console, f"/api/sessions/{sid}")
    turns = [e for e in detail["events"] if e["type"] in ("user_turn", "bot_turn")]
    assert [(e["type"], e["text"]) for e in turns] == [
        ("user_turn", "I want a refund for order 123"),
        ("bot_turn", "Your refund is processed. Anything else?"),
        ("user_turn", "and the order status?"),
        ("bot_turn", "I can help with the order status."),
    ]

    # ---- 2) business feedback on the bot's tone ----
    r = httpx.post(f"{console}/api/sessions/{sid}/feedback",
                   json={"turn_idx": 1, "tag": "tone", "comment": "too dry"})
    assert r.status_code == 200

    # ---- 3) promote into a versionable scenario ----
    yaml_scen = {
        "id": "refund-policy", "title": "Refund under 30 days",
        "persona": detail["persona"] or "upset customer",
        "user_turns": ["I want a refund for order 123"],
        "assertions": [{"kind": "contains", "target": "refund",
                        "rationale": "acknowledge the refund"},
                       {"kind": "not_contains", "target": "impossible"}],
        "source": sid,
    }
    r = httpx.post(f"{console}/api/scenarios", json={**yaml_scen, "source_session": sid})
    assert r.status_code == 200

    # ---- 4) queue a run; the eval runner executes it on a REAL pipeline ----
    rid = httpx.post(f"{console}/api/runs",
                     json={"scenario_ids": ["refund-policy"], "label": "v1"}).json()["id"]
    eval_adapter = PipecatAdapter(lambda: _factory(console))
    claimed = run_one(console, eval_adapter, label="v1")
    assert claimed is True

    # ---- 5) release gate ----
    rep = _get(console, f"/api/runs/{rid}")
    assert rep["run"]["status"] == "done"
    assert rep["scorecards"][0]["passed"] is True
    assert rep["diff"]["gate_passed"] is True
    assert rep["diff"]["new"] == ["refund-policy"]

    # ---- 6) the eval session is itself reviewable in the console ----
    sess2 = [s for s in _get(console, "/api/sessions") if s["bot_id"] == "support-bot"]
    assert len(sess2) == 2  # review session + eval session


def _get(base, path):
    return json.loads(urllib.request.urlopen(base + path, timeout=10).read())
