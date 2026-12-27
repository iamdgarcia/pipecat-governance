"""Eval runner CLI: the piece that lives in the agent project.

    python -m pipecat_governance.eval --server http://localhost:8000 \
        --adapter myapp.adapter:MyPipelineAdapter --label v4

Pulls queued runs from the console, executes each scenario through the
adapter (your real pipeline), and posts scorecards back. Polls until
stopped; use --once for CI.
"""
from __future__ import annotations

import argparse
import importlib
import time

import httpx
import yaml

from .runner import GovernanceRunner
from .scenario import Scenario
from .scoring import score_scenario


def _client(server: str, token: str = "", **kw) -> httpx.Client:
    # plain http carries no TLS: skip the ssl context so a broken
    # SSL_CERT_FILE env can never break the eval loop
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return httpx.Client(timeout=30, verify=not server.startswith("http://"),
                        headers=headers, **kw)


def load_adapter(spec: str):
    mod, _, cls = spec.partition(":")
    m = importlib.import_module(mod)
    return getattr(m, cls)() if cls else m.PipelineAdapter()


def run_one(server: str, adapter, label: str, token: str = "") -> bool:
    with _client(server, token) as c:
        r = c.get(f"{server}/api/runs/next")
        if r.status_code == 204:
            return False
        payload = r.json()
    run, scenarios = payload["run"], payload["scenarios"]
    print(f"[eval] claimed {run['id']}: {len(scenarios)} scenario(s)")
    runner = GovernanceRunner(adapter, traces_dir="traces")
    with _client(server) as c:
        for s in scenarios:
            scen = Scenario.from_dict(yaml.safe_load(s["yaml"]))
            res = runner.run_scenario(scen, label=label or run["label"])
            card = score_scenario(scen, res.transcript, label=label or run["label"])
            c.post(f"{server}/api/runs/{run['id']}/scorecards",
                   content=card.to_json().encode("utf-8"),
                   headers={"Content-Type": "application/json"})
            print(f"[eval] {scen.id}: {'PASS' if card.passed else 'FAIL'}")
        rep = c.get(f"{server}/api/runs/{run['id']}").json()
        d = rep.get("diff") or {}
        print(f"[eval] gate: {'PASSED' if d.get('gate_passed') else 'FAILED'} "
              f"regressions={d.get('regressions', [])} fixed={d.get('fixed', [])} new={d.get('new', [])}")
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="pipecat-governance eval runner")
    ap.add_argument("--server", required=True)
    ap.add_argument("--adapter", required=True, help="module:ClassName implementing PipelineAdapter")
    ap.add_argument("--label", default="")
    ap.add_argument("--token", default="", help="console auth token (if enabled)")
    ap.add_argument("--once", action="store_true", help="claim at most one run and exit")
    ap.add_argument("--interval", type=float, default=10.0)
    args = ap.parse_args()
    adapter = load_adapter(args.adapter)
    while True:
        if run_one(args.server, adapter, args.label, token=args.token):
            if args.once:
                return 0
            continue
        if args.once:
            print("[eval] no queued runs")
            return 0
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
