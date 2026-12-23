// The same rules as uzbek_nlp.py, for the browser. test_web.py checks that both
// give identical results, so change the two together.
const UzbekNLP = (() => {
  const { STEMS, SHORT_WORDS } =
    typeof require === "function" ? require("./loanwords.js") : UZBEK_LOANWORDS;

  const APOSTROPHES = "'`´‘’ʻʼ";
  const MARK = "\ue000"; // the sign in o‘ and g‘
  const TUTUQ = "\ue001"; // tutuq belgisi
  const SPLIT = "\ue002"; // keeps s and h apart in Is’hoq

  const LATIN = {
    ["o" + MARK]: "ў", ["g" + MARK]: "ғ",
    sh: "ш", ch: "ч", ya: "я", yo: "ё", yu: "ю", ye: "е", tsiya: "ция", tsion: "цион",
    a: "а", b: "б", d: "д", e: "е", f: "ф", g: "г", h: "ҳ", i: "и", j: "ж", k: "к",
    l: "л", m: "м", n: "н", o: "о", p: "п", q: "қ", r: "р", s: "с", t: "т", u: "у",
    v: "в", x: "х", y: "й", z: "з", [TUTUQ]: "ъ",
  };
  const CYRILLIC = {
    а: "a", б: "b", в: "v", г: "g", д: "d", е: "e", ё: "yo", ж: "j", з: "z", и: "i",
    й: "y", к: "k", л: "l", м: "m", н: "n", о: "o", п: "p", р: "r", с: "s", т: "t",
    у: "u", ф: "f", х: "x", ц: "s", ч: "ch", ш: "sh", щ: "sh", ъ: "’", ы: "i", ь: "",
    э: "e", ю: "yu", я: "ya", ў: "o‘", қ: "q", ғ: "g‘", ҳ: "h",
  };
  const NEW_TO_OLD = { ö: "o" + MARK, ğ: "g" + MARK, ş: "sh", ç: "ch" };
  const OLD_TO_NEW = { ["o" + MARK]: "ö", ["g" + MARK]: "ğ", sh: "ş", ch: "ç" };
  // Other ways of encoding the new letters: a combining sign, or ș with a comma.
  const VARIANTS = {
    "o\u0308": "ö", "O\u0308": "Ö", "g\u0306": "ğ", "G\u0306": "Ğ",
    "s\u0327": "ş", "S\u0327": "Ş", "c\u0327": "ç", "C\u0327": "Ç", ș: "ş", Ș: "Ş",
  };
  const VOWELS = "аеёиоуўыэюя";
  const LOANWORDS = { ...STEMS, ...SHORT_WORDS };

  const anyOf = (words) => Object.keys(words).sort((a, b) => b.length - a.length).join("|");
  const SUFFIX =
    "(?:lar|ning|ni|ga|ka|dagi|dan|da|gacha|kacha|cha|imiz|ingiz|im|ing|i|chi|lik|li|siz|dir|mi|dek|day)";
  const CHAR = `[a-z${MARK}${TUTUQ}]`;
  const LATIN_TOKEN = new RegExp(`y(?=o${MARK})|${anyOf(LATIN)}`, "gi");
  const LOANWORD = new RegExp(
    `(?<!${CHAR})(?:${anyOf(STEMS)}|(?:${anyOf(SHORT_WORDS)})(?=${SUFFIX}{0,5}(?!${CHAR})))`, "gi");
  const LATIN_E = /(?<![bcdfghjklmnpqrstvwxyzбвгджзйклмнпрстфхцчшщғқҳ])e/gi;
  const CYRILLIC_LETTER = new RegExp(`[${Object.keys(CYRILLIC).join("")}]`, "gi");

  const isLatin = (c) => c !== undefined && /[a-zöğşç]/i.test(c);
  const isWord = (c) => c !== undefined && /[\p{L}\p{N}]/u.test(c) && !APOSTROPHES.includes(c);
  const isUpper = (c) => c !== c.toLowerCase();
  const capitalize = (s) => s.charAt(0).toUpperCase() + s.slice(1);

  function markApostrophes(text) {
    for (const [variant, letter] of Object.entries(VARIANTS)) text = text.replaceAll(variant, letter);
    const closesLater = (i) => {
      if (text[i + 1] && APOSTROPHES.includes(text[i + 1])) return true;
      for (let j = i + 1; j < text.length && text[j] !== "\n"; j++)
        if (APOSTROPHES.includes(text[j]) && isLatin(text[j - 1]) && !isWord(text[j + 1])) return true;
      return false;
    };
    let result = "";
    let quoteOpen = false;
    for (let i = 0; i < text.length; i++) {
      const char = text[i];
      const before = text[i - 1];
      const after = text[i + 1];
      if (char === "\n") quoteOpen = false;
      if (!APOSTROPHES.includes(char)) {
        result += char;
      } else if (!isLatin(before)) {
        if (!isWord(before) && isWord(after)) quoteOpen = true;
        result += char;
      } else {
        const afterOorG = "oOgG".includes(before);
        if (quoteOpen && !isWord(after) && (!afterOorG || !closesLater(i))) {
          quoteOpen = false;
          result += char;
        } else {
          result += afterOorG ? MARK : TUTUQ;
        }
      }
    }
    return result;
  }

  const unmark = (text) => text.replaceAll(MARK, "‘").replaceAll(TUTUQ, "’");
  const normalizeApostrophes = (text) => unmark(markApostrophes(text));

  // Gives the spelling of the letter text[i] the case of that letter.
  function matchCase(latin, text, i) {
    const before = text[i - 1] ?? "";
    const after = text[i + 1] ?? "";
    if (!isUpper(text[i])) return latin;
    if ((after && isUpper(after)) || (!/^\p{L}/u.test(after) && before && isUpper(before)))
      return latin.toUpperCase();
    return capitalize(latin);
  }

  const expandNewLetters = (text) =>
    text.replace(/[öğşç]/gi, (char, i) => matchCase(NEW_TO_OLD[char.toLowerCase()], text, i));

  function toCyrillic(text) {
    return expandNewLetters(markApostrophes(text))
      .replace(LOANWORD, (latin, offset, whole) => {
        let word = LOANWORDS[latin.toLowerCase()];
        const next = whole[offset + latin.length];
        if (word.endsWith("ь") && next !== undefined && /\p{L}/u.test(next)) word = word.slice(0, -1);
        if (latin === latin.toUpperCase()) return word.toUpperCase();
        return isUpper(latin[0]) ? capitalize(word) : word;
      })
      .replace(new RegExp(`(s)${TUTUQ}(h)`, "gi"), `$1${SPLIT}$2`)
      .replace(LATIN_E, (e) => (e === "E" ? "Э" : "э"))
      .replace(LATIN_TOKEN, (token) => {
        const cyrillic = LATIN[token.toLowerCase()];
        return isUpper(token[0]) ? cyrillic.toUpperCase() : cyrillic;
      })
      .replaceAll(SPLIT, "");
  }

  function cyrillicToLatin(text) {
    return text.replace(CYRILLIC_LETTER, (char, i) => {
      const letter = char.toLowerCase();
      const prev = (text[i - 1] ?? "").toLowerCase();
      const next = (text[i + 1] ?? "").toLowerCase();
      const oneOf = (c, set) => c !== "" && set.includes(c);
      let latin = CYRILLIC[letter];

      if (letter === "е" && (!(prev in CYRILLIC) || oneOf(prev, VOWELS + "ъь"))) latin = "ye";
      else if (letter === "ц" && next === "ц") latin = "";
      else if (letter === "я" && text.slice(Math.max(i - 1, 0), i + 3).toLowerCase() === "тябр") latin = "a";
      else if (letter === "ц" && oneOf(prev, VOWELS + "ц")) latin = "ts";
      else if (letter === "ь" && next === "о") latin = "y";
      else if (letter === "ъ" && oneOf(next, "еёюя") && prev !== "" && !VOWELS.includes(prev)) latin = "";
      else if (letter === "ҳ" && prev === "с") latin = TUTUQ + "h";

      return matchCase(latin.replace("‘", MARK).replace("’", TUTUQ), text, i);
    });
  }

  const toLatin = (text) => unmark(cyrillicToLatin(expandNewLetters(markApostrophes(text))));

  const toNewLatin = (text) =>
    unmark(
      cyrillicToLatin(markApostrophes(text)).replace(new RegExp(Object.keys(OLD_TO_NEW).join("|"), "gi"), (old) => {
        const letter = OLD_TO_NEW[old.toLowerCase()];
        return isUpper(old[0]) ? letter.toUpperCase() : letter;
      }));

  function detectScript(text) {
    const latin = /[a-zöğşç]/i.test(text);
    const cyrillic = text.search(CYRILLIC_LETTER) !== -1;
    if (latin && cyrillic) return "mixed";
    return latin ? "latin" : cyrillic ? "cyrillic" : "unknown";
  }

  return { normalizeApostrophes, toCyrillic, toLatin, toNewLatin, detectScript };
})();

if (typeof module !== "undefined") module.exports = UzbekNLP;
