"""Emergency kill switch.

  python scripts/kill.py on      stop ALL new trades immediately (and, from Phase 7, close open ones)
  python scripts/kill.py off     allow trading again
  python scripts/kill.py         show status
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tsys.config import ROOT

KILL = ROOT / "data" / "KILL"

if __name__ == "__main__":
    arg = (sys.argv[1:] or ["status"])[0]
    if arg == "on":
        KILL.parent.mkdir(exist_ok=True)
        KILL.write_text("on")
    elif arg == "off":
        KILL.unlink(missing_ok=True)
    print("KILL SWITCH:", "ON - no new trades" if KILL.exists() else "off")
