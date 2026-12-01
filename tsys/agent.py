"""Base class for agents on the bus (Phase 3).

An Agent:
  - listens to one or more streams and handles each message (acknowledged only after the handler finishes),
  - publishes messages,
  - can ASK another agent a question and wait for the answer (request/reply), with a timeout.
    A timeout returns None, and callers must treat None as "no" - a missing answer is never an approval.
"""
import asyncio
from typing import Any

from .bus import Bus
from .messages import Envelope
from .services.base import Service


class Agent(Service):
    listens: list[str] = []

    def __init__(self, bus: Bus):
        super().__init__(bus)
        self.reply_stream = f"reply.{self.name}"
        self._waiting: dict[str, asyncio.Future] = {}

    # ---------- override ----------
    async def handle(self, stream: str, env: Envelope) -> None:
        raise NotImplementedError

    # ---------- helpers ----------
    async def publish(self, stream: str, type: str, payload: dict[str, Any], *, cause: Envelope | None = None,
                      trade_id: str | None = None, evidence: list | None = None) -> Envelope:
        env = Envelope(type=type, source=self.name, payload=payload, evidence=evidence or [],
                       trade_id=trade_id or (cause.trade_id if cause else None),
                       causation_id=cause.id if cause else None)
        await self.bus.publish(stream, env)
        return env

    async def ask(self, stream: str, type: str, payload: dict[str, Any], *, cause: Envelope | None = None,
                  trade_id: str | None = None, timeout: float = 5.0) -> Envelope | None:
        env = Envelope(type=type, source=self.name, payload=payload, reply_to=self.reply_stream,
                       trade_id=trade_id or (cause.trade_id if cause else None),
                       causation_id=cause.id if cause else None)
        fut = asyncio.get_running_loop().create_future()
        self._waiting[env.id] = fut
        await self.bus.publish(stream, env)
        try:
            return await asyncio.wait_for(fut, timeout)
        except asyncio.TimeoutError:
            self.log.warning("no answer to %s on %s within %.1fs - treated as NO", type, stream, timeout)
            return None
        finally:
            self._waiting.pop(env.id, None)

    async def reply(self, request: Envelope, type: str, payload: dict[str, Any], evidence: list | None = None) -> None:
        if not request.reply_to:
            return
        await self.bus.publish(request.reply_to, Envelope(
            type=type, source=self.name, payload=payload, evidence=evidence or [],
            trade_id=request.trade_id, causation_id=request.id))

    # ---------- loops ----------
    async def _listen(self, stream: str) -> None:
        async for msg_id, env in self.bus.consume(stream, self.name, self.name, block_ms=200):
            try:
                await self.handle(stream, env)
            except Exception:
                self.log.exception("handler failed on %s %s - message acknowledged, see log", stream, env.type)
            await self.bus.ack(stream, self.name, msg_id)
            if self.stopping:
                return

    async def _replies(self) -> None:
        async for msg_id, env in self.bus.consume(self.reply_stream, self.name, self.name, block_ms=200):
            fut = self._waiting.get(env.causation_id or "")
            if fut and not fut.done():
                fut.set_result(env)
            await self.bus.ack(self.reply_stream, self.name, msg_id)
            if self.stopping:
                return

    async def run(self) -> None:
        await asyncio.gather(self._replies(), *(self._listen(s) for s in self.listens))
