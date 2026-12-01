"""The four AI agents. Each one reads and judges; none of them sizes a trade or sends an order.

Rules for all of them:
  - they only see data passed in (never asked to recall prices from memory),
  - any price they return must appear in the input, or the answer is thrown away,
  - no answer / bad answer / over budget = None, which callers treat as "no".
"""
import json
import re
from typing import Literal

from pydantic import BaseModel, Field

from .llm import LLM


def numbers_in(text: str) -> set[float]:
    return {float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)}


# ---------- 1. Signal reader (Haiku) ----------
class SignalRead(BaseModel):
    action: Literal["open", "close", "close_all", "move_sl", "move_tp", "breakeven", "partial", "ignore"]
    direction: Literal["BUY", "SELL"] | None = None
    symbol: str | None = None
    sl: float | None = None
    tps: list[float] = Field(default_factory=list)
    entry: float | None = None
    value: float | None = None


SIGNAL_SYSTEM = """You turn one message from a forex/gold trading-signal Telegram channel into one action.
open = a new market trade with direction, a stop-loss price and at least one take-profit price.
Pending orders (buy/sell limit or stop), results/brags ("TP1 hit", "+80 pips"), promotions and chat = ignore.
"move SL to entry / BE / risk free" = breakeven. Closing part of a trade = partial. Never invent numbers."""


class SignalReader:
    def __init__(self, llm: LLM):
        self.llm = llm

    async def read(self, text: str, is_reply: bool) -> SignalRead | None:
        r = await self.llm.ask_json("haiku", SIGNAL_SYSTEM,
                                    f"This message is {'a reply to an earlier signal' if is_reply else 'a new post'}.\n\n{text}",
                                    SignalRead, 300)
        if r is None:
            return None
        allowed = numbers_in(text)
        used = [x for x in [r.sl, r.entry, r.value, *r.tps] if x is not None]
        if any(x not in allowed for x in used):
            return None                         # a number that isn't in the message = invented = rejected
        if r.action == "open" and (r.direction is None or r.sl is None or not r.tps):
            return None
        return r


# ---------- 2. News researcher (Sonnet) ----------
class NewsView(BaseModel):
    impact: Literal["low", "medium", "high"]
    bias: Literal["bullish", "bearish", "neutral"]
    veto: bool = Field(description="true if this trade should not be taken because of the news")
    reasons: list[str]


NEWS_SYSTEM = """You are a markets news analyst. Judge only from the headlines and calendar items given.
If nothing given is relevant, say impact low, bias neutral, no veto. Veto a trade when high-impact news for its
market is due within 30 minutes, or when the given news clearly argues against its direction."""


class NewsResearcher:
    def __init__(self, llm: LLM):
        self.llm = llm

    async def assess(self, symbol: str, direction: str, headlines: list[dict]) -> NewsView | None:
        if not headlines:
            return NewsView(impact="low", bias="neutral", veto=False, reasons=["no news items supplied"])
        user = f"Trade idea: {direction} {symbol}.\nNews and calendar items:\n{json.dumps(headlines, indent=1)}"
        return await self.llm.ask_json("sonnet", NEWS_SYSTEM, user, NewsView, 500)


# ---------- 3. Chief reviewer (Sonnet) ----------
class ChiefVerdict(BaseModel):
    decision: Literal["approve", "reject"]
    reasons: list[str]
    concerns: list[str] = Field(default_factory=list)


CHIEF_SYSTEM = """You are the chief reviewer in a trading team. You receive one trade proposal with its evidence
(technical analysis, volume, news, the strategy's own reasons). Challenge it like a sceptical senior trader:
does the evidence support the direction, is the stop sensible, is anything contradicting it?
Approve only if the evidence supports it. You cannot change entry, stop or target. When unsure, reject."""


class ChiefReviewer:
    def __init__(self, llm: LLM):
        self.llm = llm

    async def review(self, proposal: dict, evidence: dict) -> ChiefVerdict | None:
        user = f"Proposal:\n{json.dumps(proposal, indent=1)}\n\nEvidence:\n{json.dumps(evidence, indent=1, default=str)}"
        return await self.llm.ask_json("sonnet", CHIEF_SYSTEM, user, ChiefVerdict, 600)


# ---------- 4. Weekly review (Sonnet, once a week) ----------
class WeeklyReport(BaseModel):
    summary: str
    weaknesses: list[str]
    suggestions: list[str]


WEEKLY_SYSTEM = """You review one week of an automated trading system's decisions and results, given as statistics
and examples. Find weaknesses (agents that were wrong, rules that cost money, repeated rejections) and suggest
concrete, testable changes. Use only the numbers given."""


class WeeklyReviewer:
    def __init__(self, llm: LLM):
        self.llm = llm

    async def review(self, stats: dict) -> WeeklyReport | None:
        return await self.llm.ask_json("sonnet", WEEKLY_SYSTEM, json.dumps(stats, indent=1, default=str),
                                       WeeklyReport, 1200)
