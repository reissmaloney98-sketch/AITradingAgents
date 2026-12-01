# CHANGELOG — AITradingAgents

Dates are from file timestamps on the MacBook. The project had no Git history before 2026-12-01.

## 2026-12-01 — Antigravity sync setup
- Added `GEMINI.md` with Antigravity project rules (`git pull` before work, paper/demo mode & risk-engine safety rules, secret protection, `pytest` verification, and push-to-GitHub sync workflow).

## 2026-12-01 — GitHub migration prep
- Extended `.gitignore` (original rules kept): secrets (`.env.*`, `*.session`), OS junk, `site/node_modules/`, `site/.netlify/`, logs, triggers, `videos/`, old backups (`*.tgz`, `backups/`).
- Added `.gitattributes` (LF line endings; `.ps1` CRLF; binaries marked).
- Appended missing variable names to `.env.example` (no values).
- Added `requirements-full.txt` (full pinned Python deps).
- Added `PROJECT_STATUS.md`, `CHANGELOG.md`, `NEXT_STEPS.md`, `AI_WORKFLOW.md`.
- No working files changed, moved or deleted.

## 2026-11-30
- `auto-deploy.sh` (Netlify deploy + release upload watcher), `start-demo-mt5.sh` (portable demo MT5).

## 2026-11-29
- Release results link, trading switch, account selection (demo/live), alerts.
- Website audit; admin media library; results page + `results_sync.py`.
- `bot-control.sh` watcher for the 4 bot programs.
- Release zips rebuilt (v1.0, Agents, Signal Copier).

## 2026-11-28
- Command centre dashboard, news agent, tiers/pricing, partner portal, cloud deploy, live-agents gate.

## 2026-11-27
- Website + Netlify Functions first deployed.

## 2026-11-26
- Phases 1–6: bus, audit log, code agents, Claude AI agents, MT5 data export, backtesting, risk engine. Tests added.
