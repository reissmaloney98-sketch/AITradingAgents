import { getStore } from "@netlify/blobs";
import type { Config, Context } from "@netlify/functions";
import { clean, dayStr, hash, isBot, env } from "./_lib/util.mts";

export default async (req: Request, context: Context) => {
  if (req.method !== "POST") return new Response(null, { status: 405 });
  const ua = req.headers.get("user-agent") || "";
  if (isBot(ua)) return new Response(null, { status: 204 });
  let b: any = {};
  try { b = JSON.parse(await req.text()); } catch { return new Response(null, { status: 204 }); }
  const path = clean(b.p, 60) || "/";
  if (!path.startsWith("/") || path.startsWith("/admin")) return new Response(null, { status: 204 });
  let ref = "direct";
  try {
    const h = new URL(String(b.r || "")).hostname.replace(/^www\./, "");
    if (h && !h.endsWith("aitradingagents.dev")) ref = h.slice(0, 50);
  } catch {}
  const sv = clean(b.s, 30).toLowerCase();
  if (/^[a-z0-9._-]{1,30}$/.test(sv)) ref = sv;
  const d = dayStr();
  const ip = context.ip || req.headers.get("x-nf-client-connection-ip") || "";
  // one-way hash that changes every day, used only to count unique visitors; IP is never stored
  const vh = hash(ip + "|" + ua + "|" + d + "|" + env("ADMIN_SECRET"), 10);
  const cc = clean(context.geo?.country?.code || "??", 3);
  const dev = Number(b.w) > 0 && Number(b.w) < 768 ? "mobile" : "desktop";
  const id = Date.now().toString(36) + Math.random().toString(36).slice(2, 5);
  const key = `ev/${d}/${id}~${vh}~${cc}~${dev}~${encodeURIComponent(path.replace(/~/g, "-"))}~${encodeURIComponent(ref.replace(/~/g, "-"))}`;
  await getStore("analytics").set(key, "1");
  return new Response(null, { status: 204 });
};

export const config: Config = { path: "/api/t" };
