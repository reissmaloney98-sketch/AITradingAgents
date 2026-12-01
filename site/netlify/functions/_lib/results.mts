import { getStore } from "@netlify/blobs";
import { clean } from "./util.mts";

/** Trading Results: one blob per entry at e/<id>, settings at "settings", uploaded media at m/<id>/meta + m/<id>/<part>. */
export const rstore = () => getStore({ name: "results", consistency: "strong" });

export type Entry = {
  id: string;
  kind: "summary" | "trade" | "screenshot" | "video" | "announcement";
  title: string;
  caption: string;
  date: string; // ISO, the trade/event time (MT5 time for trades)
  instrument: string;
  agent: string;
  side: "" | "buy" | "sell";
  volume: number | null;
  entry: number | null;
  exit: number | null;
  pnl: number | null; // account currency (GBP), net as recorded in MT5
  account: "demo" | "live";
  status: string;
  category: string; // gallery: mt5 | win | loss | agent | dashboard | account
  images: string[]; // /results/... static paths or /api/media?id=...
  video: string;
  poster: string;
  ticket: string; // MT5 position/ticket, used to stop duplicates
  source: string; // "mt5-history" | "manual" | "import"
  featured: boolean;
  published: boolean;
  publishAt: string; // ISO; empty = publish now
  createdAt: string;
  updatedAt: string;
};

export const KINDS = ["summary", "trade", "screenshot", "video", "announcement"];
export const CATS = ["mt5", "win", "loss", "agent", "dashboard", "account", ""];

const num = (v: unknown) => {
  if (v === null || v === undefined || v === "") return null;
  const n = Number(String(v).replace(/[\s,£$]/g, ""));
  return Number.isFinite(n) ? Math.round(n * 100000) / 100000 : null;
};
const url = (v: unknown) => {
  const s = clean(v, 300);
  return /^\/(results\/|api\/media\?id=|[\w-]+\.(mp4|webp|jpg|png))/.test(s) ? s : "";
};
const iso = (v: unknown) => {
  const s = clean(v, 40);
  if (!s) return "";
  const d = new Date(s);
  return isNaN(+d) ? "" : d.toISOString();
};

/** Validates and normalises anything coming from the admin panel. */
export function normalise(b: any, prev?: Entry): Entry {
  const now = new Date().toISOString();
  const kind = KINDS.includes(b.kind) ? b.kind : prev?.kind || "announcement";
  return {
    id: prev?.id || clean(b.id, 40).replace(/[^\w-]/g, "") || Date.now().toString(36) + Math.random().toString(36).slice(2, 7),
    kind,
    title: clean(b.title, 140),
    caption: clean(b.caption, 1200),
    date: iso(b.date) || prev?.date || now,
    instrument: clean(b.instrument, 20).toUpperCase(),
    agent: clean(b.agent, 60),
    side: b.side === "buy" || b.side === "sell" ? b.side : "",
    volume: num(b.volume),
    entry: num(b.entry),
    exit: num(b.exit),
    pnl: num(b.pnl),
    account: b.account === "live" ? "live" : "demo",
    status: clean(b.status, 40),
    category: CATS.includes(b.category) ? b.category : "",
    images: (Array.isArray(b.images) ? b.images : []).map(url).filter(Boolean).slice(0, 12),
    video: url(b.video),
    poster: url(b.poster),
    ticket: clean(b.ticket, 40),
    source: clean(b.source, 20) || prev?.source || "manual",
    featured: !!b.featured,
    published: !!b.published,
    publishAt: iso(b.publishAt),
    createdAt: prev?.createdAt || now,
    updatedAt: now,
  };
}

export const isLive = (e: Entry, now = Date.now()) => e.published && (!e.publishAt || +new Date(e.publishAt) <= now);

export async function allEntries(): Promise<Entry[]> {
  const s = rstore();
  await ensureSeed();
  const { blobs } = await s.list({ prefix: "e/" });
  const out: Entry[] = [];
  for (const { key } of blobs) {
    const e = (await s.get(key, { type: "json" })) as Entry | null;
    if (e) out.push(e);
  }
  return out.sort((a, b) => (a.date < b.date ? 1 : -1));
}

export async function getSettings() {
  const v = (await rstore().get("settings", { type: "json" })) as any;
  return { liveActive: !!v?.liveActive, autoPublish: !!v?.autoPublish };
}

/** Day 1 is written once, from the MT5 demo history screenshot (account 1,000.00 -> 1,039.44). Nothing else is invented. */
const SHOT = "/results/day1-mt5-history.webp";
const T = (d: string) => new Date(d.replace(/\./g, "-").replace(" ", "T") + "Z").toISOString();
const TICKETS: Record<number, string> = {1: "2442386989", 2: "2442515392", 3: "2445297150", 4: "2445270570", 5: "2447381714"};
const trade = (n: number, side: "buy" | "sell", vol: number, en: number, ex: number, pnl: number, t: string) =>
  normalise({
    id: "d1-t" + n, kind: "trade", title: `XAUUSD ${side} ${vol}`, caption: "Closed trade from the MT5 demo account history, Day 1.",
    date: T(t), instrument: "XAUUSD", agent: "AI Trading Agents", side, volume: vol, entry: en, exit: ex, pnl,
    account: "demo", status: "Closed", category: pnl >= 0 ? "win" : "loss", images: [SHOT], ticket: TICKETS[n],
    source: "mt5-history", featured: false, published: true,
  });

