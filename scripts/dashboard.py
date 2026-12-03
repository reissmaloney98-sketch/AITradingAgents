"""Live dashboard: watch the agents pass messages and make decisions. Read-only. Open http://localhost:8765"""
import json
import re
import sqlite3
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DATA.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT))
from tsys import trading_mode
DEMO_DIR = Path.home() / "Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/MT5Demo/MQL5/Files"   # demo terminal (portable). The live terminal is Program Files, chosen via Agents account.
FILES = trading_mode.agents_files(DEMO_DIR) / "tsys"          # follows Agents account (demo/live)
BOT_LOG = Path.home() / "Downloads/bridge_log.txt"
PORT = 8765
STARTED = time.time()
EQ_LOG = DATA / "equity_log.csv"


def tail_lines(path: Path, n: int, grep: str | None = None) -> list[str]:
    try:
        size = path.stat().st_size
        with open(path, "rb") as f:
            f.seek(max(0, size - 400_000))
            lines = f.read().decode("utf-8", "ignore").splitlines()
    except OSError:
        return []
    if grep:
        lines = [l for l in lines if re.search(grep, l)]
    return lines[-n:]


def tail_jsonl(path: Path, n: int) -> list[dict]:
    out = []
    for l in tail_lines(path, n):
        try:
            out.append(json.loads(l))
        except ValueError:
            pass
    return out


def account() -> dict:
    p = FILES / "account.txt"
    if not p.exists():
        return {"ok": False}
    kv, pos = {}, []
    for ln in p.read_text().splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1)
            if k == "pos":
                f = v.split(",")
                pos.append({"ticket": f[0], "symbol": f[1], "side": f[2], "lots": f[3], "open": f[4], "sl": f[5], "tp": f[6], "pl": f[7]})
            else:
                kv[k] = v
    kv["ok"] = time.time() - p.stat().st_mtime < 30
    kv["positions"] = pos
    return kv


def messages(after: int) -> list[dict]:
    db = DATA / "tsys.db"
    if not db.exists():
        return []
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=2)
        q = "SELECT row, ts, stream, type, source, trade_id, data FROM audit_messages WHERE row > ? ORDER BY row DESC LIMIT 150"
        rows = con.execute(q, (after,)).fetchall()
        con.close()
    except sqlite3.Error:
        return []
    out = []
    for row, ts, stream, typ, src, tid, data in rows:
        try:
            payload = json.loads(data).get("payload", {})
        except ValueError:
            payload = {}
        out.append({"row": row, "ts": str(ts), "stream": stream, "type": typ, "source": src, "trade_id": tid, "payload": payload})
    return out


def spend() -> dict:
    out = {}
    for name, f in (("signals", "ai_spend.json"), ("own", "ai_spend_own.json")):
        try:
            out[name] = float(json.loads((DATA / f).read_text()).get(time.strftime("%Y-%m", time.gmtime()), 0.0))
        except (OSError, ValueError):
            out[name] = 0.0
    return out


def quotes_for(symbols: set) -> dict:
    out = {}
    p = FILES / "quotes.csv"
    try:
        import csv
        with open(p, newline="") as f:
            for r in csv.DictReader(f):
                if r["symbol"] in symbols:
                    out[r["symbol"]] = {"bid": float(r["bid"]), "ask": float(r["ask"])}
    except (OSError, KeyError, ValueError):
        pass
    return out


def source_of(comment: str) -> str:
    c = (comment or "").strip().lower()
    if not c.startswith("tsys"):
        return "manual / other"
    oid = c.split(" ", 1)[1] if " " in c else ""
    if oid.startswith("test"):
        return "test order"
    if oid.startswith("news"):
        return "news agent"
    return "signal follower" if oid.isdigit() else "agents' own strategy"


