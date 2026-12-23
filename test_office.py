"""Checks the Word, Excel and PowerPoint converter of the web page (docs/office.js)."""
import base64
import io
import json
import re
import shutil
import subprocess
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree

SCRIPT = """
const web = require("./docs/converter.js");
const { convertFile, convertFormula, convertText } = require("./docs/office.js");
const { file, text, formula, to } = JSON.parse(require("fs").readFileSync(0, "utf8"));
(async () => {
  if (text !== null) return { text: convertText(text, web[to]) };
  if (formula !== null) return { text: convertFormula(formula, web[to], new Set(["tug'ilgan joyi", "shahar"])) };
  const { blob, ...info } = await convertFile(Buffer.from(file, "base64"), web[to]);
  return { ...info, file: Buffer.from(await blob.arrayBuffer()).toString("base64") };
})()
  .catch((error) => ({ error: error.message }))
  .then((result) => process.stdout.write(JSON.stringify(result)));
"""
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
IMAGE = bytes(range(256)) * 20


def run(file=b"", text=None, to="toNewLatin", formula=None):
    request = {"file": base64.b64encode(file).decode(), "text": text, "formula": formula, "to": to}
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


def package(**files):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name.replace("__", "/") + ".xml", content)
    return output.getvalue()


def parts(result):
    archive = zipfile.ZipFile(io.BytesIO(base64.b64decode(result["file"])))
    return {name: archive.read(name).decode() for name in archive.namelist() if name.endswith(".xml")}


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
        self.assertEqual(run(b"")["error"], "not-office")
        self.assertEqual(run(b"\xd0\xcf\x11\xe0" * 20)["error"], "not-office")
        self.assertEqual(run(docx("<w:p/>"))["error"], "no-text")
        self.assertEqual(run(docx(runs("salom"))[:-200])["error"], "damaged")
        other = io.BytesIO()
        with zipfile.ZipFile(other, "w") as archive:
            archive.writestr("a.txt", "salom")
        self.assertEqual(run(other.getvalue())["error"], "not-office")


@unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
class TestExcel(unittest.TestCase):
    def test_workbook(self):
        result = run(package(
            xl__workbook='<workbook><sheets><sheet name="Shahar"/></sheets></workbook>',
            xl__sharedStrings="<sst><si><t>Tug'ilgan joyi</t></si><si><r><t>s</t></r><r><t>hahar_x000D_</t></r></si></sst>",
            xl__styles="<styleSheet><numFmts><numFmt numFmtId=\"164\" formatCode=\"#,##0 &quot;so'm&quot;\"/></numFmts></styleSheet>",
            xl__tables__table1="<table name=\"Shahar\"><tableColumn id=\"1\" name=\"Tug'ilgan joyi\"/></table>",
            xl__worksheets__sheet1=(
                '<worksheet><c r="A1" t="s"><v>0</v></c><c r="A2" t="str"><f>IF(B1&gt;5,"yaxshi","yomon")</f><v>yaxshi</v></c>'
                '<c r="A3"><v>15</v></c><c r="A4" t="inlineStr"><is><t>choy</t></is></c>'
                '<dataValidation type="list" prompt="Tanlang: sh"><formula1>"Ha,Yo\'q"</formula1></dataValidation>'
                '<oddHeader>&amp;C&amp;"Arial,Bold"Shahar &amp;D</oddHeader></worksheet>'
            ),
        ))
        files = parts(result)
        self.assertEqual((result["kind"], result["count"], result["pivot"]), ("xlsx", 3, False))
        self.assertIn('name="Shahar"', files["xl/workbook.xml"])
        self.assertIn("<t>Tuğilgan joyi</t>", files["xl/sharedStrings.xml"])
        self.assertIn("<r><t>ş</t></r><r><t>ahar_x000D_</t></r>", files["xl/sharedStrings.xml"])
        self.assertIn('formatCode="#,##0 &quot;söm&quot;"', files["xl/styles.xml"])
        self.assertIn('<table name="Shahar"><tableColumn id="1" name="Tuğilgan joyi"/>', files["xl/tables/table1.xml"])
        sheet = files["xl/worksheets/sheet1.xml"]
        for expected in (
            '<v>0</v>', '<f>IF(B1&gt;5,"yaxşi","yomon")</f><v>yaxşi</v>', "<v>15</v>", "<t>çoy</t>",
            'prompt="Tanlang: ş"', '<formula1>"Ha,Yöq"</formula1>', '&amp;C&amp;"Arial,Bold"Şahar &amp;D',
        ):
            self.assertIn(expected, sheet)

    def test_formulas(self):
        for source, expected in {
            'COUNTIF(A:A,"Shahar")': 'COUNTIF(A:A,"Şahar")',
            "SUM(Shahar[Tug''ilgan joyi])": "SUM(Shahar[Tuğilgan joyi])",
            "[@Shahar]&Jadval[[#Headers],[Shahar]]": "[@Şahar]&Jadval[[#Headers],[Şahar]]",
            "'Shahar \"sh\"'!A1+[1]Shahar!B2": "'Shahar \"sh\"'!A1+[1]Shahar!B2",
            'TEXT("choy","sh")&INDIRECT("Shahar!A1")&"sh"': 'TEXT("çoy","sh")&INDIRECT("Shahar!A1")&"ş"',
            'IF(A1="a ""sh"" (",MAX(1,2),"ch")': 'IF(A1="a ""ş"" (",MAX(1,2),"ç")',
        }.items():
            with self.subTest(source=source):
                self.assertEqual(run(formula=source)["text"], expected)
        self.assertEqual(
            run(formula='TEXT(A1,"dd.mm.yyyy")&SUM(A1)&"yil"', to="toCyrillic")["text"],
            'TEXT(A1,"dd.mm.yyyy")&SUM(A1)&"йил"',
        )

    def test_columns_that_would_become_the_same(self):
        table = "<table><tableColumn name=\"tog'\"/><tableColumn name=\"тоғ\"/></table>"
        self.assertEqual(run(package(xl__workbook="<w/>", xl__tables__table1=table))["error"], "same-columns")


@unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
class TestPowerPoint(unittest.TestCase):
    def test_presentation(self):
        def shape(text, kind=""):
            return f"<p:sp>{kind}<a:p><a:r><a:t>{text}</a:t></a:r></a:p></p:sp>"

        result = run(package(
            ppt__presentation="<p/>",
            ppt__slides__slide1="<p:sld><a:p><a:r><a:t>s</a:t></a:r><a:r><a:t>hahar</a:t></a:r></a:p></p:sld>",
            ppt__notesSlides__notesSlide1=shape("choy"),
            ppt__slideLayouts__slideLayout1=shape("Click here to choose", '<p:ph type="title"/>') + shape("Yosh"),
            ppt__charts__chart1="<c:f>shahar!A1</c:f><c:strCache><c:pt><c:v>Shosh</c:v></c:pt></c:strCache><c:numCache><c:v>5</c:v></c:numCache>",
        ))
        files = parts(result)
        self.assertEqual((result["kind"], result["count"]), ("pptx", 4))
        self.assertIn("<a:t>ş</a:t></a:r><a:r><a:t>ahar</a:t>", files["ppt/slides/slide1.xml"])
        self.assertIn("çoy", files["ppt/notesSlides/notesSlide1.xml"])
        layout = files["ppt/slideLayouts/slideLayout1.xml"]
        self.assertIn("Click here to choose", layout)
        self.assertIn("Yoş", layout)
        self.assertIn("<c:f>shahar!A1</c:f><c:strCache><c:pt><c:v>Şoş</c:v>", files["ppt/charts/chart1.xml"])


