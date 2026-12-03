# AI Trading Agents: Complete Setup & User Manual (v1.0)

Everything you need to install, connect, run, check and safely operate the full system: the 12-agent team, the Agent Floor dashboard, the MetaTrader 5 add-ons and the Telegram signal follower. The agents start on a **demo account**. When you are ready you can link the same agents to a **live account** with two safety locks that stay closed until you open them (section 15), and you can train and tune the agents your own way or keep them exactly as shipped (section 17). A separate, optional **live copier add-on** (section 16) can also copy channel signals to a live account.

> **Read first.** This is software, not financial advice, and not a guaranteed-profit system. No profit is promised or implied. Leveraged products (forex, gold, indices, crypto) can lose you more than you expect, and you can lose more than you deposit. The agents run on a demo account unless you open two safety locks yourself to use a live account (section 15); the optional live copier add-on (section 16) has its own lock. Test everything on demo for weeks first, and only ever risk money you can afford to lose. Telegram channels are third parties and their signals may be wrong. If you change the agents (section 17), how they behave and what they earn or lose is down to your changes. You are responsible for every trade on your accounts.

---

## Contents

1. What you get
2. How it works (the big picture)
3. The 12 agents, one by one
4. How the group-chat (Telegram) analysis works
5. Before you start: what you need
6. Using the Terminal (Mac and Windows)
7. Getting your keys (API keys, Telegram, broker): step by step
8. Install, step by step
9. Your first 5 minutes: the dashboard sample run
10. Connect MetaTrader 5 (demo first)
11. Run the agents
12. Link your Telegram channels (signal follower)
13. How signals are read and traded
14. The Risk Engine and every safety layer
15. Put the 12 agents on a live account
16. The live copier add-on (optional)
17. Train and tune your agents
18. Keeping it running day to day
19. Reading the dashboard and logs
20. Costs
21. Troubleshooting
22. Updating, backing up and moving to a new computer
23. Security checklist
24. Glossary
25. FAQ
26. Support and legal
27. The Autonomous Market Intelligence agent (news trading)

---

## 1. What you get

**Your package: All-in-One.** This manual covers everything in your download: the AI agents, the dashboards, the Market Intelligence news agent, and the Signal Copier in the `live/` folder (section 16).


| Part | What it does |
| --- | --- |
| **Agent Floor dashboard** | A page in your browser (`http://localhost:8765`) that shows the agents, the live message flow between them, trades, leaderboard, equity chart and log. It has a **Show sample run** button so you can watch it work before you connect anything. Choose between two layouts, **Classic Agent Floor** and **AI Trading Command Centre** (section 19). |
| **The 12-agent team** | Specialists for prices, scanning, technical analysis, volume, strategy, listening to channels, reading signals, AI review, position sizing, risk, sign-off and execution. See section 3. |
| **Risk Engine (no AI)** | Hard rules that cannot be argued with: risk per trade, total risk, max positions, currency limits, leverage cap, spread guard, kill switch. |
| **MetaTrader 5 add-ons (EAs)** | `TSYS_Data` exports prices. `TSYS_Exec` places orders (on a demo account, or on a live account once you open both safety locks, section 15) and enforces stop loss and take profit. `TSYS_History` and `TSYS_M1` export price history for the analysts and for backtests. |
| **Signal Copier (All-in-One only)** | `live/tg_copier.py` and `live/TG_Bridge.mq5` copy channel signals straight to MT5, follow the channel's updates and closes, and can run on a live account when you allow it. It runs alongside the 12-agent system, so you can have the agents on a demo account and the copier on your live account at the same time. See section 16. |
| **Updates and ideas** | We email you when a new version is released. You choose whether to update or stay on the version you have (section 22). Send us your ideas at hello@aitradingagents.dev and we take them on board. |
| **Signal follower** | `scripts/telegram_reader.py` reads the Telegram channels you choose and passes new trade posts through the agents (`scripts/demo_run.py`). |
| **Own-strategy lane** | The agents also look for their own setups using the built-in breakout strategy, separate from any channel. |
| **Installer and scripts** | `install.sh` / `install.ps1`, `start` and `stop` scripts, and a kill switch. |
| **This manual** | Mac and Windows, from scratch. |

---

## 2. How it works (the big picture)

1. **MetaTrader 5** exports live prices to a folder of files on your computer.
2. **Two lanes run side by side:**
   - **Lane A, signal follower.** Reads your Telegram channels. A signal is read and checked by the team.
   - **Lane B, own strategy.** The agents scan the markets themselves and propose their own setups.
3. Every idea, from either lane, goes down the same chain: **analysts → AI reviewer → sizer → Risk Engine → sign-off → executor**.
4. If every check passes, an order file is written. The executor add-on inside MT5 places the trade, with a stop loss and take profit.
5. The **dashboard** only reads the same files and logs (read-only) and animates them. It can't place trades.

Nothing is sent to us. The software runs on your own computer and your keys stay there. The only outside calls are to Anthropic (for the AI reviewer), to Telegram (to read your channels) and to your broker through MT5.

---

## 3. The 12 agents, one by one

Each agent has one job and works independently, then hands the idea on. You can watch every one on the Agent Floor.

| # | Agent | Role | What it does on its own |
| --- | --- | --- | --- |
| 1 | **Tick** | Price feed | Watches live prices and spreads from MT5 and keeps every agent on the same up-to-date numbers. |
| 2 | **Scout** | Market scanner | Sweeps the markets you choose, looking for setups worth a closer look, and hands a shortlist to the analysts. |
| 3 | **Chip** | Technical analyst | Reads the chart: trend, key levels, momentum and structure, and says whether the picture supports the idea. |
| 4 | **Boom** | Volume analyst | Checks the activity and participation behind a move to tell a real push from a thin one. |
| 5 | **Maverick** | Strategy | Turns the findings into a concrete plan with entry, stop loss and take profit, using the built-in breakout strategy. |
| 6 | **Chatty** | Channel listener | Follows the Telegram channels you pick in real time and picks up every new post. |
| 7 | **Parsley** | Signal reader | Uses Claude to read each new post and extract symbol, direction, entry, stop and targets. Every price must literally appear in the post, or the signal is dropped. |
| 8 | **Sage** | AI reviewer | An AI (Claude) that challenges every idea and must answer with reasons before it can pass. If it can't answer, the trade is rejected. |
| 9 | **Pip** | Position sizer | Does the maths: sets the lot size so that the loss at your stop equals the risk percentage you chose. |
| 10 | **Sarge** | Risk engine | Applies your hard limits and has the power to say no. The AI cannot overrule it. |
| 11 | **Gate** | Final sign-off | The last check that everything lines up before an order is released. Nothing goes through without it. |
| 12 | **Bolt** | Executor | Places the order in MT5 with its stop loss and take profit, and moves the stop to breakeven when the first target is reached. On a demo account always; on a live account only once both safety locks are open (section 15). |

**Research and market analysis** is done by Tick, Scout, Chip, Boom and Maverick. **Channel intelligence** is done by Chatty, Parsley and Sage. **Protection and execution** is done by Pip, Sarge, Gate and Bolt.

---

## 4. How the group-chat (Telegram) analysis works

The channels you follow are used in two ways.

**A. As trade instructions (live, automatic).**
1. **Chatty** (the reader) listens to the channels you choose.
2. **Parsley** reads each new post and decides whether it is a clear trade with a direction, stop loss and at least one take profit. Anything else (results, chat, pending orders, promotions, replies) is ignored.
3. A new trade is checked, sized, risk-tested and signed off like any other idea, then **Bolt** places it on your demo account within seconds.
4. In the agent system (demo) each trade runs to its own stop loss and take profit, and the stop moves to breakeven when the first target is hit. The **live copier add-on** (section 16) also follows the channel's updates and close calls.

**B. As market context (analysis).**
Using channel commentary as extra context for the AI reviewer is **not included yet**. It is planned for a later update. For now the channels are used only as trade ideas (A), and the agents still need price, trend and volume to agree, and the Risk Engine still has the final word.

The software copies and weighs what a channel posts. **It does not vouch for any channel.** You choose who to follow and you set the risk.

---

## 5. Before you start: what you need

**Computer:** Mac (Apple Silicon or Intel) or Windows 10/11. 8 GB RAM is enough. It must stay on, awake and online while it trades. A normal laptop works. If you want it to keep working while your own computer is off, you can run it on a cloud Windows server instead (section 18.2).

**Accounts and keys (all covered in section 7):**
1. A **broker with MetaTrader 5** and a free **demo** account. (Any MT5 broker works.)
2. An **Anthropic API key**, for the AI reviewer. Costs a few pounds a month.
3. **Optional, for Telegram:** a Telegram account plus an **API ID and API hash** from my.telegram.org.

**Software (all free):** Python 3.13 or newer, MetaTrader 5, a plain text editor (TextEdit or Notepad). On a Mac, MT5 runs through Wine, which the official MT5 Mac app installs for you.

---

## 6. Using the Terminal (Mac and Windows)

