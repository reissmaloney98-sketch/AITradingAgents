import type { Config, Context } from "@netlify/functions";
import { clean, hash, json, env } from "./_lib/util.mts";
import { records, SITE } from "./_lib/partners.mts";
import { sendMail } from "./_lib/mail.mts";

const EMAIL = /^[^\s@]{1,64}@[^\s@]{1,190}\.[^\s@]{2,}$/;

export default async (req: Request, context: Context) => {
  if (req.method !== "POST") return json({ error: "Method not allowed" }, 405);
  let b: any;
  try { b = await req.json(); } catch { return json({ error: "Bad request" }, 400); }
  if (clean(b["bot-field"], 20)) return json({ ok: true });
  const email = clean(b.email, 254).toLowerCase();
  const name = clean(b.name, 80);
  if (!name) return json({ error: "Please enter your name." }, 400);
  if (!EMAIL.test(email)) return json({ error: "Please enter a valid email address." }, 400);
  if (!b.agree) return json({ error: "Please tick the box to confirm you have read the partner terms." }, 400);
  const st = records();
  const hr = Math.floor(Date.now() / 36e5);
  const rl = `rl/pa/${hash((context.ip || "") + env("ADMIN_SECRET"), 10)}/${hr}/`;
  const { blobs } = await st.list({ prefix: rl });
  if (blobs.length >= 5) return json({ error: "Too many attempts. Please try again later." }, 429);
  await st.set(rl + Math.random().toString(36).slice(2), "1");
  const now = new Date().toISOString();
  const id = Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  const app = {
    id, createdAt: now, status: "new", name, email,
    platform: clean(b.platform, 120), profile: clean(b.profile, 500), audience: clean(b.audience, 40),
    niche: clean(b.niche, 60), experience: clean(b.experience, 60), type: clean(b.type, 60),
    pitch: clean(b.pitch, 1200), country: clean(b.country, 60), agreedTerms: true,
  };
  await st.setJSON(`partner/app/${now.replace(/[:.]/g, "")}-${id}`, app);
  await sendMail({ to: "hello@aitradingagents.dev", subject: `New partner application: ${name}`,
    text: `${name} <${email}> (${app.country})\nPlatforms: ${app.platform}\nLinks: ${app.profile}\nAudience: ${app.audience}\nNiche: ${app.niche}\nExperience: ${app.experience}\nPartnership type: ${app.type}\n\n${app.pitch}\n\nReview it in admin > Partners: ${SITE}/admin/` });
  await sendMail({ to: email, subject: "We got your partner application",
    text: `Hi ${name},\n\nThanks for applying to the AI Trading Agents partner programme. We read every application and will reply to this email address, normally within a few days.\n\nNo reply needed.\n\nAI Trading Agents\nhello@aitradingagents.dev` });
  return json({ ok: true });
};
export const config: Config = { path: "/api/partner-apply" };
