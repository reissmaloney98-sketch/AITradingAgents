import asyncio
import time
from types import SimpleNamespace

from tsys.agents.portfolio import Portfolio
from tsys.agents.sizing import SymbolSpec
from tsys.bus import MemoryBus
from tsys.exec.own import OwnExecutor, sync_portfolio
from tsys.messages import Envelope


def setup(tmp_path, px=3505.0, age=0, demo=1):
    d = tmp_path / "Files" / "tsys"
    (d / "results").mkdir(parents=True)
    (d / "account.txt").write_text(f"time=1\nlogin=1\ndemo={demo}\nbalance=10000\nequity=10000\ncurrency=USD\n"
                                   "pos=7,XAUUSD,BUY,0.1,3500,3490,3520,5\n")
    q = SimpleNamespace(ask=px + 0.4, bid=px, age_s=age)
    ex = OwnExecutor(MemoryBus(), tmp_path / "Files", lambda: {"XAUUSD": q}, tmp_path, wait_result=False)
    return ex, d


def env(approved=True, tid="tr_abc", entry=3505.4, sl=3495.0, tp=3525.0):
    t = {"symbol": "XAUUSD", "decision": "BUY", "entry": entry, "sl": sl, "tp": tp, "size": {"lots": 0.2}}
    return Envelope(type="risk.decision", source="risk", trade_id=tid, payload={"approved": approved, "reasons": [], "trade": t})


def go(ex, e):
    asyncio.run(ex.handle("risk.decisions", e))


def test_approved_writes_order_once(tmp_path):
    ex, d = setup(tmp_path)
    go(ex, env()); go(ex, env())
    files = list((d / "orders").glob("ord_*"))
    assert len(files) == 1 and "lots=0.2" in files[0].read_text() and "tp2=3525.0" in files[0].read_text()


def test_not_approved_or_stale_or_moved_writes_nothing(tmp_path):
    for kw, e in [({}, env(approved=False)), ({"age": 99}, env()), ({"px": 3600.0}, env())]:
        ex, d = setup(tmp_path / str(len(kw)) / str(kw), **kw)
        go(ex, e)
        assert not list((d / "orders").glob("ord_*")) if (d / "orders").exists() else True


def test_portfolio_sync(tmp_path):
    ex, d = setup(tmp_path)
    pf = Portfolio(1.0)
    assert sync_portfolio(pf, tmp_path / "Files", {"XAUUSD": SymbolSpec("XAUUSD", 100)})
    assert pf.balance == 10000 and len(pf.positions) == 1
    (d / "account.txt").write_text("demo=0\nequity=5\n")
    assert not sync_portfolio(pf, tmp_path / "Files", {"XAUUSD": SymbolSpec("XAUUSD", 100)})
