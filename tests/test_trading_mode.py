"""Trading switch: off stops NEW trades only; missing file = everything on."""
import json
import importlib.util
from pathlib import Path

from tsys import trading_mode as tm

ROOT = Path(__file__).resolve().parent.parent


def test_default_on(tmp_path):
    f = tmp_path / "m.json"
    assert tm.load(f)["agents"] and tm.load(f)["copier"]
    f.write_text("not json")
    assert tm.is_on("agents", f) and tm.is_on("copier", f)


def test_save_and_read(tmp_path):
    f = tmp_path / "d" / "m.json"
    tm.save(agents=False, copier=True, path=f)
    assert not tm.is_on("agents", f) and tm.is_on("copier", f)
    assert json.loads(f.read_text())["changed_at"] > 0


def test_gates_in_every_new_trade_path():
    for p in ("tsys/exec/demo.py", "tsys/exec/own.py", "tsys/news/intel.py"):
        assert 'trading_mode.is_on("agents")' in (ROOT / p).read_text(), p


def test_copier_gate(tmp_path, monkeypatch):
    src = (ROOT / "live" / "tg_copier.py")
    if not src.exists():
        return  # AI Agents package has no copier
    text = src.read_text()
    assert "copier_switched_on()" in text
    # run just the helper against a temp file
    ns = {"os": __import__("os"), "json": json}
    start = text.index("def copier_switched_on")
    end = text.index("def ea_heartbeat_age")
    exec(text[start:end], ns)
    f = tmp_path / "m.json"
    ns["MODE_FILE"] = str(f)
    assert ns["copier_switched_on"]() is True
    f.write_text(json.dumps({"agents": True, "copier": False}))
    assert ns["copier_switched_on"]() is False


# ---- Agents account DEMO/LIVE ----
def _live_terminal(tmp_path, demo="0", allow="1", ver="1.40", fresh=True):
    d = tmp_path / "live" / "tsys"
    d.mkdir(parents=True, exist_ok=True)
    f = d / "account.txt"
    f.write_text(f"time=1\nlogin=123\ndemo={demo}\nlive_allowed={allow}\nea_version={ver}\nbalance=100\ncurrency=GBP\n")
    if not fresh:
        import os
        os.utime(f, (1, 1))
    return tmp_path / "live"


def test_default_demo(tmp_path):
    f = tmp_path / "a.json"
    assert tm.agents_account(f)["target"] == "demo"
    assert not tm.dashboard_live_unlocked(f)
    assert tm.agents_files(tmp_path / "demo", f) == tmp_path / "demo"


def test_live_needs_word_and_ready_terminal(tmp_path, monkeypatch):
    f = tmp_path / "a.json"
    live = _live_terminal(tmp_path)
    monkeypatch.setenv("TSYS_LIVE_AGENTS_FILES_DIR", str(live))
    ok, why = tm.set_agents_account("live", "yes", f)
    assert not ok and "LIVE" in why
    ok, why = tm.set_agents_account("live", "LIVE", f)
    assert ok, why
    assert tm.dashboard_live_unlocked(f)
    assert tm.agents_files(tmp_path / "demo", f) == live
    ok, _ = tm.set_agents_account("demo", "", f)
    assert ok and not tm.dashboard_live_unlocked(f)
    assert tm.agents_files(tmp_path / "demo", f) == tmp_path / "demo"


def test_live_refused_when_terminal_not_ready(tmp_path, monkeypatch):
    f = tmp_path / "a.json"
    for kw, word in ((dict(allow="0"), "AllowLive"), (dict(demo="1"), "DEMO"), (dict(ver="1.30"), "1.40"),
                     (dict(fresh=False), "not running")):
        live = _live_terminal(tmp_path, **kw)
        monkeypatch.setenv("TSYS_LIVE_AGENTS_FILES_DIR", str(live))
        ok, why = tm.set_agents_account("live", "LIVE", f)
        assert not ok and word in why, (kw, why)
        assert not tm.dashboard_live_unlocked(f)
    monkeypatch.setenv("TSYS_LIVE_AGENTS_FILES_DIR", "")
    monkeypatch.setenv("TSYS_LIVE_FILES_DIR", "")
    monkeypatch.setattr(tm, "env_value", lambda k: "")
    ok, why = tm.set_agents_account("live", "LIVE", f)
    assert not ok and "TSYS_LIVE_AGENTS_FILES_DIR" in why


def test_tampered_file_stays_demo(tmp_path):
    f = tmp_path / "a.json"
    f.write_text(json.dumps({"target": "live"}))          # no confirm word = not unlocked
    assert not tm.dashboard_live_unlocked(f)


def test_lock1_from_dashboard(tmp_path, monkeypatch):
    from tsys.exec import demo as demo_mod
    class S:
        mode, live_trading, live_confirm = "paper", False, ""
    kv = {"demo": "0", "live_allowed": "1"}
    monkeypatch.setattr(tm, "dashboard_live_unlocked", lambda *a: False)
    assert not demo_mod.account_ok(kv, S())[0]
    monkeypatch.setattr(tm, "dashboard_live_unlocked", lambda *a: True)
    assert demo_mod.account_ok(kv, S())[0]
    assert not demo_mod.account_ok({"demo": "0", "live_allowed": "0"}, S())[0]   # lock 2 still required
