"""Phase 7 test: signal -> order file, with every refusal path."""
import asyncio
import csv
import time
from datetime import datetime

import pytest

from tsys.exec.demo import DemoRunner, Verdict, parse_open_line
from tsys.risk.engine import RiskEngine, RiskLimits

LINE = "2026-11-26 10:00:00 SENT TO MT5: OPEN|20000000123|BUY|XAUUSD;GOLD|3500|3510;3520|3505;3507"


class LLM:
    def __init__(self, d="approve"):
        self.d = d

    async def ask_json(self, model, system, user, schema, max_tokens=600):
        return None if self.d is None else Verdict(decision=self.d, reasons=["ok"])


def make(tmp_path, llm, equity=10_000, demo=1, spread=0.4, samples=100):
    files = tmp_path / "Files"
    d = files / "tsys"
    (d / "results").mkdir(parents=True)
    with open(d / "specs.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["symbol", "contract_size", "tick_value", "tick_size", "volume_min", "volume_step", "volume_max"])
        w.writerow(["XAUUSD", 100, 1, 0.01, 0.01, 0.01, 50])
    now = int(time.time())
    with open(d / "quotes.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["symbol", "bid", "ask", "spread_points", "server_time", "written_gmt", "gmt_offset"])
        w.writerow(["XAUUSD", 3505.0, 3505.0 + spread, 40, now, now, 0])
    (d / "account.txt").write_text(f"time={now}\nlogin=1\ndemo={demo}\nbalance={equity}\nequity={equity}\ncurrency=USD\n")
    eng = RiskEngine(RiskLimits(), tmp_path / "s.json", tmp_path / "KILL")
    r = DemoRunner(files, eng, llm, tmp_path)
    r.spreads["XAUUSD"].extend([0.4] * samples)
    return r, d


def run(r, sig=None):
    return asyncio.run(r.process(sig or parse_open_line(LINE), "text"))


def fake_ea(d, status="OK"):
    async def go(oid, timeout=20.0):
        return {"status": status}
    return go


def test_parse():
    s = parse_open_line(LINE)
    assert s["side"] == "BUY" and s["sl"] == 3500 and s["tps"] == [3510, 3520] and s["entry"] == [3505, 3507]
    assert parse_open_line(LINE.replace("20000000123", "10000000123")) is not None   # Fredtrading now followed too
    assert parse_open_line(LINE.replace("20000000123", "40000000123")) is None       # unknown channel ignored


def test_good_signal_writes_order(tmp_path):
    r, d = make(tmp_path, LLM())
    r.wait_result = fake_ea(d)
    assert run(r) == "PLACED"
    o = (d / "orders" / "ord_20000000123.txt").read_text()
    assert "side=BUY" in o and "sl=3500.0" in o and "tp2=3520.0" in o and "tp1=3510.0" in o


def test_duplicate_ignored(tmp_path):
    r, d = make(tmp_path, LLM())
    r.wait_result = fake_ea(d)
    run(r)
    assert run(r) == "duplicate"


@pytest.mark.parametrize("kw,why", [(dict(llm=LLM(None)), "AI REJECT"), (dict(llm=LLM("reject")), "AI REJECT"),
                                    (dict(llm=LLM(), demo=0), "REJECT"), (dict(llm=LLM(), spread=3.0), "RISK REJECT"),
                                    (dict(llm=LLM(), samples=5), "RISK REJECT"), (dict(llm=LLM(), equity=64), "RISK REJECT")])
def test_refusals_write_no_order(tmp_path, kw, why):
    r, d = make(tmp_path, **kw)
    r.wait_result = fake_ea(d)
    assert run(r) == why
    assert not list((d / "orders").glob("ord_*")) if (d / "orders").exists() else True


def test_bad_signals(tmp_path):
    r, d = make(tmp_path, LLM())
    r.wait_result = fake_ea(d)
    s = parse_open_line(LINE) | {"mid": 1, "sl": 3510}                       # stop above a BUY
    assert run(r, s) == "REJECT"
    s = parse_open_line(LINE) | {"mid": 2, "tps": [3500.5]}                  # target already behind price
    assert run(r, s) == "REJECT"
    s = parse_open_line(LINE) | {"mid": 3, "entry": [3400.0]}                # price ran away
    assert run(r, s) == "REJECT"
    assert not list((d / "orders").glob("ord_*")) if (d / "orders").exists() else True


def test_junk_entry_numbers_ignored(tmp_path):
    r, d = make(tmp_path, LLM())
    r.wait_result = fake_ea(d)
    s = parse_open_line(LINE) | {"mid": 9, "entry": [3505.0, 1.0, 2.0]}
    assert run(r, s) == "PLACED"
