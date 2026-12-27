# -*- coding: utf-8 -*-
from pipecat_governance.trace import (TraceEvent, append_event, load_trace,
                                      transcript_of, EVENT_USER_TURN,
                                      EVENT_BOT_TURN)


def test_event_roundtrip():
    ev = TraceEvent(type=EVENT_USER_TURN, session_id="s1", scenario_id="sc",
                    idx=0, text="hi", meta={"label": "v2"})
    ev2 = TraceEvent.from_json(ev.to_json())
    assert ev2 == ev


def test_append_and_load(tmp_path):
    p = tmp_path / "traces" / "s1.jsonl"
    append_event(p, TraceEvent(type=EVENT_USER_TURN, session_id="s1", idx=0, text="hi"))
    append_event(p, TraceEvent(type=EVENT_BOT_TURN, session_id="s1", idx=1, text="hello"))
    evs = load_trace(p)
    assert [e.type for e in evs] == [EVENT_USER_TURN, EVENT_BOT_TURN]
    assert evs[1].text == "hello"


def test_transcript_interleaves_by_idx():
    evs = [
        TraceEvent(type=EVENT_BOT_TURN, session_id="s", idx=1, text="bot says"),
        TraceEvent(type=EVENT_USER_TURN, session_id="s", idx=0, text="user says"),
    ]
    assert transcript_of(evs) == ["user says", "bot says"]
