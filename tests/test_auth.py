# -*- coding: utf-8 -*-
"""Auth for white-label deployments: tokens from governance.yaml."""
import json

import yaml
from fastapi.testclient import TestClient

from pipecat_governance.server import create_app

SCEN = {"id": "s1", "title": "S", "persona": "p", "user_turns": ["hi"],
        "assertions": [{"kind": "contains", "target": "ok"}]}


def _client(tmp_path, auth):
    (tmp_path / "governance.yaml").write_text(
        yaml_safe(auth), encoding="utf-8")
    return TestClient(create_app(str(tmp_path / "gov.db")))


def yaml_safe(auth):
    return yaml.safe_dump({"name": "Acme Governance", "auth": auth})


def test_open_when_no_auth(tmp_path):
    c = _client(tmp_path, auth={})
    assert c.get("/api/sessions").status_code == 200
    assert c.post("/api/scenarios", json=SCEN).status_code == 200


def test_token_required_and_roles(tmp_path):
    c = _client(tmp_path, auth={"token": "admin-secret",
                                "readonly_token": "viewer-secret"})
    # no token -> 401
    assert c.get("/api/sessions").status_code == 401
    assert c.post("/api/scenarios", json=SCEN).status_code == 401
    # viewer reads OK, writes forbidden
    assert c.get("/api/sessions", headers={"Authorization": "Bearer viewer-secret"}).status_code == 200
    r = c.post("/api/scenarios", json=SCEN, headers={"Authorization": "Bearer viewer-secret"})
    assert r.status_code == 403
    # admin writes
    r = c.post("/api/scenarios", json=SCEN, headers={"Authorization": "Bearer admin-secret"})
    assert r.status_code == 200
    # ingest needs a token too; the observer sends one
    nd = json.dumps({"type": "session_start", "session_id": "s-1", "meta": {}})
    r = c.post("/ingest", content=nd, headers={"Content-Type": "application/x-ndjson"})
    assert r.status_code == 401
    r = c.post("/ingest", content=nd, headers={
        "Content-Type": "application/x-ndjson", "Authorization": "Bearer admin-secret"})
    assert r.status_code == 200
    # branding stays open (the UI needs it before auth)
    assert c.get("/api/config").status_code == 200
