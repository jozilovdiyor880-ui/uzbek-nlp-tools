import unittest
from uzbek_nlp import normalize_apostrophes, to_cyrillic, clean_text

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

if __name__ == "__main__":
    unittest.main()
