import type { Config } from "@netlify/functions";
import { rstore } from "./_lib/results.mts";

/** Serves uploaded results media. Large files answer with byte ranges of at most 4 MB, which is how browsers stream video. */
const MAX = 4 * 1024 * 1024;

export default async (req: Request) => {
  const id = (new URL(req.url).searchParams.get("id") || "").replace(/[^\w-]/g, "");
  const s = rstore();
  const meta: any = id ? await s.get(`m/${id}/meta`, { type: "json" }) : null;
  if (!meta?.done) return new Response("Not found", { status: 404 });
  const size: number = meta.size, P: number = meta.partSize;
  const m = (req.headers.get("range") || "").match(/bytes=(\d*)-(\d*)/);
  let start = 0, end = size - 1, partial = false;
  if (m) {
    partial = true;
    if (m[1] === "" && m[2]) start = Math.max(0, size - Number(m[2]));
    else { start = Number(m[1]); if (m[2]) end = Math.min(Number(m[2]), size - 1); }
    if (start >= size || start > end) return new Response(null, { status: 416, headers: { "content-range": `bytes */${size}` } });
  } else if (size > MAX) partial = true;
  if (end - start + 1 > MAX) end = start + MAX - 1;
  const out = new Uint8Array(end - start + 1);
  let off = 0;
  for (let p = Math.floor(start / P); p <= Math.floor(end / P); p++) {
    const buf = (await s.get(`m/${id}/${p}`, { type: "arrayBuffer" })) as ArrayBuffer | null;
    if (!buf) return new Response("Missing part", { status: 500 });
    const a = Math.max(start, p * P) - p * P, z = Math.min(end, p * P + buf.byteLength - 1) - p * P;
    out.set(new Uint8Array(buf, a, z - a + 1), off);
    off += z - a + 1;
  }
  const h: Record<string, string> = {
    "content-type": meta.type, "accept-ranges": "bytes", "content-length": String(out.byteLength),
    "cache-control": "public, max-age=31536000, immutable", "x-content-type-options": "nosniff",
  };
  if (partial) h["content-range"] = `bytes ${start}-${end}/${size}`;
  return new Response(out, { status: partial ? 206 : 200, headers: h });
};

export const config: Config = { path: "/api/media" };
