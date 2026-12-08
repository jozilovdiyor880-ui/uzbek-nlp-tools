import re

LATIN_TO_CYRILLIC = {
    "o‘": "ў", "O‘": "Ў", "o'": "ў", "O'": "Ў",
    "g‘": "ғ", "G‘": "Ғ", "g'": "ғ", "G'": "Ғ",
    "sh": "ш", "Sh": "Ш", "SH": "Ш",
    "ch": "ч", "Ch": "Ч", "CH": "Ч",
    "ng": "нг", "Ng": "НГ", "NG": "НГ",
    "ya": "я", "Ya": "Я", "YA": "Я",
    "yo": "ё", "Yo": "Ё", "YO": "Ё",
    "yu": "ю", "Yu": "Ю", "YU": "Ю",
    "ye": "е", "Ye": "Е", "YE": "Е",
    "a": "а", "A": "А", "b": "б", "B": "Б",
    "d": "д", "D": "Д", "e": "е", "E": "Е",
    "f": "ф", "F": "Ф", "g": "г", "G": "Г",
    "h": "ҳ", "H": "Ҳ", "i": "и", "I": "И",
    "j": "ж", "J": "Ж", "k": "к", "K": "К",
    "l": "л", "L": "Л", "m": "м", "M": "М",
    "n": "н", "N": "Н", "o": "о", "O": "О",
    "p": "п", "P": "П", "q": "қ", "Q": "Қ",
    "r": "р", "R": "Р", "s": "с", "S": "С",
    "t": "т", "T": "Т", "u": "у", "U": "У",
    "v": "в", "V": "В", "x": "х", "X": "Х",
    "y": "й", "Y": "Й", "z": "з", "Z": "З",
    "’": "ъ", "'": "ъ"
}

def normalize_apostrophes(text: str) -> str:
    """Standardizes Uzbek apostrophes (o‘, g‘, tutuq belgisi ’)."""
    text = re.sub(r"([oOgG])[`’ʻʼ']", r"\1‘", text)
    text = re.sub(r"(?<![oOgG])[`ʻʼ']", "’", text)
    return text

def to_cyrillic(text: str) -> str:
    """Converts Uzbek Latin text to Cyrillic script accurately."""
    text = normalize_apostrophes(text)
    # So'z boshidagi E/e harfini Э/э ga o'tkazish
    text = re.sub(r"\bE", "Э", text)
    text = re.sub(r"\be", "э", text)
    for lat, cyr in sorted(LATIN_TO_CYRILLIC.items(), key=lambda x: -len(x[0])):
        text = text.replace(lat, cyr)
    return text

def clean_text(text: str) -> str:
    """Cleans extra spaces and normalizes Uzbek text."""
    text = normalize_apostrophes(text)
    return " ".join(text.split())
    
