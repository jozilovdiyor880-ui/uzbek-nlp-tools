// Restores Cyrillic text typed in the non-Unicode fonts of the 1990s and 2000s.
// Such a file holds "Øàõìàò", and only its own font showed that as "Шахмат".
const UzbekEncoding = (() => {
  // PDF files may hold the Greek μ instead of the sign µ.
  // The Uzbek fonts put ғ қ ў ҳ in the places of ² ³ ´ µ, and the capitals 16 places before.
  const UZBEK = { "²": "ғ", "³": "қ", "´": "ў", "µ": "ҳ", "μ": "ҳ", "¢": "Ғ", "£": "Қ", "¤": "Ў", "¥": "Ҳ" };
  const WINDOWS_1251 = { "¡": "Ў", "¢": "ў" };

  // No language that uses these letters has four of them in a row.
  const isOld = (text) => /[À-ÿ]{4}/.test(text);

  // Returns a function that restores any part of the text, or null if the text is
  // fine. The result always has the same length as the original.
  function detect(text) {
    if (!isOld(text)) return null;
    const uzbek = !text.includes("¡") && /[À-ÿ][²³´µμ]|[²³´µμ][À-ÿ]|[£¤¥]/.test(text);
    const extra = { "¨": "Ё", "¸": "ё", ...(uzbek ? UZBEK : WINDOWS_1251) };
    const restore = (char) =>
      extra[char] ?? (char >= "À" && char <= "ÿ" ? String.fromCharCode(char.charCodeAt(0) + 0x350) : char);
    return (part) =>
      part
        .replace(/(?<![a-z])[¡-ÿμ]*[À-ÿ][¡-ÿμ]*(?![a-z¡-ÿμ])/gi, (word) => word.replace(/[¡-ÿμ]/g, restore))
        .replace(/¹(?=\s?\d)/g, "№");
  }

  return { detect };
})();

if (typeof module !== "undefined") module.exports = UzbekEncoding;