def deals() -> dict:
    """Closed trades + stats from the EA's deals.csv (needs TSYS_Exec v1.1)."""
    p = FILES / "deals.csv"
    if not p.exists():
        return {"available": False, "closed": [], "today": {}}
    import csv
    by = {}
    try:
        with open(p, newline="") as f:
            for r in csv.DictReader(f):
                by.setdefault(r["position"], []).append(r)
    except (OSError, KeyError):
        return {"available": False, "closed": [], "today": {}}
    closed = []
    for pos, ds in by.items():
        ins = [d for d in ds if d["entry"] == "IN"]
        outs = [d for d in ds if d["entry"] == "OUT"]
        if not ins or not outs:
            continue
        i, o = ins[0], outs[-1]
        closed.append({"position": pos, "symbol": i["symbol"], "side": i["type"], "lots": i["volume"], "open": i["price"],
                       "close": o["price"], "profit": round(sum(float(d["profit"]) for d in ds), 2),
                       "closed_at": int(o["time"]), "source": source_of(i["comment"])})
    closed.sort(key=lambda c: c["closed_at"])
    day0 = time.time() - (time.time() % 86400)
    t = [c for c in closed if c["closed_at"] >= day0]
    opened_src = {}
    for pos, ds in by.items():
        ins = [d for d in ds if d["entry"] == "IN"]
        if ins:
            opened_src[pos] = source_of(ins[0]["comment"])
    return {"available": True, "closed": closed[-40:], "opened_src": opened_src,
            "today": {"trades": len(t), "wins": sum(c["profit"] > 0 for c in t), "losses": sum(c["profit"] <= 0 for c in t),
                      "pl": round(sum(c["profit"] for c in t), 2), "best": max((c["profit"] for c in t), default=0)}}


_last_eq = [0.0]


def log_equity(acc: dict) -> None:
    if not acc.get("ok") or time.time() - _last_eq[0] < 30:
        return
    _last_eq[0] = time.time()
    try:
        new = not EQ_LOG.exists()
        with open(EQ_LOG, "a") as f:
            if new:
                f.write("t,equity\n")
            f.write(f"{int(time.time())},{acc['equity']}\n")
    except OSError:
        pass


def equity_curve() -> list:
    try:
        rows = EQ_LOG.read_text().splitlines()[1:][-720:]
        return [[int(a), float(b)] for a, b in (r.split(",") for r in rows)]
    except (OSError, ValueError):
        return []


def intel_state() -> dict:
    """The Market Intelligence agent's status, console and record (read-only)."""
    out = {}
    for k, f in (("status", "news_status.json"), ("performance", "news_performance.json")):
        try:
            out[k] = json.loads((DATA / f).read_text())
        except (OSError, ValueError):
            out[k] = None
    if out["status"]:
        out["status"]["online"] = time.time() - out["status"].get("t", 0) < 90
    out["events"] = tail_jsonl(DATA / "news_events.jsonl", 60)
    out["decisions"] = tail_jsonl(DATA / "news_decisions.jsonl", 20)
    return out


def switch_state() -> dict:
    """Trading switch: shown only when both parts are installed (All-in-One). TSYS_TRADING_SWITCH=on in .env forces it on
    for setups where the copier runs from another folder (then point the copier's TSYS_TRADING_MODE_FILE at data/trading_mode.json)."""
    forced = False
    try:
        forced = any(l.strip().lower() in ("tsys_trading_switch=on", "tsys_trading_switch=true")
                     for l in (ROOT / ".env").read_text().splitlines())
    except OSError:
        pass
    m = trading_mode.load()
    ok, why, info = trading_mode.live_readiness()
    return {"available": trading_mode.has_copier() or forced, "agents": m["agents"], "copier": m["copier"],
            "changed_at": m.get("changed_at"), "account": trading_mode.agents_account()["target"],
            "live_ready": ok, "live_why": why, "live_info": info, "restart": RESTART}


RESTART = {"busy": False, "done": [], "at": None}


def switch_account(target: str, confirm: str) -> tuple[bool, str]:
    global FILES
    if RESTART["busy"]:
        return False, "a switch is already in progress"
    ok, why = trading_mode.set_agents_account(target, confirm)
    if not ok:
        return False, why
    FILES = trading_mode.agents_files(DEMO_DIR) / "tsys"

    def run():
        RESTART.update(busy=True, done=[])
        try:
            RESTART["done"] = trading_mode.restart_agents()
        finally:
            RESTART.update(busy=False, at=time.time())
    import threading
    threading.Thread(target=run, daemon=True).start()
    return True, ""


