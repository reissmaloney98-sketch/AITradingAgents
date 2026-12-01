"""Builds the per-package buyer manuals from the master manual.

    python3 docs/build_manuals.py

Master:  docs/AGENT_FLOOR_MANUAL.md        -> All-in-One manual (shipped as is)
Output:  docs/AI_AGENTS_MANUAL.md          -> AI Agents package (no Signal Copier content)
The Signal Copier package has its own hand-written manual: docs/SIGNAL_COPIER_MANUAL.md

Edit the master, then run this. It stops with an error if a sentence it rewrites has changed,
so the AI Agents manual can never silently keep copier text.
"""
import re
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parent
MASTER = DOCS / "AGENT_FLOOR_MANUAL.md"
OUT = DOCS / "AI_AGENTS_MANUAL.md"

PACKAGE_NOTE_RE = re.compile(r"\*\*(?:Which package do you have\?|Your package: All-in-One\.)\*\*.*?(?=\n\| Part \|)", re.S)

ALL_IN_ONE_NOTE = """**Your package: All-in-One.** This manual covers everything in your download: the AI agents, the dashboards, the Market Intelligence news agent, and the Signal Copier in the `live/` folder (section 16).

"""

AGENTS_NOTE = """**Your package: AI Agents.** This manual covers everything in your download: the 12 agents, the dashboards, the Telegram signal follower (section 12) and the Market Intelligence news agent (section 27). The Telegram Signal Copier is a separate product and is not in this package. To add it later, email hello@aitradingagents.dev and pay only the difference to the All-in-One.

"""

SECTION16_STUB = """## 16. Signal Copier (not in this package)

The Signal Copier copies Telegram channel signals straight into MT5 and follows the channel's updates and closes. It comes with the **All-in-One** package and is also sold on its own. It is not part of AI Agents, so there is nothing to set up here. The agents' own Telegram signal follower (section 12) is included and works without it.

To add the Signal Copier, email hello@aitradingagents.dev from the address you bought with, and you pay only the difference to the All-in-One.

---

"""

# (old, new) pairs applied to the AI Agents manual. Every `old` must be present.
AGENTS_REPLACE = [
    ("# AI Trading Agents: Complete Setup & User Manual (v1.0)",
     "# AI Trading Agents: AI Agents Setup & User Manual (v1.0)"),
    ("| **Signal Copier (All-in-One only)** | `live/tg_copier.py` and `live/TG_Bridge.mq5` copy channel signals straight to MT5, follow the channel's updates and closes, and can run on a live account when you allow it. It runs alongside the 12-agent system, so you can have the agents on a demo account and the copier on your live account at the same time. See section 16. |" + "\n", ""),
    (" A separate, optional **live copier add-on** (section 16) can also copy channel signals to a live account.", ""),
    ("; the optional live copier add-on (section 16) has its own lock.", "."),
    ("16. The live copier add-on (optional)", "16. Signal Copier (not in this package)"),
    (" The **live copier add-on** (section 16) also follows the channel's updates and close calls.", ""),
    ("TSYS_LIVE_FILES_DIR=     # only for the live copier add-on (section 16): the live terminal's MQL5/Files\n", ""),
    (" To have updates and closes followed, use the live copier add-on (section 16), on demo first.", ""),
    (" The live copier add-on has its own `AllowLive`.", ""),
    ("- **The live copier add-on (section 16)** can run on your live account at the same time, in its own terminal window.\n", ""),
    ("Every trade the agents or the copier place, demo or live,", "Every trade the agents place, demo or live,"),
    ("You can leave the agents and the copier to manage it, or step in yourself. If you move a stop by hand, the live copier add-on may move it again when the channel posts its next update. If you want",
     "You can leave the agents to manage it, or step in yourself. If you want"),
    ("\nIf you have the All-in-One and already set `TSYS_LIVE_FILES_DIR` for the Signal Copier's live terminal, the agents use that one and you can skip this line.", ""),
    ("The button does not change the Signal Copier (section 16), which always trades the terminal in `TSYS_LIVE_FILES_DIR`, or the news agent's own limits (section 27.4). The Trading switch (section 16.6) still decides which parts may open new trades.",
     "The button does not change the news agent's own limits (section 27.4)."),
    ("### 18.4 How fast is the copying?", "### 18.4 How fast are channel signals traded?"),
    ("Copying is automatic. When a clear signal appears in a channel, the system reads it and sends the order to MT5",
     "When a clear signal appears in a channel you follow (section 12), the agents read it, check it and send the order to MT5"),
    ("The Signal Copier never opens a trade from a post older than 2 minutes, and its entry-drift guard skips a trade if price has already moved more than `MaxDriftPct` (0.1% by default) from the signal's entry.",
     "Posts more than 90 seconds old are ignored, and the entry-drift guard skips a trade if price is already more than 0.5% from the signal's entry (section 13)."),
]

FORBIDDEN = ["live/", "TG_Bridge", "tg_copier", "TSYS_LIVE_FILES_DIR", "live copier", "copier add-on"]


def fail(msg: str) -> None:
    sys.exit(f"build_manuals: {msg}")


def main() -> None:
    master = MASTER.read_text(encoding="utf-8")
    if not PACKAGE_NOTE_RE.search(master):
        fail("package note ('Which package do you have?' or 'Your package:') not found in section 1")

    # AI Agents manual
    a = PACKAGE_NOTE_RE.sub(AGENTS_NOTE, master, count=1)
    for old, new in AGENTS_REPLACE:
        if old not in a:
            fail(f"text to rewrite not found, update AGENTS_REPLACE: {old[:70]!r}")
        a = a.replace(old, new)
    start = a.index("## 16. ")
    end = a.index("## 17. ")
    a = a[:start] + SECTION16_STUB + a[end:]
    leftovers = [w for w in FORBIDDEN if w in a.replace(SECTION16_STUB, "")]
    if leftovers:
        fail(f"copier text left in the AI Agents manual: {leftovers} (add a rewrite to AGENTS_REPLACE)")
    OUT.write_text(a, encoding="utf-8")

    # All-in-One manual = master with its own package note
    MASTER.write_text(PACKAGE_NOTE_RE.sub(ALL_IN_ONE_NOTE, master, count=1), encoding="utf-8")
    print(f"OK  {MASTER.name} (All-in-One)  and  {OUT.name} (AI Agents)")


if __name__ == "__main__":
    main()
