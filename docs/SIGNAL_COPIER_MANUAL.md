# AI Trading Agents: Signal Copier Manual (v1.0)

Everything you need to install, connect, run and safely operate the Signal Copier. It reads the Telegram channels you choose and copies their trade signals into MetaTrader 5 (MT5), on Mac or Windows. It starts on a **demo account**. It trades a live account only if you switch that on yourself.

> **Read first.** This is software, not financial advice, and not a guaranteed-profit system. No profit is promised or implied. Signals from Telegram channels are third-party and may be wrong. Leveraged products (forex, gold, indices, crypto) carry a high risk of loss, and you can lose more than you expect. Run it on a demo account for weeks before you consider a live account, and only ever risk money you can afford to lose. You are fully responsible for every trade.

---

## Contents

1. What you get
2. How it works
3. Before you start: what you need
4. Get your Telegram API ID and API hash
5. Find your channel IDs
6. Install, step by step
7. Put the TG_Bridge add-on into MT5 (demo first)
8. Fill in your settings and start it
9. What it does with each message
10. Settings you control (MT5 add-on inputs)
11. Keeping it running day to day
12. Going live (deliberate, manual)
13. Troubleshooting
14. Security checklist
15. Upgrading to the All-in-One
16. Support and legal

---

## 1. What you get

| Part | What it does |
| --- | --- |
| `live/tg_copier.py` | Reads the Telegram channels you choose, on your own computer, and turns each clear signal into an order command. |
| `live/TG_Bridge.mq5` | A small MT5 add-on (Expert Advisor) that places, updates and closes the trades, with its own safety checks. |
| `install.sh` / `install.ps1` | One-command installer for Mac and Windows. |
| `start` and `stop` scripts | Start and stop the copier. |
| This manual | Mac and Windows, from scratch. |

Your Telegram login, your API details and your broker login stay on your computer. We never receive them.

## 2. How it works

1. A channel you follow posts a signal, for example `XAUUSD BUY 2350, SL 2340, TP 2360 / 2370`.
2. `tg_copier.py` reads it within seconds, works out direction, symbol, entry, stop loss and take profits, and checks it against its guards (section 9).
3. It writes a small command file into MT5's `MQL5/Files` folder.
4. `TG_Bridge` in MT5 picks it up, sizes the trade from your `RiskPct`, and places it with the stop loss and take profit already attached.
5. When the channel later posts "move SL to entry", "close now" and so on, the copier follows that too.

Every action and every skipped signal is written to `live/bridge_log.txt` with the reason.

## 3. Before you start: what you need

- A Mac or a Windows PC (or a cloud Windows server, section 11) that can stay on while you want signals copied.
- **Python 3.10 or newer** (free, from python.org).
- **MetaTrader 5** from a broker that offers it, with a **demo account** to start.
- A **Telegram account** that has already joined the channels you want to copy. Only copy channels you are allowed to read, and check each channel's terms.
- Optional: an **Anthropic API key** so the copier can also read oddly worded signals. Without it, it uses rules only, which work well for normal signal formats.

**Using the terminal.** The terminal is a window where you type instructions. Copy each command exactly, press **Enter**, and wait for it to finish.
- **Mac:** press **Cmd + Space**, type `Terminal`, press Enter. Paste with **Cmd + V**. Stop a running program with **Ctrl + C**.
- **Windows 10/11:** press the **Windows key**, type `PowerShell`, press Enter. Paste with **Ctrl + V** or right-click. If Windows blocks a script, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` and answer `Y`.

## 4. Get your Telegram API ID and API hash

1. Go to **my.telegram.org** and log in with your phone number. Telegram sends a code **inside the Telegram app**.
2. Click **API development tools**.
3. Fill in App title (for example `signalcopier`) and short name. Platform: Desktop. Click **Create application**.
4. You'll see **api_id** (a number) and **api_hash** (a long string). Keep this page open for section 8.
5. Treat the **api_hash like a password**. Never post it or send it to anyone, including us.
6. If the page shows an error, try again in a few minutes, from another browser, with any VPN turned off.

## 5. Find your channel IDs

The copier needs each channel's numeric ID, not its name.
1. Join the channel in Telegram first.
2. Open **web.telegram.org** in a browser, log in, and click the channel.
3. Look at the address bar. It ends in `#-1234567890` or `#1234567890`. Take the digits.
4. Put `-100` in front of the digits, for example `-1001234567890`. That is the channel ID.
5. You can copy up to 9 channels. Separate the IDs with commas.

