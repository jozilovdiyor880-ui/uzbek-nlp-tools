import json
import shutil
import subprocess
import unittest
from pathlib import Path

SCRIPT = """
import worker, { split } from "./server/worker.js";
const SITE = "https://jozilovdiyor880-ui.github.io";
const AI = { run: async (_, { text, source_lang, target_lang }) => {
  if (text.includes("xato")) throw new Error("used up");
  return { translated_text: `${source_lang}-${target_lang}:${text}` };
} };
const send = async (body, { origin = SITE, method = "POST", ok = true } = {}) => {
  const request = new Request("https://w.dev/", { method, headers: { Origin: origin },
    body: method === "POST" ? (typeof body === "string" ? body : JSON.stringify(body)) : undefined });
  const response = await worker.fetch(request, { AI, LIMITER: { limit: async () => ({ success: ok }) } });
  return [response.status, response.status === 204 ? null : await response.json()];
};
const text = "Salom. Yaxshimisiz?\\n\\n12:30\\n" + "a".repeat(290) + ". Ha.";
const long = "So'z ".repeat(200);
console.log(JSON.stringify({
  good: await send({ text, from: "uz", to: "en" }),
  same: await send({ text, from: "uz", to: "uz" }),
  unknown: await send({ text, from: "uz", to: "xx" }),
  broken: await send("{"),
  nothing: await send("null"),
  long: await send({ text: "a".repeat(2001), from: "uz", to: "en" }),
  many: await send({ text: "a\\n".repeat(50), from: "uz", to: "en" }),
  other: await send({ text, from: "uz", to: "en" }, { origin: "https://evil.example" }),
  busy: await send({ text, from: "uz", to: "en" }, { ok: false }),
  failed: await send({ text: "xato", from: "uz", to: "en" }),
  get: await send(null, { method: "GET" }),
  options: await send(null, { method: "OPTIONS" }),
  whole: split(long).join("") === long && split(long).every((piece) => piece.length <= 301),
}));
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
class TestServer(unittest.TestCase):
    def test_answers(self):
        result = json.loads(subprocess.run(
            ["node", "--input-type=module", "-e", SCRIPT], capture_output=True, check=True,
            encoding="utf-8", cwd=Path(__file__).parent,
        ).stdout)
        status, body = result.pop("good")
        self.assertEqual(status, 200)
        self.assertEqual(body["text"].split("\n"), [
            "uz-en:Salom. Yaxshimisiz?", "", "12:30", "uz-en:" + "a" * 290 + ". Ha.",
        ])
        self.assertTrue(result.pop("whole"))
        self.assertEqual({name: answer[0] for name, answer in result.items()}, {
            "same": 400, "unknown": 400, "broken": 400, "nothing": 400, "long": 413, "many": 413,
            "other": 403, "busy": 429, "failed": 503, "get": 405, "options": 204,
        })


if __name__ == "__main__":
    unittest.main()
