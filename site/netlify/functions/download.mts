import { getStore } from "@netlify/blobs";
import type { Config } from "@netlify/functions";
import { verifyDownload } from "./_lib/links.mts";
import { FILES } from "./_lib/products.mts";


export default async (req: Request) => {
  const u = new URL(req.url);
  const f = u.searchParams.get("f") || "";
  if (!verifyDownload(f, u.searchParams.get("e") || "", u.searchParams.get("s") || "")) {
    return new Response("This download link is invalid or has expired. Email hello@aitradingagents.dev for a new one.", { status: 403 });
  }
  const data = await getStore("release").get(f, { type: "arrayBuffer" });
  if (!data) return new Response("File not found", { status: 404 });
  return new Response(data, {
    headers: {
      "content-type": FILES[f].type,
      "content-disposition": `attachment; filename="${FILES[f].name}"`,
      "cache-control": "no-store",
    },
  });
};

export const config: Config = { path: "/api/download" };
