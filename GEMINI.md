# AITradingAgents — Antigravity Project Rules

This repository is the **AI Trading Agents + Telegram Signal Copier + Website** project (`tsys`, `mt5/`, `dashboard/`, `site/`), shared across **Mac**, **Windows PC**, **GitHub (`reissmaloney98-sketch/AITradingAgents`)**, **Claude**, and **Antigravity**.

## Session Start (Every Task)
1. Run `git pull --ff-only` before inspecting or editing files so work from the Mac or Claude is never overwritten.
2. Read `PROJECT_STATUS.md`, `NEXT_STEPS.md`, `AI_WORKFLOW.md`, `README.md`, and `CHANGELOG.md` for full context and current state.

## Hard Rules
- **Paper/demo mode by default:** Never enable live trading (`TSYS_MODE`, `TSYS_LIVE_TRADING`, `TSYS_LIVE_CONFIRM`, `AllowLive` in EAs) or loosen risk limits in `tsys/risk/engine.py` without explicit approval from Reiss.
- **Secrets:** Never print, paste, or commit `.env`, `data/*.session`, `tg_bridge.py`, or broker logins. Put new variable names only in `.env.example`.
- **Cross-platform paths:** Use `pathlib` and settings from `tsys/config.py`/`.env` — never introduce hard-coded `/Users/...` or `C:\...` paths.
- **Deploys:** Confirm with Reiss before deploying `site/` (`npx netlify deploy --prod`).
- **No large binaries:** Never commit files over 50 MB or media folders (`videos/`). Do not rename, delete, or restructure working files without approval.

## Session End (After Every Confirmed Functional Update)
1. Run `.\.venv\Scripts\python.exe -m pytest -q` (Windows) or `python -m pytest -q` (Mac) to verify changes.
2. Add a dated entry to `CHANGELOG.md` (and update `NEXT_STEPS.md` / `PROJECT_STATUS.md` if architecture or priorities changed).
3. Stage, commit, and push to `origin/main` (`git add ... && git commit -m "..." && git push origin main`) so Mac, PC, and Claude stay in sync.
