"""Phase 3: the code agents wired together on the bus.

Flow for one idea (all messages share one trade_id):
  market.bars (bar closed) -> Scanner -> scan.candidates
  -> Strategy asks Technical + Volume (request/reply) -> trade.proposals  (or trade.rejected with reasons)
  -> Reviewer challenges Strategy for evidence -> trade.reviewed          (AI review plugs in here in Phase 2b)
  -> Sizer -> trade.sized
  -> RiskGate -> risk.decisions   (Phase 6 builds the real risk engine; until then it REJECTS everything)

Market data lives in a BarStore; messages carry pointers (symbol, timeframe, bar time) as evidence, not the bars.
"""
from dataclasses import asdict

import pandas as pd

from .agent import Agent
from .agents.portfolio import Portfolio
from .agents.scanner import Candidate, ScannerAgent
from .agents.sizing import PositionSizer, SymbolSpec
from .agents.strategy import StrategyAgent
from .agents.technical import TechnicalAgent, TechnicalReport, TFView
from .agents.volume import VolumeAgent
from .bus import Bus
from .messages import Envelope, new_id

S_BARS, S_CANDIDATES = "market.bars", "scan.candidates"
S_TECH, S_VOLUME, S_CHALLENGE = "technical.requests", "volume.requests", "trade.challenges"
S_PROPOSALS, S_REJECTED, S_REVIEWED = "trade.proposals", "trade.rejected", "trade.reviewed"
S_SIZED, S_RISK = "trade.sized", "risk.decisions"
ALL_STREAMS = [S_BARS, S_CANDIDATES, S_TECH, S_VOLUME, S_CHALLENGE, S_PROPOSALS, S_REJECTED, S_REVIEWED,
               S_SIZED, S_RISK]


class BarStore:
    """Latest bars per (symbol, timeframe). Phase 4 fills it from MT5/CCXT; tests fill it with fake bars."""

    def __init__(self):
        self.bars: dict[tuple[str, str], pd.DataFrame] = {}
        self.volume_kind: dict[str, str] = {}

    def put(self, symbol: str, tf: str, bars: pd.DataFrame, volume_kind: str = "tick") -> None:
        self.bars[(symbol, tf)] = bars
        self.volume_kind[symbol] = volume_kind

    def get(self, symbol: str, tf: str) -> pd.DataFrame:
        return self.bars[(symbol, tf)]


def bar_ref(symbol: str, tf: str, bars: pd.DataFrame) -> dict:
    return {"kind": "bar", "ref": {"symbol": symbol, "tf": tf, "index": int(len(bars) - 1),
                                   "close": float(bars["close"].iloc[-1])}}


class ScannerService(Agent):
    name = "scanner"
    listens = [S_BARS]

    def __init__(self, bus: Bus, store: BarStore, tf: str = "M15"):
        super().__init__(bus)
        self.store, self.tf, self.scanner = store, tf, ScannerAgent()

    async def handle(self, stream, env):
        sym, tf = env.payload["symbol"], env.payload["tf"]
        if tf != self.tf:
            return
        bars = self.store.get(sym, tf)
        for c in self.scanner.scan(sym, bars):
            await self.publish(S_CANDIDATES, "scan.candidate", asdict(c), cause=env, trade_id=new_id("tr"),
                               evidence=[bar_ref(sym, tf, bars)])


class TechnicalService(Agent):
    name = "technical"
    listens = [S_TECH]

    def __init__(self, bus: Bus, store: BarStore, tfs=("M15", "H1")):
        super().__init__(bus)
        self.store, self.tfs, self.agent = store, tfs, TechnicalAgent()

    async def handle(self, stream, env):
        sym = env.payload["symbol"]
        rep = self.agent.analyze(sym, {tf: self.store.get(sym, tf) for tf in self.tfs})
        await self.reply(env, "technical.report", rep.to_payload(),
                         evidence=[bar_ref(sym, tf, self.store.get(sym, tf)) for tf in self.tfs])


class VolumeService(Agent):
    name = "volume"
    listens = [S_VOLUME]

    def __init__(self, bus: Bus, store: BarStore, tf: str = "M15"):
        super().__init__(bus)
        self.store, self.tf, self.agent = store, tf, VolumeAgent()

    async def handle(self, stream, env):
        sym = env.payload["symbol"]
        bars = self.store.get(sym, self.tf)
        rep = self.agent.analyze(sym, bars, self.store.volume_kind.get(sym, "tick"))
        await self.reply(env, "volume.report", asdict(rep), evidence=[bar_ref(sym, self.tf, bars)])


def report_from_payload(p: dict) -> TechnicalReport:
    return TechnicalReport(p["symbol"], {k: TFView(**v) for k, v in p["views"].items()}, p["bias"])


