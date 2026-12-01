"""Portfolio Management Agent: open positions, exposure by symbol and currency, equity, drawdown."""
from collections import defaultdict
from dataclasses import dataclass, field

from .sizing import SymbolSpec

# currency legs for exposure checks (metals and indices count as their own "currency")
LEGS = {"XAUUSD": ("XAU", "USD"), "XAGUSD": ("XAG", "USD"), "BTCUSD": ("BTC", "USD"), "ETHUSD": ("ETH", "USD")}


def legs(symbol: str) -> tuple[str, str]:
    if symbol in LEGS:
        return LEGS[symbol]
    if len(symbol) == 6 and symbol.isalpha():
        return symbol[:3], symbol[3:]
    return symbol, "USD"


@dataclass
class Position:
    id: str
    spec: SymbolSpec
    side: str                       # BUY or SELL
    lots: float
    entry: float
    sl: float
    trade_id: str | None = None

    def pnl(self, price: float) -> float:
        sign = 1 if self.side == "BUY" else -1
        return (price - self.entry) * sign * self.lots * self.spec.contract_size * self.spec.quote_to_account

    def risk(self) -> float:
        return abs(self.entry - self.sl) * self.lots * self.spec.contract_size * self.spec.quote_to_account


@dataclass
class Portfolio:
    balance: float
    positions: dict[str, Position] = field(default_factory=dict)
    peak_equity: float = 0.0

    def __post_init__(self):
        self.peak_equity = max(self.peak_equity, self.balance)

    def open(self, p: Position) -> None:
        if p.id in self.positions:
            raise ValueError(f"position {p.id} already open")
        self.positions[p.id] = p

    def close(self, pid: str, price: float) -> float:
        p = self.positions.pop(pid)
        realised = p.pnl(price)
        self.balance += realised
        return realised

    def equity(self, prices: dict[str, float]) -> float:
        eq = self.balance + sum(p.pnl(prices[p.spec.symbol]) for p in self.positions.values())
        self.peak_equity = max(self.peak_equity, eq)
        return eq

    def drawdown_pct(self, prices: dict[str, float]) -> float:
        eq = self.equity(prices)
        return round((self.peak_equity - eq) / self.peak_equity * 100, 2) if self.peak_equity else 0.0

    def open_risk(self) -> float:
        return sum(p.risk() for p in self.positions.values())

    def currency_exposure(self) -> dict[str, int]:
        """How many open positions involve each currency/asset (for correlation limits)."""
        out: dict[str, int] = defaultdict(int)
        for p in self.positions.values():
            for c in set(legs(p.spec.symbol)):
                out[c] += 1
        return dict(out)
