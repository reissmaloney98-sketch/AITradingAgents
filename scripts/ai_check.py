"""AI check: two real Claude calls with your key (costs a fraction of a penny).

  1. Haiku reads a real Fredtrading signal.
  2. Sonnet chief-reviews a sample trade proposal.
Prints what each said and what it cost.

Run:  cd ~/trading-system && source .venv/bin/activate && python scripts/ai_check.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tsys.ai.agents import ChiefReviewer, SignalReader
from tsys.ai.llm import ClaudeLLM, Spend
from tsys.config import get_settings, ROOT
from tsys.logging_setup import setup_logging

SIGNAL = "XAUUSD Sell now\nEnter 3532\nSL 3552\nTP1 3526\nTP2 3519\nTP3 3507\nTP4 3497\n\nSL entry TP1"
PROPOSAL = {"symbol": "XAUUSD", "decision": "BUY", "strategy": "breakout_v1", "entry": 3264.5, "sl": 3252.4,
            "tp": 3288.7, "rr": 2.0, "reasons": ["close 3264.5 above 20-bar high 3264.0; H1 bias bull; RSI 70.7; SL 1.5xATR, TP 2R"]}
EVIDENCE = {"technical": {"M15": {"rsi": 70.7, "structure": "up", "ema50": 3240.1, "atr": 8.1},
                          "H1": {"bias": "bull", "structure": "up"}},
            "volume": "tick volume 1.0x average, balanced pressure", "news": "no news items supplied"}


async def main() -> int:
    cfg = get_settings()
    setup_logging(cfg.log_dir, "WARNING")
    spend = Spend(ROOT / "data" / "ai_spend.json", cfg.ai_monthly_cap_usd)
    before = spend.used()
    try:
        llm = ClaudeLLM(cfg.anthropic_api_key, spend)
    except ValueError as e:
        print("FAIL:", e)
        return 1

    sig = await SignalReader(llm).read(SIGNAL, False)
    print("1. Signal reader (Haiku):", sig.model_dump() if sig else "NO ANSWER")
    verdict = await ChiefReviewer(llm).review(PROPOSAL, EVIDENCE)
    print("2. Chief reviewer (Sonnet):", verdict.model_dump() if verdict else "NO ANSWER")

    cost = spend.used() - before
    print(f"\nCost of this check: ${cost:.5f}   This month so far: ${spend.used():.4f} of ${spend.cap:.2f} cap")
    ok = (sig is not None and sig.action == "open" and sig.direction == "SELL" and sig.sl == 3552
          and verdict is not None)
    print("\nAI CHECK:", "PASSED" if ok else "FAILED - see logs/tsys.log")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
