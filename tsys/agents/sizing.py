"""Position Sizing Agent: lots from risk %, SL distance, contract size, leverage and the broker's lot limits.

It never decides whether to trade: it reports the size and the risk that size really carries (which can be more
than asked when the minimum lot is too big for the account). The risk engine decides.
Live trading will use MT5's own order_calc_profit / order_calc_margin; this is the paper-mode equivalent.
"""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class SymbolSpec:
    symbol: str
    contract_size: float            # units per 1.0 lot (gold 100 oz, EURUSD 100,000)
    volume_min: float = 0.01
    volume_step: float = 0.01
    volume_max: float = 100.0
    quote_to_account: float = 1.0   # 1 unit of quote currency in account currency (USD account, USD quote = 1.0)


@dataclass
class SizeResult:
    lots: float
    risk_amount: float              # account currency lost if SL is hit
    risk_pct: float
    rr: float | None
    margin: float
    at_min_lot: bool                # True = asked-for risk was below the minimum lot, so min lot is used
    note: str


class PositionSizer:
    def size(self, spec: SymbolSpec, equity: float, risk_pct: float, entry: float, sl: float,
             tp: float | None, leverage: float) -> SizeResult:
        if equity <= 0 or risk_pct <= 0 or leverage <= 0:
            raise ValueError("equity, risk_pct and leverage must be positive")
        dist = abs(entry - sl)
        if dist == 0:
            raise ValueError("SL equals entry")
        loss_per_lot = dist * spec.contract_size * spec.quote_to_account
        raw = equity * risk_pct / 100 / loss_per_lot
        steps = math.floor(raw / spec.volume_step + 1e-9)
        lots = round(steps * spec.volume_step, 8)
        at_min = lots < spec.volume_min
        lots = min(max(lots, spec.volume_min), spec.volume_max)
        risk_amount = round(lots * loss_per_lot, 2)
        margin = round(lots * spec.contract_size * entry * spec.quote_to_account / leverage, 2)
        rr = round(abs(tp - entry) / dist, 2) if tp is not None else None
        note = (f"min lot {spec.volume_min} risks {risk_amount} ({risk_amount / equity * 100:.1f}%), above the "
                f"{risk_pct}% asked" if at_min else f"{lots} lots risks {risk_amount}")
        return SizeResult(lots, risk_amount, round(risk_amount / equity * 100, 2), rr, margin, at_min, note)
