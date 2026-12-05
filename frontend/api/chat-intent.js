import { createHash } from "node:crypto";

export default async function handler(req, res) {
  if (req.method !== "POST") return res.status(405).end();
  const key = req.headers["x-goog-api-key"];
  if (typeof key !== "string" || createHash("sha256").update(key).digest("hex") !== process.env.AIRA_MODEL_KEY_HASH) {
    return res.status(401).end();
  }
  const upstream = await fetch("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent", {
    method: "POST",
    headers: { "Content-Type": "application/json", "x-goog-api-key": key },
    body: JSON.stringify(req.body),
    signal: AbortSignal.timeout(15000),
  });
  res.setHeader("Cache-Control", "no-store");
  res.status(upstream.status).json(await upstream.json());
}
