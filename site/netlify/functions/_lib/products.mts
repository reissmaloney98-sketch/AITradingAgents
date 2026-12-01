/** One-time products. Each package has its own zip and its own manual. Keep in sync with PRODUCTS in public/checkout.html and the prices on pricing.html.
 *  files: release-store keys the buyer gets emailed (zip + manual). Old records without `product` are the bundle. */
export type ProductId = "bundle" | "agents" | "copier";
export const PRODUCTS: Record<ProductId, { name: string; gbp: number; usd: number; zip: string; manual: string; zipName: string; manualName: string }> = {
  bundle: { name: "All-in-One", gbp: 249, usd: 335, zip: "zip", manual: "manual", zipName: "AI-Trading-Agents-All-in-One.zip", manualName: "AI_Trading_Agents_All-in-One_Manual.md" },
  agents: { name: "AI Agents", gbp: 199, usd: 268, zip: "zip-agents", manual: "manual-agents", zipName: "AI-Trading-Agents-AI-Agents.zip", manualName: "AI_Trading_Agents_AI-Agents_Manual.md" },
  copier: { name: "Signal Copier", gbp: 79, usd: 106, zip: "zip-copier", manual: "manual-copier", zipName: "AI-Trading-Agents-Signal-Copier.zip", manualName: "AI_Trading_Agents_Signal_Copier_Manual.md" },
};
export const productOf = (id: unknown): ProductId => (typeof id === "string" && id in PRODUCTS ? (id as ProductId) : "bundle");

/** Every file key that can be downloaded, with the name and type it is served as. */
export const FILES: Record<string, { name: string; type: string }> = {
  zip: { name: PRODUCTS.bundle.zipName, type: "application/zip" },
  "zip-agents": { name: PRODUCTS.agents.zipName, type: "application/zip" },
  "zip-copier": { name: PRODUCTS.copier.zipName, type: "application/zip" },
  manual: { name: PRODUCTS.bundle.manualName, type: "text/markdown; charset=utf-8" },
  "manual-agents": { name: PRODUCTS.agents.manualName, type: "text/markdown; charset=utf-8" },
  "manual-copier": { name: PRODUCTS.copier.manualName, type: "text/markdown; charset=utf-8" },
};
