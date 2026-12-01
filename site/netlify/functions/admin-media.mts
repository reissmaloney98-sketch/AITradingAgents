import { getStore } from "@netlify/blobs";
import type { Config } from "@netlify/functions";
import { clean, isAdmin, json } from "./_lib/util.mts";

/** Social Media Video Library (admin only, private). Metadata at v/<id>; files at f/<fileId>/meta + f/<fileId>/<part>.
 *  Files upload in 4 MB parts because a function request is capped at 6 MB. Nothing here is public or auto-posted. */
const PART = 4 * 1024 * 1024;
const MAX_PARTS = 125; // 500 MB
const VIDEO = ["video/mp4", "video/quicktime", "video/webm", "video/x-m4v"];
const IMAGE = ["image/webp", "image/jpeg", "image/png"];
export const CATEGORIES = [
  "How AI Trading Agents Work", "How the Trading Copier Works", "Agent Dashboard Explainers", "Demo Account Trading Results",
  "Live Trading Results", "Getting Started Tutorials", "Partnership Programme Explainers", "Promotional & Advertising Videos", "Platform Features & Updates",
];
const PLATFORMS = ["TikTok", "Instagram Reels", "YouTube Shorts", "Other"];
const STATUS = ["draft", "ready", "published"];
const store = () => getStore({ name: "media-library", consistency: "strong" });
const id = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
const fid = (v: unknown) => clean(v, 40).replace(/[^\w-]/g, "");

async function dropFile(f: string) {
  if (!f) return;
  const s = store();
  const { blobs } = await s.list({ prefix: `f/${f}/` });
  for (const b of blobs) await s.delete(b.key);
}

function normalise(b: any, prev?: any) {
  const now = new Date().toISOString();
  const txt = (v: unknown, n: number) => String(v ?? "").replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f<>]/g, "").trim().slice(0, n); // keeps line breaks for captions
  return {
    id: prev?.id || id(),
    title: clean(b.title, 140),
    description: txt(b.description, 2000),
    category: CATEGORIES.includes(b.category) ? b.category : CATEGORIES[7],
    tags: (Array.isArray(b.tags) ? b.tags : String(b.tags || "").split(",")).map((t: unknown) => clean(t, 40)).filter(Boolean).slice(0, 20),
    platforms: (Array.isArray(b.platforms) ? b.platforms : []).filter((p: string) => PLATFORMS.includes(p)),
    status: STATUS.includes(b.status) ? b.status : "draft",
    postTitle: clean(b.postTitle, 150),
    tiktokCaption: txt(b.tiktokCaption, 2200),
    instagramCaption: txt(b.instagramCaption, 2200),
    hashtags: txt(b.hashtags, 600),
    cta: clean(b.cta, 200),
    link: /^https:\/\/aitradingagents\.dev(\/[\w\-./#?=&%]*)?$/.test(String(b.link || "")) ? String(b.link) : "https://aitradingagents.dev/",
    fileId: fid(b.fileId) || prev?.fileId || "",
    thumbId: fid(b.thumbId) || prev?.thumbId || "",
    duration: Number.isFinite(Number(b.duration)) ? Math.round(Number(b.duration) * 10) / 10 : prev?.duration ?? null,
    width: Number(b.width) || prev?.width || null,
    height: Number(b.height) || prev?.height || null,
    size: Number(b.size) || prev?.size || null,
    fileName: clean(b.fileName, 160) || prev?.fileName || "",
    createdAt: prev?.createdAt || now,
    updatedAt: now,
  };
}

export default async (req: Request) => {
  if (!isAdmin(req)) return json({ error: "Unauthorised" }, 401);
  const s = store();
  const u = new URL(req.url);

  if (req.method === "GET") {
    const { blobs } = await s.list({ prefix: "v/" });
    const out: any[] = [];
    for (const { key } of blobs) { const v = await s.get(key, { type: "json" }); if (v) out.push(v); }
    out.sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1));
    return json({ videos: out, categories: CATEGORIES, platforms: PLATFORMS });
  }

  if (req.method === "PUT") {
    const f = fid(u.searchParams.get("file"));
    const part = Number(u.searchParams.get("part"));
    const meta: any = f ? await s.get(`f/${f}/meta`, { type: "json" }) : null;
    if (!meta || meta.done || !Number.isInteger(part) || part < 0 || part >= meta.parts) return json({ error: "Bad upload" }, 400);
    const buf = await req.arrayBuffer();
    if (!buf.byteLength || buf.byteLength > PART) return json({ error: "Part too large" }, 413);
    await s.set(`f/${f}/${part}`, buf);
    return json({ ok: true });
  }

  if (req.method !== "POST") return json({ error: "Method not allowed" }, 405);
  let b: any = {};
  try { b = await req.json(); } catch {}

  switch (b.action) {
    case "file-init": {
      const type = String(b.type || ""), size = Number(b.size);
      const okType = b.kind === "thumb" ? IMAGE.includes(type) : VIDEO.includes(type);
      if (!okType) return json({ error: b.kind === "thumb" ? "Thumbnail must be WebP, JPEG or PNG." : "Use an MP4, MOV, M4V or WebM video." }, 400);
      if (!(size > 0) || size > PART * MAX_PARTS) return json({ error: "Videos can be up to 500 MB." }, 400);
      const f = id();
      await s.setJSON(`f/${f}/meta`, { type, size, parts: Math.ceil(size / PART), partSize: PART, done: false, at: new Date().toISOString() });
      return json({ ok: true, fileId: f, partSize: PART });
    }
    case "file-done": {
      const f = fid(b.fileId);
      const meta: any = await s.get(`f/${f}/meta`, { type: "json" });
      if (!meta) return json({ error: "Upload not found" }, 404);
      for (let i = 0; i < meta.parts; i++) if (!(await s.getMetadata(`f/${f}/${i}`))) return json({ error: `Part ${i + 1} of ${meta.parts} is missing. Upload again.` }, 400);
      meta.done = true;
      await s.setJSON(`f/${f}/meta`, meta);
      return json({ ok: true });
    }
    case "file-cancel": {
      await dropFile(fid(b.fileId));
      return json({ ok: true });
    }
    case "save": {
      const prev: any = b.id ? await s.get("v/" + fid(b.id), { type: "json" }) : null;
      const v = normalise(b.video || {}, prev);
      if (!v.title) return json({ error: "Add a title." }, 400);
      if (!v.fileId) return json({ error: "Upload a video first." }, 400);
      const fm: any = await s.get(`f/${v.fileId}/meta`, { type: "json" });
      if (!fm?.done) return json({ error: "The video upload hasn't finished." }, 400);
      await s.setJSON("v/" + v.id, v);
      // replaced files are removed so storage doesn't fill with old copies
      if (prev && prev.fileId && prev.fileId !== v.fileId) await dropFile(prev.fileId);
      if (prev && prev.thumbId && prev.thumbId !== v.thumbId) await dropFile(prev.thumbId);
      return json({ ok: true, video: v });
    }
    case "delete": {
      const k = "v/" + fid(b.id);
      const v: any = await s.get(k, { type: "json" });
      if (!v) return json({ error: "Not found" }, 404);
      await dropFile(v.fileId); await dropFile(v.thumbId);
      await s.delete(k);
      return json({ ok: true });
    }
  }
  return json({ error: "Unknown action" }, 400);
};

export const config: Config = { path: "/api/admin-media" };
