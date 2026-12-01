import { getStore } from "@netlify/blobs";
import { createHmac, randomBytes, scryptSync, timingSafeEqual } from "node:crypto";
import { env } from "./util.mts";

export const SITE = "https://aitradingagents.dev";
export const PRICE_GBP: Record<string, number> = { "one-time": 249, bundle: 249, agents: 199, copier: 79 };
export const DEFAULT_PRICE = 249;
export const HOLD_DAYS = 14;          // new partners: commission payable this many days after a confirmed sale
export const TRUSTED_HOLD_DAYS = 1;   // trusted partners (relationship built directly): paid within 1-2 days
// Commission rate by the partner's sale number (their 1st, 2nd, ... counted sale). Sales 11-20 stay on the first rate.
export const TIERS = [{ upTo: 20, pct: 20 }, { upTo: 50, pct: 35 }, { upTo: Infinity, pct: 50 }];
export const tierFor = (n: number) => TIERS.find((t) => n <= t.upTo)!.pct;
/** A partner's agreed custom rate (1-90%), or null to use the tiers. */
export const customPct = (p: any) => (typeof p?.customPct === "number" && p.customPct > 0 && p.customPct <= 90 ? p.customPct : null);
export const rateFor = (p: any, n: number) => customPct(p) ?? tierFor(n);
export const REF_RE = /^[a-z0-9][a-z0-9-]{2,23}$/;

export const records = () => getStore("records");
const secret = () => env("ADMIN_SECRET");
const sign = (p: string) => createHmac("sha256", secret()).update("partner:" + p).digest("base64url");

export function hashPw(pw: string) {
  const salt = randomBytes(16).toString("hex");
  return salt + ":" + scryptSync(pw, salt, 32).toString("hex");
}
export function checkPw(pw: string, stored: string) {
  const [salt, h] = String(stored || "").split(":");
  if (!salt || !h) return false;
  const a = Buffer.from(scryptSync(pw, salt, 32).toString("hex")), b = Buffer.from(h);
  return a.length === b.length && timingSafeEqual(a, b);
}
export const tempPassword = () => randomBytes(9).toString("base64url");

export const makePartnerToken = (ref: string, days = 14) => {
  const p = ref + "." + (Date.now() + days * 864e5);
  return p + "." + sign(p);
};
export async function partnerFromReq(req: Request) {
  if (!secret()) return null;
  const m = (req.headers.get("cookie") || "").match(/(?:^|;\s*)aitp=([^;]+)/);
  const parts = (m?.[1] || "").split(".");
  if (parts.length !== 3) return null;
  const [ref, exp, s] = parts;
  const a = Buffer.from(s), b = Buffer.from(sign(ref + "." + exp));
  if (a.length !== b.length || !timingSafeEqual(a, b) || Number(exp) < Date.now()) return null;
  const acct: any = await records().get(`partner/acct/${ref}`, { type: "json" });
  return acct && acct.status === "active" ? acct : null;
}

export async function clicksFor(ref: string) {
  const { blobs } = await getStore("partner").list({ prefix: `click/${ref}/` });
  const byDay: Record<string, number> = {};
  for (const b of blobs) { const d = b.key.split("/")[2]; byDay[d] = (byDay[d] || 0) + 1; }
  return { total: blobs.length, byDay };
}

export async function payoutsFor(ref: string) {
  const st = getStore("partner");
  const { blobs } = await st.list({ prefix: `payout/${ref}/` });
  const out: any[] = [];
  for (const b of blobs) { const r = await st.get(b.key, { type: "json" }); if (r) out.push(r); }
  out.sort((a: any, b: any) => (a.at < b.at ? 1 : -1));
  return out;
}

/** All sales attributed to a partner, with commission, using tiered rates. Nothing is trusted from the browser. */
export async function salesFor(partner: any) {
  const st = records();
  const { blobs } = await st.list({ prefix: "sub/payment/" });
  const all: any[] = [];
  for (const { key } of blobs) { const r: any = await st.get(key, { type: "json" }); if (r) all.push(r); }
  all.sort((a, b) => (a.createdAt < b.createdAt ? -1 : 1));
  const txCount: Record<string, number> = {};
  all.forEach((r) => r.txid && (txCount[r.txid] = (txCount[r.txid] || 0) + 1));
  const mine = all.filter((r) => r.ref === partner.ref);
  const hold = (partner.trusted ? TRUSTED_HOLD_DAYS : HOLD_DAYS) * 864e5;
  let n = 0;
  const sales = mine.map((r) => {
    const self = String(r.email || "").toLowerCase() === String(partner.email || "").toLowerCase();
    const dup = txCount[r.txid] > 1;
    const confirmed = r.status === "verified" || r.status === "delivered";
    const counted = confirmed && !self && !dup;
    if (counted) n++;
    const pct = counted ? rateFor(partner, n) : 0;
    const price = typeof r.priceGbp === "number" ? r.priceGbp : (PRICE_GBP[r.product] ?? PRICE_GBP[r.plan] ?? DEFAULT_PRICE); // commission on what was actually paid
    const commission = Math.round(price * pct) / 100;
    const payableAt = Date.parse(r.statusAt || r.createdAt) + hold;
    let state = "awaiting check";
    if (r.status === "rejected") state = "rejected";
    else if (self) state = "not counted (own purchase)";
    else if (dup) state = "not counted (duplicate payment)";
    else if (counted) state = Date.now() >= payableAt ? "payable" : "pending";
    return { at: r.createdAt, saleNo: counted ? n : null, plan: r.plan, state, pct, commission, payableAt: counted ? new Date(payableAt).toISOString() : null, flag: self || dup };
  });
  return { sales, counted: n, flags: sales.filter((s) => s.flag).length };
}

export async function statsFor(partner: any) {
  const [{ sales, counted, flags }, clicks, payouts] = await Promise.all([salesFor(partner), clicksFor(partner.ref), payoutsFor(partner.ref)]);
  const sum = (f: (s: any) => boolean) => Math.round(sales.filter(f).reduce((a, s) => a + s.commission, 0) * 100) / 100;
  const earned = sum((s) => s.state === "payable" || s.state === "pending");
  const payableGross = sum((s) => s.state === "payable");
  const paid = Math.round(payouts.reduce((a: number, p: any) => a + Number(p.amountGbp || 0), 0) * 100) / 100;
  const due = Math.max(0, Math.round((payableGross - paid) * 100) / 100);
  const cp = customPct(partner);
  const next = cp ? undefined : TIERS.find((t) => counted < t.upTo && t.upTo !== Infinity);
  const cur = rateFor(partner, counted + 1);
  return { sales, counted, flags, clicks, payouts, earned, paid, due, currentPct: cur, customPct: cp,
    nextTier: next ? { atSale: next.upTo + 1, pct: tierFor(next.upTo + 1), salesToGo: next.upTo - counted } : null,
    holdDays: partner.trusted ? TRUSTED_HOLD_DAYS : HOLD_DAYS };
}
