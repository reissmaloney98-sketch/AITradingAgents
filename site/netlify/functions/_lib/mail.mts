import nodemailer from "nodemailer";
import { env } from "./util.mts";

type Attachment = { filename: string; content: Buffer };

// Zoho serves mail from different hosts by region. This account is in the EU data center.
const DEFAULT_HOSTS = ["smtp.zoho.eu", "smtp.zoho.com", "smtppro.zoho.eu", "smtppro.zoho.com"];

// Returns true only if the email was accepted for sending.
export async function sendMail(opts: { to: string; subject: string; text: string; attachments?: Attachment[] }): Promise<boolean> {
  const user = env("SMTP_USER").trim();
  const pass = env("SMTP_PASS").trim();
  if (!user || !pass) { console.warn("sendMail skipped: SMTP_USER/SMTP_PASS not set"); return false; }
  const hosts = env("SMTP_HOST").trim() ? [env("SMTP_HOST").trim()] : DEFAULT_HOSTS;

  for (const host of hosts) {
    try {
      const t = nodemailer.createTransport({ host, port: 465, secure: true, auth: { user, pass }, connectionTimeout: 8000, greetingTimeout: 8000 });
      await t.sendMail({ from: `"AI Trading Agents" <${user}>`, to: opts.to, subject: opts.subject, text: opts.text, attachments: opts.attachments });
      console.log(`sendMail: sent via ${host} to ${opts.to}`);
      return true;
    } catch (err: any) {
      console.error(`sendMail failed on ${host}: ${err?.code || ""} ${err?.response || err?.message || err}`);
      // Only move on to the next server if we could not log in or connect.
      // Any other error (e.g. a policy block) means the login worked, so stop.
      if (!["EAUTH", "ECONNECTION", "ETIMEDOUT", "ESOCKET", "EDNS"].includes(err?.code)) return false;
    }
  }
  return false;
}
