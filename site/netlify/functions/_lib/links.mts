import { createHmac, timingSafeEqual } from "node:crypto";
import { env } from "./util.mts";
import { FILES } from "./products.mts";

const sig = (p: string) => createHmac("sha256", env("ADMIN_SECRET")).update("dl:" + p).digest("base64url");

export function makeDownloadUrl(file: string, days = 14) {
  const e = Date.now() + days * 864e5;
  return `https://aitradingagents.dev/api/download?f=${file}&e=${e}&s=${sig(`${file}.${e}`)}`;
}

export function verifyDownload(file: string, e: string, s: string) {
  if (!(file in FILES) || !env("ADMIN_SECRET")) return false;
  if (!(Number(e) > Date.now())) return false;
  const a = Buffer.from(s || ""), b = Buffer.from(sig(`${file}.${e}`));
  return a.length === b.length && timingSafeEqual(a, b);
}