# Lines of a real book typed in an old Uzbek font, and what they say.
OLD_FONT = {
    "ÆÀ¥ÎÍ ÀÄÀÁÈ¨ÒÈ": "ЖАҲОН АДАБИЁТИ",
    "Ñòåôàí Öâåéã_____Øàõìàò íîâåëëàñè": "Стефан Цвейг_____Шахмат новелласи",
    "Íüþ-Éîðêäàí Áóýíîñ-Àéðåñãà é´ë îëà¸òãàí": "Нью-Йоркдан Буэнос-Айресга йўл олаётган",
    "òèíèìñèç µàðàêàò \u03bcóêì ñóðàð ýäè.": "тинимсиз ҳаракат ҳукм сурар эди.",
    "³àëïî²èíè ³èéøàéòèðèá êèéãàí": "қалпоғини қийшайтириб кийган",
    "«÷àìàäîí» ¹ 5": "«чамадон» № 5",
    "Stefan, Özbek, café": "Stefan, Özbek, café",
}
RESTORE_SCRIPT = """
const { detect } = require("./docs/encoding.js");
const { all, parts } = JSON.parse(require("fs").readFileSync(0, "utf8"));
const restore = detect(all);
process.stdout.write(JSON.stringify(restore && parts.map(restore)));
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
class TestOldFonts(unittest.TestCase):
    def restore(self, parts):
        return json.loads(subprocess.run(
            ["node", "-e", RESTORE_SCRIPT], input=json.dumps({"all": "\n".join(parts), "parts": parts}),
            capture_output=True, check=True, encoding="utf-8", cwd=Path(__file__).parent,
        ).stdout)

    def test_restore(self):
        self.assertEqual(self.restore(list(OLD_FONT)), list(OLD_FONT.values()))

    def test_windows_1251(self):
        self.assertEqual(self.restore(["¡çáåêèñòîí á¢ëäè"]), ["Ўзбекистон бўлди"])

    def test_normal_text_is_left_alone(self):
        self.assertIsNone(self.restore(["Özbekiston, façade, naïve, 5 m², ÖÇ", "Ўзбекистон", "O´zbek"]))

    def test_word_document(self):
        result = run(docx(runs("Øàõ", "ìàò é´ë")))
        self.assertTrue(result["restored"])
        self.assertIn("<w:t>Şax</w:t></w:r><w:r><w:t>mat yöl</w:t>", parts(result)["word/document.xml"])


PDF_SCRIPT = """
const { toLines, toParagraphs } = require("./docs/pdf.js");
const { createDocx } = require("./docs/office.js");
const items = JSON.parse(require("fs").readFileSync(0, "utf8")).map(([str, x, y, width, size = 10]) =>
  ({ str, width, transform: [size, 0, 0, size, x, y] }));
const page = toParagraphs(toLines(items), 600);
createDocx([page, page]).arrayBuffer().then((file) =>
  process.stdout.write(JSON.stringify({ page, file: Buffer.from(file).toString("base64") })));
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
class TestPdf(unittest.TestCase):
    def test_paragraphs(self):
        items = [
            ["Hisobot", 270, 800, 60, 16],
            ["Toshkent ", 65, 760, 100], ["mak-", 450, 760, 100], ["шаҳридаги", 170, 760, 278],
            ["tab va o‘quv", 50, 748, 500], ["markazi.", 50, 736, 60],
            ["1. Birinchi", 50, 724, 500], ["2. Ikkinchi", 50, 712, 80],
            ["katta keма-", 50, 700, 500, 14], ["да", 50, 680, 20], ["Ism", 50, 640, 20], ["Yosh <5", 200, 640, 40],
        ]
        output = subprocess.run(
            ["node", "-e", PDF_SCRIPT], input=json.dumps(items), capture_output=True,
            check=True, encoding="utf-8", cwd=Path(__file__).parent,
        ).stdout
        result = json.loads(output)
        self.assertEqual([item["text"] for item in result["page"]], [
            "Hisobot", "Toshkent шаҳридаги maktab va o‘quv markazi.",
            "1. Birinchi", "2. Ikkinchi", "katta keмада", "Ism\tYosh <5",
        ])
        self.assertEqual([item["center"] for item in result["page"]], [True] + [False] * 5)
        document = parts(result)["word/document.xml"]
        ElementTree.fromstring(document)
        self.assertIn("Yosh &lt;5", document)
        self.assertEqual(document.count("<w:pageBreakBefore/>"), 1)


if __name__ == "__main__":
    unittest.main()
