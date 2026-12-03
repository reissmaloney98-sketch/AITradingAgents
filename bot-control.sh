#!/bin/bash
# Bot control watcher. Watches for trigger files and runs ONLY these fixed actions:
#   status.trigger   -> write logs/bot-status.txt (what is running, MT5 file freshness)
#   start.trigger    -> start any of the 4 bot programs that are not already running
#   restart.trigger  -> stop, then start, all 4 bot programs
#   open-live.trigger -> launch the live MT5 terminal (Program Files install, same Wine as the demo); you log in yourself
# It never changes the account (demo/live) or the trading switch: the bots read those themselves.
# Run once in Terminal:  caffeinate -i bash ~/trading-system/bot-control.sh
ROOT="$HOME/trading-system"
LOG="$ROOT/logs/bot-control.log"
OUT="$ROOT/logs/bot-status.txt"
MT5FILES="$HOME/Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/Program Files/MetaTrader 5/MQL5/Files"
SCRIPTS="dashboard demo_run demo_own news_agent"
mkdir -p "$ROOT/logs"
cd "$ROOT" || exit 1

is_running() { pgrep -f "scripts/$1.py$" >/dev/null 2>&1; }          # the normal set only; the live set (BOTH mode) is "scripts/x.py live"

start_one() {
  s="$1"
  if is_running "$s"; then echo "$s already running"; return; fi
  case "$s" in
    demo_run|demo_own) nohup caffeinate -i "$ROOT/.venv/bin/python" "scripts/$s.py" >> "logs/$s.out" 2>&1 & ;;
    *) nohup "$ROOT/.venv/bin/python" "scripts/$s.py" >> "logs/$s.out" 2>&1 & ;;
  esac
  echo "$s started"
}

write_status() {
  {
    echo "bot status $(date -u '+%Y-%m-%d %H:%M:%S') UTC"
    for s in $SCRIPTS; do
      pids=$(pgrep -f "scripts/$s.py( live)?$" | tr '\n' ' ')
      if [ -n "$pids" ]; then echo "$s: RUNNING pid $pids"; else echo "$s: STOPPED"; fi
    done
    if lsof -nP -iTCP:8765 -sTCP:LISTEN >/dev/null 2>&1; then echo "dashboard port 8765: listening"; else echo "dashboard port 8765: not listening"; fi
    echo "MT5 terminals running: $(pgrep -f terminal64 | wc -l | tr -d ' ')"
    pgrep -fl terminal64 | cut -c1-200
    echo "MT5 Files folder (name and modified time only):"
    ls -lT "$MT5FILES" 2>&1 | head -60
  } > "$OUT" 2>&1
}

echo "bot-control watching (Ctrl+C to stop)"
write_status
while true; do
  for t in status start restart open-live; do
    f="$ROOT/$t.trigger"
    if [ -f "$f" ]; then
      rm -f "$f"
      {
        echo "=== $t $(date '+%F %T') ==="
        case "$t" in
          status) ;;
          open-live)
            if pgrep -f "Program Files/MetaTrader 5/terminal64" >/dev/null 2>&1 || pgrep -fl terminal64 | grep -qv MT5Demo; then echo "live MT5 already running"; else
              WINEPREFIX="$HOME/Library/Application Support/net.metaquotes.wine.metatrader5" nohup "/Applications/MetaTrader 5.app/Contents/SharedSupport/wine/bin/wine" "C:\\Program Files\\MetaTrader 5\\terminal64.exe" >/dev/null 2>&1 &
              echo "live MT5 launched"
            fi ;;
          start) for s in $SCRIPTS; do start_one "$s"; done; "$ROOT/.venv/bin/python" -m tsys.trading_mode ensure-live ;;
          restart)
            for s in $SCRIPTS; do pkill -f "scripts/$s.py( live)?$" 2>/dev/null; done
            sleep 3
            for s in $SCRIPTS; do start_one "$s"; done; "$ROOT/.venv/bin/python" -m tsys.trading_mode ensure-live ;;
        esac
      } >> "$LOG" 2>&1
      sleep 4
      write_status
      echo "$t done, see $OUT"
    fi
  done
  sleep 5
done
