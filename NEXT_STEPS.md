# NEXT_STEPS — AITradingAgents

## 1. Put it on GitHub (on the Mac, in Terminal)
```bash
cd ~/trading-system
git init -b main
git add .
git status            # check: no .env, no data/, no videos/, no .venv/
git commit -m "Initial commit: AITradingAgents migration baseline"
gh repo create AITradingAgents --private --source=. --remote=origin --push
```
No `gh`? Create a private empty repo named `AITradingAgents` on github.com, then:
```bash
git remote add origin https://github.com/<your-username>/AITradingAgents.git
git push -u origin main
```

## 2. Copy the things Git does not carry (via a cloud drive, e.g. OneDrive/Google Drive folder `AITradingAgents-private/`)
- `.env` (secrets — private drive only)
- `~/Downloads/tg_bridge.py` (Telegram bridge; has API ID/HASH) → **move into the project as `live/tg_bridge.py` later and read the ID/HASH from `.env`**
- `data/` runtime state you want to keep: `trading_mode.json`, `demo_risk_state.json`, `dashboard_prefs.json`, `news_*.json`, `tsys.db`
- `videos/` (315 MB) — marketing source only
- Do **not** copy `data/collector_session.session`; log in to Telegram again on Windows.

## 3. Set up Windows 11
1. Install: **Git for Windows**, **Python 3.13** (tick "Add to PATH"), **Node.js LTS**, **GitHub CLI** (`winget install GitHub.cli`), **Memurai** (Redis for Windows) or Docker Desktop + `redis`, **MetaTrader 5**.
2. Clone:
   ```powershell
   mkdir C:\Users\$env:USERNAME\dev; cd C:\Users\$env:USERNAME\dev
   gh auth login
   gh repo clone AITradingAgents trading-system
   cd trading-system
   ```
3. Python:
   ```powershell
   py -3.13 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements-full.txt
   python -m pytest -q
   ```
4. Copy your `.env` in from the cloud drive. Set `TSYS_LIVE_AGENTS_FILES_DIR` to the Windows MT5 path.
5. Site:
   ```powershell
   cd site; npm install; npx netlify-cli login; npx netlify-cli link
   ```
6. MT5: open MetaEditor, copy `mt5\*.mq5` into `MQL5\Experts` (or Scripts), compile, attach.

## 4. Code changes needed before the bots run on Windows (not done — needs your OK)
- Replace the hard-coded Mac MT5 path (`~/Library/Application Support/net.metaquotes.wine.metatrader5/...`) in `tsys/data/mt5_files.py`, `scripts/dashboard.py`, `scripts/demo_run.py`, `scripts/demo_own.py`, `scripts/news_agent.py`, `scripts/demo_test_order.py` with one `.env` setting (e.g. `TSYS_DEMO_FILES_DIR`).
- Replace `~/Downloads/tg_bridge.py` / `bridge_log.txt` references with a project path.
- Windows versions of `bot-control.sh` and `start-demo-mt5.sh` (PowerShell), since they use Wine, `caffeinate`, `pgrep`, `lsof`.

## 5. Daily sync routine
- Start of session: `git pull`
- End of session: `git add . && git commit -m "what changed" && git push`
- Never work on both machines without pushing/pulling in between.

## 6. Housekeeping (optional, needs your OK to delete)
- ~20 `*.bak*` files and 2 `site-backup-*.tgz` (≈8 MB) can be deleted once Git is the backup.
- `TSYS_*.lnk` Windows shortcut files in the root are useless on Mac.
- Update `requirements.txt` to match `requirements-full.txt`.
