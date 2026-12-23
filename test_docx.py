"""Checks the Word document converter of the web page (docs/docx.js)."""
import base64
import io
import json
import re
import shutil
import subprocess
import unittest
import zipfile
from pathlib import Path

SCRIPT = """
const web = require("./docs/converter.js");
const { convertDocx, convertText } = require("./docs/docx.js");
const { file, text, to } = JSON.parse(require("fs").readFileSync(0, "utf8"));
(async () => {
  if (text !== null) return { text: convertText(text, web[to]) };
  const { blob, count } = await convertDocx(Buffer.from(file, "base64"), web[to]);
  return { count, file: Buffer.from(await blob.arrayBuffer()).toString("base64") };
})()
  .catch((error) => ({ error: error.message }))
  .then((result) => process.stdout.write(JSON.stringify(result)));
"""
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
IMAGE = bytes(range(256)) * 20


def run(file=b"", text=None, to="toNewLatin"):
    request = {"file": base64.b64encode(file).decode(), "text": text, "to": to}
    output = subprocess.run(
        ["node", "-e", SCRIPT], input=json.dumps(request), capture_output=True,
        check=True, encoding="utf-8", cwd=Path(__file__).parent,
    ).stdout
    return json.loads(output)


def docx(body, **parts):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", f"<w:document {W}><w:body>{body}</w:body></w:document>")
        archive.writestr("word/media/image1.png", IMAGE, zipfile.ZIP_STORED)
        for name, content in parts.items():
            archive.writestr(f"word/{name}.xml", content)
    return output.getvalue()


def runs(*texts):
    return "<w:p>" + "".join(f"<w:r><w:t>{text}</w:t></w:r>" for text in texts) + "</w:p>"


@unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
class TestDocx(unittest.TestCase):
    def convert(self, body, to="toNewLatin", **parts):
        result = run(docx(body, **parts), to=to)
        self.assertNotIn("error", result)
        archive = zipfile.ZipFile(io.BytesIO(base64.b64decode(result["file"])))
        self.assertIsNone(archive.testzip())
        return archive, result["count"]

    def texts(self, body, to="toNewLatin"):
        xml = self.convert(body, to)[0].read("word/document.xml").decode()
        return re.findall(r"<w:t[^>]*>([^<]*)</w:t>", xml)

    def test_word_split_between_runs(self):
        self.assertEqual(self.texts(runs("S", "hahar ", "o", "'zi")), ["Ş", "ahar ", "ö", "zi"])
        self.assertEqual(self.texts(runs("sir", "k ", "va"), "toCyrillic"), ["цир", "к ", "ва"])

    def test_tab_separates_words(self):
        body = "<w:p><w:r><w:t>as</w:t><w:tab/><w:t>hu</w:t></w:r></w:p>"
        self.assertEqual(self.texts(body), ["as", "hu"])

    def test_only_text_changes(self):
        body = (
            '<w:p w:rsidR="00sh"><w:pPr><w:pStyle w:val="Sharh"/></w:pPr><w:r><w:rPr><w:b/></w:rPr>'
            '<w:t xml:space="preserve"> Shahar &amp; &lt;tog‘&gt; </w:t></w:r>'
            "<w:r><w:instrText>HYPERLINK shahar</w:instrText></w:r></w:p><w:p/>"
        )
        archive, count = self.convert(body)
        self.assertEqual(count, 1)
        expected = body.replace("Shahar &amp; &lt;tog‘", "Şahar &amp; &lt;toğ")
        self.assertIn(expected, archive.read("word/document.xml").decode())
        self.assertEqual(archive.read("word/media/image1.png"), IMAGE)
        self.assertEqual(
            archive.namelist(), ["[Content_Types].xml", "word/document.xml", "word/media/image1.png"]
        )

    def test_text_box_inside_paragraph(self):
        body = f"<w:p><w:r><w:t>S</w:t></w:r><w:r><w:txbxContent>{runs('choy')}</w:txbxContent></w:r><w:r><w:t>hu</w:t></w:r></w:p>"
        self.assertEqual(self.texts(body), ["Ş", "çoy", "u"])

    def test_headers_and_footnotes(self):
        archive, count = self.convert(
            runs("Bosh"), header1=f"<w:hdr {W}>{runs('Yuqori sahifa')}</w:hdr>",
            footnotes=f"<w:footnotes {W}>{runs('Izoh: chiroyli')}</w:footnotes>",
            styles="<w:styles>shahar</w:styles>",
        )
        self.assertEqual(count, 3)
        self.assertIn("Yuqori sahifa".replace("sh", "ş"), archive.read("word/header1.xml").decode())
        self.assertIn("çiroyli", archive.read("word/footnotes.xml").decode())
        self.assertIn("shahar", archive.read("word/styles.xml").decode())

    def test_links_are_kept(self):
        for text, expected in {
            "Sayt: https://shahar.uz/yosh va choy": "Sayt: https://shahar.uz/yosh va çoy",
            "yosh@chiroyli.uz, (kitobchi.uz) @shoir shoir": "yosh@chiroyli.uz, (kitobchi.uz) @shoir şoir",
            "Keldi.Shoh ketdi": "Keldi.Şoh ketdi",
        }.items():
            with self.subTest(text=text):
                self.assertEqual(run(text=text)["text"], expected)

    def test_errors(self):
        self.assertEqual(run(b"")["error"], "not-docx")
        self.assertEqual(run(b"\xd0\xcf\x11\xe0" * 20)["error"], "not-docx")
        self.assertEqual(run(docx("<w:p/>"))["error"], "no-text")
        self.assertEqual(run(docx(runs("salom"))[:-200])["error"], "damaged")
        other = io.BytesIO()
        with zipfile.ZipFile(other, "w") as archive:
            archive.writestr("a.txt", "salom")
        self.assertEqual(run(other.getvalue())["error"], "not-docx")


if __name__ == "__main__":
    unittest.main()