The terminal is just a window where you type instructions. Copy the commands exactly, press **Enter**, and wait for each to finish before the next.

**Mac:** press **Cmd + Space**, type `Terminal`, press Enter. Paste with **Cmd + V**. Stop a running program with **Ctrl + C**.

**Windows 10/11:** press the **Windows key**, type `PowerShell`, press Enter (use "Windows PowerShell", not "Command Prompt"). Paste with **Ctrl + V** or right-click. If Windows blocks the environment script, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` and answer `Y`.

| Mac | Windows | Meaning |
| --- | --- | --- |
| `cd ~/agent-floor` | `cd C:\agent-floor` | go into the folder |
| `ls` | `dir` | list what's in it |
| `source .venv/bin/activate` | `.venv\Scripts\activate` | switch on the environment. **Do this in every new terminal window.** You'll see `(.venv)` at the start of the line. |
| `python3 scripts/dashboard.py` | `python scripts\dashboard.py` | start the dashboard |
| Ctrl + C | Ctrl + C | stop it |

**Several things at once:** each program needs its own terminal window or tab (Mac: Cmd + T; Windows: another PowerShell window). Activate the environment in each.

**Keeping a program running when you close the window (Mac):** put `nohup caffeinate -i` in front and `&` at the end, for example:
```
nohup caffeinate -i python3 scripts/demo_own.py > logs/demo_own.out 2>&1 &
```
This also stops the Mac sleeping. Logs go to `logs/`. To stop everything: `pkill -f demo_own.py`.

**Windows:** set Settings > System > Power > Sleep to *Never* while plugged in.

**Typing secrets:** edit your `.env` file in a normal text editor (TextEdit: Format > Make Plain Text first). Never type or paste keys into chats, emails or screenshots.

---

## 7. Getting your keys: step by step

You'll collect up to four things. Put them in the `.env` file in section 8.4.

### 7.1 Anthropic API key (the AI reviewer)
1. Go to **platform.claude.com** and sign up or log in.
2. Add a few pounds of credit (Billing). Start with about £5 to £10.
3. **Set a monthly spend limit** in the account (Limits). This is your safety net.
4. Go to **API keys**, click **Create key**, name it `agent-floor`, copy it. It starts `sk-ant-`. You only see it once.
5. Paste it into `.env` as `TSYS_ANTHROPIC_API_KEY=sk-ant-...`
6. The software also has its own monthly cap (default about $5). Check the "AI spend" tile on the dashboard.
7. **Never share the key.** If it leaks, delete it on the platform and create a new one.

### 7.2 Telegram API ID and API hash (optional, for following channels)
1. Go to **my.telegram.org** and log in with your phone number. Telegram sends a code **inside the Telegram app**.
2. Click **API development tools**.
3. Fill in App title (e.g. `agentfloor`) and short name. Platform: Desktop. Click **Create application**.
4. You'll see **api_id** (a number) and **api_hash** (a long string). Copy both.
5. Treat the **api_hash like a password**. Never post it.
6. If the page shows an error, try again in a few minutes, from another browser, with any VPN turned off.
7. **First login:** the first time you run the signal reader it asks for your phone number and the Telegram login code. **Type these in the terminal only.** It then saves a session file so you aren't asked again. **Never share the session file.**
8. If the login code doesn't arrive, wait about 10 minutes between attempts. Asking repeatedly makes Telegram block you for a while.

### 7.3 Your broker and MT5 demo account
1. Choose a broker that offers **MetaTrader 5**. Install MT5 from the broker's page or from metatrader5.com.
2. In MT5: **File > Open an Account**, pick the broker's **demo** server, fill the form. You get a login, password and server name. Keep them private.
3. For live (later): complete the broker's sign-up and identity checks and fund the account. Don't do this until section 15 says so.

### 7.4 What you do **not** need
- You never give us any key. We don't receive your Anthropic key, Telegram details or broker login.
- You don't enter your broker password anywhere in this software. MT5 holds it.

---

## 8. Install, step by step

### 8.1 Download and unpack
Download the zip from your purchase email and unzip it into your home folder. You'll have a folder called `agent-floor-release`. Rename it to `agent-floor` if you like (the examples below use `~/agent-floor` on Mac and `C:\agent-floor` on Windows).

### 8.2 Install Python
- **Mac:** open Terminal and run `python3 --version`. If it's lower than 3.13, install the latest from **python.org**.
- **Windows:** install from python.org and tick **"Add Python to PATH"**.

### 8.3 Run the installer (one command)
Mac:
```
cd ~/agent-floor
bash install.sh
```
Windows (PowerShell):
```
cd C:\agent-floor
powershell -ExecutionPolicy Bypass -File install.ps1
```
It creates the `.venv` environment, installs everything and creates your `.env` file. It stops with a clear message if Python is too old.

### 8.4 Your settings file
Open `.env` in a text editor. Fill in:
```
TSYS_MT5_FILES_DIR=      # your DEMO MT5 folder: MQL5/Files (section 10.1). Required.
TSYS_ANTHROPIC_API_KEY=sk-ant-...    # from section 7.1. Required for the agents.
TSYS_SIGNAL_LOG=         # only for the Telegram lane (section 12), e.g. data/signal_log.txt
TSYS_LIVE_FILES_DIR=     # only for the live copier add-on (section 16): the live terminal's MQL5/Files
TSYS_TG_API_ID=          # Telegram lane only (section 7.2)
TSYS_TG_API_HASH=
TSYS_TG_CHANNELS=        # channel IDs you have joined, comma separated
TSYS_AI_MONTHLY_CAP_USD=5            # optional: hard AI spend cap
```
Leave `TSYS_MODE=paper` and `TSYS_LIVE_TRADING=false` as they are until you are ready to go live (section 15). Never send `.env` to anyone or upload it anywhere.

### 8.5 Redis (optional)
Redis is only used by the `phase1_check.py` and `phase3_check.py` test scripts. Mac: `brew install redis && brew services start redis`. Windows: Memurai or WSL. Skip this for the dashboard and demo trading.

---

## 9. Your first 5 minutes: the dashboard sample run

No MT5 trading needed, but `TSYS_MT5_FILES_DIR` must be set in `.env` (the dashboard reads that folder; it may be empty at this point). Windows: use `.venv\Scripts\python.exe` in place of `python3` throughout.
```
cd ~/agent-floor && source .venv/bin/activate
python3 scripts/dashboard.py
```
Open `http://localhost:8765`. Press **Show sample run** at the bottom. You'll see a signal arrive, the agents debate, the Risk Engine block one idea, a protected demo order go through and a trade close in profit. If this works, Python and the dashboard are installed correctly.

*Mac tip: in Safari, File > Add to Dock gives you a one-click app icon.*

---

## 10. Connect MetaTrader 5 (demo first)

### 10.1 Find the MT5 data folder
In MT5: **File > Open Data Folder**. You'll use `MQL5/Experts` and `MQL5/Files`. Copy the full path of the **`MQL5/Files`** folder (without `tsys` on the end); you'll paste it into `.env` in 10.4.
*Mac note:* the folder is inside the MT5 app's Wine area, for example `~/Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/Program Files/MetaTrader 5/MQL5/`. Using **Open Data Folder** from inside MT5 is easier.

### 10.2 Install the Expert Advisors
1. Copy `mt5/TSYS_Data.mq5`, `mt5/TSYS_Exec.mq5` (and `TSYS_History.mq5`, `TSYS_M1.mq5`) into `MQL5/Experts`.
2. In MT5 press **F4** (MetaEditor), open each file and press **Compile (F7)**. The bottom panel must say **0 errors**.
3. Back in MT5: **Tools > Options > Expert Advisors** and tick **Allow Algo Trading**.
4. Drag **TSYS_Data** onto one chart (XAUUSD or EURUSD). Drag **TSYS_Exec** onto a **different** chart. Each EA needs its own chart. Keep MT5 open.
5. The EAs create `MQL5/Files/tsys/`. Prices appear there within about a minute.

### 10.3 Safety built into TSYS_Exec
- Refuses to run on a live account unless you set its input `AllowLive` to `true` yourself (section 15). The default is demo only.
- Every order must have a stop loss and a take profit.
- Duplicate-order protection.
- Adds a safety stop (0.5%) and take profit (1.0%) to any position missing them.

### 10.4 Point the software at the files
In `.env` set `TSYS_MT5_FILES_DIR` to the full path of your `MQL5/Files` folder, for example `/Users/you/Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/Program Files/MetaTrader 5/MQL5/Files` (Mac) or `C:\Users\you\AppData\Roaming\MetaQuotes\Terminal\XXXX\MQL5\Files` (Windows). The dashboard and the agents read and write inside its `tsys` subfolder. Use the DEMO terminal's folder.

### 10.5 Check it
The dashboard should show a green status and live prices. If it says "Demo EA offline", MT5 isn't running, the EA isn't attached, or Algo Trading is off.

---

## 11. Run the agents