def state(after: int) -> dict:
    acc = account()
    log_equity(acc)
    syms = {p["symbol"] for p in acc.get("positions", [])}
    return {"now": time.time(), "uptime": time.time() - STARTED, "account": acc, "messages": messages(after),
            "own": tail_jsonl(DATA / "own_decisions.jsonl", 40), "sig": tail_jsonl(DATA / "demo_decisions.jsonl", 40),
            "channel": tail_lines(BOT_LOG, 14, r"MSG \[ch2\]|SENT TO MT5"), "spend": spend(),
            "quotes": quotes_for(syms), "deals": deals(), "equity": equity_curve(), "intel": intel_state(),
            "switch": switch_state()}



# ---------------- DASHBOARD TEMPLATES (layouts the user can switch between) ----------------
# classic  = dashboard/index.html (the original Agent Floor, never modified)
# others   = dashboard/templates/<id>.html. Drop a new file there to add a layout; its <title> is its name.
PREFS = DATA / "dashboard_prefs.json"
TPL_DIR = ROOT / "dashboard" / "templates"
SAFE_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,40}$")
PANEL_ID = re.compile(r"^[a-z0-9_-]{1,40}$")


def templates() -> list[dict]:
    out = [{"id": "classic", "name": "Classic Agent Floor"}]
    try:
        for f in sorted(TPL_DIR.glob("*.html")):
            if not SAFE_ID.match(f.stem) or f.stem == "classic":
                continue
            m = re.search(r"<title>([^<]{1,80})</title>", f.read_text("utf-8", "ignore"))
            out.append({"id": f.stem, "name": m.group(1).strip() if m else f.stem})
    except OSError:
        pass
    return out


