"""Lightweight tools for Uzbek text: apostrophes, cleaning, Latin <-> Cyrillic."""
import argparse
import re
import sys

from uzbek_loanwords import SHORT_WORDS, STEMS

__version__ = "0.3.1"

# Every character people type for the letters o‘/g‘ and for tutuq belgisi.
APOSTROPHES = "'`´‘’ʻʼ"

# Internal placeholders, so that a letter mark, a tutuq belgisi and an ordinary
# quotation mark stay distinguishable until the final text is built.
_LETTER_MARK = "\ue000"
_TUTUQ = "\ue001"

_LATIN_PAIRS = {
    "o" + _LETTER_MARK: "ў", "g" + _LETTER_MARK: "ғ",
    "sh": "ш", "ch": "ч", "ya": "я", "yo": "ё", "yu": "ю", "ye": "е",
    "tsiya": "ция", "tsion": "цион",
}
LATIN_TO_CYRILLIC = {
    **_LATIN_PAIRS,
    "a": "а", "b": "б", "d": "д", "e": "е", "f": "ф", "g": "г", "h": "ҳ",
    "i": "и", "j": "ж", "k": "к", "l": "л", "m": "м", "n": "н", "o": "о",
    "p": "п", "q": "қ", "r": "р", "s": "с", "t": "т", "u": "у", "v": "в",
    "x": "х", "y": "й", "z": "з",
    _TUTUQ: "ъ",
}

CYRILLIC_TO_LATIN = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "j", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "x", "ц": "s", "ч": "ch", "ш": "sh", "щ": "sh", "ъ": "’",
    "ы": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya", "ў": "o‘", "қ": "q",
    "ғ": "g‘", "ҳ": "h",
}
_CYRILLIC_VOWELS = "аеёиоуўыэюя"

# Without ASCII, "i" would also match the Turkish İ, which is not in the tables.
_LATIN_FLAGS = re.IGNORECASE | re.ASCII

# The first alternative keeps yo‘l as y + o‘ + l instead of yo + l.
_LATIN_TOKEN = re.compile(
    f"y(?=o{_LETTER_MARK})|"
    + "|".join(sorted(LATIN_TO_CYRILLIC, key=len, reverse=True)),
    _LATIN_FLAGS,
)


def _any_of(words):
    return "|".join(sorted(words, key=len, reverse=True))


_LOANWORDS = {**STEMS, **SHORT_WORDS}
_SUFFIX = (
    "(?:lar|ning|ni|ga|ka|dagi|dan|da|gacha|kacha|cha|imiz|ingiz|im|ing|i|"
    "chi|lik|li|siz|dir|mi|dek|day)"
)
_LATIN_CHAR = f"[a-z{_LETTER_MARK}{_TUTUQ}]"
_LOANWORD = re.compile(
    f"(?<!{_LATIN_CHAR})(?:{_any_of(STEMS)}|"
    f"(?:{_any_of(SHORT_WORDS)})(?={_SUFFIX}{{0,5}}(?!{_LATIN_CHAR})))",
    _LATIN_FLAGS,
)
# After these letters the Latin "e" is written "е", not "э".
_CONSONANTS = "bcdfghjklmnpqrstvwxyzбвгджзйклмнпрстфхцчшщғқҳ"
_LATIN_E = re.compile(f"(?<![{_CONSONANTS}{_CONSONANTS.upper()}])[eE]")

_CYRILLIC_LETTER = re.compile("[" + "".join(CYRILLIC_TO_LATIN) + "]", re.IGNORECASE)
_LATIN_LETTER = re.compile("[a-zA-Z]")


def _mark_apostrophes(text: str) -> str:
    """Replaces Uzbek apostrophes with placeholders, leaving quotes untouched."""

    def is_latin(i):
        return 0 <= i < len(text) and _LATIN_LETTER.match(text[i]) is not None

    def is_word(i):
        return 0 <= i < len(text) and text[i].isalnum() and text[i] not in APOSTROPHES

    def closes_later(i):
        """Is there another word-final apostrophe on this line?"""
        for j in range(i + 1, len(text)):
            if text[j] == "\n":
                return False
            if text[j] in APOSTROPHES and is_latin(j - 1) and not is_word(j + 1):
                return True
        return False

    result = []
    quote_open = False
    for i, char in enumerate(text):
        if char == "\n":
            quote_open = False
        if char not in APOSTROPHES:
            result.append(char)
        elif not is_latin(i - 1):
            # Opening quote ('salom'), or a sign such as 5' - not Uzbek spelling.
            if not is_word(i - 1) and is_word(i + 1):
                quote_open = True
            result.append(char)
        else:
            after_o_or_g = text[i - 1] in "oOgG"
            if quote_open and not is_word(i + 1):
                # 'tog' bor' - the last word-final apostrophe closes the quote.
                if not after_o_or_g or not closes_later(i):
                    quote_open = False
                    result.append(char)
                    continue
            result.append(_LETTER_MARK if after_o_or_g else _TUTUQ)
    return "".join(result)


