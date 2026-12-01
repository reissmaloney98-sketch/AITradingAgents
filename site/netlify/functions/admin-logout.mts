import type { Config } from "@netlify/functions";
import { json } from "./_lib/util.mts";

export default async () =>
  json({ ok: true }, 200, { "set-cookie": "aita=; HttpOnly; Secure; SameSite=Strict; Path=/; Max-Age=0" });

export const config: Config = { path: "/api/admin-logout" };
