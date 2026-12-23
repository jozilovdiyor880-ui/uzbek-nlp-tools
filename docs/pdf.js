// Takes the text out of a PDF, converts it and puts it in a new Word document.
// A PDF stores letters at fixed positions, not paragraphs, so its text cannot be
// replaced in place; lines and paragraphs are worked out from those positions.
const UzbekPdf = (() => {
  const { convertText, createDocx, OfficeError } =
    typeof require === "function" ? require("./office.js") : UzbekOffice;

  // items: text pieces of pdf.js, each with str, width and transform. Pieces of one
  // line are not always in reading order, for example when it mixes two fonts.
  function toLines(items) {
    const lines = [];
    let line = null;
    for (const { str, width, transform } of items) {
      if (!str) continue;
      const [, , c, d, x, y] = transform;
      const size = Math.hypot(c, d) || line?.size || 12;
      if (!line || Math.abs(line.y - y) > Math.max(size, line.size) * 0.5) {
        if (!str.trim()) continue;
        line = { y, size, pieces: [] };
        lines.push(line);
      }
      line.pieces.push({ str, x, right: x + width });
      if (str.trim()) line.size = Math.max(line.size, size);
    }
    return lines.map(({ y, size, pieces }) => {
      pieces.sort((a, b) => a.x - b.x);
      const words = pieces.filter((piece) => piece.str.trim());
      let text = "";
      let right = words[0].x;
      for (const piece of pieces) {
        if (!piece.str.trim()) {
          if (text && !/\s$/.test(text)) text += " ";
          continue;
        }
        const gap = piece.x - right;
        if (gap > size * 1.5) text = text.trimEnd() + "\t"; // as wide as between table columns
        else if (gap > size * 0.15 && !/\s$/.test(text)) text += " ";
        text += piece.str;
        right = Math.max(right, piece.right);
      }
      return { text, x: words[0].x, y, size, right };
    });
  }

  const LIST_ITEM = /^\s*(?:[•●▪◦‣·–—-]\s|\d{1,3}[.)]\s|[a-zа-я][.)]\s)/i;

  function toParagraphs(lines, pageWidth) {
    const left = Math.min(...lines.map((line) => line.x));
    const right = Math.max(...lines.map((line) => line.right));
    const paragraphs = [];
    let last = null; // the previous line
    for (const line of lines) {
      const continues =
        last &&
        Math.abs(last.size - line.size) < line.size * 0.1 &&
        last.y > line.y &&
        last.y - line.y < line.size * 2 &&
        last.right > right - (right - left) * 0.15 &&
        line.x < last.x + line.size &&
        !line.text.includes("\t") &&
        !last.text.includes("\t") &&
        !LIST_ITEM.test(line.text);
      const text = line.text.trim();
      if (continues) {
        const paragraph = paragraphs[paragraphs.length - 1];
        // mak- + tab is one word broken at the end of a line
        if (/\p{L}[-\u00ad]$/u.test(paragraph.text) && /^\p{Ll}/u.test(text))
          paragraph.text = paragraph.text.slice(0, -1) + text;
        else paragraph.text += " " + text;
        paragraph.center = false;
      } else {
        const center =
          line.x > left + line.size * 2 && Math.abs(line.x + line.right - pageWidth) < line.size * 2;
        paragraphs.push({ text, size: line.size, center });
      }
      last = line;
    }
    return paragraphs;
  }

  async function convertPdf(buffer, convert) {
    const pdfjs = await import("./pdfjs/pdf.min.mjs");
    pdfjs.GlobalWorkerOptions.workerSrc = new URL("pdfjs/pdf.worker.min.mjs", document.baseURI).href;
    const task = pdfjs.getDocument({ data: new Uint8Array(buffer) });
    try {
      const pdf = await task.promise;
      const pages = [];
      for (let n = 1; n <= pdf.numPages; n++) {
        const page = await pdf.getPage(n);
        const lines = toLines((await page.getTextContent()).items);
        if (lines.length) pages.push(toParagraphs(lines, page.getViewport({ scale: 1 }).width));
        page.cleanup();
      }
      if (!pages.length) throw new OfficeError("no-text");
      for (const paragraph of pages.flat()) paragraph.text = convertText(paragraph.text, convert);
      return { blob: createDocx(pages), kind: "docx", count: pages.flat().length, pdf: true };
    } catch (error) {
      if (error.name === "PasswordException") throw new OfficeError("pdf-locked");
      if (error.name === "InvalidPDFException") throw new OfficeError("damaged");
      throw error;
    } finally {
      await task.destroy();
    }
  }

  return { toLines, toParagraphs, convertPdf };
})();

if (typeof module !== "undefined") module.exports = UzbekPdf;
