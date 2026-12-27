"""SQLite storage for the Governance Console.

Everything the web app manages lives here: sessions (traces), business
feedback, evaluation scenarios, queued runs and scorecards. One file,
zero infrastructure, safe to back up with `cp`.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions(
  id TEXT PRIMARY KEY, bot_id TEXT, persona TEXT, label TEXT,
  started_at REAL, ended_at REAL, status TEXT DEFAULT 'open');
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, type TEXT,
  idx INTEGER, text TEXT, meta TEXT, ts REAL);
CREATE INDEX IF NOT EXISTS idx_events_session ON events(session_id);
CREATE TABLE IF NOT EXISTS feedback(
  id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT,
  turn_idx INTEGER, tag TEXT, comment TEXT, reviewer TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS scenarios(
  id TEXT PRIMARY KEY, title TEXT, persona TEXT, yaml TEXT,
  source_session TEXT, created_by TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS runs(
  id TEXT PRIMARY KEY, scenario_ids TEXT, label TEXT, status TEXT,
  created_at REAL, started_at REAL, finished_at REAL);
CREATE TABLE IF NOT EXISTS scorecards(
  id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, scenario_id TEXT,
  label TEXT, passed INTEGER, results TEXT, turns INTEGER, ts REAL);
"""


class Store:
    def __init__(self, db_path: str | Path = "governance.db"):
        self._path = Path(db_path)
        self._lock = threading.Lock()
        with self._conn() as c:
            c.executescript(_SCHEMA)

    def _conn(self) -> sqlite3.Connection:
        c = sqlite3.connect(self._path, timeout=30)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    # ---- ingest ------------------------------------------------------------

    def ingest(self, event: dict) -> dict:
        etype = event.get("type", "")
        sid = event.get("session_id") or f"s-{uuid.uuid4().hex[:10]}"
        now = time.time()
        with self._lock, self._conn() as c:
            if etype == "session_start":
                meta = event.get("meta", {})
                c.execute(
                    "INSERT OR IGNORE INTO sessions(id,bot_id,persona,label,started_at,status)"
                    " VALUES(?,?,?,?,?,'open')",
                    (sid, meta.get("bot_id", ""), meta.get("persona", ""),
                     meta.get("label", ""), event.get("ts", now)))
            if etype == "session_end":
                c.execute("UPDATE sessions SET ended_at=?, status='closed' WHERE id=?",
                          (event.get("ts", now), sid))
            if etype in ("user_turn", "bot_turn", "session_start", "session_end"):
                c.execute(
                    "INSERT INTO events(session_id,type,idx,text,meta,ts) VALUES(?,?,?,?,?,?)",
                    (sid, etype, event.get("idx"), event.get("text", ""),
                     json.dumps(event.get("meta", {}), ensure_ascii=False),
                     event.get("ts", now)))
        return {"ok": True, "session_id": sid}

    # ---- sessions ----------------------------------------------------------

    def sessions(self, limit: int = 200) -> list[dict]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT s.*, (SELECT COUNT(*) FROM feedback f WHERE f.session_id=s.id) feedback_count"
                " FROM sessions s ORDER BY s.started_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def session(self, sid: str) -> dict | None:
        with self._conn() as c:
            s = c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
            if not s:
                return None
            evs = c.execute("SELECT * FROM events WHERE session_id=? ORDER BY id", (sid,)).fetchall()
            fb = c.execute("SELECT * FROM feedback WHERE session_id=? ORDER BY id", (sid,)).fetchall()
        out = dict(s)
        out["events"] = [dict(e) for e in evs]
        out["feedback"] = [dict(f) for f in fb]
        return out

    def transcript(self, sid: str) -> list[str]:
        s = self.session(sid)
        if not s:
            return []
        turns: dict[int, str] = {}
        for e in s["events"]:
            if e["type"] in ("user_turn", "bot_turn") and e["idx"] is not None:
                turns[e["idx"]] = e["text"] or ""
        return [turns[i] for i in sorted(turns)]

    # ---- feedback ----------------------------------------------------------

    def add_feedback(self, session_id: str, turn_idx: int | None, tag: str,
                     comment: str, reviewer: str = "") -> dict:
        with self._lock, self._conn() as c:
            cur = c.execute(
                "INSERT INTO feedback(session_id,turn_idx,tag,comment,reviewer,ts)"
                " VALUES(?,?,?,?,?,?)",
                (session_id, turn_idx, tag, comment, reviewer, time.time()))
            return {"id": cur.lastrowid}

    # ---- scenarios ---------------------------------------------------------

    def save_scenario(self, sid: str, title: str, persona: str, yaml_text: str,
                      source_session: str = "", created_by: str = "") -> dict:
        with self._lock, self._conn() as c:
            c.execute(
                "INSERT OR REPLACE INTO scenarios(id,title,persona,yaml,source_session,created_by,ts)"
                " VALUES(?,?,?,?,?,?,?)",
                (sid, title, persona, yaml_text, source_session, created_by, time.time()))
        return {"id": sid}

    def scenarios(self) -> list[dict]:
        with self._conn() as c:
            rows = c.execute("SELECT * FROM scenarios ORDER BY ts DESC").fetchall()
        return [dict(r) for r in rows]

    # ---- runs --------------------------------------------------------------

    def create_run(self, scenario_ids: list[str], label: str) -> dict:
        rid = f"run-{uuid.uuid4().hex[:8]}"
        with self._lock, self._conn() as c:
            c.execute("INSERT INTO runs(id,scenario_ids,label,status,created_at)"
                      " VALUES(?,?,?,'queued',?)",
                      (rid, json.dumps(scenario_ids), label, time.time()))
        return {"id": rid}

    def next_run(self) -> dict | None:
        with self._lock, self._conn() as c:
            r = c.execute("SELECT * FROM runs WHERE status='queued' ORDER BY created_at LIMIT 1").fetchone()
            if not r:
                return None
            c.execute("UPDATE runs SET status='claimed', started_at=? WHERE id=?",
                      (time.time(), r["id"]))
        out = dict(r)
        out["scenario_ids"] = json.loads(out["scenario_ids"])
        return out

    def save_scorecard(self, run_id: str, card: dict) -> dict:
        with self._lock, self._conn() as c:
            c.execute(
                "INSERT INTO scorecards(run_id,scenario_id,label,passed,results,turns,ts)"
                " VALUES(?,?,?,?,?,?,?)",
                (run_id, card["scenario_id"], card.get("label", ""),
                 1 if card["passed"] else 0,
                 json.dumps(card["results"], ensure_ascii=False),
                 card.get("turns", 0), time.time()))
            done = c.execute("SELECT COUNT(*) n FROM scorecards WHERE run_id=?", (run_id,)).fetchone()["n"]
            total = json.loads(c.execute("SELECT scenario_ids FROM runs WHERE id=?", (run_id,)).fetchone()["scenario_ids"])
            if done >= len(total):
                c.execute("UPDATE runs SET status='done', finished_at=? WHERE id=?",
                          (time.time(), run_id))
        return {"ok": True}

    def run_scorecards(self, run_id: str) -> list[dict]:
        with self._conn() as c:
            rows = c.execute("SELECT * FROM scorecards WHERE run_id=?", (run_id,)).fetchall()
            run = c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        cards = []
        for r in rows:
            d = dict(r)
            d["passed"] = bool(d["passed"])
            d["results"] = json.loads(d["results"])
            cards.append(d)
        diff = None
        if run:
            ids = json.loads(run["scenario_ids"])
            prev = self._last_pass(ids, run["created_at"])
            diff = self._diff(prev, {c["scenario_id"]: bool(c["passed"]) for c in cards})
        return {"run": dict(run) if run else None, "scorecards": cards, "diff": diff}

    def _last_pass(self, scenario_ids: list[str], before: float) -> dict[str, bool]:
        out: dict[str, bool] = {}
        with self._conn() as c:
            for sid in scenario_ids:
                r = c.execute(
                    "SELECT passed FROM scorecards WHERE scenario_id=? AND ts<?"
                    " ORDER BY ts DESC LIMIT 1", (sid, before)).fetchone()
                if r:
                    out[sid] = bool(r["passed"])
        return out

    @staticmethod
    def _diff(prev: dict[str, bool], now: dict[str, bool]) -> dict:
        rep = {"regressions": [], "fixed": [], "still_failing": [], "new": []}
        for sid in sorted(set(prev) | set(now)):
            b, n = prev.get(sid), now.get(sid)
            if b is None:
                rep["new"].append(sid)
            elif b and n is False:
                rep["regressions"].append(sid)
            elif b is False and n:
                rep["fixed"].append(sid)
            elif b is False and n is False:
                rep["still_failing"].append(sid)
        rep["gate_passed"] = not rep["regressions"]
        return rep
