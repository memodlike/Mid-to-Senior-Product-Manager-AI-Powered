"""Build the submission DOCX and PDF from the reviewed Markdown and its figures."""
import re
import subprocess
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent
STEM = "Karimov_Muhamedzhan_Week9_TeamManagement"
WIDTH = 7.18
INK = "18334A"
TEAL = "176B63"
# Labels in the Markdown are also used as running navigation in the exports.
INLINE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)|(\[(?:факт|гипотеза|допущение|иллюстрация|план)\])|(" + chr(96) + r"[^" + chr(96) + r"]+" + chr(96) + r")")


def element(name, **attrs):
    obj = OxmlElement("w:" + name)
    for key, value in attrs.items():
        obj.set(qn("w:" + key), str(value))
    return obj


def inline(paragraph, value):
    offset = 0
    for match in INLINE.finditer(value):
        paragraph.add_run(value[offset:match.start()])
        label, url, status, code = match.groups()
        if url:
            link = OxmlElement("w:hyperlink")
            link.set(qn("r:id"), paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True))
            run = element("r")
            properties = element("rPr")
            properties.append(element("color", val=TEAL))
            properties.append(element("u", val="single"))
            run.append(properties)
            text = element("t")
            text.text = label
            run.append(text)
            link.append(run)
            paragraph._p.append(link)
        elif status:
            run = paragraph.add_run(status)
            run.bold = True
            run.font.color.rgb = RGBColor.from_string(TEAL)
        else:
            paragraph.add_run(code[1:-1])
        offset = match.end()
    paragraph.add_run(value[offset:])


def fractions(header):
    first = header[0]
    if first.startswith("Гипотеза"):
        return (.18, .19, .39, .24)
    if first.startswith("Мера"):
        return (.24, .20, .25, .31)
    if first.startswith("Метрика"):
        return (.29, .21, .21, .29)
    if first == "Сигнал":
        return (.24, .23, .17, .36)
    if first == "Окно":
        return (.25, .15, .25, .35)
    if first == "Решение":
        return (.36, .30, .34)
    if len(header) == 5:
        return (.14, .15, .22, .21, .28)
    if len(header) == 3:
        return (.16, .53, .31) if first == "Где" else (.16, .45, .39)
    return (.35, .65)


def add_table(doc, lines):
    values = [[t.strip() for t in line.strip("|").split("|")] for line in lines]
    header, body = values[0], values[2:]
    table = doc.add_table(rows=0, cols=len(header))
    table.autofit = False
    widths = [Inches(WIDTH * f) for f in fractions(header)]
    for col, width in zip(table.columns, widths):
        col.width = width
    props = table._tbl.tblPr
    borders = element("tblBorders")
    for name in ("top", "left", "bottom", "right", "insideH", "insideV"):
        borders.append(element(name, val="single", sz="4", color="D9D9D9"))
    props.append(borders)
    margins = element("tblCellMar")
    for side in ("top", "bottom", "left", "right"):
        margins.append(element(side, w=58 if side in ("top", "bottom") else 80, type="dxa"))
    props.append(margins)
    for i, row in enumerate([header, *body]):
        cells = table.add_row()
        row_properties = cells._tr.get_or_add_trPr()
        row_properties.append(element("cantSplit"))
        if not i:
            row_properties.append(element("tblHeader", val=1))
        for cell, content, width in zip(cells.cells, row, widths):
            cell.width = width
            fill = INK if not i else ("F2F6F7" if i % 2 == 0 else "FFFFFF")
            cell._tc.get_or_add_tcPr().append(element("shd", fill=fill))
            p = cell.paragraphs[0]
            p.style = "Table copy"
            inline(p, content)
            if not i:
                for run in p.runs:
                    run.font.color.rgb = RGBColor(255, 255, 255)
                    run.bold = True


def format_page(doc):
    s = doc.sections[0]
    s.page_width, s.page_height = Inches(8.5), Inches(11)
    s.left_margin = s.right_margin = Inches((8.5-WIDTH)/2)
    s.top_margin, s.bottom_margin = Inches(.66), Inches(.65)
    s.header_distance = s.footer_distance = Inches(.27)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Arial", Pt(11)
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing = 1.10
    for style, size in [("Title", 27), ("Heading 1", 19), ("Heading 2", 15), ("Heading 3", 12)]:
        st = doc.styles[style]
        st.font.name, st.font.size = "Arial", Pt(size)
        st.font.color.rgb = RGBColor.from_string("17252E" if style == "Title" else INK)
        st.font.bold = True
        st.paragraph_format.space_before = Pt(8)
        st.paragraph_format.space_after = Pt(5)
    for style in ("Title", "Subtitle"):
        props = doc.styles[style]._element.get_or_add_pPr()
        for border in props.findall(qn("w:pBdr")):
            props.remove(border)
    st = doc.styles.add_style("Table copy", WD_STYLE_TYPE.PARAGRAPH)
    st.font.name, st.font.size = "Arial", Pt(9.5)
    st.paragraph_format.space_after = Pt(1)
    st.paragraph_format.line_spacing = 1.04
    for p, title in ((s.header.paragraphs[0], "PRODUCT MASTERS     /     УПРАВЛЕНИЕ КОМАНДОЙ"),
                     (s.footer.paragraphs[0], "JABU     /     НЕДЕЛЯ 9                                              КАРИМОВ МУХАМЕДЖАН     /     ")):
        r = p.add_run(title)
        r.font.name, r.font.size = "Arial", Pt(8)
        r.font.color.rgb = RGBColor.from_string("496071")
    field = element("fldSimple", instr="PAGE")
    s.footer.paragraphs[0]._p.append(field)


def main():
    doc = Document()
    doc.core_properties.title = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()[0].removeprefix("# ")
    doc.core_properties.author = "Мухамеджан Каримов"
    format_page(doc)
    lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    i = 0
    pending_break = False
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if line == "<!-- page -->":
            pending_break = True
        elif line.startswith("#"):
            mark, title = line.split(" ", 1)
            p = doc.add_paragraph(title, style="Title" if len(mark) == 1 else f"Heading {len(mark)-1}")
            if pending_break:
                p.paragraph_format.page_break_before = True
                pending_break = False
        elif line.startswith("|"):
            start = i - 1
            while i < len(lines) and lines[i].startswith("|"):
                i += 1
            add_table(doc, lines[start:i])
        elif line.startswith("!["):
            alt, path = re.fullmatch(r"!\[(.*?)\]\((.*?)\)", line).groups()
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            shape = p.add_run().add_picture(str(ROOT / path), width=Inches(WIDTH-.06))
            shape._inline.docPr.set("descr", alt)
        elif line:
            p = doc.add_paragraph()
            inline(p, line.removeprefix("- "))
            if line.startswith("Метки:"):
                for run in p.runs:
                    run.font.size = Pt(9)
    target = ROOT / f"{STEM}.docx"
    doc.save(target)
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run(["soffice", "-env:UserInstallation=" + Path(profile).as_uri(), "--headless",
                        "--convert-to", "pdf", "--outdir", str(ROOT), str(target)], check=True)
    if not target.with_suffix(".pdf").is_file():
        raise RuntimeError("LibreOffice не создал PDF")


if __name__ == "__main__":
    main()
