"""Phase 6: the independent risk engine. Plain rules, no AI, final say on every order.

Every rule is checked on every trade and ALL failures are reported (not just the first), so a rejection always
explains itself. Limits live in RiskLimits (defaults below); state that must survive restarts (day-start equity,
peak equity, halts) is kept in data/risk_state.json. A file named KILL in the data folder stops all new trades.
"""
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path


@dataclass(frozen=True)
class RiskLimits:
    max_risk_pct: float = 1.0            # per trade, % of equity
    max_daily_loss_pct: float = 3.0      # from the day's starting equity -> halt until next UTC day
    max_drawdown_pct: float = 10.0       # from peak equity -> halt until a person resets it
    max_open_positions: int = 3
    max_total_risk_pct: float = 5.0      # all open trades' stop-loss risk together
    max_per_currency: int = 2            # open positions sharing a currency/asset (USD, XAU, ...)
    max_leverage: float = 10.0           # total notional / equity
    max_spread_mult: float = 2.0         # reject if spread > this x the symbol's normal spread
    allowed_symbols: tuple[str, ...] = ()   # empty = any


@dataclass
class TradeRequest:
    symbol: str
    side: str                            # BUY / SELL
    entry: float
    sl: float | None
    tp: float | None
    lots: float
    risk_amount: float                   # account currency lost at SL (from the sizer)
    notional: float                      # account currency value of the position
    legs: tuple[str, ...]                # currencies/assets involved, e.g. ("XAU", "USD")


@dataclass
class Account:
    equity: float
    open_positions: int
    open_risk: float                     # sum of open trades' SL risk
    open_notional: float
    currency_counts: dict[str, int] = field(default_factory=dict)


@dataclass
class Decision:
    approved: bool
    reasons: list[str]
    checks: dict[str, bool]


class RiskEngine:
    def __init__(self, limits: RiskLimits, state_path: Path, kill_path: Path):
        self.limits, self.state_path, self.kill_path = limits, Path(state_path), Path(kill_path)
        self.state = self._load()

    # ---------- persistent state ----------
    def _load(self) -> dict:
        try:
            return json.loads(self.state_path.read_text())
        except Exception:
            return {"day": None, "day_start_equity": None, "peak_equity": None, "halted": None}

    def _save(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(self.state))

    def update_equity(self, equity: float, now: datetime | None = None) -> None:
        """Call on every account update: rolls the day, tracks the peak, trips the daily/drawdown halts."""
        now = now or datetime.now(timezone.utc)
        day = now.date().isoformat()
        s, lim = self.state, self.limits
        if s["day"] != day:
            s["day"], s["day_start_equity"] = day, equity
            if s["halted"] == "daily_loss":
                s["halted"] = None                       # new day clears a daily-loss halt (not a drawdown halt)
        s["peak_equity"] = max(s["peak_equity"] or equity, equity)
        if s["halted"] is None:
            if equity <= s["day_start_equity"] * (1 - lim.max_daily_loss_pct / 100):
                s["halted"] = "daily_loss"
            elif equity <= s["peak_equity"] * (1 - lim.max_drawdown_pct / 100):
                s["halted"] = "drawdown"
        self._save()

    def reset_drawdown_halt(self, equity: float) -> None:
        """A person, not the system, restarts trading after a drawdown halt."""
        self.state.update(halted=None, peak_equity=equity)
        self._save()

    # ---------- the decision ----------
    def check(self, t: TradeRequest, a: Account, spread: float | None, normal_spread: float | None) -> Decision:
        lim, eq = self.limits, a.equity
        c: dict[str, bool] = {}
        why: list[str] = []

        def rule(name: str, ok: bool, msg: str) -> None:
            c[name] = ok
            if not ok:
                why.append(msg)

        rule("kill_switch", not self.kill_path.exists(), "KILL switch is on")
        rule("not_halted", self.state.get("halted") is None, f"trading halted: {self.state.get('halted')}")
        rule("equity_positive", eq > 0, "no equity")
        rule("symbol_allowed", not lim.allowed_symbols or t.symbol in lim.allowed_symbols, f"{t.symbol} not on the allowed list")
        has_sl = t.sl is not None and t.sl > 0
        rule("stop_loss_set", has_sl, "no stop loss")
        if has_sl:
            right_side = t.sl < t.entry if t.side == "BUY" else t.sl > t.entry
            rule("stop_loss_side", right_side, "stop loss on the wrong side of entry")
        rule("lots_positive", t.lots > 0, "zero size")
        if eq > 0:
            rp = t.risk_amount / eq * 100
            rule("risk_per_trade", rp <= lim.max_risk_pct + 1e-9, f"risk {rp:.2f}% > {lim.max_risk_pct}% per trade")
            total = (a.open_risk + t.risk_amount) / eq * 100
            rule("total_risk", total <= lim.max_total_risk_pct + 1e-9, f"total open risk {total:.2f}% > {lim.max_total_risk_pct}%")
            lev = (a.open_notional + t.notional) / eq
            rule("leverage", lev <= lim.max_leverage + 1e-9, f"leverage {lev:.1f}x > {lim.max_leverage}x")
        rule("open_positions", a.open_positions < lim.max_open_positions, f"already {a.open_positions} open (max {lim.max_open_positions})")
        crowded = [x for x in t.legs if a.currency_counts.get(x, 0) >= lim.max_per_currency]
        rule("correlation", not crowded, f"too many open positions in {', '.join(crowded)}")
        if spread is None or normal_spread is None or normal_spread <= 0:
            rule("spread_known", False, "spread unknown")
        else:
            rule("spread", spread <= lim.max_spread_mult * normal_spread,
                 f"spread {spread:g} > {lim.max_spread_mult}x normal ({normal_spread:g})")
        return Decision(not why, why, c)

    def to_dict(self) -> dict:
        return {"limits": asdict(self.limits), "state": self.state, "kill": self.kill_path.exists()}
