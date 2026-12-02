#!/bin/bash
# Publish the Signal Copier + All-in-One updates (SL fix) to the live website downloads.
set -e
cd ~/trading-system
[ -f docs/AGENT_FLOOR_MANUAL.md.tmpnew ] && cp docs/AGENT_FLOOR_MANUAL.md.tmpnew docs/AGENT_FLOOR_MANUAL.md && rm -f docs/AGENT_FLOOR_MANUAL.md.tmpnew
grep -q "only when the channel posts" docs/AGENT_FLOOR_MANUAL.md docs/SIGNAL_COPIER_MANUAL.md
cd site
npx netlify-cli blobs:set release zip-copier --input ../AI-Trading-Agents-Signal-Copier.zip --force
npx netlify-cli blobs:set release manual-copier --input ../docs/SIGNAL_COPIER_MANUAL.md --force
npx netlify-cli blobs:set release zip --input ../AI-Trading-Agents-v1.0.zip --force
npx netlify-cli blobs:set release manual --input ../docs/AGENT_FLOOR_MANUAL.md --force
echo "UPLOADED: Signal Copier and All-in-One (zips + manuals). AI Agents-only package unchanged."
# --- sync to GitHub so the PC gets the same files (no secrets: .env, *.session and tg_bridge.py are not tracked) ---
cd ~/trading-system
rm -f ziKXSF01 zitc92tr
git add AI-Trading-Agents-Signal-Copier.zip AI-Trading-Agents-v1.0.zip docs/SIGNAL_COPIER_MANUAL.md docs/AGENT_FLOOR_MANUAL.md mt5/TSYS_Exec.mq5 mt5/TG_Bridge.mq5 upload-product.sh deploy-copier-fix.sh
git commit -m "Copier: never move SL automatically (TG_Bridge v1.32, SL only on Telegram instruction); agents skip copier trades; rebuilt Signal Copier and All-in-One packages"
git push
echo "PUSHED to GitHub. On the PC run: git pull"
