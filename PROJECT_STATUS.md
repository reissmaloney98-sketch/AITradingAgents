# PROJECT_STATUS — AITradingAgents (tsys)

_Audit date: 2026-12-01 · Audited on: MacBook (macOS, Apple Silicon)_

## Location
- **Mac:** `/Users/macbookpro/trading-system`
- **Windows (target):** `C:\Users\<you>\dev\trading-system` (recommended; keep it out of OneDrive-synced folders)
- **Git:** not a Git repository yet. No remote. GitHub repo to create: `AITradingAgents` (private).

## What this project is
A multi-agent AI trading system (`tsys`), paper mode by default, plus:
- **Python engine** (`tsys/`): message bus (Redis Streams), audit log (SQLite), code agents (indicators, technical, volume, scanner, strategy, sizing, portfolio), Claude AI agents, news agent, independent risk engine, demo/own-account execution.
- **MT5 Expert Advisors** (`mt5/*.mq5`): data export, history export, M1 export, trade execution.
- **Local dashboard** (`scripts/dashboard.py`, `dashboard/`): read-only command centre on `http://localhost:8765`.
- **Website + admin panel** (`site/`): Netlify static site, 19 Netlify Functions (TypeScript `.mts`), admin dashboard (`site/public/admin/`), partner portal (`site/public/partner/`), results page. Uses Netlify Blobs and SMTP (nodemailer).
- **Release products** (root `*.zip`): `AI-Trading-Agents-v1.0.zip`, `AI-Trading-Agents-Agents.zip`, `AI-Trading-Agents-Signal-Copier.zip` — uploaded to Netlify Blobs by `auto-deploy.sh`. **The Signal Copier zip is currently the only copy of the copier's source** (`tg_copier.py`, `TG_Bridge.mq5`, install scripts) inside this folder, so the current zips are kept in Git.
- **Marketing** (`videos/`, `voiceover/`, `marketing/`).

## Inventory (excluding `.venv`)
| Path | Contents | In Git? |
|---|---|---|
| `tsys/` | Core Python package (agents, ai, data, exec, news, risk, services, bus, pipeline, config) | Yes |
| `scripts/` | Run scripts: dashboard, demo_run, demo_own, news_agent, results_sync, topic_collector, kill, backtest, phase checks | Yes |
| `tests/` | 12 pytest files | Yes |
| `mt5/` | `TSYS_Data`, `TSYS_Exec`, `TSYS_History`, `TSYS_M1` (.mq5) | Yes |
| `dashboard/` | `index.html`, `templates/command.html` | Yes (`characters_backup/` excluded) |
| `docs/` | Buyer manuals (Agent Floor, AI Agents, Signal Copier), partner script, `build_manuals.py` | Yes |
| `site/` | Netlify site: `public/`, `netlify/functions/`, `netlify.toml`, `package.json` | Yes (`node_modules/`, `.netlify/` excluded) |
| `voiceover/`, `marketing/` | Script text | Yes |
| Root | `README.md`, `pyproject.toml`, `requirements.txt`, `requirements-full.txt`, `.env.example`, `*.sh`, `patch_release_results.py`, `release_snip.html`, 3 current release zips | Yes |
| `videos/` | 315 MB ad/footage/renders | **No** → cloud drive |
| `data/` | 181 MB: `tsys.db`, MT5 exports (172 MB), runtime state JSON, Telegram session | **No** |
| `logs/`, `deploy.log` | Runtime logs | No |
| `.venv/` | 238 MB Python env (Mac-only, rebuild) | No |

**File counts (with the updated `.gitignore`):** 179 files will be tracked (≈30 MB). 15,912 files are ignored (15,376 of them are `.venv`).

## Dependencies
- **Python ≥ 3.13** (pyproject). Packages: see `requirements-full.txt` (anthropic, redis, pydantic, pydantic-settings, sqlalchemy, pandas, numpy, python-dotenv, telethon, truststore, certifi, pytest).
- **Redis** server (bus). Mac: Homebrew. Windows: Memurai or Redis in WSL/Docker.
- **MetaTrader 5** terminal(s): one live + one portable demo at `C:\MT5Demo`. EAs from `mt5/` compiled in MetaEditor.
- **Node.js ≥ 18 + Netlify CLI** (`npx netlify-cli`) for the site; `site/package.json`: `@netlify/blobs`, `nodemailer`.
- **External file:** `~/Downloads/tg_bridge.py` (Telegram signal bridge; holds Telegram API ID/HASH). `scripts/topic_collector.py` reads it. **It lives outside this project and is not in Git.**

## Secrets (never commit)
| Where | What |
|---|---|
| `.env` | `TSYS_ANTHROPIC_API_KEY`, `TSYS_RESULTS_TOKEN`, trading switch, live MT5 folder, Redis URL, mode flags |
| `.env.bak-before-results-token` | Older copy of `.env` (contains a real API key) |
| `data/collector_session.session` | Logged-in Telegram session = account access |
| `~/Downloads/tg_bridge.py` | Telegram `API_ID` / `API_HASH` (outside project) |
| Netlify dashboard env | `ADMIN_PASSWORD`, `ADMIN_SECRET`, `SMTP_HOST`, `SMTP_USER`, `SMTP_PASS` |
| MT5 terminals | Broker logins (stay inside MT5; never in files) |

All of the above are excluded by `.gitignore`. A scan of every file that will be tracked found **no API keys, tokens, or Telegram hashes**.

## Known cross-platform issues (Mac → Windows)
These paths are hard-coded for Mac (Wine-based MT5) and **must be changed before the bots run on Windows**:
- `tsys/data/mt5_files.py` (`DEFAULT_DIR`), `scripts/dashboard.py`, `scripts/demo_run.py`, `scripts/demo_own.py`, `scripts/news_agent.py`, `scripts/demo_test_order.py` → `~/Library/Application Support/net.metaquotes.wine.metatrader5/...`
- `scripts/topic_collector.py`, `scripts/dashboard.py`, `scripts/demo_run.py` → `~/Downloads/tg_bridge.py`, `~/Downloads/bridge_log.txt`
- `bot-control.sh`, `start-demo-mt5.sh` (Wine, `caffeinate`, `pgrep`, `lsof`) → Mac-only. `auto-deploy.sh` works in Git Bash.
- `.venv` is Mac-only; rebuild it on Windows.

## Current state
- Phases 1–6 built (infrastructure, code agents, AI agents, MT5 data, backtesting, risk engine), plus demo/own-account execution, news agent, dashboard, website with admin + partner portal, and paid release zips.
- Mode: paper/demo by default; live requires `TSYS_LIVE_CONFIRM` and dashboard unlock.
