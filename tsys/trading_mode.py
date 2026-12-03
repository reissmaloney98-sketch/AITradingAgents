"""Trading switch: which parts may OPEN new trades. Set from the dashboard (Command Centre > Trading switch).

data/trading_mode.json  {"agents": true, "copier": true}
- agents: the 12 agents (own strategy + signal lane) and the Market Intelligence news agent
- copier: the Signal Copier in live/ (All-in-One only)

Switching a part OFF only stops NEW trades. Its open trades keep their stop loss and take profit and are still managed
(breakeven, the news agent's exits, the copier following the channel's updates and "close" posts).
A missing or unreadable file means both are ON, so a fresh install behaves exactly as before.
"""
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODE_FILE = ROOT / "data" / "trading_mode.json"
PARTS = ("agents", "copier")


def has_copier() -> bool:
    """The switch only makes sense when both parts are installed (All-in-One)."""
    return (ROOT / "live" / "tg_copier.py").exists()


def load(path: Path = MODE_FILE) -> dict:
    mode = {"agents": True, "copier": True}
    try:
        raw = json.loads(path.read_text())
        for p in PARTS:
            if isinstance(raw.get(p), bool):
                mode[p] = raw[p]
        mode["changed_at"] = raw.get("changed_at")
    except (OSError, ValueError, AttributeError):
        pass
    return mode


def is_on(part: str, path: Path = MODE_FILE) -> bool:
    return load(path).get(part, True) is not False


def save(agents: bool, copier: bool, path: Path = MODE_FILE) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"agents": bool(agents), "copier": bool(copier), "changed_at": int(time.time())}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    tmp.replace(path)
    return data


OFF_REASON = "Trading switch: {} turned off on the dashboard (open trades are still managed)"


# ---------------- Agents account: DEMO or LIVE (Command Centre > Agents account) ----------------
# data/agents_account.json {"target": "demo"|"live"|"both", "confirm": "LIVE", "changed_at": ...}
# BOTH = a second, separate set of the agent programs runs on the LIVE terminal at the same time as the demo set
# (started as "python scripts/<name>.py live", own state in data/live/). The demo set is unchanged.
# LIVE is lock 1 for the agents (it replaces the three live lines in .env). Lock 2 stays in MT5: AllowLive=true on
# TSYS_Exec on the live terminal. Switching takes effect when the agent programs restart (the dashboard restarts them).
import os
import subprocess
import sys

ACCOUNT_FILE = ROOT / "data" / "agents_account.json"
AGENT_SCRIPTS = ("demo_own.py", "demo_run.py", "news_agent.py")
LIVE_WORD = "LIVE"


def env_value(key: str) -> str:
    if os.environ.get(key):
        return os.environ[key].strip()
    try:
        for ln in (ROOT / ".env").read_text().splitlines():
            if ln.strip().startswith(key + "="):
                return ln.split("=", 1)[1].split("  #")[0].strip().strip('"').strip("'")
    except OSError:
        pass
    return ""


def live_files_dir() -> Path | None:
    """MQL5/Files of the LIVE MT5 terminal. TSYS_LIVE_AGENTS_FILES_DIR, else the Signal Copier's TSYS_LIVE_FILES_DIR."""
    v = env_value("TSYS_LIVE_AGENTS_FILES_DIR") or env_value("TSYS_LIVE_FILES_DIR")
    return Path(v).expanduser() if v else None


def agents_account(path: Path = ACCOUNT_FILE) -> dict:
    try:
        d = json.loads(path.read_text())
        if d.get("target") in ("live", "both") and d.get("confirm") == LIVE_WORD:
            return {"target": d["target"], "changed_at": d.get("changed_at")}
        return {"target": "demo", "changed_at": d.get("changed_at")}
    except (OSError, ValueError, AttributeError):
        return {"target": "demo", "changed_at": None}


def dashboard_live_unlocked(path: Path = ACCOUNT_FILE) -> bool:
    return agents_account(path)["target"] in ("live", "both")


def pinned_instance() -> str | None:
    """'live' when this program was started as the second (live) set: python scripts/<name>.py live."""
    return "live" if sys.argv[1:2] == ["live"] else None


def data_dir() -> Path:
    """Where the agent programs keep their state. The live set (BOTH mode) has its own folder so it never mixes with demo."""
    d = ROOT / "data" / "live" if pinned_instance() == "live" else ROOT / "data"
    d.mkdir(parents=True, exist_ok=True)
    return d


def agents_files(demo_dir: Path, path: Path = ACCOUNT_FILE) -> Path:
    """The MT5 folder this agent program should trade.
    - the live set (started with 'live', BOTH mode): always the live terminal, and only while the dashboard has it unlocked
    - otherwise: the live terminal when LIVE alone is chosen (and set up), else the demo one (DEMO or BOTH)."""
    if pinned_instance() == "live":
        live = live_files_dir()
        if live and dashboard_live_unlocked(path):
            return live
        raise SystemExit("Live agents set is not allowed right now (Agents account is not Live/Both, or the live folder is not set). Stopping.")
    if agents_account(path)["target"] == "live":
        live = live_files_dir()
        if live:
            return live
    return Path(demo_dir)