When the copier starts, it prints `Watching channel 1: <channel name>` for each one, so you can check you have the right channels.

## 6. Install, step by step

1. **Unzip** the download from your purchase email into your home folder. You'll have a folder called `signal-copier`.
2. **Install Python 3.10 or newer** from **python.org**. On Windows, tick **"Add Python to PATH"** on the first screen of the installer.
3. **Run the installer.**

Mac:
```
cd ~/signal-copier
bash install.sh
```
Windows (PowerShell):
```
cd $HOME\signal-copier
powershell -ExecutionPolicy Bypass -File install.ps1
```
It creates a private Python environment in the folder, installs what the copier needs, and creates your settings file `.env`. It ends with `Installed. Next:`.

## 7. Put the TG_Bridge add-on into MT5 (demo first)

1. Open MT5 and log in to your **demo** account (**File > Open an Account**, pick the broker's demo server).
2. In MT5 click **File > Open Data Folder**. A folder opens. Go into `MQL5`, then `Experts`.
3. Copy `live/TG_Bridge.mq5` from the `signal-copier` folder into that `Experts` folder.
4. Back in MT5, press **F4** to open MetaEditor. Find `TG_Bridge` under Experts, open it, and press **F7** to compile. It should say **0 errors**.

**Mac tips.** On a Mac, F4 and F7 usually need the **fn** key (fn+F4, fn+F7), or use the menus: **Tools > MetaQuotes Language Editor** and the **Compile** button on the toolbar. If you create the file with **File > New** in MetaEditor, check it landed in `MQL5/Experts` and not in `MQL5`; move it into `Experts` if needed, then right-click **Expert Advisors** in the MT5 Navigator and choose **Refresh**. If the editor's list does not show the file, use **File > Open** and type its full path.
5. In MT5, turn on **Algo Trading** in the toolbar (it turns green).
6. Open any chart (for example XAUUSD) and drag **TG_Bridge** from the Navigator onto it. In the window that appears, tick **Allow Algo Trading**. On a demo account leave `AllowLive` as `false`. Set `Suffix` if your broker adds one to symbol names (section 10).
7. While you are in the data folder, open `MQL5`, then `Files`, and copy the full path of that `Files` folder from the address bar. You need it in section 8.

**Mac users:** MT5 on Mac runs inside a compatibility layer, so the data folder is inside a hidden folder. **File > Open Data Folder** opens it for you in Finder. To copy the path, right-click the `Files` folder while holding **Option** and choose **Copy "Files" as Pathname**.

## 8. Fill in your settings and start it

1. Open `.env` in the `signal-copier` folder with a plain text editor (Mac: TextEdit, then **Format > Make Plain Text**; Windows: Notepad). On a Mac, files starting with a dot are hidden: press **Cmd + Shift + .** in Finder to show them.
2. Fill in:
```
TSYS_TG_API_ID=12345678
TSYS_TG_API_HASH=your api hash
TSYS_TG_CHANNELS=-1001234567890,-1009876543210
TSYS_LIVE_FILES_DIR=/full/path/to/MQL5/Files
```
Optional: `TSYS_ANTHROPIC_API_KEY=sk-ant-...` (create it at platform.claude.com and set a monthly spend limit there first). Save the file.
3. Start the copier:

Mac:
```
cd ~/signal-copier
./start.sh
```
Windows:
```
cd $HOME\signal-copier
.\start.ps1
```
4. **First run only:** it asks for your **phone number** (with country code, for example `+447700900123`) and the **login code** Telegram sends you. Type these **in the terminal only**. It saves a session file in `data/` so you aren't asked again. **Never share that file.** If the code doesn't arrive, wait about 10 minutes before trying again.
5. Check the output. You should see, in order:
   - `Watching channel 1: <name>` (one line per channel)
   - `EA heartbeat: OK` (MT5 and TG_Bridge are running)
   - a short history check (see below)
   - `Listening...`

**History check:** on every start it does a dry run over each channel's last 30 messages and writes `live/history_check.txt` showing what it would have done. **No trades are placed by this.** It's a quick way to confirm it understands your channels' format.

Leave the window open. To stop it, press **Ctrl + C**, or run `./stop.sh` (Windows: `.\stop.ps1`) from another window. Open positions keep their stop loss and take profit when it stops.

## 9. What it does with each message

- **Opens a trade** within seconds of a clear signal: direction, symbol (gold and index names understood), entry or entry zone, stop loss and up to four take profits.
- **Fills gaps instead of skipping:** a signal with no stop loss gets one 0.5% from entry; one with no take profit gets one at 1.5 times the stop distance. Levels from the channel always take priority.
- **Follows updates:** moves the stop loss, moves take profits, moves to breakeven, but **only when the channel posts that instruction**. The copier never moves a stop loss on its own (no automatic breakeven, no trailing, nothing triggered by price or by a take profit being hit). A post that only says a take profit was hit changes nothing.
- **Closes** when the channel posts a clear close (such as "close now" or "exit all now"), including as a reply to the original post. It ignores chatter such as "we will close the week strong".
- **Guards that skip a trade:**
  - **Stale message:** it never opens a trade from a post older than 2 minutes (for example, one delivered late after a reconnect), and ignores updates older than 15 minutes.
  - **Entry drift:** price has already moved more than `MaxDriftPct` from the signal's entry.
  - **Duplicate:** another channel opened the same trade in the last 30 minutes.
  - **Too many positions:** `MaxPositions` already open from the copier.
  - **Loss too big:** even the smallest lot would risk more than `MaxLossPct` of your balance.
  - **Wrong-instrument check:** stop and target prices that don't fit the instrument (for example a gold price on EURUSD).
- **Optional AI reading:** with `TSYS_ANTHROPIC_API_KEY` set, it also reads oddly worded messages. It costs pennies a month at normal channel volume.

**How fast?** Typically within seconds of the post, with the stop loss and take profit attached. It can't remove spread, slippage or a fast market, and a faster entry doesn't make a channel's call profitable.

## 10. Settings you control (MT5 add-on inputs)

Change these in MT5: right-click the chart, **Expert list**, select TG_Bridge, **Properties**, **Inputs**.

| Input | Default | Meaning |
| --- | --- | --- |
| `RiskPct` | 0.5 | Percent of balance risked per signal |
| `MaxDriftPct` | 0.1 | Skip if price moved this percent from the stated entry |
| `MaxPositions` | 6 | Maximum open positions from this add-on |
| `AllowLive` | false | Must be true to run on a live account |
| `MaxLossPct` | 20 | Skip if even the smallest lot would risk more than this percent |
| `Suffix` | blank | Your broker's symbol suffix, for example `+` or `.r` |

Start with a low `RiskPct` (0.25 to 0.5) and a small `MaxPositions`.

## 11. Keeping it running day to day

- **Keep the computer on and online, MT5 open with TG_Bridge attached, and the copier window open.** If any of these stops, signals are missed.
- **Mac:** to stop the Mac sleeping while it runs, start it with `caffeinate -i ./start.sh` instead of `./start.sh`.
- **Windows:** set Settings > System > Power > Sleep to *Never* while plugged in.
- **Morning check:** MT5 open, Algo Trading green, the copier window shows no errors, and `live/bridge_log.txt` explains every skip.
- **Cloud Windows server (optional):** you can rent a Windows server (a VPS) that never switches off, connect to it with Remote Desktop, and follow the Windows steps inside it. When you finish, close Remote Desktop with the window's **X (disconnect)**, not Sign out, so the programs keep running. Use a strong password: the server holds your Telegram session file.
- **On your phone:** install MT5 on your phone and log in to the same account to watch trades. If you move a stop by hand, the copier may move it again when the channel posts its next update. For full manual control of a trade, close it or stop the copier.

## 12. Going live (deliberate, manual)

Only after you have run it on a **demo account for at least 4 to 8 weeks** and reviewed the results after spreads over dozens of trades. One good week proves nothing, and demo results don't predict live results.

1. Open and fund a live account with your MT5 broker. Use a separate account just for this, with money you can afford to lose.
2. Log a **second** MT5 terminal into the live account (or switch this one), copy, compile and attach `TG_Bridge` there, and set `AllowLive` to `true` in its inputs. **TG_Bridge refuses to trade a live account unless you do this.**
3. Point `TSYS_LIVE_FILES_DIR` in `.env` at that terminal's `MQL5/Files` folder and restart the copier.
4. Keep risk tiny for the first month (0.25% to 0.5% per trade, 1 to 2 positions). Never raise risk to recover losses.
5. Stay at your computer for the first sessions. To stop everything at once, stop the copier **and** remove TG_Bridge from the chart. Open positions keep their stop loss and take profit.
6. Review weekly. If live results drift well away from demo, or you hit a loss limit you set beforehand, stop and go back to demo.

## 13. Troubleshooting

| Problem | Fix |
| --- | --- |
| "Fill TSYS_TG_API_ID, TSYS_TG_API_HASH, TSYS_TG_CHANNELS and TSYS_LIVE_FILES_DIR in .env first" | One of those lines in `.env` is empty. Fill it in (section 8) and save. |
| "Run bash install.sh first" | Run the installer (section 6). |
| `EA heartbeat: STALE` or `not seen` | MT5 is closed, TG_Bridge isn't on a chart, Algo Trading is off, or `TSYS_LIVE_FILES_DIR` points at the wrong folder. |
| Telegram code doesn't arrive | Wait about 10 minutes between tries, open Telegram on your phone, turn off any VPN. |
| "database is locked" | Two copies of the copier are running. Stop both (`stop` script), start one. |
| `Watching channel` shows the wrong channel, or an error | Check the IDs in `TSYS_TG_CHANNELS` (section 5) and that you have joined each channel. |
| A signal wasn't copied | Read `live/bridge_log.txt`: it gives the reason (stale post, drift, duplicate, max positions, loss too big, no clear direction). |
| MT5 **Experts** tab says "SKIP: symbol not found ... Check the Suffix input" | Your broker adds a suffix to symbol names. Set `Suffix` in TG_Bridge's inputs (section 10). |
| Experts tab message about a LIVE account and AllowLive | TG_Bridge is on a live account with `AllowLive=false`. Use a demo account, or follow section 12. |
| EA compile errors | Copy the latest `TG_Bridge.mq5` from your download and compile again. |
| Mac "can't be opened" | System Settings > Privacy & Security > Open Anyway. |
| Python version error | Install Python 3.10 or newer from python.org and run the installer again. |

## 14. Security checklist

- Never share your `.env` file, your Telegram api_hash or the session file in `data/`.
- We will never ask for your Telegram login code, broker password or API keys. Anyone who does is not us.
- Type your phone number and Telegram code only into the copier's own terminal window.
- If you think your session file has leaked, open Telegram > Settings > Devices and end that session, then delete the file in `data/` and log in again.
- Keep your computer or server updated and password-protected.

## 15. Upgrading to the All-in-One

The All-in-One adds the AI Agents: a 12-agent trading team, the Command Centre dashboard, the Market Intelligence news agent and a full manual. To upgrade, email hello@aitradingagents.dev from the address you bought with, and you pay only the difference.

## 16. Support and legal

- Support: hello@aitradingagents.dev. Include what you ran and the last lines of the terminal output or `live/bridge_log.txt`, with any keys removed.
- Your licence: one buyer, the current major version, with 12 months of updates. See aitradingagents.dev/licence.html and /terms.html.
- This is software, not financial advice. No profit is promised or implied. Past results, demo results and channel claims do not predict future results. You are responsible for every trade it places on your accounts.