**Easiest:** start the dashboard and the own-strategy agents together.
```
./start.sh        # Windows: .\start.ps1
./stop.sh         # Windows: .\stop.ps1
```
If a Mac says "permission denied", run them with `bash start.sh` and `bash stop.sh` instead.
Open `http://localhost:8765`. Logs go to `logs/`. If the agents can't start (for example a live account whose locks are closed), the start script says so and shows the reason.

**Or run each yourself** in separate terminals (environment activated):
```
python3 scripts/dashboard.py   # the dashboard
python3 scripts/demo_own.py    # Lane B: the agents' own strategy
python3 scripts/demo_run.py    # Lane A: follow your Telegram channels (needs section 12)
```
Start with **dashboard + demo_own** and add the signal lane when ready. Lane A is not started by `start.sh`, because the reader needs a first login by hand.

Defaults: **0.5% risk per trade** on the own lane and **1.5%** on the signal lane. The AI has a monthly spend cap (own lane $2, signal lane from `TSYS_AI_MONTHLY_CAP_USD`).

**Expect long quiet periods.** Most of the time nothing should trade. That's the system working. If the log says `quotes are stale`, `TSYS_Data` isn't running in MT5.

**Check the demo is healthy:** `python3 scripts/phase4_check.py` is a quick check of the MT5 files and EA; add `--record 24` to record for 24 hours and report gaps.

---

## 12. Link your Telegram channels (signal follower)

Only follow channels you are allowed to read, and check each channel's terms. The reader is **read-only**: it never posts or sends anything, and it never touches MT5.

### 12.1 Add your settings
In `.env` set `TSYS_TG_API_ID` and `TSYS_TG_API_HASH` (section 7.2), `TSYS_TG_CHANNELS` (the numeric IDs of channels you have already joined in Telegram, comma separated, up to 9, for example `-1001234567890,-1009876543210`), and `TSYS_SIGNAL_LOG` (for example `data/signal_log.txt`). Never paste these into chats.

To find a channel ID, open the channel in Telegram Web: the number in the address is the ID. Add `-100` in front.

### 12.2 First run and login
```
python3 scripts/telegram_reader.py
```
It asks for your **phone number** and the **login code** Telegram sends you. Type them in the terminal only. A session file is created in `data/` so you aren't asked again. Never share it.

### 12.3 Start the signal lane
Keep the reader running. In a second terminal run `python3 scripts/demo_run.py`. It follows the signal log and passes each trade through the agents.

### 12.4 Check it's listening
The reader prints `Watching channel 1: <name>` and then `Listening`. Each post appears as `MSG [ch1]: ...`. Channels are numbered ch1, ch2 and so on, in the order you list them. The dashboard leaderboard shows results per channel so you can compare them over weeks.

---

## 13. How signals are read and traded

**Reading.** For every new (non-reply) post, the reader asks Claude whether it is a clear market trade. A trade needs a **direction, a stop loss and at least one take profit**. Every price Claude returns must literally appear in the post, otherwise the post is ignored. Pending (limit/stop) orders, results, brags, recaps, promotions, replies and chat are ignored. Posts more than 90 seconds old are ignored.

**Checks before a trade.** The signal lane then checks, in order: price, stop and target make sense; entry drift; spread; sizing on your demo equity; the Risk Engine; the AI reviewer. If any step says no, nothing is placed.

**Trading.** One demo position per signal. The target is the last take profit. When the first take profit is reached the stop moves to breakeven.

**Entry drift guard.** If price is already more than **0.5%** away from the signal's entry, the trade is skipped instead of chased.

**What the agent lane does not do:** it does not follow stop/target updates, "move to breakeven" or close posts from the channel, and a post without both a stop loss and a take profit is ignored. The executor's safety net still adds a stop and target to any unprotected position. To have updates and closes followed, use the live copier add-on (section 16), on demo first.

**Logging.** Every decision, including every rejection and its reason, is written to `data/demo_decisions.jsonl` and shown on the dashboard. Read it if a trade you expected didn't happen.

---

## 14. The Risk Engine and every safety layer

| Layer | Default | What it does |
| --- | --- | --- |
| Risk per trade | 0.5% own lane, 1.5% signal lane | Lot size is set so the loss at the stop equals this. |
| Daily loss limit | 3% | Halts new trades until the next UTC day. |
| Drawdown limit | 10% from peak | Halts until you reset it by hand. |
| Total open risk | 5% | Blocks new trades when too much is at risk at once. |
| Max open positions | 3 | |
| Max per currency | 2 | Stops stacking the same exposure. |
| Leverage cap | 10x | |
| Spread guard | 2x normal | Blocks when the spread is more than twice normal. |
| Entry drift | 0.5% | Skips a stale entry. |
| Mandatory stop loss and take profit | always | Every order has both. |
| AI reviewer | must answer | If the AI can't answer, the trade is rejected. |
| Live-account locks | closed | `TSYS_Exec` refuses a live account unless **both** locks are open: the three live lines in `.env` and `AllowLive=true` on the EA (section 15.2). The live copier add-on has its own `AllowLive`. |
| Safety net in the executor | 0.5% SL / 1.0% TP | Protects any unprotected position. |
| **Kill switch** | `python3 scripts/kill.py on` (`off` to release, no argument shows status) | Stops all new orders instantly. |

The Risk Engine has the final word. The AI cannot override it. Tighten the limits as you like; don't loosen them to chase profit.

---

## 15. Put the 12 agents on a live account

Everything up to here runs on a demo account with virtual money. When you trust what you have seen, the same 12 agents can trade a **live account**. You don't change any agent code and you don't install anything extra: you open **two safety locks**, point the agents at your live MT5 terminal and start them the same way as before. Both locks are **closed** until you open them yourself.

> **Real money is at risk.** Nothing here is a promise of profit. Start small, stay at your computer for the first sessions, and only use money you can afford to lose entirely. You are fully responsible for every trade on your accounts.

### 15.1 Before you go live
Tick every one of these first:
- You ran the agents on a **demo account for at least 4 to 8 weeks** and reviewed dozens of trades after spreads. One good week proves nothing.
- You have read section 14 and are happy with every Risk Engine limit. Tighten them if in doubt.
- You have a **separate live account**, funded only with money you can afford to lose entirely.
- You set a monthly spend limit in your Anthropic account (section 7.1).
- The computer and MT5 can stay on and online. If they are off, open trades rely only on their stop loss and take profit.

Demo results don't predict live results. On a live account fills can be slower, spreads wider, and commission and slippage apply.

### 15.2 The two locks
| Lock | Where | What to set |
| --- | --- | --- |
| **1. Software lock** | The **Agents account** button in the Command Centre (section 15.7), **or** the `.env` file in the folder the agents run from | Choose **Live** and type `LIVE`. Or, in `.env`: `TSYS_MODE=live`, `TSYS_LIVE_TRADING=true` and `TSYS_LIVE_CONFIRM=I-UNDERSTAND-REAL-MONEY`, all three typed exactly. |
| **2. MetaTrader lock** | The inputs of the `TSYS_Exec` add-on in your live MT5 terminal | `AllowLive` set to `true` |

Both must be open. If either is closed, the agents refuse the live account and tell you which lock is the problem. On a demo account the locks make no difference, so you can leave them closed there.

### 15.3 Step by step
1. **Use a separate MT5 terminal for the live account.** Install MetaTrader 5 a second time from your broker and log in to the live account there. Keep your demo terminal for testing.
2. **Install the add-ons in the live terminal** exactly as in section 10.2: copy `TSYS_Data`, `TSYS_Exec`, `TSYS_History` and `TSYS_M1` into its `MQL5/Experts`, compile each (F7, 0 errors), turn on **Algo Trading**, and drag `TSYS_Data` and `TSYS_Exec` onto separate charts. Use the `TSYS_Exec` from this package (version 1.40 or newer). Older versions refuse live accounts, and on a Mac they can close MT5.
3. **Open lock 2 in MT5.** In the `TSYS_Exec` inputs set `AllowLive` to `true`. While you are there, lower `MaxLots` (default 0.50), which caps any single order. The Experts tab (Cmd+T / Ctrl+T, then **Experts**) shows a message saying the add-on is running on a LIVE account. That is expected. It is written there, not shown as a pop-up.
4. **Give the live agents their own folder.** Unzip the package again into a new folder, for example `agent-floor-live`, and run the installer there (section 8.3). A separate folder keeps your demo agents' loss limits and peak equity apart from your live account's.
5. **Set up that folder's `.env`.** Set `TSYS_MT5_FILES_DIR` to the **live terminal's** `MQL5/Files` folder (section 10.4), add your `TSYS_ANTHROPIC_API_KEY`, and open lock 1 by adding these three lines (replace the existing `TSYS_MODE` and `TSYS_LIVE_TRADING` lines):
```
TSYS_MODE=live
TSYS_LIVE_TRADING=true
TSYS_LIVE_CONFIRM=I-UNDERSTAND-REAL-MONEY
```
6. **Lower the risk for the first month.** The defaults are 0.5% per trade on the own lane and 1.5% on the signal lane. Set both to 0.25% or less. In `scripts/demo_own.py` change the two `0.5` values (in `RiskLimits(max_risk_pct=...)` and `a.risk_pct = ...`). In `scripts/demo_run.py` change the two `1.5` values (in `RiskLimits(max_risk_pct=...)` and `risk_pct=...`).
7. **Start the agents** as in section 11. `./start.sh` (Windows: `.\start.ps1`) tells you straight away if they refuse to start and why. When they do start on a live account they print a boxed **LIVE ACCOUNT ... REAL MONEY** banner, and the dashboard tag changes from DEMO to **LIVE ACCOUNT**. If you don't see both, stop and re-check the locks.
8. **Stay with it for the first sessions.** Follow the first trades from order to close, on the dashboard and in the MT5 Trade tab, and check the lot size is what you expect.
9. **Review every week.** Compare with your demo results. If live drifts well away from demo, or you reach a loss limit you set beforehand, stop and go back to demo (section 15.4).

