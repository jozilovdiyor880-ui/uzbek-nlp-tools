// Converts the text of a Word document (.docx) and leaves everything else as it is.
// A .docx is a ZIP archive of XML files; only the text inside the XML is replaced.
const UzbekDocx = (() => {
  const MAX_PART = 100e6; // refuse absurdly large parts instead of freezing the browser
  const PARTS = /^word\/(?:(?:document|header|footer|footnotes|endnotes|comments)\d*|charts\/chart\d*|diagrams\/(?:data|drawing)\d*)\.xml$/;

  class DocxError extends Error {} // its message is one of: not-docx, damaged, no-text

  // --- Text -------------------------------------------------------------------

  const LINK =
    /:\/\/|^\W*www\.|^\W*@\w|\S@\S+\.\S|^\W*(?:[a-z0-9-]+\.)+(?:uz|com|org|net|ru|info|io|edu|gov)(?:[/?#]\S*|\W*)$/i;

  // Converts text but keeps web addresses and e-mails as they are.
  function convertText(text, convert) {
    const result = convert(text);
    const before = text.split(/(\s+)/);
    const after = result.split(/(\s+)/);
    if (before.length !== after.length) return result;
    return after.map((word, i) => (LINK.test(before[i]) ? before[i] : word)).join("");
  }

  // Word may split one word over several pieces (s + hahar). The pieces are
  // converted together, and every word goes back to the pieces it came from.
  function convertPieces(pieces, convert) {
    const text = pieces.join("");
    const before = text.split(/(\s+)/);
    const after = convertText(text, convert).split(/(\s+)/);
    if (before.length !== after.length) return pieces.map((piece) => convertText(piece, convert));

    const result = pieces.map(() => "");
    let piece = 0;
    let left = pieces.length ? pieces[0].length : 0; // characters left in this piece
    before.forEach((word, w) => {
      let used = 0; // characters of the original word already placed
      let placed = 0; // characters of the converted word already placed
      while (used < word.length) {
        while (left === 0) left = pieces[++piece].length;
        const take = Math.min(left, word.length - used);
        used += take;
        left -= take;
        const end =
          used === word.length
            ? after[w].length
            : Math.max(placed, Math.min(after[w].length, convert(word.slice(0, used)).length));
        result[piece] += after[w].slice(placed, end);
        placed = end;
      }
    });
    return result;
  }

  // --- XML --------------------------------------------------------------------

  const NAMED = { lt: "<", gt: ">", amp: "&", quot: '"', apos: "'" };
  const decode = (xml) =>
    xml.replace(/&(?:#x([0-9a-f]+)|#(\d+)|(lt|gt|amp|quot|apos));/gi, (_, hex, dec, name) =>
      name ? NAMED[name.toLowerCase()] : String.fromCodePoint(hex ? parseInt(hex, 16) : Number(dec)));
  const encode = (text) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

  function convertXml(xml, convert) {
    const tokens = xml.match(/<(?:[^>"']|"[^"]*"|'[^']*')*>|[^<]+/g) || [];
    const open = [[]]; // paragraphs can be nested: a text box sits inside a paragraph
    let count = 0;
    let inText = false;

    const finish = (items) => {
      const pieces = items.map((i) => (i === null ? "\n" : decode(tokens[i])));
      if (!pieces.some((piece) => /\S/.test(piece))) return;
      count++;
      convertPieces(pieces, convert).forEach((piece, n) => {
        if (items[n] !== null) tokens[items[n]] = encode(piece);
      });
    };

    tokens.forEach((token, i) => {
      if (token[0] !== "<") {
        if (inText) open[open.length - 1].push(i);
        return;
      }
      const [, close, name] = /^<(\/?)([^\s/>]*)/.exec(token);
      const empty = token.endsWith("/>");
      if (name === "w:t" || name === "a:t") inText = !close && !empty;
      else if ((name === "w:p" || name === "a:p") && !empty) {
        if (!close) open.push([]);
        else if (open.length > 1) finish(open.pop());
      } else if (/^(?:w:(?:tab|br|cr)|a:br)$/.test(name) && !close) open[open.length - 1].push(null);
    });
    while (open.length) finish(open.pop());
    return { xml: tokens.join(""), count };
  }

  // --- ZIP --------------------------------------------------------------------

  const CRC = Uint32Array.from({ length: 256 }, (_, n) => {
    for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1;
    return n;
  });
  function crc32(bytes) {
    let crc = -1;
    for (const byte of bytes) crc = CRC[(crc ^ byte) & 255] ^ (crc >>> 8);
    return ~crc >>> 0;
  }

  const pipe = async (bytes, stream) =>
    new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(stream)).arrayBuffer());

  function readZip(bytes) {
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    if (bytes.length < 22 || view.getUint32(0, true) !== 0x04034b50) throw new DocxError("not-docx");
    let end = bytes.length - 22;
    while (end >= 0 && view.getUint32(end, true) !== 0x06054b50) end--;
    if (end < 0) throw new DocxError("damaged");

    const entries = [];
    let at = view.getUint32(end + 16, true);
    for (let n = view.getUint16(end + 10, true); n > 0; n--) {
      if (view.getUint32(at, true) !== 0x02014b50) throw new DocxError("damaged");
      const packed = view.getUint32(at + 20, true);
      const nameLength = view.getUint16(at + 28, true);
      const local = view.getUint32(at + 42, true);
      const start = local + 30 + view.getUint16(local + 26, true) + view.getUint16(local + 28, true);
      if (start + packed > bytes.length) throw new DocxError("damaged");
      const name = bytes.slice(at + 46, at + 46 + nameLength);
      entries.push({
        name,
        path: new TextDecoder().decode(name),
        flags: view.getUint16(at + 8, true) & ~8, // sizes go in the header, not after the data
        method: view.getUint16(at + 10, true),
        time: view.getUint32(at + 12, true),
        crc: view.getUint32(at + 16, true),
        size: view.getUint32(at + 24, true),
        data: bytes.subarray(start, start + packed),
      });
      at += 46 + nameLength + view.getUint16(at + 30, true) + view.getUint16(at + 32, true);
    }
    return entries;
  }

  function writeZip(entries) {
    const chunks = [];
    const directory = [];
    let offset = 0;
    const header = (entry, central) => {
      const size = central ? 46 : 30;
      const bytes = new Uint8Array(size + entry.name.length);
      const view = new DataView(bytes.buffer);
      view.setUint32(0, central ? 0x02014b50 : 0x04034b50, true);
      if (central) view.setUint16(4, 20, true);
      const at = central ? 6 : 4;
      view.setUint16(at, 20, true);
      view.setUint16(at + 2, entry.flags, true);
      view.setUint16(at + 4, entry.method, true);
      view.setUint32(at + 6, entry.time, true);
      view.setUint32(at + 10, entry.crc, true);
      view.setUint32(at + 14, entry.data.length, true);
      view.setUint32(at + 18, entry.size, true);
      view.setUint16(at + 22, entry.name.length, true);
      if (central) view.setUint32(42, offset, true);
      bytes.set(entry.name, size);
      return bytes;
    };
    for (const entry of entries) {
      directory.push(header(entry, true));
      const local = header(entry, false);
      chunks.push(local, entry.data);
      offset += local.length + entry.data.length;
    }
    const end = new Uint8Array(22);
    const view = new DataView(end.buffer);
    view.setUint32(0, 0x06054b50, true);
    view.setUint16(8, entries.length, true);
    view.setUint16(10, entries.length, true);
    view.setUint32(12, directory.reduce((sum, item) => sum + item.length, 0), true);
    view.setUint32(16, offset, true);
    return new Blob([...chunks, ...directory, end], {
      type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    });
  }

  // --- Document ---------------------------------------------------------------

  // Takes the bytes of a .docx and returns { blob, count }: the converted file
  // and the number of paragraphs with text.
  async function convertDocx(buffer, convert) {
    let entries;
    try {
      entries = readZip(new Uint8Array(buffer));
    } catch (error) {
      throw error instanceof DocxError ? error : new DocxError("damaged");
    }
    if (!entries.some((entry) => entry.path === "word/document.xml")) throw new DocxError("not-docx");

    let count = 0;
    for (const entry of entries) {
      if (!PARTS.test(entry.path)) continue;
      if (entry.size > MAX_PART || ![0, 8].includes(entry.method) || entry.flags & 1) throw new DocxError("damaged");
      let bytes = entry.data;
      if (entry.method === 8) {
        try {
          bytes = await pipe(bytes, new DecompressionStream("deflate-raw"));
        } catch {
          throw new DocxError("damaged");
        }
      }
      if (crc32(bytes) !== entry.crc) throw new DocxError("damaged");
      const part = convertXml(new TextDecoder("utf-8", { ignoreBOM: true }).decode(bytes), convert);
      count += part.count;
      bytes = new TextEncoder().encode(part.xml);
      entry.crc = crc32(bytes);
      entry.size = bytes.length;
      entry.method = 8;
      entry.data = await pipe(bytes, new CompressionStream("deflate-raw"));
    }
    if (!count) throw new DocxError("no-text");
    return { blob: writeZip(entries), count };
  }

  return { convertText, convertPieces, convertDocx, DocxError };
})();

if (typeof module !== "undefined") module.exports = UzbekDocx;
