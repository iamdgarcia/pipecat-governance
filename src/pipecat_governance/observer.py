"""GovernanceObserver: one line in the pipeline, conversations into the console.

    pipeline_task = PipelineTask(
        ..., observers=[GovernanceObserver(url="http://localhost:8000/ingest")])

Utterance-level capture (like pipecat-turn-ledger): final user transcriptions
and TTS text are buffered per speaking turn, so reviewers see what people
actually said, not frame noise. Posts are background and non-blocking; if the
console is down, events are dropped after a bounded retry — governance must
never break the voice call. Requires the `pipecat` extra.
"""
from __future__ import annotations

import logging
import uuid

from .trace import TraceEvent

log = logging.getLogger(__name__)

try:
    from pipecat.frames.frames import (  # noqa: F401  (frame surface for subclasses)
        EndFrame,
        StartFrame,
        TranscriptionFrame,
        TTSTextFrame,
        UserStartedSpeakingFrame,
        UserStoppedSpeakingFrame,
    )
    from pipecat.observers.base_observer import BaseObserver, FramePushed
except ImportError as e:  # pragma: no cover
    raise ImportError("GovernanceObserver needs pipecat: pip install pipecat") from e


class GovernanceObserver(BaseObserver):
    def __init__(self, url: str, bot_id: str = "", label: str = "",
                 token: str = "", max_queue: int = 500, **kwargs):
        super().__init__(observe_every_push=False, **kwargs)
        self._url = url.rstrip("/")
        self._bot_id = bot_id
        self._label = label
        self._token = token
        self._session_id = f"s-{uuid.uuid4().hex[:10]}"
        self._user_buf: list[str] = []
        self._bot_buf: list[str] = []
        self._idx = 0
        self._started = False
        self._pending: list[dict] = []
        self._max_queue = max_queue
        self._dropped = 0

    # ---- frame handling ----------------------------------------------------

    def begin_session(self, meta: dict | None = None):
        """Explicit session start (used by PipecatAdapter; StartFrame also triggers it)."""
        if not self._started:
            self._started = True
            self._emit("session_start", meta={"bot_id": self._bot_id,
                                              "label": self._label, **(meta or {})})

    async def on_push_frame(self, data: FramePushed):
        f = data.frame
        if isinstance(f, StartFrame):
            self.begin_session()
        elif isinstance(f, UserStartedSpeakingFrame):
            self._flush_bot()
        elif isinstance(f, TranscriptionFrame):
            self._user_buf.append(f.text)
        elif isinstance(f, UserStoppedSpeakingFrame):
            self._flush_user()
        elif isinstance(f, TTSTextFrame):
            self._bot_buf.append(f.text)
        elif isinstance(f, EndFrame):
            self._flush_user()
            self._flush_bot()
            self._emit("session_end")

    # ---- buffering ---------------------------------------------------------

    def _emit(self, etype: str, text: str = "", meta: dict | None = None):
        self._pending.append(TraceEvent(
            type=etype, session_id=self._session_id, idx=self._idx if etype.endswith("turn") else None,
            text=text, meta=meta or {}).to_json())
        while len(self._pending) > self._max_queue:  # bounded: never eat the bot's memory
            self._pending.pop(0)
            self._dropped += 1

    def _flush_user(self):
        if not self._user_buf:
            return
        self._emit("user_turn", text=" ".join(self._user_buf).strip())
        self._user_buf.clear()
        self._idx += 1

    def _flush_bot(self):
        if not self._bot_buf:
            return
        self._emit("bot_turn", text=" ".join(self._bot_buf).strip())
        self._bot_buf.clear()
        self._idx += 1

    # ---- shipping ----------------------------------------------------------

    def drain(self) -> list[str]:
        out, self._pending = self._pending, []
        return out

    async def ship(self):
        """POST pending events. Public so tests and custom loops can drive it;
        also callable from a background task the host app owns."""
        batch, self._pending = self.drain(), []
        if not batch:
            return 0
        body = "\n".join(batch).encode("utf-8")
        try:
            import httpx
            # plain http carries no TLS: skip the ssl context entirely so a
            # broken SSL_CERT_FILE env can never break the voice call
            async with httpx.AsyncClient(timeout=5,
                                         verify=not self._url.startswith("http://")) as client:
                headers = {"Content-Type": "application/x-ndjson"}
                if self._token:
                    headers["Authorization"] = f"Bearer {self._token}"
                r = await client.post(self._url, content=body, headers=headers)
                r.raise_for_status()
            self._dropped = 0
            return len(batch)
        except Exception as e:  # never break the call
            self._pending = batch + self._pending
            if self._dropped == 0:
                log.warning("governance console unreachable (%s); buffering", e)
            return 0