### 15.4 Switching live off
Any one of these stops new live trades straight away:
- **Kill switch:** `python3 scripts/kill.py on` (and `off` to release it).
- **Stop the agents:** press Ctrl+C in their window, or run `./stop.sh` (Windows: `.\stop.ps1`).
- **Close lock 2:** set `AllowLive` back to `false` on `TSYS_Exec`, or remove it from the chart.
- **Close lock 1:** blank out `TSYS_LIVE_CONFIRM` in `.env` and restart.

Open positions keep their stop loss and take profit. You can close any of them by hand in MT5 at any time.

### 15.5 What stays the same on live
A live trade goes through exactly the same chain as a demo trade: Sage's AI review (no answer means rejected), Pip's sizing, Sarge's Risk Engine limits, Gate's final check, then Bolt places it with a stop loss and take profit. The differences are that Pip sizes on your **live** balance, so lot sizes are real, and that the daily loss and drawdown limits are measured on your live account. Nothing is relaxed because it is real money, and nothing guarantees a profit either.

### 15.6 Running demo and live at the same time
Keep your demo setup running next to your live one, if you like:
- **Two folders, two terminals.** Your original `agent-floor` folder stays on the **demo** MT5 terminal with the locks closed. The `agent-floor-live` folder runs on the **live** terminal with the locks open. Each has its own `.env`, `data/` and MT5 terminal, so they never share files.
- **One terminal window each.** Start each one in its own window (section 6). Never run two copies of the same program in the same folder (section 18).
- **One dashboard at a time**, unless you change `PORT` in `scripts/dashboard.py` in one folder (for example to 8766). Then you can open both pages side by side.
- **Telegram:** each folder keeps its own Telegram session file.
- **The live copier add-on (section 16)** can run on your live account at the same time, in its own terminal window.

Watching the demo agents next to the live ones lets you compare them over time. A good demo result does not guarantee the same live result. If the agents say the account is locked, section 21 lists each message and its fix.

### 15.7 The easy way: the Agents account button (Demo / Live)
Instead of editing `.env` and keeping a second folder, you can move the agents between your demo and live accounts from the dashboard. Open the **AI Trading Command Centre** layout and use the **Agents account** panel at the top left.

**One-time setup**
1. Set up the live MT5 terminal as in section 15.3 steps 1 to 3: the add-ons installed and compiled, `TSYS_Data` and `TSYS_Exec` (version 1.40 or newer) on charts, Algo Trading on, and **`AllowLive` set to `true`** on `TSYS_Exec`. That is lock 2, and it can only be opened in MT5, never from the dashboard.
2. In your `.env`, add the live terminal's `MQL5/Files` folder (section 10.1 shows how to find it):
```
TSYS_LIVE_AGENTS_FILES_DIR=/full/path/to/the/LIVE/terminal/MQL5/Files
```
If you have the All-in-One and already set `TSYS_LIVE_FILES_DIR` for the Signal Copier's live terminal, the agents use that one and you can skip this line.
3. Lower the risk for the first month (section 15.3 step 6), then restart the dashboard.

**Going live**
1. Click **Live**. The dashboard checks that the live terminal is open, that it really is a live account, that `TSYS_Exec` 1.40 is running there and that `AllowLive` is on. If anything is missing it refuses and tells you exactly what.
2. Type `LIVE` and click **Go live**. The panel turns red (**LIVE · REAL MONEY**), and the agents that are running (own strategy, signal lane and the news agent) restart on the live account by themselves within a few seconds.

**Back to demo:** click **Demo**. No typing, and it takes effect straight away; the agents restart on your demo account.

**Open trades** keep their stop loss and take profit whichever way you switch. Trades opened on one account are managed on that account; check the live terminal's Trade tab after switching back to demo.

The button does not change the Signal Copier (section 16), which always trades the terminal in `TSYS_LIVE_FILES_DIR`, or the news agent's own limits (section 27.4). The Trading switch (section 16.6) still decides which parts may open new trades.

---

## 16. The live copier add-on (optional)

> **All-in-One only.** The Signal Copier is in the `live/` folder of the All-in-One download. If you bought **AI Agents**, your download has no `live/` folder and you can skip this section.

This is a separate, optional add-on in the `live/` folder. It copies the Telegram channels you choose straight to MT5, with its own safety rules. It is a **different route to a live account** from section 15: it does **not** go through the 12-agent chain, the AI reviewer or the Risk Engine. It is simpler and faster, so treat it with extra care. You can use it instead of the 12 agents on live, or alongside them (section 15.6).

**It trades real money only if you allow it.** The MT5 add-on `TG_Bridge` refuses to run on a live account unless you set the input `AllowLive` to `true` yourself.

### 16.1 When to use it
Only after you have run it on a **demo account for at least 4 to 8 weeks** and reviewed the results after spreads over dozens of trades. One good week proves nothing, and demo results don't predict live results. Only risk money you can afford to lose entirely. You are fully responsible for every trade.

### 16.2 What it does with each message
- **Opens a trade** within seconds of a clear signal: direction, symbol (gold and index names understood), entry or entry zone, stop loss and up to four take profits.
- **Fills gaps instead of skipping:** no stop loss gets one 0.5% from entry; no take profit gets one at 1.5 times the stop distance. Levels from the channel always take priority.
- **Follows updates:** moves the stop loss, moves take profits, moves to breakeven, but **only when the channel posts that instruction**. The copier never moves a stop loss on its own (no automatic breakeven, no trailing, nothing triggered by price or by a take profit being hit). A post that only says a take profit was hit changes nothing.
- **Closes** when the channel posts a clear close (such as "close now" or "exit all now"), including as a reply to the original post. It ignores chatter such as "we will close the week strong".
- **Guards:** entry-drift guard, stale-message guard (nothing is opened from an old message), duplicate guard across channels, a limit on open positions, a maximum-loss guard per signal, and checks that stop and target prices fit the instrument.
- **Optional AI reading:** with `TSYS_ANTHROPIC_API_KEY` set, it also reads oddly worded messages. Without it, it uses rules only.
- **On start-up** it does a dry run over each channel's recent messages and writes `live/history_check.txt` so you can see what it would have done. No trades are placed by this.
- Every action and every skip is written to `live/bridge_log.txt` with the reason.

### 16.3 Settings you control (MT5 add-on inputs)
| Input | Default | Meaning |
| --- | --- | --- |
| `RiskPct` | 0.5 | Percent of balance risked per signal |
| `MaxDriftPct` | 0.1 | Skip if price moved this percent from the stated entry |
| `MaxPositions` | 6 | Maximum open positions from this add-on |
| `AllowLive` | false | Must be true to run on a live account |
| `MaxLossPct` | 20 | Skip if even the smallest lot would risk more than this percent |
| `Suffix` | blank | Your broker's symbol suffix, for example `+` or `.r` |

Start with a low `RiskPct` (0.25 to 0.5) and a small `MaxPositions`.

### 16.4 Set it up, on demo first
1. **Use a separate MT5 terminal** for this add-on. Keep your demo terminal for the 12-agent system. In that terminal use **File > Open Data Folder**.
2. Copy `live/TG_Bridge.mq5` into its `MQL5/Experts`, open it in MetaEditor (F4) and compile (F7) until it says 0 errors. Turn on **Algo Trading**.
3. Drag **TG_Bridge** onto one chart. For a demo account leave `AllowLive` as `false`.
4. In `.env` set `TSYS_LIVE_FILES_DIR` to that terminal's `MQL5/Files` folder, and set `TSYS_TG_API_ID`, `TSYS_TG_API_HASH` and `TSYS_TG_CHANNELS` (section 12.1). Optional: `TSYS_ANTHROPIC_API_KEY`.
5. Run it (Windows: `python live\tg_copier.py`):
```
python3 live/tg_copier.py
```
The first run asks for your phone number and Telegram login code, in the terminal only.
6. The log should show `Watching channel 1: ...`, then `EA heartbeat: OK`, then `Listening`. A stale heartbeat means MT5 is closed or the add-on is not attached.
7. **Watch it on demo for weeks.** Keep MT5 and the computer on and online. Read `live/bridge_log.txt` for the reason behind every skip.

