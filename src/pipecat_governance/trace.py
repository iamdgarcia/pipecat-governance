# -*- coding: utf-8 -*-
"""Session trace: the JSONL contract between the runner and the console.

One session = one JSONL file. Each line is a self-contained event so the
console can stream-render a transcript, and so other sinks (the
turn-ledger Postgres schema, for one) can map to it losslessly.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path

EVENT_SESSION_START = "session_start"
EVENT_USER_TURN = "user_turn"
EVENT_BOT_TURN = "bot_turn"
EVENT_SESSION_END = "session_end"


@dataclass
class TraceEvent:
    type: str
    session_id: str
    scenario_id: str = ""
    idx: int | None = None
    text: str = ""
    meta: dict = field(default_factory=dict)
    ts: float = field(default_factory=time.time)

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    @classmethod
    def from_json(cls, line: str) -> "TraceEvent":
        return cls(**json.loads(line))


def append_event(path: str | Path, ev: TraceEvent) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(ev.to_json() + "\n")


def load_trace(path: str | Path) -> list[TraceEvent]:
    return [TraceEvent.from_json(line) for line in
            Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def transcript_of(events: list[TraceEvent]) -> list[str]:
    """Interleaved [user, bot, user, bot...] text list, user first."""
    turns: list[tuple[int, str]] = []
    for ev in events:
        if ev.type == EVENT_USER_TURN:
            turns.append((ev.idx or 0, ev.text))
        elif ev.type == EVENT_BOT_TURN:
            turns.append((ev.idx or 0, ev.text))
    turns.sort(key=lambda t: (t[0], t[1] != "" if False else 0))
    out: list[str] = []
    for idx, text in turns:
        while len(out) <= idx:
            out.append("")
        out[idx] = text
    return out
