import type { Config } from "@netlify/functions";
import { clean, hash, isAdmin, json } from "./_lib/util.mts";
import { records, statsFor, hashPw, tempPassword, REF_RE, SITE, TIERS, HOLD_DAYS, TRUSTED_HOLD_DAYS } from "./_lib/partners.mts";
import { getStore } from "@netlify/blobs";
import { sendMail } from "./_lib/mail.mts";

const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 18);

async function loginEmail(p: any, pw: string) {
  return sendMail({ to: p.email, subject: "Your AI Trading Agents partner login",
    text: `Hi ${p.name},\n\nYour partner account is ready.\n\nSign in: ${SITE}/partner/\nEmail: ${p.email}\nTemporary password: ${pw}\n\nPlease sign in and change the password straight away.\n\nYour personal link: ${SITE}/?ref=${p.ref}\n\nCommission: ${TIERS[0].pct}% on your first ${TIERS[0].upTo} sales, ${TIERS[1].pct}% on sales ${TIERS[0].upTo + 1} to ${TIERS[1].upTo}, ${TIERS[2].pct}% from sale ${TIERS[1].upTo + 1}. Commission is payable ${HOLD_DAYS} days after a confirmed sale. Once we have built a working relationship directly, we pay within ${TRUSTED_HOLD_DAYS} to 2 days of confirmed sales.\n\nInside the panel there is a learning video and script that explain the software, so you can describe it accurately. Please read the partner terms before you promote.\n\nAI Trading Agents\nhello@aitradingagents.dev` });
}

export default async (req: Request) => {
  if (!isAdmin(req)) return json({ error: "Unauthorised" }, 401);
  const st = records();
  if (req.method === "GET") {
    const { blobs: ab } = await st.list({ prefix: "partner/app/" });
    const applications: any[] = [];
    for (const { key } of ab) { const a: any = await st.get(key, { type: "json" }); if (a) applications.push({ ...a, key }); }
    applications.sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1));
    const { blobs: pb } = await st.list({ prefix: "partner/acct/" });
    const partners: any[] = [];
    for (const { key } of pb) {
      const p: any = await st.get(key, { type: "json" });
      if (!p) continue;
      const s = await statsFor(p);
      partners.push({ ref: p.ref, name: p.name, email: p.email, status: p.status, trusted: !!p.trusted, createdAt: p.createdAt, customPct: s.customPct,
        clicks: s.clicks.total, sales: s.counted, pct: s.currentPct, earned: s.earned, paid: s.paid, due: s.due, flags: s.flags, holdDays: s.holdDays });
    }
    partners.sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1));
    return json({ applications, partners });
  }
  if (req.method !== "POST") return json({ error: "Method not allowed" }, 405);
  let b: any = {};
  try { b = await req.json(); } catch {}
  const act = clean(b.action, 20);

  if (act === "approve" || act === "reject") {
    const key = clean(b.key, 200);
    if (!key.startsWith("partner/app/")) return json({ error: "Bad key" }, 400);
    const app: any = await st.get(key, { type: "json" });
    if (!app) return json({ error: "Not found" }, 404);
    if (app.status !== "new") return json({ error: "Already handled" }, 400);
    if (act === "reject") { app.status = "rejected"; await st.setJSON(key, app); return json({ ok: true }); }
    const emailKey = `partner/byemail/${hash(app.email, 24)}`;
    if (await st.get(emailKey, { type: "json" })) return json({ error: "A partner with this email already exists." }, 400);
    let ref = slug(clean(b.ref, 30) || app.name) || "partner";
    if (ref.length < 3) ref += "-ref";
    if (!REF_RE.test(ref)) return json({ error: "Bad link code." }, 400);
    for (let i = 2; await st.get(`partner/acct/${ref}`, { type: "json" }); i++) ref = ref.replace(/-\d+$/, "") + "-" + i;
    const pw = tempPassword();
    const p = { ref, name: app.name, email: app.email, pass: hashPw(pw), status: "active", trusted: false, createdAt: new Date().toISOString(), appKey: key };
    await st.setJSON(`partner/acct/${ref}`, p);
    await st.setJSON(emailKey, { ref });
    app.status = "approved"; app.ref = ref; await st.setJSON(key, app);
    const emailed = await loginEmail(p, pw);
    return json({ ok: true, ref, tempPassword: pw, emailed });
  }

  const ref = clean(b.ref, 30).toLowerCase();
  const p: any = await st.get(`partner/acct/${ref}`, { type: "json" });
  if (!p) return json({ error: "Partner not found" }, 404);
  if (act === "suspend" || act === "activate") { p.status = act === "suspend" ? "suspended" : "active"; await st.setJSON(`partner/acct/${ref}`, p); return json({ ok: true }); }
  if (act === "trusted") { p.trusted = !!b.value; await st.setJSON(`partner/acct/${ref}`, p); return json({ ok: true }); }
  if (act === "rate") {
    const v = String(b.value ?? "").trim();
    if (v === "") { delete p.customPct; }
    else { const n = Math.round(Number(v) * 100) / 100; if (!(n > 0 && n <= 90)) return json({ error: "Enter a rate between 1 and 90, or leave empty for the standard tiers." }, 400); p.customPct = n; }
    await st.setJSON(`partner/acct/${ref}`, p); return json({ ok: true, customPct: p.customPct ?? null });
  }
  if (act === "resetpw") { const pw = tempPassword(); p.pass = hashPw(pw); await st.setJSON(`partner/acct/${ref}`, p); const emailed = await loginEmail(p, pw); return json({ ok: true, tempPassword: pw, emailed }); }
  if (act === "payout") {
    const amt = Math.round(Number(b.amountGbp) * 100) / 100;
    if (!(amt > 0) || amt > 100000) return json({ error: "Enter a valid amount in GBP." }, 400);
    const at = new Date().toISOString();
    await getStore("partner").setJSON(`payout/${ref}/${at.replace(/[:.]/g, "")}`, { at, amountGbp: amt, txid: clean(b.txid, 140), note: clean(b.note, 200) });
    await sendMail({ to: p.email, subject: "Partner payout sent", text: `Hi ${p.name},\n\nWe have paid you £${amt.toFixed(2)} of partner commission.${b.txid ? "\nTransaction: " + clean(b.txid, 140) : ""}\n\nYou can see it in your partner panel: ${SITE}/partner/\n\nAI Trading Agents` });
    return json({ ok: true });
  }
  return json({ error: "Unknown action" }, 400);
};
export const config: Config = { path: "/api/admin-partners" };
