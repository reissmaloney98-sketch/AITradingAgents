"""Phase 1 pass test, run against your real Redis and database.

Two dummy services exchange 10,000 messages. PASS means: none lost, none duplicated, every one stored in the
audit log, nothing left unacknowledged, and one trade can be traced from start to finish.

Run:  cd ~/trading-system && source .venv/bin/activate && python scripts/phase1_check.py
"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tsys.audit import AuditLog
from tsys.bus import RedisBus
from tsys.config import get_settings
from tsys.logging_setup import setup_logging
from tsys.messages import Envelope, new_id
from tsys.services.audit_logger import AuditLogger

N = 10_000


async def main() -> int:
    cfg = get_settings()
    setup_logging(cfg.log_dir, "WARNING")
    bus = RedisBus(cfg.redis_url, cfg.stream_maxlen)
    if not await bus.ping():
        print("FAIL: Redis is not answering. Run: brew services start redis")
        return 1
    audit = AuditLog(cfg.db_url)

    stream = f"check.{int(time.time())}"          # a fresh stream each run
    trade_id = new_id("tr")
    logger = AuditLogger(bus, audit, [stream])
    logger_task = asyncio.create_task(logger.run())

    received: set[str] = set()
    dupes = 0

    async def consumer():
        nonlocal dupes
        async for msg_id, env in bus.consume(stream, "checker", "checker-1", batch=500, block_ms=200):
            if env.id in received:
                dupes += 1
            received.add(env.id)
            await bus.ack(stream, "checker", msg_id)
            if len(received) >= N:
                return

    consumer_task = asyncio.create_task(consumer())

    t0 = time.time()
    sent: set[str] = set()
    prev = None
    for i in range(N):
        # the first 3 messages form one traceable chain: scan -> proposal -> risk decision
        if i < 3:
            kind = ["scan.candidate", "trade.proposal", "risk.decision"][i]
            env = Envelope(type=kind, source="phase1.producer", trade_id=trade_id,
                           causation_id=prev, payload={"step": i})
            prev = env.id
        else:
            env = Envelope(type="check.ping", source="phase1.producer", payload={"n": i})
        sent.add(env.id)
        await bus.publish(stream, env)
    send_secs = time.time() - t0

    try:
        await asyncio.wait_for(consumer_task, timeout=60)
    except asyncio.TimeoutError:
        print(f"FAIL: consumer only received {len(received)}/{N} within 60s")
    # let the audit logger catch up
    for _ in range(300):
        if audit.count(stream) >= N:
            break
        await asyncio.sleep(0.1)
    logger.stop()
    await asyncio.sleep(0.5)
    logger_task.cancel()

    stored = audit.count(stream)
    pending_checker = (await bus.r.xpending(stream, "checker"))["pending"]
    pending_audit = (await bus.r.xpending(stream, "audit"))["pending"]
    chain = audit.trace(trade_id)
    chain_ok = ([e.type for e in chain] == ["scan.candidate", "trade.proposal", "risk.decision"]
                and chain[1].causation_id == chain[0].id and chain[2].causation_id == chain[1].id)

    checks = {
        f"all {N} messages received": received == sent,
        "no duplicates delivered": dupes == 0,
        f"all {N} stored in the audit log": stored == N,
        "nothing left unacknowledged": pending_checker == 0 and pending_audit == 0,
        "one trade traced start to finish": chain_ok,
    }
    print(f"\nSent {N} messages in {send_secs:.1f}s. Received {len(received)}, stored {stored}.")
    for name, ok in checks.items():
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")

    await bus.r.delete(stream)                    # tidy up the test stream (audit rows are kept)
    await bus.close()
    passed = all(checks.values())
    print("\nPHASE 1 PASS TEST:", "PASSED" if passed else "FAILED")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
