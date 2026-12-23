// Converts the text of Word, Excel and PowerPoint files (.docx, .xlsx, .pptx) and
// leaves everything else as it is. Such a file is a ZIP archive of XML files; only
// the text inside the XML is replaced.
const UzbekOffice = (() => {
  const { detect } = typeof require === "function" ? require("./encoding.js") : UzbekEncoding;

  const MAX_PART = 100e6; // refuse absurdly large parts instead of freezing the browser
  const MIME = "application/vnd.openxmlformats-officedocument.";
  const KINDS = {
    docx: {
      main: "word/document.xml",
      mime: MIME + "wordprocessingml.document",
      parts: /^word\/(?:(?:document|header|footer|footnotes|endnotes|comments)\d*|charts\/chart\d*|diagrams\/(?:data|drawing)\d*)\.xml$/,
    },
    pptx: {
      main: "ppt/presentation.xml",
      mime: MIME + "presentationml.presentation",
      parts: /^ppt\/(?:slides|notesSlides|slideLayouts|slideMasters|comments|charts|diagrams)\/[^/]+\.xml$/,
    },
    xlsx: {
      main: "xl/workbook.xml",
      mime: MIME + "spreadsheetml.sheet",
      parts: /^xl\/(?:(?:workbook|sharedStrings|styles|comments\d*)|(?:worksheets|tables|threadedComments|comments|drawings|charts|diagrams)\/[^/]+)\.xml$/,
    },
  };

  // The message is one of: not-office, damaged, no-text, same-columns, pdf-locked.
  class OfficeError extends Error {}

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
  const encodeAttribute = (text) =>
    encode(text).replace(/"/g, "&quot;").replace(/[\t\n\r]/g, (c) => `&#${c.charCodeAt(0)};`);
  const tokenize = (xml) => xml.match(/<(?:[^>"']|"[^"]*"|'[^']*')*>|[^<]+/g) || [];
  const isText = (pieces) => pieces.some((piece) => /\S/.test(piece));

  // Word and PowerPoint text, and the shapes and charts of all three programs.
  function convertXml(xml, convert) {
    const tokens = tokenize(xml);
    const open = [[]]; // paragraphs can be nested: a text box sits inside a paragraph
    let count = 0;
    let inText = false;
    let inCache = false; // names of series and categories, stored in the chart itself
    let inValue = false;

    const finish = (items) => {
      const pieces = items.map((i) => (i === null ? "\n" : decode(tokens[i])));
      if (!isText(pieces)) return;
      count++;
      convertPieces(pieces, convert).forEach((piece, n) => {
        if (items[n] !== null) tokens[items[n]] = encode(piece);
      });
    };

    tokens.forEach((token, i) => {
      if (token[0] !== "<") {
        if (inText) open[open.length - 1].push(i);
        else if (inValue) finish([i]);
        return;
      }
      const [, close, name] = /^<(\/?)([^\s/>]*)/.exec(token);
      const empty = token.endsWith("/>");
      if (name === "w:t" || name === "a:t") inText = !close && !empty;
      else if (name === "c:strCache" || name === "c:strLit") inCache = !close && !empty;
      else if (name === "c:v") inValue = inCache && !close && !empty;
      else if ((name === "w:p" || name === "a:p") && !empty) {
        if (!close) open.push([]);
        else if (open.length > 1) finish(open.pop());
      } else if (/^(?:w:(?:tab|br|cr)|a:br)$/.test(name) && !close) open[open.length - 1].push(null);
    });
    while (open.length) finish(open.pop());
    return { xml: tokens.join(""), count };
  }

  // Slide layouts hold hints such as "Click to add title", which are never shown.
  // Their other text, such as the name of a university, is.
  const convertLayout = (xml, convert) => {
    let count = 0;
    const result = xml.replace(/<p:sp>[\s\S]*?<\/p:sp>/g, (shape) => {
      if (/<p:ph\b/.test(shape)) return shape;
      const part = convertXml(shape, convert);
      count += part.count;
      return part.xml;
    });
    return { xml: result, count };
  };

  // --- Excel ------------------------------------------------------------------

  // Hides codes from the conversion, such as _x000D_ in a cell.
  function convertAround(codes, pieces, convert) {
    const hidden = [];
    const masked = pieces.map((piece) =>
      piece.replace(codes, (code) => String.fromCharCode(0xe100 + (hidden.push(code) - 1))));
    if (!hidden.length || hidden.length > 0x1000) return hidden.length ? pieces : convertPieces(pieces, convert);
    return convertPieces(masked, convert).map((piece) =>
      piece.replace(/[\ue100-\uf0ff]/g, (c) => hidden[c.charCodeAt(0) - 0xe100] ?? c));
  }
  const ESCAPES = /_x[0-9a-f]{4}_/gi;
  const PAGE_CODES = /&(?:"[^"]*"|K[0-9a-f]{6}|\d+|[\s\S])/gi; // &C and &"Arial,Bold" in page headers
  const convertCell = (text, convert) => convertAround(ESCAPES, [text], convert)[0];

  // In these functions a string is a code or an address, not text.
  const CODE_FUNCTIONS = /^(?:INDIRECT|DATEDIF|CELL|INFO|CONVERT|GETPIVOTDATA|CUBE\w+|RTD|WEBSERVICE)$/i;

  // Converts strings and table column names in a formula, so that
  // COUNTIF(A:A,"Shahar") and Table1[Shahar] still match the converted cells.
  function convertFormula(formula, convert, columns) {
    const calls = [];
    const pattern =
      /"(?:[^"]|"")*"|\[(?:'[\s\S]|[^[\]'])*\]|'(?:[^']|'')*'|([a-z_][\w.]*)?\(|[),]/gi;
    return formula.replace(pattern, (token, name) => {
      const call = calls[calls.length - 1];
      if (token.endsWith("(") && token[0] !== '"' && token[0] !== "'") calls.push({ name: name || "", argument: 0 });
      else if (token === ")") calls.pop();
      else if (token === ",") call && call.argument++;
      else if (token[0] === '"') {
        if (call && (CODE_FUNCTIONS.test(call.name) || (/^TEXT$/i.test(call.name) && call.argument))) return token;
        return `"${convertCell(token.slice(1, -1).replace(/""/g, '"'), convert).replace(/"/g, '""')}"`;
      } else if (token[0] === "[") {
        const at = token[1] === "@" ? "@" : "";
        const column = token.slice(1 + at.length, -1).replace(/'([\s\S])/g, "$1");
        if (columns.has(column.toLowerCase()))
          return `[${at}${convertCell(column, convert).replace(/['[\]#@]/g, "'$&")}]`;
      }
      return token;
    });
  }

  const FORMULAS = new Set([
    "f", "formula", "formula1", "formula2", "calculatedColumnFormula", "totalsRowFormula", "definedName",
  ]);
  const ATTRIBUTES = {
    tableColumn: ["name", "totalsRowLabel"],
    filter: ["val"],
    customFilter: ["val"],
    cfRule: ["text"],
    dataValidation: ["promptTitle", "prompt", "errorTitle", "error"],
    numFmt: ["formatCode"],
  };
  const localName = (tag) => /^<\/?(?:[^\s/>:]*:)?([^\s/>]*)/.exec(tag)[1];

  function columnNames(xml) {
    return tokenize(xml)
      .filter((tag) => tag[0] === "<" && localName(tag) === "tableColumn")
      .map((tag) => decode(/\sname="([^"]*)"/.exec(tag)?.[1] ?? ""));
  }

  function convertSheet(xml, convert, columns) {
    const tokens = tokenize(xml);
    const path = [];
    let cell = null; // text pieces of the current cell or comment
    let formulaText = false; // the cell holds the text result of a formula
    let count = 0;

    const attribute = (tag, value) => {
      if (tag === "numFmt") return value.replace(/"[^"]*"/g, (text) => `"${convertCell(text.slice(1, -1), convert)}"`);
      return convertCell(value, convert);
    };
    const finish = () => {
      const pieces = cell.map((i) => decode(tokens[i]));
      if (isText(pieces)) {
        count++;
        convertAround(ESCAPES, pieces, convert).forEach((piece, n) => (tokens[cell[n]] = encode(piece)));
      }
      cell = null;
    };

    tokens.forEach((token, i) => {
      const parent = path[path.length - 1];
      if (token[0] !== "<") {
        if (cell && (parent === "t" || parent === "text") && !path.includes("rPh")) cell.push(i);
        else if (FORMULAS.has(parent)) tokens[i] = encode(convertFormula(decode(token), convert, columns));
        else if (parent === "v" && formulaText) tokens[i] = encode(convertCell(decode(token), convert));
        else if (/^(?:odd|even|first)(?:Header|Footer)$/.test(parent))
          tokens[i] = encode(convertAround(PAGE_CODES, [decode(token)], convert)[0]);
        return;
      }
      if (/^<[?!]/.test(token)) return;
      const name = localName(token);
      if (token[1] === "/") {
        path.pop();
        if (cell && ["si", "is", "text"].includes(name)) finish();
        return;
      }
      for (const key of ATTRIBUTES[name] || [])
        tokens[i] = tokens[i].replace(new RegExp(`(\\s${key}=")([^"]*)"`), (_, start, value) =>
          `${start}${encodeAttribute(attribute(name, decode(value)))}"`);
      if (name === "c") formulaText = /\st="str"/.test(token);
      if (token.endsWith("/>")) return;
      path.push(name);
      if (["si", "is", "text"].includes(name)) cell = [];
    });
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
    if (bytes.length < 22 || view.getUint32(0, true) !== 0x04034b50) throw new OfficeError("not-office");
    let end = bytes.length - 22;
    while (end >= 0 && view.getUint32(end, true) !== 0x06054b50) end--;
    if (end < 0) throw new OfficeError("damaged");

    const entries = [];
    let at = view.getUint32(end + 16, true);
    for (let n = view.getUint16(end + 10, true); n > 0; n--) {
      if (view.getUint32(at, true) !== 0x02014b50) throw new OfficeError("damaged");
      const packed = view.getUint32(at + 20, true);
      const nameLength = view.getUint16(at + 28, true);
      const local = view.getUint32(at + 42, true);
      const start = local + 30 + view.getUint16(local + 26, true) + view.getUint16(local + 28, true);
      if (start + packed > bytes.length) throw new OfficeError("damaged");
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

  function writeZip(entries, type) {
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
      type,
    });
  }

  // --- Document ---------------------------------------------------------------

  async function unpack(entry) {
    if (entry.size > MAX_PART || ![0, 8].includes(entry.method) || entry.flags & 1) throw new OfficeError("damaged");
    let bytes = entry.data;
    if (entry.method === 8) {
      try {
        bytes = await pipe(bytes, new DecompressionStream("deflate-raw"));
      } catch {
        throw new OfficeError("damaged");
      }
    }
    if (crc32(bytes) !== entry.crc) throw new OfficeError("damaged");
    return bytes;
  }

  async function pack(entry, bytes) {
    entry.crc = crc32(bytes);
    entry.size = bytes.length;
    entry.method = 8;
    entry.data = await pipe(bytes, new CompressionStream("deflate-raw"));
  }

  const toXml = (bytes) => new TextDecoder("utf-8", { ignoreBOM: true }).decode(bytes);

  // Takes the bytes of a file and returns { blob, kind, count, pivot, restored }: the converted
  // file, its kind (docx, xlsx or pptx), the number of paragraphs or cells with text,
  // whether it has a pivot table, whose own copy of the data is not converted, and
  // whether its text was in an old non-Unicode font.
  async function convertFile(buffer, convert) {
    let entries;
    try {
      entries = readZip(new Uint8Array(buffer));
    } catch (error) {
      throw error instanceof OfficeError ? error : new OfficeError("damaged");
    }
    const has = (path) => entries.some((entry) => entry.path === path);
    const kind = Object.keys(KINDS).find((key) => has(KINDS[key].main));
    if (!kind) throw new OfficeError("not-office");

    let text = "";
    for (const entry of entries)
      if (KINDS[kind].parts.test(entry.path)) {
        // Line breaks between paragraphs and cells, nothing between pieces of a word.
        const xml = toXml(await unpack(entry));
        text += decode(xml.replace(/<\/(?:\w+:)?(?:p|si|is|text|v|f)>/g, "\n").replace(/<[^>]*>/g, ""));
      }
    const restore = detect(text);
    const original = convert;
    if (restore) convert = (part) => original(restore(part));

    const columns = new Set();
    for (const entry of entries) {
      if (!/^xl\/tables\/[^/]+\.xml$/.test(entry.path)) continue;
      const names = columnNames(toXml(await unpack(entry)));
      names.forEach((name) => columns.add(name.toLowerCase()));
      const converted = names.map((name) => convertCell(name, convert).toLowerCase());
      if (new Set(converted).size < names.length) throw new OfficeError("same-columns");
    }

    let count = 0;
    for (const entry of entries) {
      if (/^(?:word|ppt)\/embeddings\/[^/]+\.xlsx$/.test(entry.path)) {
        // The data behind a chart. If it cannot be converted, it stays as it is.
        try {
          const { blob } = await convertFile(await unpack(entry), original);
          await pack(entry, new Uint8Array(await blob.arrayBuffer()));
        } catch (error) {
          if (!(error instanceof OfficeError)) throw error;
        }
        continue;
      }
      if (!KINDS[kind].parts.test(entry.path)) continue;
      const xml = toXml(await unpack(entry));
      let part;
      if (/^ppt\/slide(?:Layouts|Masters)\//.test(entry.path)) part = convertLayout(xml, convert);
      else if (kind !== "xlsx" || /^xl\/(?:drawings|charts|diagrams)\//.test(entry.path)) part = convertXml(xml, convert);
      else part = convertSheet(xml, convert, columns);
      count += part.count;
      if (part.xml !== xml) await pack(entry, new TextEncoder().encode(part.xml));
    }
    if (!count) throw new OfficeError("no-text");
    const pivot = entries.some((entry) => entry.path.startsWith("xl/pivotTables/"));
    return { blob: writeZip(entries, KINDS[kind].mime), kind, count, pivot, restored: Boolean(restore) };
  }

  // Makes a new Word document. pages: lists of { text, size, center } paragraphs.
  function createDocx(pages) {
    const w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"';
    const types = "http://schemas.openxmlformats.org/package/2006";
    const head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n';
    const clean = (text) => text.replace(/[\0-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]/g, "");
    const body = pages.map((page, n) =>
      page.map(({ text, size, center }, i) => {
        const runs = clean(text).split("\t")
          .map((part) => `<w:t xml:space="preserve">${encode(part)}</w:t>`).join("<w:tab/>");
        const start = n > 0 && i === 0 ? "<w:pageBreakBefore/>" : "";
        const half = Math.min(144, Math.max(12, Math.round(size * 2)));
        return `<w:p><w:pPr>${start}<w:spacing w:after="120"/>${center ? '<w:jc w:val="center"/>' : ""}</w:pPr>` +
          '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>' +
          `<w:sz w:val="${half}"/></w:rPr>${runs}</w:r></w:p>`;
      }).join("")).join("");
    const files = {
      "[Content_Types].xml":
        `${head}<Types xmlns="${types}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>` +
        `<Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="${KINDS.docx.mime}.main+xml"/></Types>`,
      "_rels/.rels":
        `${head}<Relationships xmlns="${types}/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>`,
      "word/document.xml":
        `${head}<w:document ${w}><w:body>${body}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>` +
        '<w:pgMar w:top="1134" w:right="850" w:bottom="1134" w:left="1701" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>',
    };
    const encoder = new TextEncoder();
    const entries = Object.entries(files).map(([path, content]) => {
      const data = encoder.encode(content);
      return { name: encoder.encode(path), flags: 0, method: 0, time: 0x00210000, crc: crc32(data), size: data.length, data };
    });
    return writeZip(entries, KINDS.docx.mime);
  }

  return { convertText, convertPieces, convertFormula, convertFile, createDocx, OfficeError };
})();

if (typeof module !== "undefined") module.exports = UzbekOffice;
