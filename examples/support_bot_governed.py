# -*- coding: utf-8 -*-
"""End-to-end example: a support bot with governance wired in.

Run the console, then this script; open http://localhost:8000 and watch the
conversation land, review it, promote feedback into a scenario, queue a run
and read the gate. Swap ScriptedSupportBot for your real LLM+TTS processors
to govern the actual bot.
"""
import asyncio
import threading
import time

import uvicorn
from pipecat.frames.frames import (
    EndFrame,
    TranscriptionFrame,
    TTSTextFrame,
    UserStartedSpeakingFrame,
    UserStoppedSpeakingFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineTask
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from pipecat_governance import GovernanceRunner, Scenario, score_scenario
from pipecat_governance.observer import GovernanceObserver
from pipecat_governance.pipecat_adapter import PipecatAdapter, TextTurnCollector
from pipecat_governance.server import create_app

# ---- 1) the console (in production: a separate deployment for your client) --
server = uvicorn.Server(create_app("governance.db"), host="127.0.0.1", port=8000,
                        log_level="error")
threading.Thread(target=server.run, daemon=True).start()
time.sleep(1)

# ---- 2) your bot: any processors; here a scripted one stands in for LLM+TTS --
class ScriptedSupportBot(FrameProcessor):
    REPLIES = ["Your refund is processed. Anything else?",
               "The order shipped yesterday and arrives tomorrow."]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.replies = list(self.REPLIES)

    async def process_frame(self, frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, TranscriptionFrame):
            reply = self.replies.pop(0) if self.replies else ""
            for chunk in (reply, ):
                await self.push_frame(TTSTextFrame(chunk, text_type="sentence"))
        await self.push_frame(frame, direction)


def pipeline_factory():
    # THE integration: one observer line in your runtime
    observer = GovernanceObserver(url="http://localhost:8000/ingest",
                                  bot_id="support", label="live")
    return PipelineTask(Pipeline([ScriptedSupportBot(), TextTurnCollector()]),
                        observers=[observer])


# ---- 3) a live conversation: the console records every turn ------------------
async def live_call():
    task = pipeline_factory()
    run_task = asyncio.get_running_loop().create_task(
        PipelineRunner(handle_sigint=False).run(task))
    for user_text in ["I want a refund for order 123", "and when does it ship?"]:
        await task.queue_frame(UserStartedSpeakingFrame())
        await task.queue_frame(
            TranscriptionFrame(user_text, "user", str(int(time.time() * 1000))))
        await task.queue_frame(UserStoppedSpeakingFrame())
        await asyncio.sleep(0.3)
    await task.queue_frame(EndFrame())
    await run_task


asyncio.run(live_call())
print("conversation recorded: open http://localhost:8000 and review it")

# ---- 4) evaluate a scenario against the SAME pipeline -------------------------
SCEN = Scenario.from_yaml("examples/scenarios/refund-policy.yaml")
adapter = PipecatAdapter(pipeline_factory)
res = GovernanceRunner(adapter).run_scenario(SCEN, label="v1")
card = score_scenario(SCEN, res.transcript, label="v1")
card.save("scorecards/refund-policy-v1.json")
print("scorecard passed:", card.passed, "| gate artifact: scorecards/refund-policy-v1.json")
