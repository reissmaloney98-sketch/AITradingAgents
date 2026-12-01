"""The AI side of the Market Intelligence team. Each agent reads and judges only what it is given; none of them
sizes a trade or sends an order. Any missing or invalid answer is None, which callers treat as "no trade"."""
import json
from typing import Literal

from pydantic import BaseModel, Field

from ..ai.llm import LLM
from .settings import UNIVERSE

Sym = Literal[tuple(UNIVERSE)]  # type: ignore[valid-type]
Category = Literal["interest_rates", "inflation", "employment", "gdp_growth", "central_bank", "geopolitics", "elections",
                   "government_policy", "tariffs_trade", "earnings_company", "crypto", "commodities", "market_move_report",
                   "sentiment", "other"]


class Impact(BaseModel):
    symbol: Sym
    direction: Literal["BUY", "SELL"]
    strength: int = Field(ge=1, le=3, description="1 weak, 2 clear, 3 strong expected effect")
    reason: str


class Triage(BaseModel):
    market_moving: bool
    category: Category
    confirmed: bool = Field(description="false for rumours, 'reportedly', unnamed sources, or opinions")
    credibility: float = Field(ge=0, le=1)
    reports_past_move: bool = Field(description="true if the post mainly reports a move that ALREADY happened")
    event_key: str = Field(description="short stable id for this story, e.g. 'us-tariffs-china-2026-11', so follow-up posts map to it")
    summary: str
    instruments: list[Impact] = Field(default_factory=list, max_length=4)


TRIAGE_SYSTEM = f"""You are the AUTONOMOUS MARKET INTELLIGENCE agent of a trading team. You read one post from a financial news
Telegram channel and decide whether it can move markets. Only consider these instruments: {", ".join(UNIVERSE)}.
Be strict: jokes, greetings, memes, celebrity gossip, "happy Friday", recaps of yesterday and posts about a single stock
we cannot trade are NOT market moving. A post that only reports a move that already happened ("S&P closes up 4%") is
reports_past_move=true; the opportunity is usually gone. Never invent facts that are not in the post."""


class InstrumentView(BaseModel):
    symbol: Sym
    agrees: bool = Field(description="does this desk agree the move is likely in the proposed direction?")
    confidence: float = Field(ge=0, le=1)
    notes: str


FX_SYSTEM = """You are the FOREX RESEARCH desk (forex pairs, gold, silver, oil). For one news item and the instruments the
intelligence agent flagged, judge each instrument from the given prices and indicator values: is the proposed direction
consistent with how this market usually reacts to this kind of news, given where price is now? Use only the data given."""

CRYPTO_SYSTEM = """You are the CRYPTO RESEARCH desk (Bitcoin, Ethereum). For one news item, judge each flagged crypto
instrument from the given prices and indicator values. Crypto reacts to liquidity, regulation, ETF flows and risk
sentiment. Use only the data given."""


class Fundamentals(BaseModel):
    verdict: Literal["supports", "neutral", "against"]
    priced_in: Literal["likely", "partly", "unlikely"]
    expectation_vs_actual: str
    volatility: Literal["low", "medium", "high"]
    conflicting: list[str] = Field(default_factory=list)
    upcoming_risk: str = Field(description="known scheduled events in the data given that could reverse the move, or 'none given'")
    notes: str


FUND_SYSTEM = """You are the FUNDAMENTAL ANALYSIS desk. For one news item and a proposed trade, assess the economic
implications: does it change rates, growth, inflation or risk appetite expectations? Is it already priced in (look at how
far price already moved since the post, given below)? Is it confirmed? What could conflict with it? Be sceptical: most
headlines don't produce a tradeable move. Use only the data given."""


class ChiefCall(BaseModel):
    decision: Literal["go", "wait", "no"]
    confidence: float = Field(ge=0, le=1)
    reasons: list[str]


CHIEF_SYSTEM = """You are the CHIEF TRADING agent. You see a news-driven trade idea with every desk's view, the technical
report, the measured history of similar news, and the risk limits. Give a sceptical senior-trader call: go (take it now),
wait (only if price confirms), or no. When the desks disagree or the history is poor, say no."""


class Plan(BaseModel):
    action: Literal["BUY", "SELL", "WAIT_FOR_CONFIRMATION", "NO_TRADE"]
    symbol: Sym
    sl_atr: float = Field(ge=0.5, le=5, description="stop distance in ATR(14, M15) units")
    rr: float = Field(ge=0.5, le=6, description="target distance as a multiple of the stop distance")
    max_hold_hours: float = Field(ge=0.25, le=48)
    confidence: float = Field(ge=0, le=1)
    rationale: str


PLAN_SYSTEM = """You are the AUTONOMOUS MARKET INTELLIGENCE agent making the FINAL decision. You consulted your desks
(given below). You decide independently: you may disagree with any desk. Choose BUY or SELL only when the evidence
together supports it, WAIT_FOR_CONFIRMATION when the idea is good but price hasn't confirmed, otherwise NO_TRADE.
Pick the stop in ATR units (wider in high volatility) and the reward:risk. You do not choose lot size; the risk agents do."""


def _js(x) -> str:
    return json.dumps(x, indent=1, default=str)


class Desks:
    """The research agents. Haiku for quick reads, Sonnet for judgement."""

    def __init__(self, llm: LLM):
        self.llm = llm

    async def triage(self, text: str, posted_min_ago: float, lessons: dict) -> Triage | None:
        user = (f"Post (published {posted_min_ago:.0f} min ago):\n{text}\n\n"
                f"What our measured history says about news categories (hit rate = moved the predicted way after 1 hour):\n{_js(lessons)}")
        return await self.llm.ask_json("haiku", TRIAGE_SYSTEM, user, Triage, 700)

    async def desk(self, kind: str, text: str, ideas: list[dict], market: dict) -> list[InstrumentView] | None:
        class Views(BaseModel):
            views: list[InstrumentView]
        system = CRYPTO_SYSTEM if kind == "crypto" else FX_SYSTEM
        r = await self.llm.ask_json("haiku", system, f"News:\n{text}\n\nIdeas:\n{_js(ideas)}\n\nMarket data:\n{_js(market)}", Views, 700)
        return None if r is None else r.views

    async def fundamentals(self, text: str, idea: dict, market: dict) -> Fundamentals | None:
        return await self.llm.ask_json("sonnet", FUND_SYSTEM, f"News:\n{text}\n\nIdea:\n{_js(idea)}\n\nMarket data:\n{_js(market)}",
                                       Fundamentals, 800)

    async def chief(self, dossier: dict) -> ChiefCall | None:
        return await self.llm.ask_json("sonnet", CHIEF_SYSTEM, _js(dossier), ChiefCall, 600)

    async def plan(self, dossier: dict) -> Plan | None:
        return await self.llm.ask_json("sonnet", PLAN_SYSTEM, _js(dossier), Plan, 700)

    async def still_valid(self, text: str, position: dict) -> ChiefCall | None:
        """Position management: does a NEW post argue against an open news trade? (go = keep, no = close)"""
        return await self.llm.ask_json("haiku", CHIEF_SYSTEM + " Here you judge whether an OPEN trade should be kept (go) or "
                                       "closed now (no) because of a new post.", f"New post:\n{text}\n\nOpen trade:\n{_js(position)}",
                                       ChiefCall, 400)
