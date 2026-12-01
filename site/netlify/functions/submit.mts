import { getStore } from "@netlify/blobs";
import type { Config, Context } from "@netlify/functions";
import { clean, hash, json, env } from "./_lib/util.mts";
import { sendMail } from "./_lib/mail.mts";
import { REF_RE } from "./_lib/partners.mts";
import { PRODUCTS, productOf } from "./_lib/products.mts";

/** Promo codes: percent off. Keep in sync with PROMOS in public/checkout.html. Each email can use a code once. */
const PROMOS: Record<string, number> = { AGENT40: 40 };

const EMAIL = /^[^\s@]{1,64}@[^\s@]{1,190}\.[^\s@]{2,}$/;

export default async (req: Request, context: Context) => {
  if (req.method !== "POST") return json({ error: "Method not allowed" }, 405);
  let b: any;
  try { b = await req.json(); } catch { return json({ error: "Bad request" }, 400); }
  if (clean(b["bot-field"], 20)) return json({ ok: true }); // honeypot: pretend success

  const form = clean(b.form, 30);
  const type = form === "crypto-payment" ? "payment" : form === "waitlist" || form === "early-access" ? "waitlist" : "";
  if (!type) return json({ error: "Unknown form" }, 400);
  const email = clean(b.email, 254).toLowerCase();
  if (!EMAIL.test(email)) return json({ error: "Please enter a valid email address." }, 400);

  const store = getStore("records");
  // light rate limit: max 8 submissions per IP per hour
  const ip = context.ip || "";
  const hr = Math.floor(Date.now() / 36e5);
  const rlPrefix = `rl/${hash(ip + env("ADMIN_SECRET"), 10)}/${hr}/`;
  const { blobs } = await store.list({ prefix: rlPrefix });
  if (blobs.length >= 8) return json({ error: "Too many attempts. Please try again later." }, 429);
  await store.set(rlPrefix + Math.random().toString(36).slice(2), "1");

  const now = new Date().toISOString();
  const id = Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  const rec: any = { id, type, form, createdAt: now, email, status: "new", note: "" };
  const srcIn = clean(b.src, 30).toLowerCase();
  rec.src = /^[a-z0-9._-]{1,30}$/.test(srcIn) ? srcIn : "unknown";
  if (type === "payment") {
    const txid = clean(b.txid, 140);
    if (txid.length < 20) return json({ error: "Please paste the full transaction ID." }, 400);
    const product = productOf(clean(b.product, 20));
    const P = PRODUCTS[product];
    const plan = clean(b.plan, 80);
    const coin = clean(b.coin, 60);
    const promoIn = clean(b.promo, 20).toUpperCase();
    let promo = "", off = 0;
    if (promoIn && PROMOS[promoIn]) {
      // one use per email
      const { blobs: prev } = await store.list({ prefix: "sub/payment/" });
      let used = false;
      for (const { key } of prev) {
        const r: any = await store.get(key, { type: "json" });
        if (r && r.promo === promoIn && String(r.email).toLowerCase() === email && r.status !== "rejected") { used = true; break; }
      }
      if (used) return json({ error: `The code ${promoIn} has already been used with this email. Remove it and send the full amount, or contact us.` }, 400);
      promo = promoIn; off = PROMOS[promoIn];
    }
    const priceGbp = Math.round(P.gbp * (100 - off)) / 100;
    const amountUsd = Math.round((P.usd * (100 - off)) / 100);
    Object.assign(rec, {
      product, productName: P.name, plan, coin, txid, promo, discountPct: off, priceGbp, amountUsd,
      agreedTerms: !!b.agree_terms, waivedCancel: !!b.waive_cancel,
    });
    // partner attribution: only a real, active partner code is kept
    const refIn = clean(b.ref, 30).toLowerCase();
    if (REF_RE.test(refIn)) {
      const pa: any = await store.get(`partner/acct/${refIn}`, { type: "json" });
      if (pa && pa.status === "active") rec.ref = refIn;
    }
    await store.setJSON(`sub/${type}/${now.replace(/[:.]/g, "")}-${id}`, rec);

    await sendMail({
      to: "hello@aitradingagents.dev",
      subject: `New payment: ${P.name} £${priceGbp} — check and deliver`,
      text: `A buyer says they've sent payment.\n\nEmail: ${email}\nProduct: ${P.name} (one-time)\nPlan text: ${plan}\nPromo: ${promo ? promo + " (-" + off + "%)" : "none"}\nExpected amount: ${amountUsd} USDT (≈ £${priceGbp})\nCame from: ${rec.src}${rec.ref ? " (partner " + rec.ref + ")" : ""}\nCoin/network: ${coin}\nTransaction ID: ${txid}\n\nCheck it on-chain, then mark it verified/delivered in the admin panel:\nhttps://aitradingagents.dev/admin/index.html`,
    });
    await sendMail({
      to: email,
      subject: "We've got your payment confirmation — AI Trading Agents",
      text: `Hi,\n\nThanks — we've received your payment confirmation for AI Trading Agents ${P.name} (one-time, £${priceGbp}, ${amountUsd} USDT).\n\nWe check every payment manually on-chain before sending anything out, so there's nothing more you need to do right now. Once it's confirmed, we'll email your download link and licence to this address, normally within 30 to 60 minutes.\n\nIf anything looks off or takes longer than expected, just reply to this email or reach us at hello@aitradingagents.dev.\n\nThanks for your patience,\nAI Trading Agents`,
    });
    return json({ ok: true });
  }

  Object.assign(rec, {
    name: clean(b.name, 80),
    plan: clean(b.plan, 40),
    account: clean(b.account, 20),
    interest: clean(b.interest, 20),
    broker: clean(b.broker, 60),
    experience: clean(b.experience, 20),
    message: clean(b.message, 500),
    contactConsent: !!b.contact_consent,
  });
  await store.setJSON(`sub/${type}/${now.replace(/[:.]/g, "")}-${id}`, rec);
  return json({ ok: true });
};

export const config: Config = { path: "/api/submit" };
