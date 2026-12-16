# uzbek-nlp-tools

A lightweight, dependency-free Python library for Uzbek text normalization, apostrophe standardization, and Latin-to-Cyrillic script conversion.

## Features

- **Apostrophe Normalization:** Standardizes inconsistent Uzbek apostrophes (`o'`, `g'`, `o‘`, `g‘`, and *tutuq belgisi* `’`).
- **Latin-to-Cyrillic Transliteration:** Accurately converts Uzbek Latin text into Cyrillic script, including digraphs (`sh`, `ch`, `ng`, `ya`, `yo`, `yu`, `ye`).
- **Text Cleaning:** Removes redundant whitespace and formats raw Uzbek text for NLP pipelines and LLM preprocessing.

## Installation

Clone the repository and import the module directly:

```bash
git clone https://github.com/jozilovdiyor880-ui/uzbek-nlp-tools.git
cd uzbek-nlp-tools
```

Then use it in Python:

```python
from uzbek_nlp import normalize_apostrophes, to_cyrillic, clean_text
```

## Usage

```python
from uzbek_nlp import normalize_apostrophes, to_cyrillic, clean_text

print(normalize_apostrophes("O'zbekiston g'alaba ma'no"))
# O‘zbekiston g‘alaba ma’no

print(to_cyrillic("O'zbekiston Respublikasi"))
# Ўзбекистон Республикаси

print(to_cyrillic("Ertaga maktabga boraman"))
# Эртага мактабга бораман

print(clean_text("  Salom    dunyo!  "))
# Salom dunyo!
```

## Running tests

The tests use Python's built-in `unittest`, so nothing needs to be installed:

```bash
python -m unittest discover -p "test_*.py"
```

The same tests run automatically on GitHub Actions for every push and pull request to `main`.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
