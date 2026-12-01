#!/bin/bash
# Watches for trigger files and runs ONLY these fixed actions:
#   deploy-now.trigger        -> deploy the site to production
#   upload-release.trigger    -> upload ALL software zips and buyer manuals to Netlify Blobs
# Run once in Terminal:  bash ~/trading-system/auto-deploy.sh
SITE="$HOME/trading-system/site"
DEPLOY_TRIGGER="$HOME/trading-system/deploy-now.trigger"
UPLOAD_TRIGGER="$HOME/trading-system/upload-release.trigger"
LOG="$HOME/trading-system/deploy.log"
echo "auto-deploy watching (Ctrl+C to stop)"
while true; do
  if [ -f "$DEPLOY_TRIGGER" ]; then
    rm -f "$DEPLOY_TRIGGER"
    {
      echo "=== deploy started $(date '+%Y-%m-%d %H:%M:%S') ==="
      cd "$SITE" && npx netlify-cli deploy --prod 2>&1
      echo "=== deploy finished $(date '+%Y-%m-%d %H:%M:%S') exit=$? ==="
      echo
    } >> "$LOG"
    echo "deploy done, see $LOG"
  fi
  if [ -f "$UPLOAD_TRIGGER" ]; then
    rm -f "$UPLOAD_TRIGGER"
    {
      echo "=== release upload started $(date '+%Y-%m-%d %H:%M:%S') ==="
      # Bundle (All-in-One)
      cd "$SITE" && npx netlify-cli blobs:set release zip --input ../AI-Trading-Agents-v1.0.zip --force 2>&1
      cd "$SITE" && npx netlify-cli blobs:set release manual --input ../docs/AGENT_FLOOR_MANUAL.md --force 2>&1
      # AI Agents only
      cd "$SITE" && npx netlify-cli blobs:set release zip-agents --input ../AI-Trading-Agents-Agents.zip --force 2>&1
      cd "$SITE" && npx netlify-cli blobs:set release manual-agents --input ../docs/AI_AGENTS_MANUAL.md --force 2>&1
      # Signal Copier only
      cd "$SITE" && npx netlify-cli blobs:set release zip-copier --input ../AI-Trading-Agents-Signal-Copier.zip --force 2>&1
      cd "$SITE" && npx netlify-cli blobs:set release manual-copier --input ../docs/SIGNAL_COPIER_MANUAL.md --force 2>&1
      echo "=== release upload finished $(date '+%Y-%m-%d %H:%M:%S') ==="
      echo
    } >> "$LOG"
    echo "release upload done, see $LOG"
  fi
  sleep 5
done
