import { getStore } from "@netlify/blobs";
import type { Config, Context } from "@netlify/functions";
import { env, hash, json, makeToken, safeEq } from "./_lib/util.mts";

export default async (req: Request, context: Context) => {
  if (req.method !== "POST") return json({ error: "Method not allowed" }, 405);
  const pw = env("ADMIN_PASSWORD");
  if (!pw || !env("ADMIN_SECRET")) return json({ error: "Admin is not configured yet." }, 503);

  const store = getStore("records");
  const win = Math.floor(Date.now() / 9e5); // 15-minute window
  const k = `login/${hash((context.ip || "") + env("ADMIN_SECRET"), 10)}/${win}`;
  const tries = Number((await store.get(k)) || 0);
  if (tries >= 5) return json({ error: "Too many attempts. Try again in 15 minutes." }, 429);

  let b: any = {};
  try { b = await req.json(); } catch {}
  if (!safeEq(String(b.password || ""), pw)) {
    await store.set(k, String(tries + 1));
    await new Promise((r) => setTimeout(r, 700));
    return json({ error: "Wrong password." }, 401);
  }
  const cookie = `aita=${makeToken(7)}; HttpOnly; Secure; SameSite=Strict; Path=/; Max-Age=${7 * 86400}`;
  return json({ ok: true }, 200, { "set-cookie": cookie });
};

export const config: Config = { path: "/api/admin-login" };
