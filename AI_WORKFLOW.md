# AI_WORKFLOW — AITradingAgents

How to hand this project to any AI coding tool (Claude, Google Antigravity, Ollama, OpenCode) on either machine without losing progress.

## Start of every AI session
1. `git pull` first.
2. Tell the AI to read, in this order: `PROJECT_STATUS.md`, `NEXT_STEPS.md`, `README.md`, then `CHANGELOG.md`.
3. Paste this prompt:
   > Read PROJECT_STATUS.md, NEXT_STEPS.md and README.md. This is a live trading system. Paper/demo mode by default. Never enable live trading, change risk limits, or touch `.env` without asking me. Do not rename, delete or restructure working files. Make a `.bak` only if not using Git; prefer Git commits.

## Rules for any AI tool
- **Secrets:** never print, paste, commit or upload `.env`, `data/*.session`, `tg_bridge.py`, broker logins. Use `.env.example` for new variable names.
- **Live trading:** `TSYS_MODE`, `TSYS_LIVE_TRADING`, `TSYS_LIVE_CONFIRM`, `AllowLive` in EAs — change only with explicit human approval.
- **Risk engine** (`tsys/risk/engine.py`): limits are deliberate (1%/trade, 5% total, 3% daily halt, 10% drawdown halt). Don't loosen.
- **Tests:** run `python -m pytest -q` after every change; all must pass.
- **Big files:** never add files over 50 MB. Media goes to the cloud drive, not Git.
- **Paths:** use `pathlib` and settings from `tsys/config.py`/`.env`, never hard-coded `/Users/...` or `C:\...` paths.

## End of every AI session
1. Run tests.
2. Add a dated line to `CHANGELOG.md`; update `NEXT_STEPS.md` / `PROJECT_STATUS.md` if things changed.
3. `git add . && git commit -m "<summary>" && git push`.

## Tool notes
- **Claude (desktop/Cowork/Code):** connect the `trading-system` folder; GitHub is linked to Claude.
- **Antigravity / OpenCode:** open the repo folder; point them at this file first.
- **Ollama (local models):** smaller context — give it `PROJECT_STATUS.md` and only the files being edited.

## Key commands
| Task | Mac | Windows |
|---|---|---|
| Activate env | `source .venv/bin/activate` | `.\.venv\Scripts\Activate.ps1` |
| Tests | `python -m pytest -q` | same |
| Dashboard | `python scripts/dashboard.py` → http://localhost:8765 | same |
| Kill switch | `python scripts/kill.py on` | same |
| Deploy site | `cd site && npx netlify-cli deploy --prod` | same |
