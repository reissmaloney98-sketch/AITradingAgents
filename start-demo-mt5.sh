#!/bin/bash
# Starts ONLY the portable demo MT5 (C:\MT5Demo) next to the live terminal.
# It never opens the MetaTrader 5 app launcher, which is what swaps/closes terminals.
WINE="/Applications/MetaTrader 5.app/Contents/SharedSupport/wine/bin/wine"
export WINEPREFIX="$HOME/Library/Application Support/net.metaquotes.wine.metatrader5"

[ -x "$WINE" ] || { echo "Wine not found at: $WINE"; exit 1; }

if pgrep -fi mt5demo >/dev/null 2>&1; then
  echo "Demo MT5 is already running. Nothing started, live untouched."
  exit 0
fi

echo "--- BEFORE ---"
pgrep -fl terminal64 || echo "(no MT5 terminals running)"

nohup "$WINE" 'C:\MT5Demo\terminal64.exe' /portable >/dev/null 2>&1 &
echo "Starting demo..."
sleep 20

echo "--- AFTER ---"
pgrep -fl terminal64 || echo "(none)"
echo "Done. Check the live MT5 window is still open."
