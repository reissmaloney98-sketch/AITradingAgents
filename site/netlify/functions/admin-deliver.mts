import { getStore } from "@netlify/blobs";
import type { Config } from "@netlify/functions";
import { clean, isAdmin, json } from "./_lib/util.mts";
import { sendMail } from "./_lib/mail.mts";
import { makeDownloadUrl } from "./_lib/links.mts";
import { PRODUCTS, productOf } from "./_lib/products.mts";

const SUBJECT = (name: string) => `Your AI Trading Agents ${name} download and setup manual`;
const body = (name: string, zipName: string, zip: string, manual: string, extra: string) => `Hi,

Thank you for your purchase of AI Trading Agents ${name}.

Your downloads (links are valid for 14 days):

1. The software (${zipName}):
${zip}

2. The complete setup and user manual:
${manual}

Start with the "Read first" section of the manual, then follow the install steps for your computer.${extra}

Please remember:
- Start on a demo account. No profit is promised or implied.
- We will never ask for your broker password, API keys or Telegram login.

If a link has expired or anything does not work, reply to this email or contact hello@aitradingagents.dev.

Thanks,
AI Trading Agents`;

export default async (req: Request) => {
  if (req.method !== "POST") return json({ error: "Method not allowed" }, 405);
  if (!isAdmin(req)) return json({ error: "Unauthorised" }, 401);
  let b: any = {};
  try { b = await req.json(); } catch {}
  const key = clean(b.key, 200);
  if (!key.startsWith("sub/payment/")) return json({ error: "Bad key" }, 400);

  const records = getStore("records");
  const r: any = await records.get(key, { type: "json" });
  if (!r) return json({ error: "Not found" }, 404);
  if (r.emailSentAt) return json({ error: "Already sent on " + r.emailSentAt }, 409);
  if (!["verified", "delivered"].includes(r.status)) {
    return json({ error: "Tick Verified first, after you have checked the payment" }, 400);
  }

  const release = getStore("release");
  const P = PRODUCTS[productOf(r.product)];
  const [zip, manual] = await Promise.all([release.get(P.zip, { type: "arrayBuffer" }), release.get(P.manual, { type: "arrayBuffer" })]);
  if (!zip || !manual) return json({ error: `Software files for ${P.name} are not uploaded yet (${P.zip}, ${P.manual})` }, 500);

  const extra = productOf(r.product) === "copier"
    ? "\n\nThe Signal Copier copies trade signals from Telegram channels you choose into MetaTrader 5. You log in to Telegram yourself on your own computer; your login never leaves it."
    : productOf(r.product) === "agents"
      ? "\n\nThis package is the AI agents and dashboards. The Telegram Signal Copier is not included; to add it later, reply to this email and you pay only the difference to the All-in-One."
      : "";
  const ok = await sendMail({ to: r.email, subject: SUBJECT(P.name), text: body(P.name, P.zipName, makeDownloadUrl(P.zip), makeDownloadUrl(P.manual), extra) });
  if (!ok) return json({ error: "Email could not be sent. Check the function log." }, 502);

  const now = new Date().toISOString();
  r.emailSentAt = now;
  r.deliveredProduct = productOf(r.product);
  r.status = "delivered";
  r.statusAt = now;
  await records.setJSON(key, r);
  return json({ ok: true, sentAt: now });
};

export const config: Config = { path: "/api/admin-deliver" };