def normalize_apostrophes(text: str) -> str:
    """Standardizes Uzbek apostrophes (o‘, g‘, tutuq belgisi ’).

    Single quotation marks around words are left as they are.
    """
    return _mark_apostrophes(text).replace(_LETTER_MARK, "‘").replace(_TUTUQ, "’")


def _convert_loanword(match):
    latin = match.group()
    cyrillic = _LOANWORDS[latin.lower()]
    if cyrillic.endswith("ь") and match.string[match.end():][:1].isalpha():
        cyrillic = cyrillic[:-1]  # апрель, but апрелда
    if latin.isupper():
        return cyrillic.upper()
    return cyrillic.capitalize() if latin[0].isupper() else cyrillic


def to_cyrillic(text: str) -> str:
    """Converts Uzbek Latin text to Cyrillic script."""
    text = _mark_apostrophes(text)
    text = _LOANWORD.sub(_convert_loanword, text)
    # In Is’hoq the apostrophe only shows that s and h are separate letters.
    text = re.sub(f"(s){_TUTUQ}(h)", "\\1\ue002\\2", text, flags=_LATIN_FLAGS)
    # E is written Э at the start of a word and after a vowel: ertaga, poema.
    text = _LATIN_E.sub(lambda m: "Э" if m.group() == "E" else "э", text)

    def convert(match):
        token = match.group()
        cyrillic = LATIN_TO_CYRILLIC[token.lower()]
        return cyrillic.upper() if token[0].isupper() else cyrillic

    return _LATIN_TOKEN.sub(convert, text).replace("\ue002", "")


def to_latin(text: str) -> str:
    """Converts Uzbek Cyrillic text to Latin script."""

    def char_at(i):
        return text[i] if 0 <= i < len(text) else ""

    def convert(match):
        i = match.start()
        char = match.group()
        letter = char.lower()
        before, after = char_at(i - 1), char_at(i + 1)
        prev, following = before.lower(), after.lower()
        latin = CYRILLIC_TO_LATIN[letter]

        if letter == "е" and (
            prev not in CYRILLIC_TO_LATIN or prev in _CYRILLIC_VOWELS + "ъь"
        ):
            latin = "ye"  # ер -> yer, объект -> obyekt
        elif letter == "ц" and following == "ц":
            latin = ""  # пицца -> pitsa
        elif letter == "я" and text[i - 1:i + 3].lower() == "тябр":
            latin = "a"  # октябрь -> oktabr
        elif letter == "ц" and prev and prev in _CYRILLIC_VOWELS + "ц":
            latin = "ts"  # лицей -> litsey, but цирк -> sirk
        elif letter == "ь" and following == "о":
            latin = "y"  # бульон -> bulyon
        elif letter == "ъ" and following and following in "еёюя":
            if prev not in _CYRILLIC_VOWELS:
                latin = ""  # объект -> obyekt, but маъюс -> ma’yus
        elif letter == "ҳ" and prev == "с":
            latin = "’h"  # Исҳоқ -> Is’hoq, so that it is not read as "sh"

        if not char.isupper():
            return latin
        if after.isupper() or (not after.isalpha() and before.isupper()):
            return latin.upper()  # ШАҲАР -> SHAHAR
        return latin.capitalize()  # Шаҳар -> Shahar

    return _CYRILLIC_LETTER.sub(convert, text)


def detect_script(text: str) -> str:
    """Returns "latin", "cyrillic", "mixed" or "unknown" (no letters found)."""
    has_latin = _LATIN_LETTER.search(text) is not None
    has_cyrillic = _CYRILLIC_LETTER.search(text) is not None
    if has_latin and has_cyrillic:
        return "mixed"
    if has_latin:
        return "latin"
    return "cyrillic" if has_cyrillic else "unknown"


def clean_text(text: str) -> str:
    """Cleans extra spaces and normalizes Uzbek text."""
    return " ".join(normalize_apostrophes(text).split())


def main(argv=None) -> int:
    """Command line entry point: uzbek-nlp {cyrillic,latin,clean,detect} [text]."""
    commands = {
        "cyrillic": to_cyrillic,
        "latin": to_latin,
        "clean": clean_text,
        "detect": detect_script,
    }
    parser = argparse.ArgumentParser(prog="uzbek-nlp", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("command", choices=commands)
    parser.add_argument("text", nargs="*", help="text to process (default: stdin)")
    args = parser.parse_args(argv)

    text = " ".join(args.text) if args.text else sys.stdin.read().rstrip("\n")
    print(commands[args.command](text))
    return 0


if __name__ == "__main__":
    sys.exit(main())
