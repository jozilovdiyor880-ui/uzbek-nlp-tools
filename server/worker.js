// Translation server for the web page, run on Cloudflare Workers.
// It uses the open M2M100 model through the Workers AI binding, so it needs no key.
// Texts are neither stored nor logged.
const MODEL = "@cf/meta/m2m100-1.2b";
const LANGUAGES = ["uz", "ru", "en", "ko", "tr", "es", "fr", "it", "hi", "zh"];
const SITE = "https://jozilovdiyor880-ui.github.io";
const LIMIT = 2000; // characters in one request
const PIECE = 300; // the model loses the end of long texts

// Splits a line into sentences and joins short neighbours, up to PIECE characters.
export function split(line) {
  const sentences = line.match(/[^.!?…。！？।]+(?:[.!?…。！？।]+["'”»)]*\s*|$)|[.!?…。！？।]+\s*/gu) || [];
  const pieces = [];
  for (let sentence of sentences) {
    while (sentence.length > PIECE) {
      const space = sentence.lastIndexOf(" ", PIECE);
      const end = space > 0 ? space + 1 : PIECE;
      pieces.push(sentence.slice(0, end));
      sentence = sentence.slice(end);
    }
    const last = pieces.length - 1;
    if (last >= 0 && pieces[last].length + sentence.length <= PIECE) pieces[last] += sentence;
    else pieces.push(sentence);
  }
  return pieces;
}

async function translate(ai, text, from, to) {
  const lines = text.split("\n").map(split);
  if (lines.flat().length > 45) return null; // a free Worker may make 50 calls
  const join = to === "zh" ? "" : " ";
  const result = [];
  for (const pieces of lines) {
    const done = await Promise.all(pieces.map(async (piece) => {
      if (!/\p{L}/u.test(piece)) return piece.trim();
      const answer = await ai.run(MODEL, { text: piece.trim(), source_lang: from, target_lang: to });
      return answer.translated_text.trim();
    }));
    result.push(done.join(join));
  }
  return result.join("\n");
}

export default {
  async fetch(request, env) {
    const headers = {
      "Access-Control-Allow-Origin": SITE,
      "Access-Control-Allow-Headers": "Content-Type",
      "Access-Control-Allow-Methods": "POST",
      "Vary": "Origin",
    };
    const reply = (status, body) => Response.json(body, { status, headers });
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers });
    if (request.method !== "POST") return reply(405, { error: "method" });
    // Keeps other sites out; it does not stop a program that fakes the header.
    if (request.headers.get("Origin") !== SITE) return reply(403, { error: "origin" });
    if (env.LIMITER) {
      const key = request.headers.get("CF-Connecting-IP") || "unknown";
      if (!(await env.LIMITER.limit({ key })).success) return reply(429, { error: "busy" });
    }
    let body;
    try { body = await request.json(); } catch { return reply(400, { error: "input" }); }
    const { text, from, to } = body ?? {};
    if (typeof text !== "string" || !text.trim() || from === to || !LANGUAGES.includes(from) || !LANGUAGES.includes(to))
      return reply(400, { error: "input" });
    if (text.length > LIMIT) return reply(413, { error: "long" });
    try {
      const result = await translate(env.AI, text, from, to);
      return result === null ? reply(413, { error: "long" }) : reply(200, { text: result });
    } catch {
      return reply(503, { error: "model" }); // usually the free daily allowance is used up
    }
  },
};