### 16.5 Going live (deliberate, manual)
1. Open and fund a live account with your MT5 broker. Use a separate account just for this, with money you can afford to lose.
2. Log a **second** MT5 terminal into the live account, compile and attach `TG_Bridge` there, and set `AllowLive` to `true` in the add-on's inputs.
3. Point `TSYS_LIVE_FILES_DIR` at that terminal's `MQL5/Files` folder and restart the copier.
4. Keep risk tiny for the first month (0.25% to 0.5% per trade, 1 to 2 positions). Never raise risk to recover losses.
5. Stay at your computer for the first sessions. To stop everything at once, stop the Python script **and** remove the add-on from the chart. Open positions keep their stop loss and take profit.
6. Review weekly. If live results drift well away from demo, or you hit a loss limit you set beforehand, stop and go back to demo.

This add-on has its own lock (`AllowLive` on `TG_Bridge`). It is separate from the two locks the 12 agents use (section 15.2), so opening one never opens the other.

### 16.6 The Trading switch: copier, agents or both
The All-in-One dashboard has a **Trading switch** panel in the AI Trading Command Centre layout (section 19). Choose:
- **Copier only:** the Signal Copier opens new trades; the agents don't.
- **Agents only:** the agents (including the news agent in section 27) open new trades; the copier doesn't.
- **Both:** both open new trades.

Switching a part off stops **new** trades only. Trades it already opened keep their stop loss and take profit and are still managed: the copier still follows the channel's updates and "close" posts, and the agents still move stops to breakeven and run the news agent's exits. Your choice is saved in `data/trading_mode.json` and works straight away, with no restart.

**Same account?** The copier and the agents tag their trades differently (each has its own magic number), so they never touch each other's trades. But if both are on and both buy the same market, you are risking money twice on one move. If both trade the same account, keep each one's risk small.

**Copier in another folder?** If you run the copier from a different folder, add `TSYS_TRADING_SWITCH=on` to the agents' `.env` and `TSYS_TRADING_MODE_FILE=` with the full path to the agents' `data/trading_mode.json` to the copier's `.env`, then restart both.

Always true: signals from Telegram channels are third-party and may be wrong. The computer must stay on and online. You are fully responsible for any live trading.

---

## 17. Train and tune your agents

The agents are not a black box. Every rule they follow sits in a plain text file in the folder you installed. You can **leave them exactly as they ship**, or **change them to suit the way you want to trade**. Both are fine.

- **Keep them as shipped.** The default setup is the one the owner runs and keeps testing, and new versions come from it (section 22). Plenty of people never change anything.
- **Train them your way.** Change what the agents look for, how they judge a trade, which markets they watch and how much they risk. Try every change on demo first.

**What "training" means here.** It means tuning the agents' rules, instructions and limits yourself. The agents do not teach themselves from your trades and nothing is learned in the background. You change something, you test it, and you decide whether to keep it.

### 17.1 What you can change
| Agent | What you can change | Where |
| --- | --- | --- |
| **Scout** (market scanner) | How many bars make a breakout (`breakout_lookback`, 20) and how big a bar must be to count as an unusual move (`move_atr`, 2.0 times ATR) | `tsys/agents/scanner.py` |
| **Chip** (technical analyst) | The trend, momentum and level rules, and the indicators behind them | `tsys/agents/technical.py`, `tsys/agents/indicators.py` |
| **Boom** (volume analyst) | How the activity behind a move is judged | `tsys/agents/volume.py` |
| **Maverick** (strategy) | Stop distance (`sl_atr`, 1.5 times ATR), reward-to-risk (`rr`, 2.0), the two timeframes (`entry_tf` M15, `bias_tf` H1), the RSI limits (75 and 25), or add rules of your own | `tsys/agents/strategy.py` |
| **Sage** (AI reviewer) | The written instructions the reviewer follows: what to challenge, what to approve, when to say no. Plain English. | Own-strategy lane: `CHIEF_SYSTEM` in `tsys/ai/agents.py`. Signal lane: `SYSTEM` in `tsys/exec/demo.py` |
| **Pip** (sizer) | Risk per trade | `scripts/demo_own.py` and `scripts/demo_run.py` (section 15.3, step 6) |
| **Sarge** (Risk Engine) | Every limit in section 14, and which markets are allowed (`allowed_symbols`) | `RiskLimits` in `tsys/risk/engine.py`, and the `RiskLimits(...)` line in each script |
| **Chatty** (channel listener) | Which Telegram channels to follow | `TSYS_TG_CHANNELS` in `.env` (section 12) |
| **Tick** (price feed) | Which markets are watched | The `Symbols` input of `TSYS_Data` (section 17.3) |

When you change Sage's instructions, keep them short and specific. The reviewer must still give reasons, and a missing or unusable answer still means the trade is rejected, whatever you write. The Risk Engine always has the final word.

