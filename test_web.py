"""Checks that the web page converts text exactly like the Python library."""
import json
import random
import shutil
import subprocess
import unittest
from pathlib import Path

import build_web
import uzbek_nlp
from uzbek_loanwords import SHORT_WORDS, STEMS

FUNCTIONS = {
    "normalizeApostrophes": uzbek_nlp.normalize_apostrophes,
    "toCyrillic": uzbek_nlp.to_cyrillic,
    "toLatin": uzbek_nlp.to_latin,
    "toNewLatin": uzbek_nlp.to_new_latin,
    "detectScript": uzbek_nlp.detect_script,
}
SCRIPT = """
const web = require("./docs/converter.js");
const { names, texts } = JSON.parse(require("fs").readFileSync(0, "utf8"));
const results = names.map((name) => texts.map((text) => web[name](text)));
process.stdout.write(JSON.stringify(results));
"""


def sample_texts():
    texts = [
        "", "O'zbekiston Respublikasi", "'katta tog' bor'", "'Salom' dedi, ma'no",
        "'tog‘' 'tog''", "Is'hoq YO'L SHAHAR", "ШАҲАР Исҳоқ объект маъюс", "İstanbul ıſ\u212a 😀 ß",
    ]
    for latin, cyrillic in {**STEMS, **SHORT_WORDS}.items():
        for suffix in ("", "da", "larimizdan", "a", "ka"):
            texts += [latin + suffix, latin.capitalize() + suffix, latin.upper() + suffix]
        texts += [cyrillic, cyrillic.capitalize(), cyrillic.upper()]
    rng = random.Random(1)
    parts = list("abdefghijklmnopqrstuvxyzABEGHOSTYZ'‘’ʻ  \n.5-") + [
        "sh", "o'", "g'", "yo", "ye", "ts", "tsiya", "s'h", "rol", "sirk", "ö", "ğ", "ş", "ç", "Ö", "Ş", "ç", "o\u0308", "s\u0327", "ș",
    ]
    cyrillic_parts = list("абвгдеёжзийклмнопрстуфхцчшщъыьэюяўқғҳАЕЁЖОЦЧШЪЬЯЎҒҲ  .")
    for _ in range(3000):
        texts.append("".join(rng.choices(parts, k=12)))
        texts.append("".join(rng.choices(cyrillic_parts, k=12)))
        texts.append("".join(rng.choices(parts + cyrillic_parts, k=12)))
    return texts


class TestWeb(unittest.TestCase):
    def test_loanwords_are_up_to_date(self):
        self.assertEqual(
            build_web.TARGET.read_text(encoding="utf-8"),
            build_web.render(),
            "Run: python build_web.py",
        )

    @unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
    def test_same_results_as_python(self):
        texts = sample_texts()
        output = subprocess.run(
            ["node", "-e", SCRIPT],
            input=json.dumps({"names": list(FUNCTIONS), "texts": texts}),
            capture_output=True, check=True, encoding="utf-8",
            cwd=Path(__file__).parent,
        ).stdout
        for (name, function), results in zip(FUNCTIONS.items(), json.loads(output)):
            for text, result in zip(texts, results):
                if function(text) != result:
                    self.fail(f"{name}({text!r}): {result!r}, Python: {function(text)!r}")


if __name__ == "__main__":
    unittest.main()
