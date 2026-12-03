"""Run the agents' OWN scanning strategy on the DEMO account. Ctrl+C to stop. Never touches live."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tsys.agents.portfolio import Portfolio
from tsys.ai.llm import ClaudeLLM, Spend
from tsys.audit import AuditLog
from tsys.bus import MemoryBus
from tsys.config import ROOT, get_settings
from tsys.data.mt5_files import Mt5FileFeed, read_specs
from tsys.exec.own import OwnExecutor, sync_portfolio
from tsys.pipeline import ALL_STREAMS, REPLY_STREAMS, BarStore, build_agents
from tsys.risk.engine import RiskEngine, RiskLimits
from tsys.services.audit_logger import AuditLogger

from tsys import trading_mode
FILES = trading_mode.agents_files(Path.home() / "Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/MT5Demo/MQL5/Files")
D = FILES / "tsys"


async def main():
    s = get_settings()
    data = trading_mode.data_dir()          # data/live/ for the live set (BOTH mode)
    bus, store, specs = MemoryBus(), BarStore(), read_specs(D)
    pf = Portfolio(1.0)
    if not sync_portfolio(pf, FILES, specs):
        sys.exit("TSYS_Exec is not running, or this account is not allowed (a demo account, or a live account with every live switch on). Stopping.")
    llm = ClaudeLLM(s.anthropic_api_key, Spend(data / "ai_spend_own.json", 2.0)) if s.anthropic_api_key else None
    if llm is None:
        sys.exit("No API key in .env - the AI reviewer is required. Stopping.")
    engine = RiskEngine(RiskLimits(max_risk_pct=0.5), data / "own_risk_state.json", ROOT / "data" / "KILL")
    feed = Mt5FileFeed(bus, store, D)
    spreads = {}

    def spread(sym):
        q = feed.quotes.get(sym)
        return (q.ask - q.bid) if q and q.age_s < 30 else None

    agents = build_agents(bus, store, specs, pf, timeout=60.0, llm=llm, risk_engine=engine, quotes=spread, normal_spreads=spreads)
    for a in agents:
        if a.name == "sizer":
            a.risk_pct = 0.5
    agents.append(OwnExecutor(bus, FILES, lambda: feed.quotes, data))
    agents.append(AuditLogger(bus, AuditLog(f"sqlite:///{data / 'tsys.db'}"), ALL_STREAMS + REPLY_STREAMS, batch=1))
    tasks = [asyncio.create_task(a.run_forever()) for a in agents + [feed]]
    print("Own-strategy agents running on DEMO (0.5% risk per trade). Ctrl+C to stop.", flush=True)
    import statistics
    from collections import defaultdict, deque
    hist = defaultdict(lambda: deque(maxlen=1500))
    while True:
        sync_portfolio(pf, FILES, specs)
        for sym, q in feed.quotes.items():                       # "normal" spread = median seen (needs 60+ samples)
            if q.age_s < 30 and q.ask > q.bid:
                hist[sym].append(q.ask - q.bid)
                if len(hist[sym]) >= 60:
                    spreads[sym] = statistics.median(hist[sym])
        await asyncio.sleep(5)


try:
    asyncio.run(main())
except KeyboardInterrupt:
    print("stopped")