export async function ensureSeed() {
  const s = rstore();
  if (await s.get("seeded")) return;
  const seed: Entry[] = [
    normalise({
      id: "day1", kind: "summary", title: "Day 1: our AI agents are live",
      caption: "Our AI Trading Agents have completed their first day of demo trading on Gold (XAUUSD), recording £39.44 in profit: five closed trades, demo balance £1,000.00 to £1,039.44. This marks the beginning of our ongoing trading performance showcase.",
      date: T("2026.11.26 13:40:07"), instrument: "XAUUSD", agent: "AI Trading Agents", pnl: 39.44, account: "demo",
      status: "First day completed", category: "mt5", images: [SHOT], source: "mt5-history", featured: true, published: true,
    }),
    trade(1, "buy", 0.01, 3560.89, 3570.0, 6.94, "2026.11.25 22:15:50"),
    trade(2, "buy", 0.01, 3576.8, 3576.9, 0.08, "2026.11.25 22:26:34"),
    trade(3, "buy", 0.01, 3596.45, 3604.53, 6.17, "2026.11.26 07:34:46"),
    trade(4, "sell", 0.01, 3595.14, 3560.97, 26.06, "2026.11.26 12:22:22"),
    trade(5, "sell", 0.05, 3565.01, 3564.96, 0.19, "2026.11.26 13:40:07"),
    normalise({
      id: "shot-d1", kind: "screenshot", title: "MT5 demo history, Day 1",
      caption: "MetaTrader 5 history for the demo account: deposit 1,000.00, five XAUUSD trades, profit 39.44, balance 1,039.44.",
      date: T("2026.11.26 14:39:00"), instrument: "XAUUSD", account: "demo", category: "mt5", images: [SHOT], published: true,
    }),
    normalise({
      id: "vid-cc", kind: "video", title: "AI Trading Command Centre walkthrough",
      caption: "Dashboard demonstration recorded from the built-in sample run: simulated data, nothing traded, not a result.",
      date: "2026-11-28T12:00:00Z", account: "demo", category: "dashboard", video: "/command-centre-demo.mp4", poster: "/command-centre-poster.webp", published: true,
    }),
    normalise({
      id: "vid-floor", kind: "video", title: "Classic Agent Floor walkthrough",
      caption: "Scripted simulation with example data showing how the agents handle a trade. Not a real or past result.",
      date: "2026-11-27T12:00:00Z", account: "demo", category: "dashboard", video: "/agent-floor-demo.mp4", poster: "/poster.jpg", published: true,
    }),
  ];
  for (const e of seed) await s.setJSON("e/" + e.id, e);
  await s.set("seeded", new Date().toISOString());
}

/** What visitors may see. No internal fields. */
export const publicView = (e: Entry) => {
  const { published, publishAt, source, createdAt, updatedAt, ticket, ...rest } = e;
  return rest;
};

import { createHmac } from "node:crypto";
import { env } from "./util.mts";
/** Token the Mac's results_sync.py sends. Derived from ADMIN_SECRET, so no extra setting is needed; shown only to a signed-in admin. */
export const syncToken = () => (env("ADMIN_SECRET") ? createHmac("sha256", env("ADMIN_SECRET")).update("results-sync-v1").digest("base64url") : "");

/** Maps the source tag our software writes to a readable agent name. Unknown tags are shown as written. */
export function agentFrom(c: string) {
  const t = (c || "").toLowerCase();
  if (/news|intel/.test(t)) return "Market Intelligence";
  if (/own|scan|strat/.test(t)) return "AI Agents (own strategy)";
  if (/sig|tg|copier|bridge|channel/.test(t)) return "Signal lane";
  return c ? clean(c, 60) : "Not recorded";
}

/** Adds closed trades as entries, skipping any ticket already stored. */
export async function addTrades(rows: any[], account: "demo" | "live", source: string, publish: boolean) {
  const s = rstore();
  const existing = new Set((await allEntries()).map((x) => x.ticket).filter(Boolean));
  let added = 0, skipped = 0;
  for (const r of rows) {
    if (!r || !r.symbol || r.pnl === null || r.pnl === undefined || !Number.isFinite(Number(r.pnl))) { skipped++; continue; }
    if (r.ticket && existing.has(String(r.ticket))) { skipped++; continue; }
    const e = normalise({
      kind: "trade", title: `${r.symbol} ${r.side} ${r.volume ?? ""}`.trim(),
      caption: source === "sync" ? "Sent automatically from the MT5 trade history." : "Imported from MT5 history.",
      date: r.time, instrument: r.symbol, agent: agentFrom(r.comment), side: r.side, volume: r.volume, entry: r.entry, exit: r.exit, pnl: r.pnl,
      account, status: "Closed", category: Number(r.pnl) >= 0 ? "win" : "loss", ticket: String(r.ticket || ""), source, published: publish,
    });
    await s.setJSON("e/" + e.id, e);
    if (r.ticket) existing.add(String(r.ticket));
    added++;
  }
  return { added, skipped };
}