def _kv(p: Path) -> dict:
    kv = {}
    for ln in p.read_text().splitlines():
        if "=" in ln and not ln.startswith("pos="):
            k, v = ln.split("=", 1)
            kv[k] = v
    return kv


def live_readiness() -> tuple[bool, list[str], dict]:
    """Every check that must pass before the dashboard lets the agents go LIVE."""
    why, info = [], {}
    live = live_files_dir()
    if not live:
        return False, ["Set TSYS_LIVE_AGENTS_FILES_DIR in .env to your LIVE MT5 terminal's MQL5/Files folder"], info
    acct = live / "tsys" / "account.txt"
    if not acct.exists() or time.time() - acct.stat().st_mtime > 30:
        return False, ["TSYS_Exec is not running on the live MT5 terminal (open it, attach TSYS_Exec to a chart, Algo Trading on)"], info
    try:
        kv = _kv(acct)
    except OSError:
        return False, ["Can't read the live terminal's account file"], info
    info = {"login": kv.get("login"), "balance": kv.get("balance"), "currency": kv.get("currency")}
    if kv.get("demo") != "0":
        why.append("The terminal in TSYS_LIVE_AGENTS_FILES_DIR is a DEMO account, not live")
    if kv.get("live_allowed") != "1":
        why.append("Set AllowLive = true in TSYS_Exec's inputs on the live MT5 terminal (lock 2)")
    try:
        if float(kv.get("ea_version", "0")) < 1.4:
            why.append("Update TSYS_Exec on the live terminal to version 1.40 or newer")
    except ValueError:
        why.append("Update TSYS_Exec on the live terminal to version 1.40 or newer")
    return not why, why, info


def set_agents_account(target: str, confirm: str = "", path: Path = ACCOUNT_FILE) -> tuple[bool, str]:
    if target == "demo":
        data = {"target": "demo", "changed_at": int(time.time())}
    elif target in ("live", "both"):
        if confirm.strip() != LIVE_WORD:
            return False, f"Type {LIVE_WORD} to confirm real-money trading"
        ok, why, _ = live_readiness()
        if not ok:
            return False, "; ".join(why)
        data = {"target": target, "confirm": LIVE_WORD, "changed_at": int(time.time())}
    else:
        return False, "unknown target"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    tmp.replace(path)
    return True, ""


def _python() -> str:
    for p in (ROOT / ".venv" / "bin" / "python", ROOT / ".venv" / "Scripts" / "python.exe"):
        if p.exists():
            return str(p)
    return sys.executable


def _running(script: str, live: bool = False) -> list[int]:
    """Process ids of one agent program: the normal set (live=False) or the live set started with 'live' (live=True)."""
    if os.name == "nt":
        like = f"*{script} live" if live else f"*{script}"
        extra = "" if live else f" -and $_.CommandLine -notlike '*{script} live*'"
        cmd = ["powershell", "-NoProfile", "-Command",
               f"Get-CimInstance Win32_Process | Where-Object {{ $_.CommandLine -like '{like}'{extra} }} | ForEach-Object {{ $_.ProcessId }}"]
    else:
        cmd = ["pgrep", "-f", f"scripts/{script} live$" if live else f"scripts/{script}$"]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=15).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    me = os.getpid()
    return [int(x) for x in out.split() if x.strip().isdigit() and int(x) != me]


def _kill(pids: list[int]) -> None:
    for pid in pids:
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, timeout=15)
            else:
                os.kill(pid, 15)
        except (OSError, subprocess.SubprocessError):
            pass


def _spawn(script: str, live: bool = False) -> None:
    (ROOT / "logs").mkdir(exist_ok=True)
    name = script.replace(".py", "_live.out" if live else ".out")
    log = open(ROOT / "logs" / name, "a")
    kw = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
    args = [_python(), f"scripts/{script}"] + (["live"] if live else [])
    subprocess.Popen(args, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **kw)


def ensure_live_set(restart: bool = False, only: list[str] | None = None) -> list[str]:
    """BOTH mode: make sure the live set of agent programs is running. Any other mode: stop it.
    restart=True restarts a live program that is already running. only= limits which programs are started."""
    both = agents_account()["target"] == "both"
    done = []
    for script in AGENT_SCRIPTS:
        pids = _running(script, live=True)
        if not both:
            _kill(pids)
            continue
        if only is not None and script not in only:
            continue
        if pids and not restart:
            continue
        if pids:
            _kill(pids)
            time.sleep(2)
        _spawn(script, live=True)
        done.append(script + " (live)")
    return done


def restart_agents() -> list[str]:
    """Restart the agent programs that are running now, so they pick up the new account. Returns the ones restarted.
    In BOTH mode the live set is started alongside; in any other mode it is stopped."""
    done = []
    for script in AGENT_SCRIPTS:
        pids = _running(script)
        if not pids:
            continue
        _kill(pids)
        time.sleep(2)
        _spawn(script)
        done.append(script)
    done += ensure_live_set(restart=True, only=done and [d for d in done] or [])
    return done


if __name__ == "__main__":      # python -m tsys.trading_mode ensure-live   (used by bot-control.sh)
    if sys.argv[1:2] == ["ensure-live"]:
        print("live set:", ", ".join(ensure_live_set()) or "nothing to start")
