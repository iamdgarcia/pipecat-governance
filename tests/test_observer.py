"""GovernanceObserver against real pipecat frames (pipecat installed here)."""
import pytest

pipecat = pytest.importorskip("pipecat")

from pipecat.frames.frames import (  # noqa: E402
    EndFrame,
    StartFrame,
    TranscriptionFrame,
    TTSTextFrame,
    UserStartedSpeakingFrame,
    UserStoppedSpeakingFrame,
)
from pipecat.observers.base_observer import FramePushed  # noqa: E402
from pipecat.processors.frame_processor import FrameDirection  # noqa: E402

from pipecat_governance.observer import GovernanceObserver  # noqa: E402


def _push(observer, frame):
    import asyncio
    asyncio.get_event_loop_policy().new_event_loop().run_until_complete(
        observer.on_push_frame(FramePushed(source=None, destination=None,
                                           frame=frame,
                                           direction=FrameDirection.DOWNSTREAM,
                                           timestamp=0)))


def _events(observer):
    return [__import__("json").loads(e) for e in observer.drain()]


def test_utterance_buffering_and_metadata():
    o = GovernanceObserver(url="http://x/ingest", bot_id="support-bot", label="v4")
    _push(o, StartFrame())
    _push(o, TranscriptionFrame("I want a refund", "user", 0))
    _push(o, UserStoppedSpeakingFrame())
    _push(o, TTSTextFrame("Your refund", text_type="sentence"))
    _push(o, TTSTextFrame("is being processed.", text_type="sentence"))
    _push(o, UserStartedSpeakingFrame())  # barge-in flushes the bot utterance
    evs = _events(o)
    types = [e["type"] for e in evs]
    assert types == ["session_start", "user_turn", "bot_turn"]
    assert evs[1]["text"] == "I want a refund" and evs[1]["idx"] == 0
    assert evs[2]["text"] == "Your refund is being processed." and evs[2]["idx"] == 1
    assert evs[0]["meta"]["bot_id"] == "support-bot"


def test_session_end_flushes_buffers():
    o = GovernanceObserver(url="http://x/ingest")
    _push(o, StartFrame())
    _push(o, TranscriptionFrame("hello", "user", 0))
    _push(o, TTSTextFrame("hi there", text_type="sentence"))
    _push(o, EndFrame())
    evs = _events(o)
    assert [e["type"] for e in evs] == ["session_start", "user_turn", "bot_turn", "session_end"]
