# -*- coding: utf-8 -*-
"""PipecatAdapter: run evaluation scenarios against a REAL PipelineTask.

The adapter drives a live pipeline the same way a transport does: it queues
user turns (UserStartedSpeaking → TranscriptionFrame → UserStoppedSpeaking),
waits for the bot's turn to complete, and returns the reply text. Your
pipeline factory builds the task (LLM, TTS, whatever your bot runs) and wires
a TextTurnCollector; the adapter handles execution and turn sync.

Sync facade by design: GovernanceRunner and the eval CLI call it
synchronously; the asyncio machinery runs on a private loop thread.

Note: the shipped ScriptedBot is a test double for eval rigs — inside a
governance pipeline it IS the voice of the bot (it stands where TTS would);
it is not a plugin pretending to speak in a production pipeline.
"""
from __future__ import annotations

import asyncio
import threading
import time
from typing import Callable, Iterable

from .observer import GovernanceObserver
from .trace import TraceEvent

try:
    from pipecat.frames.frames import (
        EndFrame,
        Frame,
        TranscriptionFrame,
        TTSTextFrame,
        UserStartedSpeakingFrame,
        UserStoppedSpeakingFrame,
    )
    from pipecat.pipeline.runner import PipelineRunner
    from pipecat.pipeline.task import PipelineTask
    from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
except ImportError as e:  # pragma: no cover
    raise ImportError("PipecatAdapter needs pipecat: pip install pipecat") from e

USER_ID = "governance-user"


class _TurnDone(Frame):
    """Internal end-of-bot-turn marker pushed by turn producers."""


class ScriptedBot(FrameProcessor):
    """Replies to each user turn with the next canned reply.

    Stands where your LLM+TTS would: each TranscriptionFrame in, the next
    reply out as TTSTextFrame chunks, then a turn-done marker.
    """

    def __init__(self, replies: Iterable[str], **kwargs):
        super().__init__(**kwargs)
        self.replies = list(replies)
        self.turn_done: asyncio.Event | None = None

    async def process_frame(self, frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, TranscriptionFrame):
            reply = self.replies.pop(0) if self.replies else ""
            for chunk in _sentence_chunks(reply):
                await self.push_frame(TTSTextFrame(chunk, text_type="sentence"))
            await self.push_frame(_TurnDone())
            if self.turn_done:
                self.turn_done.set()
        await self.push_frame(frame, direction)


class TextTurnCollector(FrameProcessor):
    """Collects bot replies (TTSTextFrame chunks) per turn.

    Commits a reply on a turn-done frame (LLMFullResponseEndFrame by
    default, _TurnDone for the scripted bot) and on EndFrame.
    """

    def __init__(self, turn_done_frames: tuple = (_TurnDone,), **kwargs):
        super().__init__(**kwargs)
        self.replies: list[str] = []
        self._buf: list[str] = []
        self._done_frames = turn_done_frames
        self.turn_done: asyncio.Event | None = None

    async def process_frame(self, frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, TTSTextFrame):
            self._buf.append(frame.text)
        elif isinstance(frame, self._done_frames) or isinstance(frame, EndFrame):
            self._commit()
            if self.turn_done:
                self.turn_done.set()
        await self.push_frame(frame, direction)

    def _commit(self):
        if self._buf:
            self.replies.append(" ".join(self._buf).strip())
            self._buf.clear()

    def last(self) -> str:
        return self.replies[-1] if self.replies else ""


def _sentence_chunks(text: str) -> list[str]:
    out, cur = [], ""
    for ch in text:
        cur += ch
        if ch in ".!?\n":
            out.append(cur.strip())
            cur = ""
    if cur.strip():
        out.append(cur.strip())
    return [c for c in out if c]


class PipecatAdapter:
    """PipelineAdapter over a live PipelineTask (see module docstring).

    pipeline_factory() must return a PipelineTask whose pipeline includes a
    TextTurnCollector and, for console reporting, a GovernanceObserver in its
    observers — the adapter discovers both on the RUNNING task (pipecat
    clones processors, so the instances your factory built are not the ones
    that execute).
    """

    def __init__(self, pipeline_factory: Callable[[], PipelineTask],
                 observer=None, turn_timeout: float = 30.0):
        self._factory = pipeline_factory
        self._observer = observer
        self._timeout = turn_timeout
        self._task = None
        self._runner_task = None
        self._collector: TextTurnCollector | None = None
        self._session_id = ""
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None

    # ---- sync facade (PipelineAdapter protocol) ----------------------------

    def start_session(self, scenario) -> None:
        self._ensure_loop()
        self._submit(self._astart_session(scenario))

    def send_user_turn(self, text: str) -> str:
        return self._submit(self._asend_user_turn(text))

    def end_session(self) -> None:
        self._submit(self._aend_session())

    # ---- loop plumbing -----------------------------------------------------

    def _ensure_loop(self):
        if self._loop:
            return
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._thread.start()

    def _submit(self, coro):
        return asyncio.run_coroutine_threadsafe(coro, self._loop).result(timeout=self._timeout + 30)

    # ---- async internals ---------------------------------------------------

    async def _astart_session(self, scenario):
        self._task = self._factory()
        self._collector = _find_collector(self._task)
        self._observer = _find_observer(self._task) or self._observer
        self._session_id = f"{scenario.id}-{int(time.time())}"
        if self._observer:
            self._observer.begin_session({"persona": scenario.persona,
                                          "label": scenario.id})
        self._runner_task = asyncio.get_running_loop().create_task(
            PipelineRunner(handle_sigint=False).run(self._task))

    async def _asend_user_turn(self, text: str) -> str:
        collector, task = self._collector, self._task
        done = asyncio.Event()
        collector.turn_done = done
        await task.queue_frame(UserStartedSpeakingFrame())
        await task.queue_frame(TranscriptionFrame(text, USER_ID, str(int(time.time() * 1000))))
        await task.queue_frame(UserStoppedSpeakingFrame())
        await asyncio.wait_for(done.wait(), timeout=self._timeout)
        collector.turn_done = None
        if self._observer:
            await self._observer.ship()
        return collector.last()

    async def _aend_session(self):
        if not self._task:
            return
        await self._task.queue_frame(EndFrame())
        if self._runner_task:
            await asyncio.wait_for(self._runner_task, timeout=self._timeout)
            self._runner_task = None
        if self._observer:
            await self._observer.ship()

    # ---- trace helper ------------------------------------------------------

    def trace_event(self, type_: str, text: str = "") -> TraceEvent:
        return TraceEvent(type=type_, session_id=self._session_id, text=text)


def _find_collector(task: PipelineTask) -> TextTurnCollector:
    # pipecat wraps the user pipeline (PipelineSource -> RTVI -> Pipeline -> Sink)
    # and clones processors, so the collector must be found recursively; the
    # clone found here is the instance the running pipeline actually uses.
    for proc in _walk(task.pipeline):
        if isinstance(proc, TextTurnCollector):
            return proc
    raise ValueError("pipeline must include a TextTurnCollector")


def _walk(container):
    from pipecat.pipeline.pipeline import Pipeline
    for proc in container.processors:
        if isinstance(proc, Pipeline):
            yield from _walk(proc)
        else:
            yield proc


def _find_observer(task: PipelineTask):
    """The GovernanceObserver actually attached to the running task (observers
    are NOT cloned by pipecat, so this is the instance that sees frames)."""
    wo = getattr(task, "_observer", None)
    for o in getattr(wo, "_observers", None) or []:
        if isinstance(o, GovernanceObserver):
            return o
    return None
