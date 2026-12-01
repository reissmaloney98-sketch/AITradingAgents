import type { Config } from "@netlify/functions";
import { json } from "./_lib/util.mts";
import { partnerFromReq, statsFor, SITE, TIERS } from "./_lib/partners.mts";

export default async (req: Request) => {
  const p = await partnerFromReq(req);
  if (!p) return json({ error: "Unauthorised" }, 401);
  const s = await statsFor(p);
  return json({ name: p.name, email: p.email, ref: p.ref, trusted: !!p.trusted, link: `${SITE}/?ref=${p.ref}`,
    tiers: s.customPct ? [{ upTo: null, pct: s.customPct }] : TIERS.map((t) => ({ upTo: t.upTo === Infinity ? null : t.upTo, pct: t.pct })), ...s });
};
export const config: Config = { path: "/api/partner-me" };
