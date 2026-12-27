# -*- coding: utf-8 -*-
"""Runner: execute scenarios against a real pipeline through an adapter.

The runner owns the loop (scripted user turns in, bot replies out, trace
events recorded) and stays agnostic about how the bot runs. A
PipelineAdapter bridges to the real thing; the pipecat adapter (headless
PipelineTask driven by text turns) ships as an extra in v0.2.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .scenario import Scenario
from .trace import (TraceEvent, append_event, load_trace, transcript_of,
                    EVENT_SESSION_START, EVENT_USER_TURN, EVENT_BOT_TURN,
                    EVENT_SESSION_END)


class PipelineAdapter(Protocol):
    """Bridge between a scenario and a real bot pipeline.

    Implement this over your PipelineTask to run headless evals; the
    adapter sees one session at a time and receives raw user text.
    """

    def start_session(self, scenario: Scenario) -> None: ...
    def send_user_turn(self, text: str) -> str:  # returns bot reply text
        ...
    def end_session(self) -> None: ...


@dataclass
class SessionResult:
    scenario_id: str
    session_id: str
    transcript: list[str]
    trace_path: str


class GovernanceRunner:
    def __init__(self, adapter: PipelineAdapter, traces_dir: str | Path = "traces"):
        self._adapter = adapter
        self._traces_dir = Path(traces_dir)

    def run_scenario(self, scenario: Scenario, label: str = "") -> SessionResult:
        session_id = f"{scenario.id}-{label or 'run'}-{int(time())}"
        trace_path = self._traces_dir / f"{session_id}.jsonl"
        append_event(trace_path, TraceEvent(
            type=EVENT_SESSION_START, session_id=session_id,
            scenario_id=scenario.id, meta={"label": label, "persona": scenario.persona}))
        self._adapter.start_session(scenario)
        transcript: list[str] = []
        try:
            for i, user_text in enumerate(scenario.user_turns):
                append_event(trace_path, TraceEvent(
                    type=EVENT_USER_TURN, session_id=session_id,
                    scenario_id=scenario.id, idx=i * 2, text=user_text))
                reply = self._adapter.send_user_turn(user_text)
                append_event(trace_path, TraceEvent(
                    type=EVENT_BOT_TURN, session_id=session_id,
                    scenario_id=scenario.id, idx=i * 2 + 1, text=reply))
                transcript.append(user_text)
                transcript.append(reply)
        finally:
            self._adapter.end_session()
            append_event(trace_path, TraceEvent(
                type=EVENT_SESSION_END, session_id=session_id, scenario_id=scenario.id))
        return SessionResult(scenario_id=scenario.id, session_id=session_id,
                             transcript=transcript, trace_path=str(trace_path))


def time() -> int:
    import time as _t
    return int(_t.time())


def transcript_from_trace(path: str | Path) -> list[str]:
    return transcript_of(load_trace(path))
