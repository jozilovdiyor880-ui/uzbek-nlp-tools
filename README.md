# uzbek-nlp-tools

A lightweight, dependency-free Python library for Uzbek text normalization, apostrophe standardization, and conversion between Cyrillic, the 1995 Latin alphabet and the new Latin alphabet (`ö`, `ğ`, `ş`, `ç`).

**[Try it in your browser](https://jozilovdiyor880-ui.github.io/uzbek-nlp-tools/)**, no installation needed.

## Features

- **Apostrophe Normalization:** Standardizes inconsistent Uzbek apostrophes (`o'`, `g'`, `o‘`, `g‘`, and *tutuq belgisi* `’`) without touching quotation marks.
- **Latin ↔ Cyrillic Transliteration:** Converts in both directions, including digraphs (`sh`, `ch`, `ya`, `yo`, `yu`, `ye`), `e`/`э`, capital letters and common loanwords.
- **New Alphabet:** Converts to and from the Latin alphabet set by [law O‘RQ-1184](https://lex.uz/docs/8548754) of 21 October 2026.
- **Script Detection:** Tells whether a text is Latin, Cyrillic or mixed.
- **Command Line Tool:** Converts text and files without writing any code.
- **Text Cleaning:** Removes redundant whitespace and formats raw Uzbek text for NLP pipelines and LLM preprocessing.

## Installation

Requires Python 3.10 or newer.

```bash
pip install uzbek-nlp-tools
```

To install the latest development version instead:

```bash
pip install git+https://github.com/jozilovdiyor880-ui/uzbek-nlp-tools.git
```

## Usage

```python
from uzbek_nlp import normalize_apostrophes, to_cyrillic, to_latin, to_new_latin, detect_script, clean_text

print(normalize_apostrophes("O'zbekiston g'alaba ma'no"))
# O‘zbekiston g‘alaba ma’no

print(to_cyrillic("O'zbekiston Respublikasi"))
# Ўзбекистон Республикаси

print(to_cyrillic("Ertaga maktabga boraman"))
# Эртага мактабга бораман

print(clean_text("  Salom    dunyo!  "))
# Salom dunyo!

print(to_latin("Ўзбекистон Республикаси"))
# O‘zbekiston Respublikasi

print(to_new_latin("O'zbekistonning go'zal shahri"))
# Özbekistonning gözal şahri

print(to_cyrillic("Özbekistonning gözal şahri"))
# Ўзбекистоннинг гўзал шаҳри

print(detect_script("Салом"))
# cyrillic
```

### Command line

```bash
uzbek-nlp cyrillic "O'zbekiston"      # Ўзбекистон
uzbek-nlp latin "Салом дунё"          # Salom dunyo
uzbek-nlp new-latin "Шаҳар"           # Şahar
uzbek-nlp latin < kirill.txt > lotin.txt
```

The commands are `cyrillic`, `latin`, `new-latin`, `clean` and `detect`.

## Web page

The online converter, [Özbekça tarjimon](https://jozilovdiyor880-ui.github.io/uzbek-nlp-tools/),
runs entirely in the browser, so the text is not sent anywhere. It also
converts Word, Excel and PowerPoint files (`.docx`, `.xlsx`, `.pptx`) and keeps their formatting. Text from a PDF
is saved as a Word file; [pdf.js](https://mozilla.github.io/pdf.js/) reads the PDF. For translating into other
languages it opens Google Translate with the text filled in. The source is in the
[docs](https://github.com/jozilovdiyor880-ui/uzbek-nlp-tools/tree/main/docs) folder.
Its rules mirror the Python code, and `test_web.py` checks
that both give the same results (this test needs Node.js).

## Limitations

Some loanwords lose information in the Latin script (`sirk` is `цирк`, `obyekt`
is `объект`). Common ones are listed in [uzbek_loanwords.py](https://github.com/jozilovdiyor880-ui/uzbek-nlp-tools/blob/main/uzbek_loanwords.py)
and are converted correctly, also with suffixes: `aprelda` becomes `апрелда`.

Loanwords missing from that list follow the general rules, so `ц`, `ь` and `ъ`
may be lost. To add a word, add one line with its Latin and Cyrillic
spelling, then run `python build_web.py` to update the web page.

The law on the new alphabet lists its letters, but detailed spelling rules had
not been published when this version was written. The apostrophe in words such as
`Is’hoq` is therefore kept.

## Running tests

The tests use Python's built-in `unittest`, so nothing needs to be installed:

```bash
python -m unittest discover -p "test_*.py"
```

The same tests run automatically on GitHub Actions for every push and pull request to `main`.

## Releasing a new version

1. Update `__version__` in `uzbek_nlp.py` and merge it to `main`.
2. Publish a GitHub release whose tag is the version with a `v`, e.g. `v0.3.0`.

GitHub Actions then tests the package and uploads it to PyPI.

## License

This project is licensed under the MIT License. See [LICENSE](https://github.com/jozilovdiyor880-ui/uzbek-nlp-tools/blob/main/LICENSE) for details.
