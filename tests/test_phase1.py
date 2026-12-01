import asyncio
import os

import pytest
from pydantic import ValidationError

from tsys.audit import AuditLog
from tsys.bus import MemoryBus, RedisBus
from tsys.config import Settings
from tsys.messages import Envelope, new_id
from tsys.services.audit_logger import AuditLogger


# ---------- messages ----------
def test_envelope_roundtrip():
    e = Envelope(type="trade.proposal", source="strategy.test", trade_id="tr_1",
                 payload={"symbol": "XAUUSD", "sl": 3512.0}, evidence=[{"kind": "bar", "ref": {"tf": "M15"}}])
    assert Envelope.from_json(e.to_json()) == e


def test_envelope_rejects_unknown_fields_and_empty_type():
    with pytest.raises(ValidationError):
        Envelope(type="x", source="y", surprise=1)
    with pytest.raises(ValidationError):
        Envelope(type="", source="y")


def test_reply_keeps_trade_id_and_sets_causation():
    a = Envelope(type="scan.candidate", source="scanner", trade_id="tr_9")
    b = a.reply(type="trade.proposal", source="strategy")
    assert b.trade_id == "tr_9" and b.causation_id == a.id and b.id != a.id


# ---------- config ----------
def test_defaults_are_paper_mode():
    s = Settings(_env_file=None)
    assert s.mode == "paper" and s.live_trading is False


# ---------- audit ----------
def test_audit_ignores_redelivered_duplicates(tmp_path):
    audit = AuditLog(f"sqlite:///{tmp_path / 'a.db'}")
    e = Envelope(type="t", source="s", trade_id="tr_x")
    assert audit.record_many([("s1", e)]) == 1
    assert audit.record_many([("s1", e)]) == 0
    assert audit.count("s1") == 1
    assert [m.id for m in audit.trace("tr_x")] == [e.id]


# ---------- memory bus + audit logger ----------
def test_memory_bus_audit_logger_stores_everything(tmp_path):
    async def go():
        bus = MemoryBus()
        audit = AuditLog(f"sqlite:///{tmp_path / 'b.db'}")
        lg = AuditLogger(bus, audit, ["s"], batch=50)
        task = asyncio.create_task(lg.run())
        for i in range(500):
            await bus.publish("s", Envelope(type="ping", source="t", payload={"i": i}))
        for _ in range(100):
            if audit.count("s") == 500:
                break
            await asyncio.sleep(0.05)
        lg.stop()
        task.cancel()
        return audit.count("s"), len(bus.acked[("s", "audit")])
    stored, acked = asyncio.run(go())
    assert stored == 500 and acked == 500


# ---------- real Redis (skipped if Redis isn't running) ----------
def _redis_up() -> bool:
    try:
        import redis
        return redis.Redis.from_url(os.environ.get("TSYS_REDIS_URL", "redis://localhost:6379/0")).ping()
    except Exception:
        return False


@pytest.mark.skipif(not _redis_up(), reason="Redis not running")
def test_redis_unacked_message_is_redelivered_not_lost():
    async def go():
        bus = RedisBus(os.environ.get("TSYS_REDIS_URL", "redis://localhost:6379/0"))
        stream = f"test.{new_id()}"
        e = Envelope(type="ping", source="t")
        await bus.publish(stream, e)
        # first consumer reads but "crashes" before acknowledging
        gen = bus.consume(stream, "g", "c1", block_ms=100)
        _, got = await gen.__anext__()
        await gen.aclose()
        # restarted consumer gets the same message again
        gen2 = bus.consume(stream, "g", "c1", block_ms=100)
        msg_id, again = await gen2.__anext__()
        await bus.ack(stream, "g", msg_id)
        await gen2.aclose()
        pending = (await bus.r.xpending(stream, "g"))["pending"]
        await bus.r.delete(stream)
        await bus.close()
        return got.id, again.id, pending
    first, second, pending = asyncio.run(go())
    assert first == second and pending == 0
