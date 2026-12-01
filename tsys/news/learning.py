"""Evidence-based learning, measured from real prices. Nothing here changes code, risk limits or permissions.

1. Every flagged instrument gets a PREDICTION (direction, price, ATR at the time).
2. At +15 min, +1 h, +4 h and +24 h the real price is recorded: did it move the predicted way, and by how many ATRs?
3. Once a day the results are summarised per news category and instrument into a new, numbered lessons file
   (data/news_lessons/v0001.json, v0002.json ...). Old versions are never edited. The agent reads the newest one.
4. The only thing lessons can do: make the agent MORE careful (a category with a poor measured record needs more
   confidence to trade). They can never raise risk, size or limits.
"""
import csv
import json
import time
from collections import defaultdict
from pathlib import Path

HORIZONS = {"15m": 900, "1h": 3600, "4h": 14400, "24h": 86400}
MIN_SAMPLES = 15            # below this a category's record is "not enough evidence" and changes nothing


class Learning:
    def __init__(self, data: Path):
        self.pred_path = data / "news_predictions.jsonl"
        self.lessons_dir = data / "news_lessons"
        self.lessons_dir.mkdir(parents=True, exist_ok=True)
        self.preds: list[dict] = []
        try:
            self.preds = [json.loads(l) for l in self.pred_path.read_text().splitlines() if l.strip()]
        except OSError:
            pass

    # ---------- predictions and outcomes ----------
    def predict(self, *, event_key: str, news_id: str, category: str, symbol: str, direction: str, price: float,
                atr: float | None, condition: str, traded: bool) -> None:
        if any(p["news_id"] == news_id and p["symbol"] == symbol for p in self.preds):
            return
        self.preds.append({"t": time.time(), "event_key": event_key, "news_id": news_id, "category": category, "symbol": symbol,
                           "direction": direction, "price": price, "atr": atr, "condition": condition, "traded": traded,
                           "outcomes": {}})
        self._save()

    def update(self, price_now) -> int:
        """price_now(symbol) -> mid price or None. Fills any horizon that has passed. Returns how many were filled."""
        n, now = 0, time.time()
        for p in self.preds:
            for h, secs in HORIZONS.items():
                if h in p["outcomes"] or now - p["t"] < secs:
                    continue
                if now - p["t"] > secs + 3600:          # missed by over an hour (computer was off): don't guess
                    p["outcomes"][h] = None
                    continue
                px = price_now(p["symbol"])
                if px is None:
                    continue
                move = px - p["price"]
                signed = move if p["direction"] == "BUY" else -move
                p["outcomes"][h] = {"price": px, "move_atr": round(signed / p["atr"], 3) if p.get("atr") else None,
                                    "move_pct": round(signed / p["price"] * 100, 4), "hit": signed > 0}
                n += 1
        if n:
            self._save()
        return n

    def _save(self) -> None:
        self.preds = self.preds[-5000:]
        tmp = self.pred_path.with_suffix(".tmp")
        tmp.write_text("".join(json.dumps(p) + "\n" for p in self.preds))
        tmp.replace(self.pred_path)

    # ---------- lessons (versioned) ----------
    def summary(self) -> dict:
        def agg(rows):
            done = [r["outcomes"].get("1h") for r in rows if r["outcomes"].get("1h")]
            if not done:
                return {"n": 0}
            hits = sum(1 for o in done if o["hit"])
            moves = [o["move_atr"] for o in done if o.get("move_atr") is not None]
            return {"n": len(done), "hit_rate_1h": round(hits / len(done), 3),
                    "avg_move_atr_1h": round(sum(moves) / len(moves), 3) if moves else None}
        by_cat, by_sym = defaultdict(list), defaultdict(list)
        for p in self.preds:
            by_cat[p["category"]].append(p)
            by_sym[p["symbol"]].append(p)
        return {"categories": {k: agg(v) for k, v in sorted(by_cat.items())},
                "instruments": {k: agg(v) for k, v in sorted(by_sym.items())},
                "total_predictions": len(self.preds), "min_samples_to_count": MIN_SAMPLES}

    def current_lessons(self) -> dict:
        files = sorted(self.lessons_dir.glob("v*.json"))
        if not files:
            return {"version": 0, "categories": {}, "instruments": {}}
        return json.loads(files[-1].read_text())

    def publish_lessons(self) -> int | None:
        """Write a new version if the evidence changed. Returns the new version number, or None."""
        cur, s = self.current_lessons(), self.summary()
        if {k: cur.get(k) for k in ("categories", "instruments")} == {k: s[k] for k in ("categories", "instruments")}:
            return None
        v = cur.get("version", 0) + 1
        s.update({"version": v, "created": time.strftime("%Y-%m-%d %H:%M:%S"), "previous": cur.get("version", 0)})
        (self.lessons_dir / f"v{v:04d}.json").write_text(json.dumps(s, indent=1))
        return v

    def extra_confidence(self, category: str) -> float:
        """How much MORE confidence a category needs, from measured evidence. Never negative (never loosens)."""
        c = self.current_lessons().get("categories", {}).get(category, {})
        if c.get("n", 0) < MIN_SAMPLES or c.get("hit_rate_1h") is None:
            return 0.0
        hr = c["hit_rate_1h"]
        return 0.0 if hr >= 0.55 else 0.1 if hr >= 0.45 else 1.0      # 1.0 = effectively blocked until evidence improves

    def progress(self) -> dict:
        s = self.summary()
        measured = sum(1 for p in self.preds if p["outcomes"].get("1h"))
        return {"predictions": len(self.preds), "measured_1h": measured, "lessons_version": self.current_lessons().get("version", 0),
                "categories_with_evidence": sum(1 for c in s["categories"].values() if c.get("n", 0) >= MIN_SAMPLES)}


