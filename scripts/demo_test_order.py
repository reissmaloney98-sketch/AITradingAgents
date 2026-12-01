"""Place ONE small test trade on the DEMO account to prove the order path works (0.01 lot gold, tight SL/TP)."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tsys.data.mt5_files import read_quotes, read_specs
from tsys.exec.demo import read_kv

D = Path.home() / "Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/MT5Demo/MQL5/Files/tsys"
kv, _ = read_kv(D / "account.txt")
if kv.get("demo") != "1" or time.time() - (D / "account.txt").stat().st_mtime > 30:
    sys.exit("Demo EA not running or not a demo account. Nothing sent.")
q = read_quotes(D)[0]["XAUUSD"]
if q.age_s > 30:
    sys.exit("Quotes are stale. Nothing sent.")
oid = f"test{int(time.time())}"
(D / "orders").mkdir(exist_ok=True)
tmp = D / "orders" / f"{oid}.part"
tmp.write_text(f"id={oid}\nsymbol=XAUUSD\nside=BUY\nlots=0.01\nsl={q.bid - 8:.2f}\ntp1=0\ntp2={q.ask + 8:.2f}\ncreated={int(time.time())}\n")
tmp.replace(D / "orders" / f"ord_{oid}.txt")
print(f"Sent: BUY 0.01 XAUUSD at ~{q.ask}, SL {q.bid - 8:.2f}, TP {q.ask + 8:.2f}. Waiting for the EA...")
for _ in range(30):
    time.sleep(0.5)
    r = D / "results" / f"res_{oid}.txt"
    if r.exists():
        print(r.read_text())
        break
else:
    print("No answer from the EA after 15s.")
