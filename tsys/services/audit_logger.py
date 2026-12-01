"""Writes every message from the given streams into the audit database, then acknowledges it."""
import asyncio

from ..audit import AuditLog
from ..bus import Bus
from .base import Service


class AuditLogger(Service):
    name = "audit_logger"
    group = "audit"

    def __init__(self, bus: Bus, audit: AuditLog, streams: list[str], batch: int = 200):
        super().__init__(bus)
        self.audit = audit
        self.streams = streams
        self.batch = batch
        self.stored = 0

    async def _follow(self, stream: str) -> None:
        pending: list[tuple[str, str, object]] = []
        async for msg_id, env in self.bus.consume(stream, self.group, self.name, batch=self.batch, block_ms=200):
            pending.append((msg_id, stream, env))
            if len(pending) >= self.batch:
                await self._flush(pending)
            if self.stopping:
                break
            await asyncio.sleep(0)
        await self._flush(pending)

    async def _flush(self, pending) -> None:
        if not pending:
            return
        self.stored += await asyncio.to_thread(self.audit.record_many, [(st, env) for _, st, env in pending])
        for msg_id, st, _ in pending:            # acknowledge only after the write succeeded
            await self.bus.ack(st, self.group, msg_id)
        pending.clear()

    async def run(self) -> None:
        await asyncio.gather(*(self._follow(s) for s in self.streams))
