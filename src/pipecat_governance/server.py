"""Governance Console server: self-hosted web app for the governance loop.

Run it next to (or away from) your agent:

    python -m pipecat_governance.server --db governance.db --port 8000

The agent reports with one observer line in its runtime:

    observers=[GovernanceObserver(url="http://localhost:8000/ingest")]

White-label via governance.yaml next to the db (name, logo, colors, locale):
the UI reads /api/config and re-skins itself.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from . import __version__
from .scoring import Scorecard
from .storage import Store

ROOT = Path(__file__).resolve().parent


def load_branding(db_dir: Path) -> dict:
    cfg = db_dir / "governance.yaml"
    if cfg.is_file():
        return yaml.safe_load(cfg.read_text(encoding="utf-8")) or {}
    return {}


def create_app(db_path: str = "governance.db") -> FastAPI:
    store = Store(db_path)
    app = FastAPI(title="Governance Console", version=__version__,
                  docs_url=None, redoc_url=None)

    # ---- auth (white-label deployments): tokens in governance.yaml ----------
    # auth:
    #   token: <admin, read+write>
    #   readonly_token: <viewer, read-only>   (optional)
    # Absent -> auth disabled (local development default).
    _cfg = load_branding(Path(db_path).parent)
    _admin = (_cfg.get("auth") or {}).get("token")
    _viewer = (_cfg.get("auth") or {}).get("readonly_token")

    def _role(authorization: str):
        """'admin' | 'viewer' | None"""
        tok = authorization[7:] if authorization.lower().startswith("bearer ") else ""
        if _admin and tok == _admin:
            return "admin"
        if _viewer and tok == _viewer:
            return "viewer"
        return None

    def guard(write: bool):
        async def dep(authorization: str = Header(default="")):
            if not _admin:
                return
            role = _role(authorization)
            if role == "admin" or (role == "viewer" and not write):
                return
            if not role:
                raise HTTPException(401, "missing or invalid token")
            raise HTTPException(403, "read-only token")
        return dep

    read = guard(write=False)
    write = guard(write=True)

    @app.post("/ingest")
    async def ingest(request: Request, _=Depends(write)):
        events = []
        body = await request.body()
        for line in body.decode("utf-8", "replace").splitlines():
            line = line.strip()
            if line:
                events.append(json.loads(line))
        out = [store.ingest(e) for e in events]
        return JSONResponse({"ok": True, "count": len(out)})

    @app.get("/api/config")
    async def config():
        b = load_branding(Path(db_path).parent)
        b.setdefault("name", "Governance Console")
        b.setdefault("locale", "en")
        return b

    @app.get("/api/sessions")
    async def sessions(_=Depends(read)):
        return store.sessions()

    @app.get("/api/sessions/{sid}")
    async def session(sid: str, _=Depends(read)):
        s = store.session(sid)
        if not s:
            raise HTTPException(404)
        return s

    @app.post("/api/sessions/{sid}/feedback")
    async def feedback(sid: str, request: Request, _=Depends(write)):
        d = await request.json()
        return store.add_feedback(sid, d.get("turn_idx"), d.get("tag", ""),
                                  d.get("comment", ""), d.get("reviewer", ""))

    @app.get("/api/scenarios")
    async def scenarios(_=Depends(read)):
        return store.scenarios()

    @app.post("/api/scenarios")
    async def save_scenario(request: Request, _=Depends(write)):
        d = await request.json()
        from .scenario import Scenario
        raw = d.get("yaml")
        try:
            data = yaml.safe_load(raw) if isinstance(raw, str) else (raw or d)
            s = Scenario.from_dict(data)
        except Exception as e:
            raise HTTPException(422, f"invalid scenario: {e}")
        return store.save_scenario(s.id, s.title, s.persona, s.to_yaml(),
                                   d.get("source_session", ""), d.get("created_by", ""))

    @app.post("/api/runs")
    async def create_run(request: Request, _=Depends(write)):
        d = await request.json()
        return store.create_run(d["scenario_ids"], d.get("label", ""))

    @app.get("/api/runs/next")
    async def next_run(_=Depends(read)):
        r = store.next_run()
        if not r:
            return JSONResponse({"ok": False}, status_code=204)
        scenarios = [s for s in store.scenarios() if s["id"] in r["scenario_ids"]]
        return {"run": r, "scenarios": scenarios}

    @app.post("/api/runs/{rid}/scorecards")
    async def post_scorecard(rid: str, request: Request, _=Depends(write)):
        d = await request.json()
        card = Scorecard.from_json(json.dumps(d))
        return store.save_scorecard(rid, {"scenario_id": card.scenario_id,
                                          "label": card.label, "passed": card.passed,
                                          "results": [vars(r) for r in card.results],
                                          "turns": card.turns})

    @app.get("/api/runs/{rid}")
    async def run_report(rid: str, _=Depends(read)):
        return store.run_scorecards(rid)

    @app.get("/")
    async def index():
        return FileResponse(ROOT / "ui" / "index.html")

    @app.get("/app.js")
    async def app_js():
        return FileResponse(ROOT / "ui" / "app.js")

    return app


def main() -> int:
    ap = argparse.ArgumentParser(description="Governance Console server")
    ap.add_argument("--db", default="governance.db")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    import uvicorn
    app = create_app(args.db)
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
