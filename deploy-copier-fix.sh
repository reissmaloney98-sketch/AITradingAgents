#!/bin/bash
# One-shot: deploy copier SL fix (TG_Bridge v1.32 + TSYS_Exec CopierMagic + tg_bridge.py) to the LIVE MT5.
# Backs up live files, compiles with MetaEditor, aborts (restoring) on any compile error. Never touches account/switch.
set -u
WP="$HOME/Library/Application Support/net.metaquotes.wine.metatrader5"
T="$WP/drive_c/Program Files/MetaTrader 5"
EX="$T/MQL5/Experts"
WINE="/Applications/MetaTrader 5.app/Contents/SharedSupport/wine/bin/wine"
STAMP=$(date +%Y%m%d-%H%M%S)
BK="$HOME/trading-system/backups/copier-fix-$STAMP"
mkdir -p "$BK"
export WINEPREFIX="$WP"
[ -d "$EX" ] || { echo "Live Experts folder not found: $EX"; exit 1; }
for f in TG_Bridge.mq5 TG_Bridge.ex5 TSYS_Exec.mq5 TSYS_Exec.ex5; do [ -f "$EX/$f" ] && cp -p "$EX/$f" "$BK/"; done
cp -p "$HOME/Downloads/tg_bridge.py" "$BK/"
echo "Backups in $BK"
cp "$HOME/Downloads/TG_Bridge_v1.32.mq5" "$EX/TG_Bridge.mq5"
cp "$HOME/trading-system/mt5/TSYS_Exec.mq5" "$EX/TSYS_Exec.mq5"
fail=0
for n in TG_Bridge TSYS_Exec; do
  rm -f "$BK/$n.log"
  LOGF="$EX/$n.compile.log"; rm -f "$LOGF"
  ( cd "$T" && "$WINE" MetaEditor64.exe "/compile:MQL5\\Experts\\$n.mq5" "/log:MQL5\\Experts\\$n.compile.log" 2>&1 | tail -3 )
  sleep 3
  if [ -f "$LOGF" ]; then iconv -f UTF-16 -t UTF-8 "$LOGF" 2>/dev/null | tail -3; iconv -f UTF-16 -t UTF-8 "$LOGF" 2>/dev/null | grep -q "Result: 0 errors" || fail=1
  else echo "$n: no compile log"; fail=1; fi
done
if [ $fail -ne 0 ]; then
  echo "COMPILE FAILED - restoring previous live files"
  for f in TG_Bridge.mq5 TG_Bridge.ex5 TSYS_Exec.mq5 TSYS_Exec.ex5; do [ -f "$BK/$f" ] && cp -p "$BK/$f" "$EX/"; done
  exit 1
fi
echo "Compiled OK (0 errors). MT5 reloads the EAs on the chart; check Experts tab for 'TG_Bridge v1.32'."
pkill -f "tg_bridge.py" 2>/dev/null; sleep 2
cd "$HOME/Downloads" && nohup caffeinate -i "$HOME/trading-system/.venv/bin/python" tg_bridge.py >> "$HOME/trading-system/logs/tg_bridge.out" 2>&1 &
sleep 3; pgrep -fl tg_bridge.py | cut -c1-120
echo "Done. Bridge restarted."