# ---------- permanent performance record ----------
def performance(deals_csv: Path, decisions_path: Path) -> dict:
    """News-agent trades are the MT5 deals whose comment starts 'tsys news'. Joined to the agent's own decision log
    for category, R:R and market condition."""
    meta = {}
    try:
        for l in decisions_path.read_text().splitlines():
            d = json.loads(l)
            if d.get("order_id"):
                meta[d["order_id"]] = d
    except (OSError, ValueError):
        pass
    by = defaultdict(list)
    try:
        with open(deals_csv, newline="") as f:
            for r in csv.DictReader(f):
                by[r["position"]].append(r)
    except (OSError, KeyError):
        return {"available": False}
    trades = []
    for ds in by.values():
        ins = [d for d in ds if d["entry"] == "IN"]
        outs = [d for d in ds if d["entry"] == "OUT"]
        if not ins or not ins[0]["comment"].lower().startswith("tsys news") or not outs:
            continue
        oid = ins[0]["comment"].split(" ", 1)[1].strip()
        m = meta.get(oid, {})
        trades.append({"symbol": ins[0]["symbol"], "profit": sum(float(d["profit"]) for d in ds), "rr": m.get("rr"),
                       "category": m.get("category", "unknown"), "condition": m.get("condition", "unknown"),
                       "closed_at": int(outs[-1]["time"])})
    # history from earlier exports is kept in our own file, because MT5's deals.csv covers only 7 days
    hist_path = decisions_path.parent / "news_trades.jsonl"
    try:
        seen = {(t["symbol"], t["closed_at"]) for t in (json.loads(l) for l in hist_path.read_text().splitlines() if l.strip())}
    except (OSError, ValueError):
        seen = set()
    with open(hist_path, "a") as f:
        for t in trades:
            if (t["symbol"], t["closed_at"]) not in seen:
                f.write(json.dumps(t) + "\n")
    allt = [json.loads(l) for l in hist_path.read_text().splitlines() if l.strip()] if hist_path.exists() else []

    def stats(ts):
        w = [t for t in ts if t["profit"] > 0]
        l = [t for t in ts if t["profit"] <= 0]
        gw, gl = sum(t["profit"] for t in w), -sum(t["profit"] for t in l)
        rrs = [t["rr"] for t in ts if t.get("rr")]
        return {"trades": len(ts), "wins": len(w), "losses": len(l), "win_rate": round(len(w) / len(ts), 3) if ts else None,
                "profit_factor": round(gw / gl, 2) if gl > 0 else (None if not w else "no losses"),
                "avg_rr": round(sum(rrs) / len(rrs), 2) if rrs else None, "pl": round(gw - gl, 2)}
    group = lambda key: {k: stats([t for t in allt if t.get(key) == k]) for k in sorted({t.get(key) for t in allt})}
    return {"available": True, "all": stats(allt), "by_instrument": group("symbol"), "by_category": group("category"),
            "by_condition": group("condition"), "updated": time.strftime("%Y-%m-%d %H:%M:%S")}
