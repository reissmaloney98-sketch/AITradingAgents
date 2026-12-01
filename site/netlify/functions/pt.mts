import { getStore } from "@netlify/blobs";
import type { Config, Context } from "@netlify/functions";
import { dayStr, hash, isBot, env } from "./_lib/util.mts";
import { REF_RE, records } from "./_lib/partners.mts";

export default async (req: Request, context: Context) => {
  if (req.method !== "POST") return new Response(null, { status: 405 });
  const ua = req.headers.get("user-agent") || "";
  if (isBot(ua)) return new Response(null, { status: 204 });
  let b: any = {};
  try { b = JSON.parse(await req.text()); } catch { return new Response(null, { status: 204 }); }
  const ref = String(b.ref || "").toLowerCase();
  if (!REF_RE.test(ref)) return new Response(null, { status: 204 });
  const acct: any = await records().get(`partner/acct/${ref}`, { type: "json" });
  if (!acct || acct.status !== "active") return new Response(null, { status: 204 });
  const d = dayStr();
  // one click per visitor per day; the hash changes daily and the IP is never stored
  const vh = hash((context.ip || "") + "|" + ua + "|" + d + "|" + env("ADMIN_SECRET"), 12);
  await getStore("partner").set(`click/${ref}/${d}/${vh}`, "1");
  return new Response(null, { status: 204 });
};
export const config: Config = { path: "/api/pt" };
