import { createHmac, createHash, timingSafeEqual } from "node:crypto";

export const env = (k: string) => (globalThis as any).Netlify?.env?.get?.(k) ?? process.env[k] ?? "";

export const json = (data: unknown, status = 200, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json", "cache-control": "no-store", ...headers },
  });

const secret = () => env("ADMIN_SECRET");
const sign = (p: string) => createHmac("sha256", secret()).update(p).digest("base64url");

export function makeToken(days = 7) {
  const p = String(Date.now() + days * 864e5);
  return p + "." + sign(p);
}

export function isAdmin(req: Request) {
  if (!secret()) return false;
  const m = (req.headers.get("cookie") || "").match(/(?:^|;\s*)aita=([^;]+)/);
  const t = m?.[1];
  if (!t) return false;
  const [p, s] = t.split(".");
  if (!p || !s) return false;
  const a = Buffer.from(s), b = Buffer.from(sign(p));
  if (a.length !== b.length || !timingSafeEqual(a, b)) return false;
  return Number(p) > Date.now();
}

export function safeEq(a: string, b: string) {
  const x = createHash("sha256").update(a).digest();
  const y = createHash("sha256").update(b).digest();
  return timingSafeEqual(x, y);
}

export const dayStr = (d = new Date()) => d.toISOString().slice(0, 10);
export const hash = (s: string, n = 12) => createHash("sha256").update(s).digest("hex").slice(0, n);
export const clean = (s: unknown, max = 200) =>
  String(s ?? "").replace(/[\u0000-\u001f<>]/g, " ").replace(/\s+/g, " ").trim().slice(0, max);
export const isBot = (ua: string) => /bot|crawl|spider|slurp|headless|preview|facebookexternalhit|monitor|curl|wget|python-requests/i.test(ua);
