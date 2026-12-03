"""Run the demo agents: follow Trading Central FX signals on the DEMO account. Ctrl+C to stop. Never touches live."""
import asyncio
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tsys.ai.llm import ClaudeLLM, Spend
from tsys.config import ROOT, get_settings
from tsys.exec.demo import MAX_SIGNAL_AGE, DemoRunner, parse_open_line
from tsys.risk.engine import RiskEngine, RiskLimits

from tsys import trading_mode
DEMO_FILES = trading_mode.agents_files(Path.home() / "Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/MT5Demo/MQL5/Files")
BOT_LOG = Path.home() / "Downloads/bridge_log.txt"


async def main():
    s = get_settings()
    data = trading_mode.data_dir()          # data/live/ for the live set (BOTH mode)
    engine = RiskEngine(RiskLimits(max_risk_pct=1.5), data / "demo_risk_state.json", ROOT / "data" / "KILL")
    llm = ClaudeLLM(s.anthropic_api_key, Spend(data / "ai_spend.json", s.ai_monthly_cap_usd)) if s.anthropic_api_key else None
    r = DemoRunner(DEMO_FILES, engine, llm, data, risk_pct=1.5)
    print("Demo agents running. Following Trading Central FX from", BOT_LOG, "-> DEMO only. Ctrl+C to stop.", flush=True)
    pos = BOT_LOG.stat().st_size                       # only signals that arrive from now on
    last_msg = ""
    while True:
        r.sample_spreads()
        size = BOT_LOG.stat().st_size
        if size < pos:
            pos = 0
        if size > pos:
            with open(BOT_LOG, "rb") as f:
                f.seek(pos)
                chunk = f.read().decode("utf-8", "ignore")
            pos = size
            for line in chunk.splitlines():
                mm = re.search(r"MSG \[ch[123]\]: ", line)
                if mm:
                    last_msg = line[mm.end():].strip()
                sig = parse_open_line(line)
                if sig:
                    await r.process(sig, last_msg)
        await asyncio.sleep(2)


try:
    asyncio.run(main())
except KeyboardInterrupt:
    print("stopped")
