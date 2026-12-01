import { getStore } from "@netlify/blobs";
import type { Config } from "@netlify/functions";
import { dayStr, isAdmin, json } from "./_lib/util.mts";

type Ev = { day: string; ts: number; vh: string; cc: string; dev: string; path: string; ref: string };

export default async (req: Request) => {
  if (!isAdmin(req)) return json({ error: "Unauthorised" }, 401);
  const days = Math.min(90, Math.max(1, Number(new URL(req.url).searchParams.get("days")) || 30));
  const from = dayStr(new Date(Date.now() - (days - 1) * 864e5));

  const an = getStore("analytics");
  const { blobs } = await an.list({ prefix: "ev/" });
  const evs: Ev[] = [];
  for (const { key } of blobs) {
    const [, day, rest] = key.split("/");
    if (!day || day < from) continue;
    const [id, vh, cc, dev, path, ref] = (rest || "").split("~");
    evs.push({ day, ts: parseInt(id.slice(0, 8), 36), vh, cc, dev, path: decodeURIComponent(path || "/"), ref: decodeURIComponent(ref || "direct") });
  }

  const dayList: string[] = [];
  for (let i = days - 1; i >= 0; i--) dayList.push(dayStr(new Date(Date.now() - i * 864e5)));
  const series = dayList.map((d) => {
    const e = evs.filter((x) => x.day === d);
    return { day: d, views: e.length, visitors: new Set(e.map((x) => x.vh)).size };
  });

  const count = (arr: string[], n = 8) => {
    const m: Record<string, number> = {};
    arr.forEach((a) => (m[a] = (m[a] || 0) + 1));
    return Object.entries(m).sort((a, b) => b[1] - a[1]).slice(0, n).map(([name, n]) => ({ name, n }));
  };
  // unique-visitor based counts (a visitor counted once per day)
  const uniq = (key: (e: Ev) => string) => {
    const seen = new Set<string>(); const out: string[] = [];
    for (const e of evs) { const k = e.day + e.vh + key(e); if (!seen.has(k)) { seen.add(k); out.push(key(e)); } }
    return out;
  };
  const visitorsInRange = (f: (e: Ev) => boolean) => new Set(evs.filter(f).map((e) => e.day + e.vh)).size;

  const todayStr = dayStr();
  const fiveMin = Date.now() - 5 * 60 * 1000;
  const funnel = {
    visited: visitorsInRange(() => true),
    pricing: visitorsInRange((e) => e.path.startsWith("/pricing")),
    checkout: visitorsInRange((e) => e.path.startsWith("/checkout")),
  };

  const rec = getStore("records");
  const { blobs: sb } = await rec.list({ prefix: "sub/" });
  let waitlist = 0, payNew = 0, payVerified = 0, payDelivered = 0, monthly = 0, oneTime = 0;
  let revenue = 0;
  const byProduct: Record<string, { count: number; gbp: number }> = { bundle: { count: 0, gbp: 0 }, agents: { count: 0, gbp: 0 }, copier: { count: 0, gbp: 0 } };
  for (const { key } of sb) {
    const r: any = await rec.get(key, { type: "json" });
    if (!r) continue;
    if (r.type === "waitlist") waitlist++;
    if (r.type === "payment") {
      if (r.status === "new") payNew++;
      if (r.status === "verified") payVerified++;
      if (r.status === "delivered") {
        payDelivered++;
        if (/month/i.test(r.plan)) monthly++; else oneTime++;
        const pid = r.product in byProduct ? r.product : "bundle";
        byProduct[pid].count++;
        const paid = typeof r.priceGbp === "number" ? r.priceGbp : (/month/i.test(r.plan) ? 29 : 249);
        byProduct[pid].gbp += paid; revenue += paid;
      }
    }
  }

  return json({
    days, series,
    totals: {
      views: evs.length,
      visitors: funnel.visited,
      today: visitorsInRange((e) => e.day === todayStr),
      liveNow: new Set(evs.filter((e) => e.ts >= fiveMin).map((e) => e.vh)).size,
    },
    pages: count(evs.map((e) => e.path), 10),
    referrers: count(uniq((e) => e.ref), 8),
    countries: count(uniq((e) => e.cc), 8),
    devices: count(uniq((e) => e.dev), 3),
    funnel: { ...funnel, paymentsConfirmed: payNew + payVerified + payDelivered },
    sales: { waitlist, payNew, payVerified, payDelivered, revenueGbp: Math.round(revenue * 100) / 100, monthly, oneTime, byProduct },
  });
};

export const config: Config = { path: "/api/admin-stats" };