class StrategyService(Agent):
    name = "strategy"
    listens = [S_CANDIDATES, S_CHALLENGE]

    def __init__(self, bus: Bus, timeout: float = 5.0):
        super().__init__(bus)
        self.agent, self.timeout = StrategyAgent(), timeout
        self.proposals: dict[str, dict] = {}            # trade_id -> what it proposed and why (for challenges)

    async def handle(self, stream, env):
        if stream == S_CHALLENGE:
            return await self._answer_challenge(env)
        cand = Candidate(**env.payload)
        tech = await self.ask(S_TECH, "technical.request", {"symbol": cand.symbol}, cause=env, timeout=self.timeout)
        vol = await self.ask(S_VOLUME, "volume.request", {"symbol": cand.symbol}, cause=env, timeout=self.timeout)
        if tech is None or vol is None:
            missing = [n for n, r in (("technical", tech), ("volume", vol)) if r is None]
            await self.publish(S_REJECTED, "trade.rejected",
                               {"symbol": cand.symbol, "reasons": [f"no answer from {', '.join(missing)} agent"]},
                               cause=env)
            return
        prop = self.agent.evaluate(cand, report_from_payload(tech.payload))
        payload = asdict(prop) | {"volume_note": vol.payload["note"]}
        if prop.decision == "NO_TRADE":
            await self.publish(S_REJECTED, "trade.rejected", payload, cause=env)
            return
        self.proposals[env.trade_id] = {"proposal": payload, "evidence": tech.evidence + vol.evidence}
        await self.publish(S_PROPOSALS, "trade.proposal", payload, cause=env, evidence=tech.evidence + vol.evidence)

    async def _answer_challenge(self, env):
        known = self.proposals.get(env.trade_id)
        if known is None:
            return await self.reply(env, "challenge.answer", {"answered": False, "why": "unknown trade"})
        await self.reply(env, "challenge.answer", {"answered": True, "reasons": known["proposal"]["reasons"],
                                                    "volume_note": known["proposal"]["volume_note"]},
                         evidence=known["evidence"])


class ReviewerService(Agent):
    """Stand-in for the Chief/Research AI agents (Phase 2b). It challenges every proposal and approves only
    when the strategy answers with evidence. No answer, or an answer without evidence = rejected."""
    name = "reviewer"
    listens = [S_PROPOSALS]

    def __init__(self, bus: Bus, timeout: float = 5.0):
        super().__init__(bus)
        self.timeout = timeout

    async def handle(self, stream, env):
        ans = await self.ask(S_CHALLENGE, "trade.challenge", {"question": "show the evidence for this trade"},
                             cause=env, timeout=self.timeout)
        ok = ans is not None and ans.payload.get("answered") and len(ans.evidence) > 0
        why = ("strategy answered with evidence" if ok else
               "no answer to challenge" if ans is None else "answer had no evidence")
        await self.publish(S_REVIEWED, "trade.reviewed", env.payload | {"approved": bool(ok), "review": why},
                           cause=ans or env, evidence=ans.evidence if ans else [])


class SizerService(Agent):
    name = "sizer"
    listens = [S_REVIEWED]

    def __init__(self, bus: Bus, specs: dict[str, SymbolSpec], portfolio: Portfolio, risk_pct: float = 1.0,
                 leverage: float = 100):
        super().__init__(bus)
        self.specs, self.pf, self.risk_pct, self.leverage = specs, portfolio, risk_pct, leverage
        self.sizer = PositionSizer()

    async def handle(self, stream, env):
        p = env.payload
        if not p.get("approved"):
            return
        spec = self.specs.get(p["symbol"])
        if spec is None:
            await self.publish(S_REJECTED, "trade.rejected", {"symbol": p["symbol"], "reasons": ["no symbol spec"]},
                               cause=env)
            return
        r = self.sizer.size(spec, self.pf.balance, self.risk_pct, p["entry"], p["sl"], p["tp"], self.leverage)
        await self.publish(S_SIZED, "trade.sized", p | {"size": asdict(r)}, cause=env, evidence=env.evidence)


class RiskGate(Agent):
    """Placeholder until Phase 6. Fail-safe: rejects every trade, so nothing can reach execution yet."""
    name = "risk"
    listens = [S_SIZED]

    async def handle(self, stream, env):
        await self.publish(S_RISK, "risk.decision",
                           {"approved": False, "reasons": ["risk engine not built yet (Phase 6) - all trades rejected"],
                            "symbol": env.payload["symbol"]}, cause=env)


