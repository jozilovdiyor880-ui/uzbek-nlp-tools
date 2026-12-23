import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from uzbek_loanwords import SHORT_WORDS, STEMS
from uzbek_nlp import (
    clean_text,
    detect_script,
    main,
    normalize_apostrophes,
    to_cyrillic,
    to_latin,
    to_new_latin,
)

class TestUzbekNLP(unittest.TestCase):
    def test_normalize_apostrophes(self):
        self.assertEqual(normalize_apostrophes("O'zbekiston"), "O‘zbekiston")
        self.assertEqual(normalize_apostrophes("g'alaba"), "g‘alaba")
        self.assertEqual(normalize_apostrophes("ma'no"), "ma’no")

    def test_to_cyrillic(self):
        self.assertEqual(to_cyrillic("O'zbekiston"), "Ўзбекистон")
        self.assertEqual(to_cyrillic("Shoshilinch"), "Шошилинч")
        self.assertEqual(to_cyrillic("Chiroyli"), "Чиройли")

    def test_to_cyrillic_word_start_e(self):
        self.assertEqual(to_cyrillic("Ertaga"), "Эртага")
        self.assertEqual(to_cyrillic("mehmon"), "меҳмон")

    def test_to_cyrillic_tutuq_belgisi(self):
        self.assertEqual(to_cyrillic("ma'lumot"), "маълумот")

    def test_to_cyrillic_sentence(self):
        self.assertEqual(to_cyrillic("Yangi yil muborak!"), "Янги йил муборак!")

    def test_clean_text(self):
        self.assertEqual(clean_text("  Salom   dunyo!  "), "Salom dunyo!")

    def check(self, function, cases):
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(function(source), expected)

    def test_normalize_keeps_quotes(self):
        self.check(normalize_apostrophes, {
            "'Salom' dedi": "'Salom' dedi",
            "‘ma'no’": "‘ma’no’",
            "'katta tog' bor'": "'katta tog‘ bor'",
            "'Navro'z' va bog'": "'Navro‘z' va bog‘",
            "5' uzoq": "5' uzoq",
        })

    def test_normalize_all_apostrophe_variants(self):
        for mark in "'`´‘’ʻʼ":
            with self.subTest(mark=mark):
                self.assertEqual(normalize_apostrophes(f"o{mark}zbek"), "o‘zbek")
                self.assertEqual(normalize_apostrophes(f"ma{mark}no"), "ma’no")

    def test_normalize_is_idempotent(self):
        once = normalize_apostrophes("'O'zbek' tog' ma'no jam' bo'ldi")
        self.assertEqual(normalize_apostrophes(once), once)

    def test_to_cyrillic_edge_cases(self):
        self.check(to_cyrillic, {
            "Ngo": "Нго",
            "poema": "поэма",
            "aeroport": "аэропорт",
            "Is'hoq": "Исҳоқ",
            "yo'l": "йўл",
            "YO'L": "ЙЎЛ",
            "SHAHAR": "ШАҲАР",
            "yetti": "етти",
            "'Salom' dedi": "'Салом' деди",
        })

    def test_to_latin(self):
        self.check(to_latin, {
            "Ўзбекистон": "O‘zbekiston",
            "ғалаба": "g‘alaba",
            "маъно": "ma’no",
            "ер": "yer",
            "мен": "men",
            "Эртага": "Ertaga",
            "поэма": "poema",
            "объект": "obyekt",
            "маъюс": "ma’yus",
            "бульон": "bulyon",
            "лицей": "litsey",
            "цирк": "sirk",
            "Исҳоқ": "Is’hoq",
            "Янги йил муборак!": "Yangi yil muborak!",
        })

    def test_to_latin_case(self):
        self.check(to_latin, {
            "Шаҳар": "Shahar", "ШАҲАР": "SHAHAR", "ТОШ": "TOSH", "Я": "Ya",
        })

    def test_round_trip(self):
        for text in (
            "O‘zbekiston Respublikasi mustaqil davlat.",
            "Men ertaga yangi maktabga boraman, sen-chi?",
            "Is’hoq ma’lumotni o‘qib, tog‘ yo‘lidan ketdi.",
        ):
            with self.subTest(text=text):
                self.assertEqual(to_latin(to_cyrillic(text)), text)

    def test_loanwords(self):
        self.check(to_cyrillic, {
            "sirk": "цирк", "Sirkda": "Циркда", "SIRK": "ЦИРК",
            "obyektlar": "объектлар", "litseyda": "лицейда",
            "konstitutsiya": "конституция", "informatsion": "информацион",
            "AKSIYA": "АКЦИЯ", "medalyon": "медальон",
        })

    def test_loanword_soft_sign_before_suffix(self):
        self.check(to_cyrillic, {
            "aprel": "апрель", "aprelda": "апрелда", "rolini": "ролини",
            "7-oktabr.": "7-октябрь.", "filmlar": "фильмлар",
        })

    def test_words_similar_to_loanwords(self):
        self.check(to_cyrillic, {
            "sirka": "сирка", "sirkasi": "сиркаси", "rolik": "ролик",
            "ketsa": "кетса", "aytsin": "айтсин", "pensiya": "пенсия",
            "leksika": "лексика", "aksioma": "аксиома",
        })

    def test_loanword_table_round_trip(self):
        for latin, cyrillic in {**STEMS, **SHORT_WORDS}.items():
            with self.subTest(latin=latin):
                self.assertEqual(to_cyrillic(latin), cyrillic)
                self.assertEqual(to_latin(cyrillic), latin)

    def test_detect_script(self):
        self.check(detect_script, {
            "Salom": "latin", "Салом": "cyrillic", "Salom дунё": "mixed", "123!": "unknown",
        })

    NEW_ALPHABET = {
        # new: (1995 Latin, Cyrillic)
        "Özbekiston": ("O‘zbekiston", "Ўзбекистон"),
        "toğ yöli": ("tog‘ yo‘li", "тоғ йўли"),
        "Şahar çiroyli": ("Shahar chiroyli", "Шаҳар чиройли"),
        "ŞAHAR": ("SHAHAR", "ШАҲАР"),
        "ma’no": ("ma’no", "маъно"),
        "Is’hoq": ("Is’hoq", "Исҳоқ"),
        "yangi": ("yangi", "янги"),
        "şprits": ("shprits", "шприц"),
        "ŞPRITS": ("SHPRITS", "ШПРИЦ"),
        "'toğ'": ("'tog‘'", "'тоғ'"),
    }

    def test_new_alphabet(self):
        for new, (latin, cyrillic) in self.NEW_ALPHABET.items():
            with self.subTest(new=new):
                self.assertEqual(to_new_latin(latin), new)
                self.assertEqual(to_new_latin(cyrillic), new)
                self.assertEqual(to_new_latin(new), new)
                self.assertEqual(to_latin(new), latin)
                self.assertEqual(to_cyrillic(new), cyrillic)

    def test_new_alphabet_other_encodings(self):
        self.assertEqual(to_latin("o\u0308 g\u0306 s\u0327 c\u0327 ș"), "o‘ g‘ sh ch sh")
        self.assertEqual(to_new_latin("O'zbek, g`isht"), "Özbek, ğişt")

    def test_foreign_letters_do_not_crash(self):
        self.assertEqual(to_cyrillic("İstanbul"), "İстанбул")
        self.assertEqual(to_cyrillic("ıſ\u212a"), "ıſ\u212a")

    def test_empty_text(self):
        for function in (normalize_apostrophes, to_cyrillic, to_latin, clean_text):
            self.assertEqual(function(""), "")


class TestCommandLine(unittest.TestCase):
    def run_main(self, *argv):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(argv), 0)
        return output.getvalue()

    def test_argument(self):
        self.assertEqual(self.run_main("latin", "Салом", "дунё"), "Salom dunyo\n")

    def test_stdin(self):
        with patch("sys.stdin", io.StringIO("Salom\ndunyo\n")):
            self.assertEqual(self.run_main("cyrillic"), "Салом\nдунё\n")


if __name__ == "__main__":
    unittest.main()
