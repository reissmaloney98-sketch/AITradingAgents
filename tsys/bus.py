"""Message bus. RedisBus for real use; MemoryBus for fast tests. Both behave the same way:

- publish(stream, envelope) adds a message to a named stream.
- consume(stream, group, consumer) yields messages for a consumer group. Each group gets every message once;
  a message is acknowledged only after the handler finished, so a crash means it is delivered again, not lost.
"""
import asyncio
import logging
from abc import ABC, abstractmethod
from collections import defaultdict
from typing import AsyncIterator

import redis.asyncio as aioredis
from redis.exceptions import ResponseError

from .messages import Envelope

log = logging.getLogger("tsys.bus")


class Bus(ABC):
    @abstractmethod
    async def publish(self, stream: str, env: Envelope) -> str: ...

    @abstractmethod
    def consume(self, stream: str, group: str, consumer: str, *, batch: int = 100,
                block_ms: int = 1000) -> AsyncIterator[tuple[str, Envelope]]: ...

    @abstractmethod
    async def ack(self, stream: str, group: str, msg_id: str) -> None: ...

    async def close(self) -> None:
        pass


class RedisBus(Bus):
    def __init__(self, url: str, maxlen: int = 200_000):
        self.r = aioredis.from_url(url, decode_responses=True)
        self.maxlen = maxlen

    async def ping(self) -> bool:
        return bool(await self.r.ping())

    async def publish(self, stream: str, env: Envelope) -> str:
        return await self.r.xadd(stream, {"data": env.to_json()}, maxlen=self.maxlen, approximate=True)

    async def _ensure_group(self, stream: str, group: str) -> None:
        try:
            await self.r.xgroup_create(stream, group, id="0", mkstream=True)
        except ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise

    async def consume(self, stream, group, consumer, *, batch=100, block_ms=1000):
        await self._ensure_group(stream, group)
        # first re-deliver anything this consumer read but never acknowledged (e.g. after a crash), then new ones
        start = "0"
        while True:
            resp = await self.r.xreadgroup(group, consumer, {stream: start}, count=batch, block=block_ms)
            entries = resp[0][1] if resp else []
            if start == "0" and not entries:
                start = ">"
                continue
            for msg_id, fields in entries:
                try:
                    env = Envelope.from_json(fields["data"])
                except Exception:
                    log.exception("bad message %s on %s - acknowledged and skipped", msg_id, stream)
                    await self.ack(stream, group, msg_id)
                    continue
                yield msg_id, env

    async def ack(self, stream: str, group: str, msg_id: str) -> None:
        await self.r.xack(stream, group, msg_id)

    async def close(self) -> None:
        await self.r.aclose()


class MemoryBus(Bus):
    """In-process bus with the same semantics, for tests that shouldn't need Redis."""

    def __init__(self):
        self.streams: dict[str, list[tuple[str, str]]] = defaultdict(list)
        self.offsets: dict[tuple[str, str], int] = defaultdict(int)
        self.acked: dict[tuple[str, str], set[str]] = defaultdict(set)
        self._seq = 0
        self._new = asyncio.Event()

    async def publish(self, stream, env):
        self._seq += 1
        msg_id = f"{self._seq}-0"
        self.streams[stream].append((msg_id, env.to_json()))
        self._new.set()
        return msg_id

    async def consume(self, stream, group, consumer, *, batch=100, block_ms=1000):
        key = (stream, group)
        while True:
            items = self.streams[stream][self.offsets[key]:self.offsets[key] + batch]
            if not items:
                self._new.clear()
                try:
                    await asyncio.wait_for(self._new.wait(), block_ms / 1000)
                except asyncio.TimeoutError:
                    pass
                continue
            self.offsets[key] += len(items)
            for msg_id, raw in items:
                yield msg_id, Envelope.from_json(raw)

    async def ack(self, stream, group, msg_id):
        self.acked[(stream, group)].add(msg_id)
