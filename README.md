# tsys: multi-agent trading system

Paper mode by default. Live trading is never enabled without your explicit approval.

## Phase 1: infrastructure (this version)

| File | What it does |
| --- | --- |
| `tsys/config.py` | All settings, read from `.env` |
| `tsys/logging_setup.py` | Screen logs + JSON logs in `logs/tsys.log` |
| `tsys/messages.py` | The one message format (`Envelope`) with `trade_id` / `causation_id` for tracing |
| `tsys/bus.py` | Redis Streams bus (real) and memory bus (tests); messages are only acknowledged after they're handled |
| `tsys/audit.py` | Stores every message in `data/tsys.db`; `trace(trade_id)` replays one trade |
| `tsys/services/base.py` | Base class every agent/service builds on (restarts itself after a crash) |
| `tsys/services/audit_logger.py` | Service that writes bus messages to the audit log |
| `scripts/phase1_check.py` | Phase 1 pass test: 10,000 messages, none lost |

## Phase 2, batch 1: code agents (no AI)

| File | Agent |
| --- | --- |
| `tsys/agents/indicators.py` | SMA, EMA, RSI, MACD, ATR, swings, market structure, support/resistance, Fibonacci |
| `tsys/agents/technical.py` | Technical Analysis: per-timeframe view + overall bias (only when all timeframes agree) |
| `tsys/agents/volume.py` | Volume Intelligence: relative volume, buy/sell pressure, unusual flag; labels tick vs real volume |
| `tsys/agents/scanner.py` | Market Scanner: breakouts, unusual moves (vs ATR), EMA20/50 trend changes |
| `tsys/agents/strategy.py` | Trading Strategy `breakout_v1`: BUY/SELL/NO_TRADE with entry, SL, TP and reasons |
| `tsys/agents/sizing.py` | Position Sizing: lots from risk %, SL distance, lot limits, margin; reports real risk at min lot |
| `tsys/agents/portfolio.py` | Portfolio: positions, P/L, equity, drawdown, open risk, currency exposure |
| `tests/test_agents.py` | 16 tests on fake data with known answers |

## Phase 3: agents talking on the bus

| File | What it does |
| --- | --- |
| `tsys/agent.py` | Agent base: listen, publish, ask/reply with timeout (no answer = NO) |
| `tsys/pipeline.py` | Scanner, technical, volume, strategy, reviewer (challenges with evidence), sizer, risk placeholder (rejects all until Phase 6) |
| `scripts/phase3_check.py` | Phase 3 pass test: one idea traced through 11 steps; silent agent = NO |

## Commands

```
cd ~/trading-system && source .venv/bin/activate
python -m pytest -q                 # unit tests
python scripts/phase1_check.py      # Phase 1 pass test (needs Redis running)
```

## Phase 2, batch 2: AI agents (Claude)

| File | What it does |
| --- | --- |
| `tsys/ai/llm.py` | Claude client: JSON-only answers checked against a schema, monthly spend cap (`TSYS_AI_MONTHLY_CAP_USD`, default $5), failures = None |
| `tsys/ai/agents.py` | Signal reader (Haiku), news researcher (Sonnet), chief reviewer (Sonnet), weekly reviewer (Sonnet) |
| `tsys/pipeline.py` | `ChiefReviewerService`: evidence challenge + news check + chief review; all must say yes |
| `scripts/ai_check.py` | Two real Claude calls with your key; prints answers and cost |

## Phase 4: real market data from MT5

| File | What it does |
| --- | --- |
| `mt5/TSYS_Data.mq5` | Export-only EA (places no trades): closed M15/H1 bars, quotes and symbol specs into `MQL5/Files/tsys/` |
| `tsys/data/mt5_files.py` | Reads the export (times converted to UTC, volume labelled tick), finds real gaps, feeds the BarStore and publishes `bar.closed` |
| `scripts/phase4_check.py` | Quick check now; `--record 24` = the 24-hour pass test |

## Phase 5: backtesting

| File | What it does |
| --- | --- |
| `mt5/TSYS_History.mq5` | One-off MT5 script: exports 2 years of M15/H1 history to `MQL5/Files/tsys/history/` (no trades) |
| `tsys/backtest.py` | Runs the real strategy code bar by bar: spread charged, stop assumed first, no look-ahead, results in R |
| `scripts/backtest.py` | Backtest report: in-sample (first 70%) vs out-of-sample (last 30%); pass = out-of-sample profitable after costs |

## Phase 6: independent risk engine (no AI)

| File | What it does |
| --- | --- |
| `tsys/risk/engine.py` | Checks every rule on every trade and lists every failure: kill switch, halts, stop loss set and on the right side, 1% per trade, 5% total, 3 positions, 2 per currency, 10x leverage, spread <= 2x normal, allow-list. Daily-loss halt (3%) clears next day; drawdown halt (10%) needs a person. State survives restarts. |
| `tsys/pipeline.py` | `RiskService`: the engine's answer is final |
| `scripts/kill.py` | `on` / `off` / status for the emergency kill switch |
| `tests/test_risk.py` | Pass test: tries to break every rule |
