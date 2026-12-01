import { getStore } from "@netlify/blobs";
import type { Config } from "@netlify/functions";
import { clean, isAdmin, json } from "./_lib/util.mts";

const STATUS = ["new", "verified", "delivered", "rejected"];

export default async (req: Request) => {
  if (!isAdmin(req)) return json({ error: "Unauthorised" }, 401);
  const store = getStore("records");
  const url = new URL(req.url);

  if (req.method === "GET") {
    const type = url.searchParams.get("type") === "waitlist" ? "waitlist" : "payment";
    const { blobs } = await store.list({ prefix: `sub/${type}/` });
    const out: any[] = [];
    for (const { key } of blobs) {
      const r: any = await store.get(key, { type: "json" });
      if (r) out.push({ ...r, key });
    }
    out.sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1));
    const seen: Record<string, number> = {};
    out.forEach((r) => r.txid && (seen[r.txid] = (seen[r.txid] || 0) + 1));
    out.forEach((r) => r.txid && seen[r.txid] > 1 && (r.duplicate = true));
    return json({ records: out });
  }

  let b: any = {};
  try { b = await req.json(); } catch {}
  const key = clean(b.key, 200);
  if (!key.startsWith("sub/")) return json({ error: "Bad key" }, 400);

  if (req.method === "PATCH") {
    const r: any = await store.get(key, { type: "json" });
    if (!r) return json({ error: "Not found" }, 404);
    if (b.status !== undefined) {
      if (!STATUS.includes(b.status)) return json({ error: "Bad status" }, 400);
      r.status = b.status;
      r.statusAt = new Date().toISOString();
    }
    if (b.note !== undefined) r.note = clean(b.note, 300);
    await store.setJSON(key, r);
    return json({ ok: true });
  }
  if (req.method === "DELETE") {
    await store.delete(key);
    return json({ ok: true });
  }
  return json({ error: "Method not allowed" }, 405);
};

export const config: Config = { path: "/api/admin-records" };
