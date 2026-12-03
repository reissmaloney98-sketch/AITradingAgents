#!/bin/bash
# Publish the AI Lens update: buyer downloads (All-in-One + AI Agents zips and manuals) and GitHub.
set -e
cd ~/trading-system
if [ -f docs/AI_AGENTS_MANUAL.md.tmpnew ]; then
  chflags nouchg docs/AI_AGENTS_MANUAL.md 2>/dev/null || true; chmod u+w docs/AI_AGENTS_MANUAL.md
  cp docs/AI_AGENTS_MANUAL.md.tmpnew docs/AI_AGENTS_MANUAL.md && rm -f docs/AI_AGENTS_MANUAL.md.tmpnew
fi
grep -q "AI Lens (visual only)" docs/AI_AGENTS_MANUAL.md && grep -q "AI Lens (visual only)" docs/AGENT_FLOOR_MANUAL.md
cd site
npx netlify-cli blobs:set release zip --input ../AI-Trading-Agents-v1.0.zip --force
npx netlify-cli blobs:set release manual --input ../docs/AGENT_FLOOR_MANUAL.md --force
npx netlify-cli blobs:set release zip-agents --input ../AI-Trading-Agents-Agents.zip --force
npx netlify-cli blobs:set release manual-agents --input ../docs/AI_AGENTS_MANUAL.md --force
echo "UPLOADED: All-in-One and AI Agents downloads now include the AI Lens."
cd ~/trading-system
git add dashboard/templates/command.html scripts/dashboard.py docs/AI_AGENTS_MANUAL.md docs/AGENT_FLOOR_MANUAL.md \
        AI-Trading-Agents-v1.0.zip AI-Trading-Agents-Agents.zip research/indicator-engine upload-lens.sh
git commit -m "Command Centre: AI Lens visual indicator (trend cloud, ATR trail, confluence marks, HUD); not used by agents. Manuals + buyer zips updated; indicator research and baseline backtest added"
git pull --rebase
git push
echo "PUSHED to GitHub. On the PC: git pull"