def load_prefs() -> dict:
    try:
        d = json.loads(PREFS.read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_prefs(new: dict) -> dict:
    """Only known keys with safe values are stored. Agents, trading settings and .env are never touched."""
    cur = load_prefs()
    ids = {t["id"] for t in templates()}
    if isinstance(new.get("template"), str) and new["template"] in ids:
        cur["template"] = new["template"]
    if isinstance(new.get("layouts"), dict):
        lay = cur.setdefault("layouts", {})
        for tid, cfg in list(new["layouts"].items())[:20]:
            if tid not in ids or not isinstance(cfg, dict):
                continue
            keep = {}
            if isinstance(cfg.get("hidden"), list):
                keep["hidden"] = [x for x in cfg["hidden"] if isinstance(x, str) and PANEL_ID.match(x)][:40]
            if isinstance(cfg.get("order"), list):
                keep["order"] = [x for x in cfg["order"] if isinstance(x, str) and PANEL_ID.match(x)][:40]
            if isinstance(cfg.get("symbol"), str) and re.match(r"^[A-Za-z0-9._#-]{1,20}$", cfg["symbol"]):
                keep["symbol"] = cfg["symbol"]
            if cfg.get("tf") in ("M15", "H1"):
                keep["tf"] = cfg["tf"]
            if isinstance(cfg.get("lens"), bool):
                keep["lens"] = cfg["lens"]
            lay[tid] = keep
    tmp = PREFS.with_suffix(".tmp")
    tmp.write_text(json.dumps(cur, indent=1))
    tmp.replace(PREFS)
    return cur


def page_for(tid: str) -> bytes:
    if tid != "classic" and SAFE_ID.match(tid) and (TPL_DIR / f"{tid}.html").exists():
        html = (TPL_DIR / f"{tid}.html").read_bytes()
    else:
        tid, html = "classic", (ROOT / "dashboard" / "index.html").read_bytes()
    tag = f'<script>window.TSYS_TEMPLATE="{tid}"</script><script src="/switcher.js"></script>'.encode()
    i = html.rfind(b"</body>")
    return html[:i] + tag + html[i:] if i >= 0 else html + tag


def market() -> dict:
    """Every symbol the data EA exports (quotes.csv) and which bar files exist. Read-only."""
    import csv
    q, off = {}, 0
    try:
        with open(FILES / "quotes.csv", newline="") as f:
            for r in csv.DictReader(f):
                off = int(r.get("gmt_offset") or 0)
                q[r["symbol"]] = {"bid": float(r["bid"]), "ask": float(r["ask"]), "spread": float(r.get("spread_points") or 0),
                                  "age": round(time.time() - int(r.get("written_gmt") or 0))}
    except (OSError, KeyError, ValueError):
        pass
    bars = {}
    try:
        for f in FILES.glob("*_*.csv"):
            sym, _, tf = f.stem.rpartition("_")
            if tf in ("M15", "H1") and sym:
                bars.setdefault(sym, []).append(tf)
    except OSError:
        pass
    return {"quotes": q, "bars": bars, "gmt_offset": off}


def bars(symbol: str, tf: str, n: int) -> dict:
    import csv
    if tf not in ("M15", "H1") or not re.match(r"^[A-Za-z0-9._#-]{1,20}$", symbol):
        return {"ok": False, "bars": []}
    off = market()["gmt_offset"]
    out = []
    try:
        with open(FILES / f"{symbol}_{tf}.csv", newline="") as f:
            for r in csv.DictReader(f):
                out.append([int(r["time"]) - off, float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"])])
    except (OSError, KeyError, ValueError):
        return {"ok": False, "bars": []}
    return {"ok": True, "symbol": symbol, "tf": tf, "bars": out[-max(20, min(n, 300)):]}


SWITCHER_JS = r"""(function(){
var T=window.TSYS_TEMPLATE||"classic";
var b=document.createElement("div");b.id="tsysLayout";
b.style.cssText="position:fixed;left:12px;bottom:12px;z-index:2147483000;font:600 12px system-ui,-apple-system,Segoe UI,sans-serif";
b.innerHTML='<button id="tsysLayoutBtn" aria-haspopup="true" style="background:#0d1117ee;color:#e8eef7;border:1px solid #39465a;border-radius:10px;padding:8px 12px;cursor:pointer;box-shadow:0 4px 18px #0008">&#9638; Layout</button><div id="tsysLayoutMenu" role="menu" style="display:none;position:absolute;left:0;bottom:42px;min-width:250px;background:#0d1117f7;border:1px solid #39465a;border-radius:12px;padding:6px;box-shadow:0 10px 40px #000c"></div>';
document.body.appendChild(b);
var menu=b.querySelector("#tsysLayoutMenu");
function render(d){var h='<div style="color:#8b98a9;font-weight:600;padding:6px 10px 4px;font-size:11px;letter-spacing:.08em">DASHBOARD LAYOUT</div>';
(d.templates||[]).forEach(function(t){var on=t.id===T;h+='<button data-id="'+t.id+'" role="menuitemradio" aria-checked="'+on+'" style="display:flex;width:100%;gap:8px;align-items:center;text-align:left;background:'+(on?'#1b2533':'transparent')+';color:#e8eef7;border:0;border-radius:8px;padding:9px 10px;cursor:pointer;font:inherit"><span style="width:14px;color:#3ee08f">'+(on?'&#10003;':'')+'</span>'+t.name.replace(/</g,"&lt;")+'</button>'});
h+='<div style="color:#6d7a8c;font-weight:500;padding:6px 10px 4px;font-size:11px">Saved on this computer. Agents and trading settings are not changed.</div>';
menu.innerHTML=h;
menu.querySelectorAll("button[data-id]").forEach(function(x){x.onclick=function(){var id=x.getAttribute("data-id");if(id===T){menu.style.display="none";return}
try{localStorage.setItem("tsys_template",id)}catch(e){}
fetch("/api/prefs",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({template:id})}).then(function(){location.href="/"}).catch(function(){location.href="/t/"+id})}})}
b.querySelector("#tsysLayoutBtn").onclick=function(){if(menu.style.display==="none"){menu.style.display="block";fetch("/api/prefs").then(function(r){return r.json()}).then(render).catch(function(){render({templates:[{id:"classic",name:"Classic Agent Floor"},{id:"command",name:"AI Trading Command Centre"}]})})}else menu.style.display="none"};
document.addEventListener("click",function(e){if(!b.contains(e.target))menu.style.display="none"});
})();"""

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body: bytes, ctype: str, code: int = 200):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        js = "application/json"
        if self.path.startswith("/api/state"):
            m = re.search(r"after=(\d+)", self.path)
            return self.send(json.dumps(state(int(m.group(1)) if m else 0), default=str).encode(), js)
        if path == "/api/prefs":
            d = load_prefs()
            return self.send(json.dumps({"template": d.get("template", "classic"), "layouts": d.get("layouts", {}),
                                         "templates": templates()}).encode(), js)
        if path == "/api/market":
            return self.send(json.dumps(market()).encode(), js)
        if path == "/api/bars":
            q = dict(x.split("=", 1) for x in self.path.split("?", 1)[1].split("&") if "=" in x) if "?" in self.path else {}
            try:
                n = int(q.get("n", "200"))
            except ValueError:
                n = 200
            return self.send(json.dumps(bars(q.get("symbol", ""), q.get("tf", "M15"), n)).encode(), js)
        if path == "/switcher.js":
            return self.send(SWITCHER_JS.encode(), "text/javascript; charset=utf-8")
        if path in ("/classic", "/t/classic"):
            return self.send(page_for("classic"), "text/html; charset=utf-8")
        if path.startswith("/t/"):
            return self.send(page_for(path[3:]), "text/html; charset=utf-8")
        return self.send(page_for(load_prefs().get("template", "classic")), "text/html; charset=utf-8")

    def do_POST(self):
        if self.path.split("?", 1)[0] == "/api/agents-account" and "application/json" in (self.headers.get("Content-Type") or ""):
            try:
                n = min(int(self.headers.get("Content-Length") or 0), 2000)
                d = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(d, dict) or d.get("target") not in ("demo", "live", "both"):
                    raise ValueError
                ok, why = switch_account(d["target"], str(d.get("confirm", ""))[:20])
            except (ValueError, OSError):
                return self.send(b'{"ok":false,"why":"bad request"}', "application/json", 400)
            return self.send(json.dumps({"ok": ok, "why": why, **switch_state()}).encode(), "application/json", 200 if ok else 409)
        if self.path.split("?", 1)[0] == "/api/trading-mode" and "application/json" in (self.headers.get("Content-Type") or ""):
            try:
                n = min(int(self.headers.get("Content-Length") or 0), 2000)
                d = json.loads(self.rfile.read(n) or b"{}")
                if not (isinstance(d, dict) and isinstance(d.get("agents"), bool) and isinstance(d.get("copier"), bool)):
                    raise ValueError
                if not switch_state()["available"]:
                    return self.send(b'{"ok":false,"why":"the Trading switch needs the All-in-One"}', "application/json", 400)
                saved = trading_mode.save(d["agents"], d["copier"])
            except (ValueError, OSError):
                return self.send(b'{"ok":false}', "application/json", 400)
            return self.send(json.dumps({"ok": True, **saved}).encode(), "application/json")
        if self.path.split("?", 1)[0] != "/api/prefs" or "application/json" not in (self.headers.get("Content-Type") or ""):
            return self.send(b'{"ok":false}', "application/json", 400)
        try:
            n = min(int(self.headers.get("Content-Length") or 0), 20_000)
            d = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(d, dict):
                raise ValueError
            cur = save_prefs(d)
        except (ValueError, OSError):
            return self.send(b'{"ok":false}', "application/json", 400)
        return self.send(json.dumps({"ok": True, "template": cur.get("template", "classic")}).encode(), "application/json")


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    print(f"Dashboard: http://localhost:{PORT}  (Ctrl+C to stop)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        sys.exit(0)