### 17.2 The safe way to change anything
1. **Copy the file first** so you can undo. Mac: `cp tsys/agents/strategy.py tsys/agents/strategy.py.original`. Windows: `copy tsys\agents\strategy.py tsys\agents\strategy.py.original`.
2. **Change one thing at a time**, in any text editor. If you change five things, you won't know which one helped.
3. **Run the checks.** With the environment activated, install the test tool once (`pip install pytest`), then run `python3 -m pytest tests -q`. A test can fail simply because it checks the original numbers; read the message to see whether that is the reason or you have made a real mistake.
4. **Backtest it** (this tests the breakout strategy: Scout's breakout rule, Chip and Maverick). In MT5 run the `TSYS_History` script once; it saves about two years of price history. Then run `python3 scripts/backtest.py XAUUSD EURUSD` (or no names for every market). It replays that history through the real Chip and Maverick code, charges the spread, and splits the history 70/30 so you can see how the last 30% went, which the rules weren't built on. The breakout window (20 bars) is fixed in `tsys/backtest.py`, on the line starting `lookback =`; change it there too if you change Scout's. The backtest does not test the AI instructions, the signal lane or the Risk Engine, and it can't predict the future. If you keep adjusting until it looks good, you are fitting the past, not finding something that works.
5. **Run it on demo for weeks** and compare with how it behaved before (the dashboard and `data/demo_decisions.jsonl`).
6. **Only then think about live** (section 15). Never go live with a change you haven't watched on demo.

To undo a change, copy the `.original` file back over the edited one.

### 17.3 Add or change markets (crypto, indices, oil and more)
The agents work on the markets that `TSYS_Data` exports. To add or remove markets:
1. In MT5 open the `TSYS_Data` inputs (right-click its chart, **Expert Advisors > Properties > Inputs**) and edit `Symbols`, a comma-separated list. The default list already holds gold, silver, the major forex pairs, indices, oil, `BTCUSD` and `ETHUSD`.
2. Use your broker's exact symbol names as shown in MT5's Market Watch, plus the `Suffix` input if your broker adds one (such as `+` or `.r`). The market must exist at your broker and be tradeable on your account type.
3. Do the same in `TSYS_History` and `TSYS_M1` if you want history for backtests.
4. Click OK, wait a minute for the new files to appear in `MQL5/Files/tsys/`, then restart the agents so they read the new list.

Crypto, indices, oil and other markets work the same way as forex. The Risk Engine treats a pair such as `EURUSD` as two currencies, `BTCUSD` and `ETHUSD` as their own assets, and any other symbol as its own asset against USD. Contract sizes, trading hours, spreads and minimum lot sizes differ a lot between markets, and crypto trades at weekends, so **test every new market on demo before you use it live**.

To limit the agents to a short list, set `allowed_symbols` in the script's `RiskLimits(...)`, for example `RiskLimits(max_risk_pct=0.5, allowed_symbols=("XAUUSD", "EURUSD"))`. Empty means any market.

### 17.4 Updates and ideas
New versions are optional: we email you, and you choose to update or stay on the version you have (section 22). If you have an idea, or you built something that works well, email hello@aitradingagents.dev. We read every suggestion and take it on board.

---

## 18. Keeping it running day to day

**Morning checklist (2 minutes):**
1. Is MT5 open, with Algo Trading green, and both EAs on their charts?
2. Is the dashboard green? Is the date current?
3. Are the follower and own-strategy programs still running? (`ps aux | grep python` on Mac)
4. If you use the Telegram lane, is the reader still running and showing new `MSG` lines?
5. Check AI spend.

**Never run two copies of the same program.** Two readers using the same session cause a "database is locked" loop. If you see it, stop them (`pkill -f telegram_reader.py` on Mac), then start one clean copy.

**If MT5 freezes:** force-quit it, reopen, re-attach the EAs, then restart the Python programs.

**Bank holidays and weekends:** forex and gold are closed at weekends, so expect nothing.

### 18.1 Where to run it
| | Your own computer | Cloud Windows server (optional) |
| --- | --- | --- |
| Needs | A Mac (Terminal) or Windows PC that stays on, awake and online with MT5 open | A Windows server you rent from a hosting company, always on |
| While you are out | The computer must stay on and connected | You can close your own laptop. The programs keep reading channels, opening and closing trades and analysing the markets |
| Extra cost | None | A monthly fee set by the hosting company |
| Setup | Sections 8 to 12 | The same steps on the server (section 18.2) |

Both run the same software. Pick the one that suits how you live your day.

### 18.2 Running it on a cloud Windows server (optional)
A cloud Windows server (often called a **VPS**) is a Windows computer in a data centre that never switches off. You control it from your own computer over Remote Desktop. You rent the server yourself from a hosting company of your choice. We don't host it for you, and we haven't tested every provider, so treat this as a guide. **If you get stuck at any point during setup, email hello@aitradingagents.dev and we will help you.** Send the provider name, the Windows version and the exact message on screen (never your keys or passwords).

1. **Rent the server.** Choose Windows (Windows Server 2019 or 2022, or Windows 10/11). MT5 runs natively on Windows. We suggest at least 2 CPU cores and 4 GB of RAM, and 8 GB if you can. Many traders choose a data centre near their broker's trade server. Use a long, unique password for the server and never share it.
2. **Connect to it.** On Windows, open **Remote Desktop Connection**. On a Mac, install **Windows App** (formerly Microsoft Remote Desktop) from the App Store. Enter the server address and login your provider gave you. You will see a normal Windows desktop.
3. **Install MetaTrader 5 on the server.** Download it from your broker's website inside the server's browser, then log in to your **demo** account first.
4. **Install Python.** Download it from python.org inside the server and tick **"Add Python to PATH"**.
5. **Get the software onto the server.** Open your purchase email inside the server and download the zip from the link, then unzip it to `C:\agent-floor`. Alternatively copy the zip over the Remote Desktop connection.
6. **Follow the Windows steps.** From here it is identical to a Windows PC: section 8.3 (installer), 8.4 (settings), 10 (connect MT5 and the two EAs), 11 (run the agents), and 12 (Telegram channels). Run everything inside the server.
7. **Leave it running.** When you finish, close Remote Desktop using the window's **X (disconnect)**. Do **not** use Sign out, Shut down or Restart, because that stops the programs. Reconnect any time to check on them.
8. **After a restart.** If the server restarts (for example after a Windows update), the programs don't start by themselves. Reconnect, open MT5, attach the EAs if needed and run `.\start.ps1` again. Add this to your morning checklist (section 18).

**Keep the server safe.** It holds your Telegram login file and API keys, so use a strong password, keep Windows updated, and if your provider offers it, allow Remote Desktop only from your own IP address. Look at the dashboard (`http://localhost:8765`) from inside the server session. Don't open that port to the internet. Start on a **demo** account and only go live once you have followed section 15.

### 18.3 Watching and adjusting from your phone
The programs run on your computer or server, and your phone is a window onto the same trading account.
1. Install **MetaTrader 5** on your phone (iOS or Android).
2. Log in with the same broker, account number and server as the account the agents trade. Use the **investor password** to watch only (it can't place or change trades), or your normal trading password if you want to adjust trades from the phone.
3. Open the **Trade** tab. Every trade the agents or the copier place, demo or live, appears there within moments.
4. MT5 can send you notifications about trading activity. The options are in the app's settings, and the menu names differ slightly by phone and app version.
5. To change a trade by hand, tap it and choose **Modify** (stop loss and take profit) or **Close**.

**Who is in charge of each trade?** The copier manages only its own trades (magic number 26112026) and the agents manage only theirs: the agents' safety net skips copier trades. You can leave both to manage, or step in yourself. If you move a stop by hand, the live copier add-on may move it again when the channel posts its next update. If you want full manual control of a trade, close it, or stop the programs. The kill switch (`python3 scripts/kill.py on`) stops all new orders but does not close trades already open.

### 18.4 How fast is the copying?
Copying is automatic. When a clear signal appears in a channel, the system reads it and sends the order to MT5, with the stop loss and take profit already attached, typically within seconds. There is no human typing delay, which keeps your entry as close to the trader's entry as an automated system can. It can't remove spread, slippage or a fast market. The Signal Copier never opens a trade from a post older than 2 minutes, and its entry-drift guard skips a trade if price has already moved more than `MaxDriftPct` (0.1% by default) from the signal's entry. A faster entry doesn't make a channel's call profitable, and nothing here promises a profit.

---

## 19. Reading the dashboard and logs

### 19.1 Two dashboard layouts

The dashboard comes with two layouts. Both read exactly the same data from the same place, so you can switch any time and nothing about your agents changes.

| Layout | What it is |
| --- | --- |
| **Classic Agent Floor** | The original page: the two lanes of agents, the message flow, the leaderboard and the equity chart. This is the default. |
| **AI Trading Command Centre** | A trading-terminal style page: a live price chart, the agents and the five-agent news desk drawn around a shared-intelligence hub, a panel for every agent showing what it is doing right now, plus account, risk, signals, positions and recent trades. |

### 19.2 Switching layouts

1. Open the dashboard (`http://localhost:8765`).
2. Click **Layout** in the bottom-left corner.
3. Pick **AI Trading Command Centre** (or **Classic Agent Floor** to go back).

The page reloads in the layout you picked, and it opens in that layout every time from then on. Direct links also work: `http://localhost:8765/t/command` always opens the Command Centre and `http://localhost:8765/classic` always opens the Classic layout, whatever you saved.

### 19.3 What the Command Centre shows

- **Header:** server status, DEMO or LIVE account, whether the MT5 add-on (EA) is online, and how many agent messages have been seen.
- **Market:** candles for every instrument your `TSYS_Data` add-on exports (M15 or H1), the current price and spread, the 20-bar move, a 20-bar average line (orange) and the entry, stop loss and take profit of any open position on that instrument. The instrument and timeframe you pick are remembered.
- **Agent network:** the trading agents and the news desk around the shared message bus. A pulse travels along a line only when a real message passes between agents. Lit agents are working right now.
- **Agent intelligence:** one card per agent with its role, status, current task, latest update (with the time) and where its information comes from. Statuses: **WORKING** (active in the last 15 seconds), **COMPLETED** (finished its last task), **WAITING** (no work yet), **ERROR** (something it needs is offline, for example the EA), and **ARMED** for the Risk Engine, which is always on.
- **Account and risk:** balance, equity, open and today's profit or loss, open positions and lots, positions without a stop, blocked versus placed ideas, and AI spend this month.
- **Signals and decisions, open positions, recent trades, equity curve and message bus:** the same records the Classic layout uses.
- **Sample run:** press **Sample run** to watch a scripted example before anything is connected. A yellow **SAMPLE RUN · SIMULATED DATA · NOTHING IS TRADED** banner shows the whole time, the prices are marked **SIMULATED PRICES**, nothing is sent to MT5 and nothing is saved. After about 25 seconds your real data comes back.
- **AI Lens (visual only):** press **◈ AI Lens** above the chart to overlay a trend cloud (21 and 55 EMA), a neon ATR trailing line, BUY/SELL marks where at least three of five measures agree, and a panel with the bias score, regime, RSI and volatility. It is calculated from your MT5 bars inside the dashboard only. The agents never use it, and its marks are not predictions: in our 2-year test on 19 markets they were break-even to slightly negative after costs.
- **Panels:** press **Panels** to hide or show any panel. Your choice is remembered for this layout only.

Nothing on either layout is invented. If a panel shows dashes or "waiting", the matching part of the system isn't running yet (see section 21).

### 19.4 How your choice is saved

Your layout, hidden panels, instrument and timeframe are saved on your own computer in `data/dashboard_prefs.json`. Switching layouts never touches `.env`, your agents, your risk settings, your MT5 add-ons or your trades. Each install keeps its own choice, so a second copy (for example a live folder next to a demo folder, section 15.6) can use a different layout. To reset, close the dashboard, delete `data/dashboard_prefs.json` and start it again: it opens in the Classic layout.

### 19.5 Adding more layouts later

Layouts live in `dashboard/templates/`. Every `.html` file in that folder appears in the **Layout** menu automatically, named after its `<title>`. The file name (letters, numbers, `-` and `_`) is its address, for example `dashboard/templates/command.html` is `/t/command`. A layout gets its data from the same read-only addresses the built-in ones use: `/api/state` (account, positions, agent messages, decisions, trades, equity), `/api/market` (prices and which instruments have bars) and `/api/bars?symbol=XAUUSD&tf=M15` (candles). New layouts from us arrive with updates (section 22). `dashboard/index.html` is the Classic layout. Leave it in place.

### 19.6 Reading the Classic layout and the logs

- **Status dot:** green means running.
- **Tiles:** balance, open trades, wins and losses, AI spend this month.
- **Message flow:** shows each idea moving from agent to agent, including why a trade was blocked.
- **Leaderboard:** results per source (own strategy, each channel, each agent role).
- **Equity chart:** judge it over weeks, never days. One good day proves nothing.
- **Logs** live in `logs/`. Rejected trades and their reasons are in `data/demo_decisions.jsonl`; program output is in `logs/*.out`.

---

## 20. Costs

| Item | Typical cost |
| --- | --- |
| Software licence | See the pricing page |
| Anthropic API (AI reviewer) | A few pounds a month; you set the cap |
| Broker demo account | Free |
| Broker live account | Spreads and commissions apply on every trade |
| Telegram API | Free |
| Cloud Windows server (optional) | A monthly fee set by the hosting company |
| Paid signal channels | Whatever they charge |
| Computer power | Normal laptop electricity |

---

## 21. Troubleshooting

| Problem | Fix |
| --- | --- |
| "server not reachable" | `dashboard.py` isn't running. Start it. |
| Page loads but all dashes | Normal until agents have run and MT5 files exist. Use **Show sample run**. |
| "Stopping: TSYS_Exec is not running (account.txt is missing or old)" | Open MT5, attach `TSYS_Exec` to a chart, turn Algo Trading on, wait a minute, then restart the script. |
| "this is a LIVE account. To allow it set TSYS_MODE=live ..." | Lock 1 is closed or mistyped. Fix the three live lines in `.env` (section 15.2) and restart the agents. |
| "this is a LIVE account. Set AllowLive=true on the TSYS_Exec EA" | Lock 2 is closed. Set `AllowLive` to `true` in the `TSYS_Exec` inputs in your live MT5 (section 15.3, step 3). |
| Experts tab says "this is a LIVE account and AllowLive is false" | Same fix: set `AllowLive` to `true` on `TSYS_Exec`, or use a demo account. The message shows in the Experts tab (Cmd+T / Ctrl+T), not as a pop-up. |
| Dashboard says "EA locked (AllowLive off, no trades)" | Same fix: lock 2 (`AllowLive`) is closed. |
| EA compile errors | Copy the latest `.mq5` files and recompile. |
| EA won't trade | Algo Trading must be green. On a live account both locks must be open (section 15.2). Read the Experts tab. |
| No files in `MQL5/Files/tsys` | `TSYS_Data` isn't on a chart, or Algo Trading is off. |
| AI spend stays 0 | Key missing or wrong, or no credit. |
| Telegram code doesn't arrive | Wait ~10 minutes between tries; open Telegram on a phone; no VPN. |
| "database is locked" | Two copies of the reader are running. Stop all, start one. |
| `quotes are stale` in the log | `TSYS_Data` isn't running, MT5 is closed or Algo Trading is off. Fix MT5, then wait a minute. |
| "Set TSYS_MT5_FILES_DIR in .env" | Fill that line in (section 10.4). |
| `wine64` not found (Mac) | The command is `wine`. |
| "port already in use" | Another dashboard is open. Close it or change `PORT`. |
| No **Layout** button, or only one layout listed | You are on an older `scripts/dashboard.py`. Copy the new `scripts/dashboard.py` and the `dashboard/templates/` folder from the latest zip, then restart the dashboard. |
| Layout menu works but the page opens in the old layout | Hard-refresh the page (Mac: Cmd+Shift+R, Windows: Ctrl+F5). If it still happens, delete `data/dashboard_prefs.json` and restart the dashboard. |
| Command Centre chart says "Waiting for price data" | `TSYS_Data` isn't on a chart, Algo Trading is off, or no bar has closed yet. It writes candles when each 15-minute bar closes. |
| Command Centre: an agent shows **ERROR** | Read its card: it names what is missing, usually MT5 or the EA being offline. |
| A layout page is blank | Open `http://localhost:8765/classic` to get back to the Classic layout, then tell us which layout and browser. |
| Mac "can't be opened" | System Settings > Privacy & Security > Open Anyway. |
| A trade wasn't copied | Check `data/demo_decisions.jsonl` and the reader output: drift guard, stale post, risk block, stale quotes, or a post without direction, stop and target. |
| Python version error | You need 3.13 or newer. |

---

## 22. Updating, backing up and moving

- **Updates are optional.** When we release a new version we email the address you bought with and tell you what has changed. You choose: **update**, or **stay on the version you have**, which carries on working exactly as it is. The software never updates itself and never contacts us.
- **To update:** download the new zip from the email and copy it over your folder, **except** `.env`, `data/` and any files you have changed yourself (section 17). A new version replaces the originals, so keep a copy of your changed files first and re-apply your changes afterwards. Recompile the EAs.
- **Back up:** copy `.env`, `data/` and `logs/` somewhere safe (not shared), plus any agent files you have changed. `data/` also holds your saved dashboard layout.
- **New computer:** install per section 8, copy back `.env` and `data/`, re-attach the EAs. Telegram will need a fresh login.

---

## 23. Security checklist

- Leave `TSYS_MODE=paper` and `TSYS_LIVE_TRADING=false` as they are until you are ready for real money (section 15). Open the live locks only in the folder that runs on your live account, never in your demo folder.
- Never share `.env`, your API keys, your Telegram `api_hash` or the session file.
- Set a monthly spend limit in your Anthropic account.
- Don't run it on a computer others can access.
- Use a separate broker account and MT5 terminal for live.
- Keep MT5 and your computer updated.
- Never send us your keys. Support will never ask for them.

---

## 24. Glossary

- **EA (Expert Advisor):** a program that runs inside MT5.
- **Stop loss (SL):** the price where a losing trade closes automatically.
- **Take profit (TP):** the price where a winning trade closes automatically.
- **Lot:** the size of a trade.
- **Spread:** the gap between buy and sell price, a cost of every trade.
- **Drift:** how far price has moved since the signal.
- **Demo account:** practice account with virtual money.
- **API key:** a secret code that lets software use a service.
- **Kill switch:** the emergency stop for new orders.
- **Live account:** a real-money account. The agents need both safety locks open to trade one (section 15).
- **Safety locks:** the two switches (the live lines in `.env`, and `AllowLive` in MT5) that must both be open before the agents trade a live account.
- **Training (tuning):** changing the agents' rules, instructions and limits yourself and testing the result. They don't learn on their own (section 17).
- **Backtest:** replaying a strategy over past price history to see what it would have done. It doesn't predict the future.

---

## 25. FAQ

**Will it make me money?** No one can promise that. Demo and past results don't predict live results. Run it on demo and judge it yourself.
**Can it trade my live account?** Yes, once you open both safety locks yourself (section 15), after you have tested on demo. Both are closed by default. It is your money and your responsibility, and no profit is promised.
**Can I use MT4?** No. MT5 only.
**Can I use it without Telegram?** Yes. The own-strategy lane works alone.
**Can I run demo and live at the same time?** Yes. Run one folder on your demo terminal and a second folder on your live terminal, each in its own terminal window. See section 15.6.

**How many channels can I follow?** Several at once.
**Does it need to stay on?** Yes. If it's off, open trades rely only on their stops.
**Can it trade while I sleep?** Yes, if the computer stays on and online.
**What does it cost to run?** See section 20.
**Is my data sent to you?** No. See the privacy policy.

**Can I add other markets, such as crypto?** Yes. Edit the `Symbols` list in `TSYS_Data` (section 17.3). `BTCUSD` and `ETHUSD` are already in the default list if your broker offers them.
**Can I change how the agents think?** Yes, or leave them as they are. Training means tuning their rules, instructions and limits; they don't learn on their own. See section 17.
**Do I have to install updates?** No. We email you when there is a new version. Update when you want, or stay on the version you have (section 22).
**Can I suggest an idea?** Yes: hello@aitradingagents.dev. We read every suggestion and take it on board.

---

**Can it keep working while my computer is off?** Yes, if you run it on an always-on cloud Windows server (section 18.2). On your own laptop or PC it only works while that computer is on, awake and online.

**Can I watch and adjust trades from my phone?** Yes. Log in to the same account in the MT5 mobile app (section 18.3).

**Is the copying instant?** It is automatic, with no human delay, typically within seconds of the post (section 18.4). It can't beat spread, slippage or a fast market, and it doesn't promise profit.

## 26. Support and legal

- Support: hello@aitradingagents.dev (include your plan and any error text; never include keys).
- Ideas and requests: hello@aitradingagents.dev. We read every suggestion and take it on board.
- Terms: aitradingagents.dev/terms.html
- Privacy: aitradingagents.dev/privacy.html
- Refunds: aitradingagents.dev/refunds.html
- Risk warning: aitradingagents.dev/risk.html
- Licence: aitradingagents.dev/licence.html

---

## 27. The Autonomous Market Intelligence agent (news trading)

An extra, optional agent that reads breaking financial news on Telegram around the clock, works out which markets it can move, consults the rest of the team, and places and manages its own trades. It starts on **demo**, keeps its own permanent record, and learns from what prices actually did after each headline. It is **off until you switch it on**.

### 27.1 What it does, step by step

For every new post in the channels you choose (default: the public channel **@daytradingIG**):

1. **Market Intelligence** reads it: is it market-moving, confirmed, credible, already old news, and which instruments could move (gold, silver, forex majors, US30, NAS100, SPX500, GER40, UK100, oil, Bitcoin, Ethereum).
2. **Technical Analysis** checks price action and indicators on each instrument.
3. **Forex Research** (forex, gold, silver, oil) or **Crypto Research** gives its desk view.
4. **Fundamental Analysis** judges the economic implications, whether it's already priced in, and what could conflict.
5. **Chief Trading** gives a sceptical second opinion.
6. **Market Intelligence makes the final decision itself**: buy, sell, wait for price to confirm, or no trade. It can overrule any desk.
7. **Position Sizer** works out the lot size from your fixed risk %.
8. **Risk Management** (the same central Risk Engine as every other agent, plus the news protections in 27.4) has the final say. It is never bypassed.
9. The order goes to MT5 with a stop loss and take profit, labelled `tsys news-…`.

Afterwards it **manages its own positions**: stop to breakeven at +1R, locks in +1R at +2R, closes at its time limit, and closes early if newer news turns against the trade. It never widens a stop.

It ignores: jokes, greetings, gossip, recaps, posts about single stocks it can't trade, rumours, low-credibility posts, posts older than 15 minutes, and posts that only report a move that already happened. A follow-up on a story it already traded is never traded again.

### 27.2 Switch it on (demo)

1. **Update the MT5 add-on to TSYS_Exec 1.40.** Copy the new `mt5/TSYS_Exec.mq5` into MT5 (section 10.2), open it in MetaEditor, press **Compile**, then re-attach it to its chart. 1.40 adds "modify" and "close" orders for the system's own positions; placing trades works exactly as before. Without 1.40 the agent still trades, but can't manage positions or use `--close-all`.
2. Add to `.env`:
   ```
   TSYS_NEWS_ENABLED=true
   TSYS_NEWS_CHANNELS=daytradingIG
   ```
   More channels: comma separated, e.g. `daytradingIG,another_public_channel`. They must be **public** channels (it reads their public web page, so no Telegram login is needed).
3. Check it: `python3 scripts/news_agent.py --check` (feed, AI key, MT5, add-on version).
4. Start everything with `./start.sh` (it starts this agent too when `TSYS_NEWS_ENABLED=true`), or just this agent: `python3 scripts/news_agent.py`.

It runs 24/7 while your computer is on and awake. On the first start it treats posts already in the channel as history and waits for new ones.

### 27.3 Modes

| Mode | How | What happens |
| --- | --- | --- |
| **Demo Autonomous** (default) | `TSYS_NEWS_MODE=demo` | Trades the demo account on its own. Refuses any live account. |
| **Live Autonomous** | Section 27.6 | Trades a live account on its own, inside the limits below. |

There is no "ask me first" mode: the agent is built to decide and trade by itself, inside fixed limits.

### 27.4 Limits and protections (fixed while it runs)

The agent can never change these. Learning can only make it **more** careful, never less.

| Setting (`.env`) | Default | Meaning |
| --- | --- | --- |
| `TSYS_NEWS_RISK_PCT` | 0.5 | % of equity risked per trade |
| `TSYS_NEWS_MAX_TRADES_PER_DAY` | 3 | news trades per UTC day |
| `TSYS_NEWS_MAX_OPEN` | 2 | news positions open at once |
| `TSYS_NEWS_MAX_PER_INSTRUMENT` | 1 | news positions per instrument |
| `TSYS_NEWS_INSTRUMENT_COOLDOWN_MIN` | 60 | minutes between news trades on the same instrument |
| `TSYS_NEWS_DAILY_LOSS_PCT` | 2.0 | news losses today at this % of equity: suspended until the next UTC day |
| `TSYS_NEWS_MAX_DRAWDOWN_PCT` | 6.0 | total news losses at this % of equity: suspended until you reset it |
| `TSYS_NEWS_MAX_SPREAD_MULT` | 2.0 | spread above this × normal: blocked |
| `TSYS_NEWS_MIN_RR` / `TSYS_NEWS_MAX_RR` | 1.5 / 3.0 | reward:risk range it may choose |
| `TSYS_NEWS_MIN_SL_ATR` / `TSYS_NEWS_MAX_SL_ATR` | 1.0 / 3.0 | stop distance range, in ATR |
| `TSYS_NEWS_MAX_HOLD_HOURS` | 8 | longest it keeps a trade |
| `TSYS_NEWS_MIN_CONFIDENCE` | 0.6 | minimum confidence to trade |
| `TSYS_NEWS_AI_CAP_USD` | 5.0 | monthly AI budget for this agent (separate from the others) |

On top of these the **central Risk Engine** applies every rule from section 14 (stop loss required, total open risk, leverage, positions sharing a currency, the account-wide position cap, spread). It counts every open position on the account, so news trades and the other agents share the same limits. Every order carries a unique ID, so it can't be placed twice.

**Emergency stops**

| Command | Effect |
| --- | --- |
| `python3 scripts/news_agent.py --stop` | No new news trades. Open trades keep their stops. |
| `python3 scripts/news_agent.py --close-all` | Stop, **and** close every open news-agent position (needs TSYS_Exec 1.40). |
| `python3 scripts/news_agent.py --resume` | Clear the stop. |
| `python3 scripts/kill.py on` | Stops **every** agent (section 14). |
| `python3 scripts/news_agent.py --reset-drawdown` | After the total-drawdown suspension, once you've reviewed why. |

### 27.5 Watching it

- **Dashboard:** choose **AI Trading Command Centre** (section 19) and open the **Autonomous Market Intelligence** panel. It shows:
  - whether it's online, its mode and the feed status;
  - the latest news it analysed, market sentiment, what it's monitoring and its latest decision;
  - open positions, P/L, total trades, win rate, profit factor and average R:R;
  - learning progress and results by news category;
  - a live console of every step it takes.

  The five news agents also appear in the agent network and the agent cards. Everything shown is a real event from the agent; nothing is simulated.
- **Terminal:** `python3 scripts/news_agent.py --status`
- **Files** in `data/`:
  - `news_events.jsonl`: the console;
  - `news_decisions.jsonl`: every decision and why;
  - `news_trades.jsonl`: the permanent trade record;
  - `news_performance.json`: the record by instrument, news category and market condition;
  - `news_predictions.jsonl` and the `news_lessons/` folder: learning.

### 27.6 Going live (deliberate, two steps)

Only after weeks of demo results you're happy with (27.5), and after reading section 15:

1. Open every live lock from section 15.2 (`TSYS_MODE=live`, `TSYS_LIVE_TRADING=true`, `TSYS_LIVE_CONFIRM=I-UNDERSTAND-REAL-MONEY`, and `AllowLive=true` on the live terminal's TSYS_Exec).
2. Then activate this agent specifically:
   ```
   TSYS_NEWS_MODE=live
   TSYS_NEWS_LIVE_CONFIRM=I-ACTIVATE-NEWS-AGENT-LIVE
   TSYS_NEWS_MT5_FILES_DIR=/path/to/the LIVE terminal's MQL5/Files
   ```
3. Restart it. It prints a **LIVE AUTONOMOUS · REAL MONEY** banner and the dashboard shows **LIVE AUTONOMOUS**. If either is missing, a lock is still closed and it won't trade the live account.

To switch live off: set `TSYS_NEWS_MODE=demo` (or use `--stop`) and restart. Consider a lower `TSYS_NEWS_RISK_PCT` for live.

### 27.7 How it learns (evidence, not guesswork)

- Every instrument it flags becomes a **prediction**, traded or not. At **15 minutes, 1 hour, 4 hours and 24 hours** it records what the price actually did, in % and in ATR.
- Every 6 hours, if the evidence changed, it writes a **new numbered lessons file** (`data/news_lessons/v0001.json`, `v0002.json` and so on). Old versions are never edited, so you can always see what it knew and when.
- The lessons are shown to the agent when it reads new posts, and they can only make it more careful. A news category with 15 or more measured results and a poor hit rate needs more confidence before it trades, or is skipped entirely until the record improves.
- It **never** changes its own code, its risk limits or its permissions.

### 27.8 Costs and troubleshooting

AI: each post gets one quick read (a fraction of a cent). Only market-moving posts get the full desk review (a few cents each). The default cap is $5 a month. When it's reached, the agent stops reading new posts until the next month; your other agents have separate budgets.

| Problem | Fix |
| --- | --- |
| Panel says NOT STARTED or OFFLINE | Set `TSYS_NEWS_ENABLED=true` in `.env`, then run `./start.sh`. Or run `python3 scripts/news_agent.py` and read its output. |
| FEED DOWN | No internet, or the channel isn't public. `--check` shows the exact error. |
| "needs TSYS_Exec 1.40" | Do step 1 of 27.2. |
| It never trades | Normal for most posts. The console says why for each one. Check `--status` for a stop or suspension, and that the AI budget isn't used up. |
| "LIVE account but the news agent is in demo mode" | It's connected to a live terminal while in demo mode. Point `TSYS_NEWS_MT5_FILES_DIR` at the demo terminal, or follow 27.6. |
