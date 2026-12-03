#!/bin/bash
# Demo + Live support: put TG_Bridge v1.32 and the updated TSYS_Exec on the DEMO terminal too, then restart the bridge and the dashboard.
# Does NOT switch anything to live: you choose "Demo + Live" on the dashboard and type LIVE yourself.
set -u
WP="$HOME/Library/Application Support/net.metaquotes.wine.metatrader5"
T="$WP/drive_c/MT5Demo"; EX="$T/MQL5/Experts"
WINE="/Applications/MetaTrader 5.app/Contents/SharedSupport/wine/bin/wine"
export WINEPREFIX="$WP"
[ -d "$EX" ] || { echo "Demo Experts folder not found: $EX"; exit 1; }
BK="$HOME/trading-system/backups/both-$(date +%Y%m%d-%H%M%S)"; mkdir -p "$BK"
for f in TG_Bridge.mq5 TG_Bridge.ex5 TSYS_Exec.mq5 TSYS_Exec.ex5; do [ -f "$EX/$f" ] && cp -p "$EX/$f" "$BK/"; done
cp "$HOME/trading-system/mt5/TG_Bridge.mq5" "$EX/TG_Bridge.mq5"
cp "$HOME/trading-system/mt5/TSYS_Exec.mq5" "$EX/TSYS_Exec.mq5"
fail=0
for n in TG_Bridge TSYS_Exec; do
  L="$EX/$n.compile.log"; rm -f "$L"
  ( cd "$T" && "$WINE" MetaEditor64.exe /portable "/compile:MQL5\\Experts\\$n.mq5" "/log:MQL5\\Experts\\$n.compile.log" >/dev/null 2>&1 )
  sleep 3
  if [ -f "$L" ] && iconv -f UTF-16 -t UTF-8 "$L" 2>/dev/null | grep -q "Result: 0 errors"; then echo "$n compiled OK on demo"; else echo "$n: COMPILE FAILED on demo"; fail=1; fi
done
[ $fail -ne 0 ] && { echo "restoring"; for f in TG_Bridge.mq5 TG_Bridge.ex5 TSYS_Exec.mq5 TSYS_Exec.ex5; do [ -f "$BK/$f" ] && cp -p "$BK/$f" "$EX/"; done; exit 1; }
pkill -f "tg_bridge.py" 2>/dev/null; sleep 2
cd "$HOME/Downloads" && nohup caffeinate -i "$HOME/trading-system/.venv/bin/python" tg_bridge.py >> "$HOME/trading-system/logs/tg_bridge.out" 2>&1 &
cd "$HOME/trading-system" && touch restart.trigger
echo "Bridge restarted; dashboard and agents restart in ~10 s."
echo "NEXT in the DEMO MT5: attach TG_Bridge to a chart (own chart), Algo Trading on. Then use the dashboard: Agents account > Demo + Live."
