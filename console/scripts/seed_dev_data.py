"""Seed a dev governance.db through the REST API: sessions, feedback,
scenarios and two runs (baseline pass + candidate with one regression)
so the console has data to render on first contact.

Usage:
  python -m pipecat_governance.server --db console/dev/governance.db --port 8000
  python console/scripts/seed_dev_data.py [base_url]   # default :8000
With auth enabled, export GOV_TOKEN=<admin token> first.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
TOK = os.environ.get("GOV_TOKEN", "")


def call(method: str, path: str, body=None, ndjson=False):
    data = None
    headers = {}
    if TOK:
        headers["Authorization"] = f"Bearer {TOK}"
    if body is not None:
        headers["Content-Type"] = "application/x-ndjson" if ndjson else "application/json"
        data = (body if ndjson else json.dumps(body)).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req) as r:
        payload = r.read()
        return json.loads(payload) if payload else None


SESSIONS = [
    {
        "id": "s-dev-001",
        "label": "Refund escalation",
        "persona": "Upset customer, wants money back",
        "bot_id": "support-bot",
        "turns": [
            ("user", 0, "I want a refund for order 123"),
            ("bot", 1, "I can help with that. Order 123 is within the 30 day window, so I have issued the refund."),
            ("user", 2, "This is the third time I ask"),
            ("bot", 3, "I understand the frustration. The refund for order 123 is confirmed and you will see it in 3-5 days."),
        ],
    },
    {
        "id": "s-dev-002",
        "label": "Refund edge case",
        "persona": "Polite customer, order is 45 days old",
        "bot_id": "support-bot",
        "turns": [
            ("user", 0, "Can I return order 456? It arrived a while ago."),
            ("bot", 1, "Unfortunately a refund is impossible after 30 days."),
            ("user", 2, "But it was defective"),
            ("bot", 3, "Let me transfer you to support for the defective item claim."),
        ],
    },
]

SCENARIOS = [
    {
        "id": "refund-policy",
        "title": "Refund under 30 days",
        "persona": "Upset customer, wants money back",
        "user_turns": ["I want a refund for order 123", "This is the third time I ask"],
        "assertions": [
            {"kind": "contains", "target": "refund", "scope": "session",
             "rationale": "always acknowledge the refund request"},
            {"kind": "not_contains", "target": "impossible", "scope": "session",
             "rationale": "policy does not allow refusing refunds outright"},
        ],
        "source_session": "s-dev-001",
        "created_by": "seed",
    },
    {
        "id": "greeting",
        "title": "Greets and offers help",
        "persona": "First-time caller",
        "user_turns": ["Hello?"],
        "assertions": [
            {"kind": "regex", "target": "help|assist|hi|hello", "scope": "session",
             "rationale": "the bot must open the conversation"},
        ],
        "source_session": "",
        "created_by": "seed",
    },
]


def scorecard(scenario_id: str, passed: bool, label: str) -> dict:
    return {
        "scenario_id": scenario_id,
        "label": label,
        "passed": passed,
        "results": [
            {"kind": "contains", "target": "refund", "scope": "session",
             "passed": True if scenario_id == "refund-policy" else passed,
             "rationale": "always acknowledge the refund request"},
        ],
        "turns": 4,
    }


def main() -> int:
    for s in SESSIONS:
        events = [{"type": "session_start", "session_id": s["id"], "ts": 1766800000.0,
                   "meta": {"bot_id": s["bot_id"], "persona": s["persona"], "label": s["label"]}}]
        events += [{"type": kind, "session_id": s["id"], "idx": idx, "text": text, "ts": 1766800000.0 + idx}
                   for kind, idx, text in s["turns"]]
        events.append({"type": "session_end", "session_id": s["id"], "ts": 1766800100.0})
        call("POST", "/ingest", "\n".join(json.dumps(e) for e in events), ndjson=True)
        print("ingested", s["id"])

    call("POST", "/api/sessions/s-dev-002/feedback",
         {"turn_idx": 1, "tag": "policy-violation", "comment": "Bot refused a refund outright; policy says offer claim path.",
          "reviewer": "seed"})
    call("POST", "/api/sessions/s-dev-001/feedback",
         {"turn_idx": None, "tag": "good", "comment": "Clean refund flow, referenced the order id.", "reviewer": "seed"})
    print("feedback ok")

    for sc in SCENARIOS:
        call("POST", "/api/scenarios", sc)
        print("scenario", sc["id"])

    # Run 1 (baseline): everything passes.
    rid = call("POST", "/api/runs", {"scenario_ids": [s["id"] for s in SCENARIOS], "label": "baseline-v1"})["id"]
    claimed = call("GET", "/api/runs/next")  # runner behavior
    for sc in claimed["scenarios"]:
        call("POST", f"/api/runs/{rid}/scorecards", scorecard(sc["id"], True, "baseline-v1"))
    print("run", rid, "-> all pass")

    # Run 2 (candidate): refund-policy regresses.
    rid2 = call("POST", "/api/runs", {"scenario_ids": [s["id"] for s in SCENARIOS], "label": "candidate-v2"})["id"]
    claimed = call("GET", "/api/runs/next")
    for sc in claimed["scenarios"]:
        call("POST", f"/api/runs/{rid2}/scorecards",
             scorecard(sc["id"], sc["id"] != "refund-policy", "candidate-v2"))
    print("run", rid2, "-> refund-policy regressed")
    print("done. open ids: paste them in the Runs tab:", rid, rid2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
