import type { Config } from "@netlify/functions";
import { addTrades, getSettings, syncToken } from "./_lib/results.mts";
import { clean, json, safeEq } from "./_lib/util.mts";

/** Receives closed trades from scripts/results_sync.py on the Mac. Needs the sync token from the admin Trading results tab.
 *  Trades are stored as drafts for review unless "auto-publish synced trades" is on. Tickets already stored are skipped. */
export default async (req: Request) => {
  if (req.method !== "POST") return json({ error: "Method not allowed" }, 405);
  const tok = (req.headers.get("authorization") || "").replace(/^Bearer\s+/i, "");
  const want = syncToken();
  if (!want || !tok || !safeEq(tok, want)) return json({ error: "Unauthorised" }, 401);
  let b: any = {};
  try { b = await req.json(); } catch {}
  const account = b.account === "live" ? "live" : "demo";
  const list = Array.isArray(b.trades) ? b.trades.slice(0, 500) : [];
  const n = (v: unknown) => { const x = Number(v); return Number.isFinite(x) ? x : null; };
  const rows = list.map((t: any) => ({
    ticket: clean(t.position ?? t.ticket, 30).replace(/\D/g, ""),
    symbol: clean(t.symbol, 20).toUpperCase(),
    side: String(t.side || "").toLowerCase().startsWith("s") ? "sell" : "buy",
    volume: n(t.lots ?? t.volume), entry: n(t.open ?? t.entry), exit: n(t.close ?? t.exit), pnl: n(t.profit ?? t.pnl),
    time: Number(t.closed_at) > 1e9 ? new Date(Number(t.closed_at) * 1000).toISOString() : clean(t.time, 40),
    comment: clean(t.source ?? t.comment, 60),
  })).filter((r: any) => r.ticket && /^[A-Z0-9._#-]{2,20}$/.test(r.symbol));
  const { autoPublish } = await getSettings();
  const res = await addTrades(rows, account, "sync", autoPublish);
  return json({ ok: true, received: list.length, ...res, published: autoPublish });
};

export const config: Config = { path: "/api/results-sync" };