class ChiefReviewerService(ReviewerService):
    """The AI review step: evidence challenge (as before) + news check + Claude chief review.
    Approved only if all three say yes. Any missing AI answer = rejected (ai_review_required)."""
    name = "reviewer"

    def __init__(self, bus: Bus, llm, news_source=None, timeout: float = 5.0, ai_required: bool = True):
        super().__init__(bus, timeout)
        from .ai.agents import ChiefReviewer, NewsResearcher
        self.chief, self.newsr = ChiefReviewer(llm), NewsResearcher(llm)
        self.news_source = news_source or (lambda symbol: [])     # Phase 4 supplies real headlines
        self.ai_required = ai_required

    async def handle(self, stream, env):
        p = env.payload
        ans = await self.ask(S_CHALLENGE, "trade.challenge", {"question": "show the evidence for this trade"},
                             cause=env, timeout=self.timeout)
        reasons: list[str] = []
        if ans is None or not ans.payload.get("answered") or not ans.evidence:
            reasons.append("strategy could not back the trade with evidence")
        news = await self.newsr.assess(p["symbol"], p["decision"], self.news_source(p["symbol"]))
        verdict = None
        if not reasons:
            verdict = await self.chief.review(p, {"strategy_answer": ans.payload, "evidence": [e.model_dump() for e in ans.evidence],
                                                  "news": news.model_dump() if news else "unavailable"})
        if news is None and self.ai_required:
            reasons.append("news check unavailable (AI down or over budget)")
        elif news is not None and news.veto:
            reasons.append("news veto: " + "; ".join(news.reasons))
        if verdict is None and not reasons and self.ai_required:
            reasons.append("chief review unavailable (AI down or over budget)")
        elif verdict is not None and verdict.decision != "approve":
            reasons.append("chief rejected: " + "; ".join(verdict.reasons))
        ok = not reasons
        review = "; ".join(verdict.reasons) if ok and verdict else "; ".join(reasons) or "approved without AI"
        await self.publish(S_REVIEWED, "trade.reviewed",
                           p | {"approved": ok, "review": review,
                                "concerns": verdict.concerns if verdict else [],
                                "news": news.model_dump() if news else None},
                           cause=ans or env, evidence=ans.evidence if ans else [])


class RiskService(Agent):
    """Phase 6: asks the independent RiskEngine about every sized trade. Its answer is final."""
    name = "risk"
    listens = [S_SIZED]

    def __init__(self, bus: Bus, engine, specs: dict[str, SymbolSpec], portfolio: Portfolio, quotes=None,
                 normal_spreads: dict[str, float] | None = None):
        super().__init__(bus)
        self.engine, self.specs, self.pf = engine, specs, portfolio
        self.quotes = quotes or (lambda symbol: None)           # symbol -> current spread (price units) or None
        self.normal = normal_spreads or {}

    async def handle(self, stream, env):
        from .agents.portfolio import legs
        from .risk.engine import Account, TradeRequest
        p, size = env.payload, env.payload["size"]
        spec = self.specs[p["symbol"]]
        req = TradeRequest(p["symbol"], p["decision"], p["entry"], p.get("sl"), p.get("tp"), size["lots"],
                           size["risk_amount"], size["lots"] * spec.contract_size * p["entry"] * spec.quote_to_account,
                           legs(p["symbol"]))
        pos = list(self.pf.positions.values())
        acct = Account(self.pf.balance, len(pos), self.pf.open_risk(),
                       sum(x.lots * x.spec.contract_size * x.entry * x.spec.quote_to_account for x in pos),
                       self.pf.currency_exposure())
        self.engine.update_equity(acct.equity)
        d = self.engine.check(req, acct, self.quotes(p["symbol"]), self.normal.get(p["symbol"]))
        await self.publish(S_RISK, "risk.decision", {"approved": d.approved, "reasons": d.reasons or ["all rules passed"],
                                                     "checks": d.checks, "symbol": p["symbol"], "trade": p}, cause=env)


def build_agents(bus: Bus, store: BarStore, specs: dict[str, SymbolSpec], portfolio: Portfolio,
                 timeout: float = 5.0, skip: tuple[str, ...] = (), llm=None, news_source=None,
                 ai_required: bool = True, risk_engine=None, quotes=None, normal_spreads=None) -> list[Agent]:
    """All agents. With `llm`, the reviewer is the AI chief reviewer; without, the rule-only reviewer.
    `skip` leaves some out (used to test what happens when an agent is down)."""
    reviewer = (ChiefReviewerService(bus, llm, news_source, timeout, ai_required) if llm is not None
                else ReviewerService(bus, timeout))
    agents = [ScannerService(bus, store), TechnicalService(bus, store), VolumeService(bus, store),
              StrategyService(bus, timeout), reviewer, SizerService(bus, specs, portfolio),
              RiskService(bus, risk_engine, specs, portfolio, quotes, normal_spreads) if risk_engine else RiskGate(bus)]
    return [a for a in agents if a.name not in skip]


REPLY_STREAMS = ["reply.strategy", "reply.reviewer"]
