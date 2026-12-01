import type { Config } from "@netlify/functions";
import { addTrades, allEntries, getSettings, normalise, rstore, syncToken, type Entry } from "./_lib/results.mts";
import { clean, isAdmin, json } from "./_lib/util.mts";

/** Trading Results Manager (admin only). Media is uploaded in parts of up to 4 MB because a function request is capped at 6 MB. */
export const PART = 4 * 1024 * 1024;
const MAX_PARTS = 75; // ~300 MB
const MEDIA_TYPES = ["image/webp", "image/jpeg", "image/png", "video/mp4", "video/webm", "video/quicktime"];

export default async (req: Request) => {
  if (!isAdmin(req)) return json({ error: "Unauthorised" }, 401);
  const s = rstore();
  const u = new URL(req.url);

  if (req.method === "GET") {
    const [entries, settings] = await Promise.all([allEntries(), getSettings()]);
    return json({ entries, settings, syncToken: syncToken() });
  }

  if (req.method === "PUT") {
    const id = clean(u.searchParams.get("media"), 40).replace(/[^\w-]/g, "");
    const part = Number(u.searchParams.get("part"));
    const meta: any = await s.get(`m/${id}/meta`, { type: "json" });
    if (!meta || meta.done || !Number.isInteger(part) || part < 0 || part >= MAX_PARTS) return json({ error: "Bad upload" }, 400);
    const buf = await req.arrayBuffer();
    if (!buf.byteLength || buf.byteLength > PART) return json({ error: "Part too large" }, 413);
    await s.set(`m/${id}/${part}`, buf);
    return json({ ok: true });
  }

  if (req.method !== "POST") return json({ error: "Method not allowed" }, 405);
  let b: any = {};
  try { b = await req.json(); } catch {}
  const id = clean(b.id, 40).replace(/[^\w-]/g, "");

  switch (b.action) {
    case "save": {
      const prev = id ? ((await s.get("e/" + id, { type: "json" })) as Entry | null) : null;
      const e = normalise(b.entry || {}, prev || undefined);
      if (!e.title) return json({ error: "A title is needed." }, 400);
      if (e.kind === "trade" && (!e.instrument || e.pnl === null)) return json({ error: "A trade needs an instrument and a profit or loss figure." }, 400);
      if (e.kind === "trade" && e.ticket) {
        const dup = (await allEntries()).find((x) => x.ticket === e.ticket && x.id !== e.id);
        if (dup) return json({ error: `Duplicate: ticket ${e.ticket} is already entry "${dup.title}".` }, 409);
      }
      if (e.featured) for (const x of await allEntries()) if (x.featured && x.id !== e.id) await s.setJSON("e/" + x.id, { ...x, featured: false });
      await s.setJSON("e/" + e.id, e);
      return json({ ok: true, entry: e });
    }
    case "delete": {
      await s.delete("e/" + id);
      return json({ ok: true });
    }
    case "settings": {
      const old = await getSettings();
      await s.setJSON("settings", { liveActive: b.liveActive === undefined ? old.liveActive : !!b.liveActive, autoPublish: b.autoPublish === undefined ? old.autoPublish : !!b.autoPublish });
      return json({ ok: true, settings: await getSettings() });
    }
    case "import": {
      const rows = parseMt5(String(b.text || "").slice(0, 400000));
      if (!rows.length) return json({ error: "No trades found. Paste the MT5 History (Positions) table including its header row." }, 400);
      const account = b.account === "live" ? "live" : "demo";
      const { added, skipped } = await addTrades(rows, account, "import", false);
      return json({ ok: true, added, skipped, found: rows.length });
    }
    case "media-init": {
      const type = String(b.type || "");
      const size = Number(b.size);
      if (!MEDIA_TYPES.includes(type) || !(size > 0) || size > PART * MAX_PARTS) return json({ error: "Use WebP, JPEG, PNG, MP4, WebM or MOV, up to 300 MB." }, 400);
      const mid = Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
      await s.setJSON(`m/${mid}/meta`, { type, size, parts: Math.ceil(size / PART), partSize: PART, name: clean(b.name, 120), done: false, at: new Date().toISOString() });
      return json({ ok: true, id: mid, partSize: PART });
    }
    case "media-done": {
      const meta: any = await s.get(`m/${id}/meta`, { type: "json" });
      if (!meta) return json({ error: "Not found" }, 404);
      for (let i = 0; i < meta.parts; i++) if (!(await s.getMetadata(`m/${id}/${i}`))) return json({ error: `Part ${i + 1} is missing, upload again.` }, 400);
      meta.done = true;
      await s.setJSON(`m/${id}/meta`, meta);
      return json({ ok: true, url: `/api/media?id=${id}` });
    }
    case "media-delete": {
      const { blobs } = await s.list({ prefix: `m/${id}/` });
      for (const x of blobs) await s.delete(x.key);
      return json({ ok: true });
    }
  }
  return json({ error: "Unknown action" }, 400);
};

/** Reads the MT5 desktop History table (Positions view) copied with its header row, tab or comma separated.
 *  Columns: Time, Position, Symbol, Type, Volume, Price, S/L, T/P, Time, Price, Commission, Swap, Profit[, Comment]. */
export function parseMt5(text: string) {
  const lines = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  const split = (l: string) => (l.includes("\t") ? l.split("\t") : l.split(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/)).map((c) => c.replace(/^"|"$/g, "").trim());
  const hi = lines.findIndex((l) => /symbol/i.test(l) && /profit/i.test(l));
  if (hi < 0) return [];
  const H = split(lines[hi]).map((h) => h.toLowerCase());
  const all = (name: string) => H.map((h, i) => (h === name || h.startsWith(name) ? i : -1)).filter((i) => i >= 0);
  const times = all("time"), prices = all("price");
  const col = (n: string) => H.findIndex((h) => h === n || h.startsWith(n));
  const ci = { pos: H.findIndex((h) => /^(position|ticket|order)/.test(h)), sym: col("symbol"), type: col("type"), vol: col("volume"), com: col("commission"), swap: col("swap"), pnl: col("profit"), cmt: col("comment") };
  const n = (v?: string) => { const x = Number(String(v ?? "").replace(/\s/g, "").replace(/,(?=\d{3}\b)/g, "")); return Number.isFinite(x) && String(v ?? "").trim() !== "" ? x : null; };
  const out: any[] = [];
  for (const l of lines.slice(hi + 1)) {
    const c = split(l);
    const symbol = (c[ci.sym] || "").toUpperCase();
    const type = (c[ci.type] || "").toLowerCase();
    const profit = n(c[ci.pnl]);
    if (!/^[A-Z0-9._#-]{2,20}$/.test(symbol) || !/^(buy|sell)/.test(type) || profit === null) continue; // skips balance, totals and blank rows
    const pnl = Math.round((profit + (n(c[ci.com]) ?? 0) + (n(c[ci.swap]) ?? 0)) * 100) / 100;
    const tm = (c[times[1] ?? times[0]] || c[times[0]] || "").replace(/\./g, "-").replace(" ", "T");
    out.push({
      ticket: ci.pos >= 0 ? (c[ci.pos] || "").replace(/\D/g, "") : "",
      symbol, side: type.startsWith("buy") ? "buy" : "sell", volume: n(c[ci.vol]),
      entry: n(c[prices[0]]), exit: prices[1] !== undefined ? n(c[prices[1]]) : null, pnl,
      time: tm ? tm + "Z" : "", comment: ci.cmt >= 0 ? c[ci.cmt] || "" : "",
    });
  }
  return out;
}

export const config: Config = { path: "/api/admin-results" };
