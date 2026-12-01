import type { Config, Context } from "@netlify/functions";
import { clean, hash, json, env } from "./_lib/util.mts";
import { records, checkPw, makePartnerToken, hashPw, partnerFromReq } from "./_lib/partners.mts";

const cookie = (v: string, age: number) => `aitp=${v}; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=${age}`;

export default async (req: Request, context: Context) => {
  const url = new URL(req.url);
  if (req.method !== "POST") return json({ error: "Method not allowed" }, 405);
  if (url.searchParams.get("a") === "logout") return json({ ok: true }, 200, { "set-cookie": cookie("", 0) });
  let b: any = {};
  try { b = await req.json(); } catch {}
  const st = records();
  if (url.searchParams.get("a") === "password") {
    const p = await partnerFromReq(req);
    if (!p) return json({ error: "Please sign in again." }, 401);
    const next = String(b.next || "");
    if (next.length < 10) return json({ error: "Use at least 10 characters." }, 400);
    if (!checkPw(String(b.current || ""), p.pass)) return json({ error: "Current password is wrong." }, 400);
    p.pass = hashPw(next);
    await st.setJSON(`partner/acct/${p.ref}`, p);
    return json({ ok: true });
  }
  // login, rate limited per IP: 10 tries per hour
  const hr = Math.floor(Date.now() / 36e5);
  const rl = `rl/pl/${hash((context.ip || "") + env("ADMIN_SECRET"), 10)}/${hr}/`;
  const { blobs } = await st.list({ prefix: rl });
  if (blobs.length >= 10) return json({ error: "Too many attempts. Try again later." }, 429);
  await st.set(rl + Math.random().toString(36).slice(2), "1");
  const email = clean(b.email, 254).toLowerCase();
  const ref: any = await st.get(`partner/byemail/${hash(email, 24)}`, { type: "json" });
  const acct: any = ref?.ref ? await st.get(`partner/acct/${ref.ref}`, { type: "json" }) : null;
  const ok = acct && acct.status === "active" && checkPw(String(b.password || ""), acct.pass);
  if (!ok) return json({ error: "Email or password is wrong, or the account is not active." }, 401);
  return json({ ok: true }, 200, { "set-cookie": cookie(makePartnerToken(acct.ref), 14 * 86400) });
};
export const config: Config = { path: "/api/partner-auth" };
