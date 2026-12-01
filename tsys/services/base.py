"""Base class for every service/agent: a name, a bus, a run loop, and clean shutdown with crash logging."""
import asyncio
import logging

from ..bus import Bus


class Service:
    name = "service"

    def __init__(self, bus: Bus):
        self.bus = bus
        self.log = logging.getLogger(f"tsys.{self.name}")
        self._stop = asyncio.Event()

    def stop(self) -> None:
        self._stop.set()

    @property
    def stopping(self) -> bool:
        return self._stop.is_set()

    async def run(self) -> None:
        raise NotImplementedError

    async def run_forever(self, restart_delay: float = 2.0) -> None:
        """Run, and if it crashes, log it and restart after a short pause (until stop() is called)."""
        while not self.stopping:
            try:
                await self.run()
            except asyncio.CancelledError:
                raise
            except Exception:
                self.log.exception("%s crashed - restarting in %.0fs", self.name, restart_delay)
                await asyncio.sleep(restart_delay)
