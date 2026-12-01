import type { Config } from "@netlify/functions";
import { allEntries, getSettings, isLive, publicView } from "./_lib/results.mts";

/** Public, read-only. Only published entries whose scheduled time has passed. CORS is open so the buyer's local dashboard can show "new update" badges. */
export default async (req: Request) => {
  const now = Date.now();
  const settings = await getSettings();
  const list = (await allEntries()).filter((e) => isLive(e, now) && (settings.liveActive || e.account !== "live"));
  const u = new URL(req.url);
  const body = u.searchParams.get("latest")
    ? { latest: list[0] ? { id: list[0].id, title: list[0].title, date: list[0].date } : null }
    : { entries: list.map(publicView), liveActive: settings.liveActive, generatedAt: new Date(now).toISOString() };
  return new Response(JSON.stringify(body), {
    headers: {
      "content-type": "application/json",
      "cache-control": "public, max-age=0, must-revalidate",
      "netlify-cdn-cache-control": "public, max-age=60, stale-while-revalidate=300",
      "access-control-allow-origin": "*",
    },
  });
};

export const config: Config = { path: "/api/results" };
