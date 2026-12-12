"""Собирает материалы задания и экспортирует документы."""
import sys
sys.dont_write_bytecode = True
import compose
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
STEM = "Karimov_Muhamedzhan_Week9_TeamStructure"
WIDTH = 7.18
INK = "18334A"
TEAL = "176B63"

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
    widths = {
        "Критерий": (.42,.58), "Команда": (.16,.41,.43),
        "Вариант": (.20,.30,.50), "Спринт": (.12,.105,.16,.13,.15,.335),
        "Что из 9.1 влияет на схему": (.42,.58), "Мера из 9.1": (.32,.68),
        "Роль": (.17,.29,.28,.26),
        "Решение": (.296,.065,.055,.09,.09,.055,.09,.12,.139),
        "Риск и основание": (.27,.15,.23,.35),
        "Встреча": (.20,.20,.12,.15,.33), "Срок с выхода": (.16,.40,.44),
        "Практика": (.42,.12,.18,.28),
        "Сигнал": (.22,.39,.39), "Источник": (.21,.42,.37)
    }
    if header[0]=="Месяц":
        return (.09,.09,.09,.115,.26,.355) if len(header)==6 else (.10,.4,.5)
    return widths[header[0]]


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
    vertical = 27 if header[0] in ("Критерий","Практика","Сигнал","Источник","Месяц","Решение","Роль","Мера из 9.1") else 58
    for side in ("top", "bottom", "left", "right"):
        margins.append(element(side, w=vertical if side in ("top", "bottom") else 80, type="dxa"))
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
            if header[0]=="Решение" and cell._tc is not cells.cells[0]._tc:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            inline(p, content)
            if header[0] in ("Практика", "Сигнал"):
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.0
            if content in ("A","A/R"):
                for r in p.runs:
                    r.bold = True
                    r.font.color.rgb = RGBColor.from_string(TEAL)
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
    normal.paragraph_format.line_spacing = 1.075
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
    for p, title in ((s.header.paragraphs[0], "УПРАВЛЕНИЕ КОМАНДОЙ     /     НЕДЕЛЯ 9     /     УРОВЕНЬ 2"),
                     (s.footer.paragraphs[0], "КАРИМОВ МУХАМЕДЖАН     /     УРОВЕНЬ 2 · CASE 2                                    СТР. ")):
        r = p.add_run(title)
        r.font.name, r.font.size = "Arial", Pt(8)
        r.font.color.rgb = RGBColor.from_string("496071")
    field = element("fldSimple", instr="PAGE")
    s.footer.paragraphs[0]._p.append(field)


def main():
    compose.build()
    doc = Document()
    doc.core_properties.title = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()[0].removeprefix("# ")
    doc.core_properties.author = doc.core_properties.last_modified_by = ""
    format_page(doc)
    lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    i = 0
    pending_break = False
    first_page = True
    card = False
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if line == "<!-- page -->":
            pending_break = True
            first_page = False
        elif line == chr(96)*3:
            end = lines.index(line, i)
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.keep_together = True
            run = p.add_run("\n".join(lines[i:end]))
            run.font.name, run.font.size = "Courier New", Pt(10)
            run.font.color.rgb = RGBColor.from_string(INK)
            i = end + 1
        elif i == 3:
            p = doc.add_paragraph()
            run = p.add_run(line)
            run.font.size = Pt(9)
            run.font.color.rgb = RGBColor.from_string("496071")
        elif line.startswith("#"):
            mark, title = line.split(" ", 1)
            card = title == "0. Карточка решения"
            p = doc.add_paragraph(title, style="Title" if len(mark) == 1 else f"Heading {len(mark)-1}")
            if first_page:
                p.paragraph_format.space_before = Pt(4)
                p.paragraph_format.space_after = Pt(3)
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
            if first_page:
                p.paragraph_format.space_after = Pt(1)
                p.paragraph_format.line_spacing = 1.0
            shape = p.add_run().add_picture(str(ROOT / path), width=Inches(WIDTH-.06))
            shape._inline.docPr.set("descr", alt)
        elif line:
            p = doc.add_paragraph()
            if line.startswith(("[план] У дробей", "[план] Для каждого решения", "[план] Из папки работы")):
                p.paragraph_format.line_spacing = 1.0
            if i > 1 and lines[i-2].startswith("|"):
                p.paragraph_format.space_before = Pt(3)
            inline(p, line.removeprefix("- "))
            if first_page:
                p.paragraph_format.space_after = Pt(3)
                p.paragraph_format.line_spacing = 1.0
                for run in p.runs:
                    run.font.size = Pt(9 if card else 10)
                    if card:
                        run.font.name = "Arial Narrow"
                        if len(line) > 140:
                            run._r.get_or_add_rPr().append(element("spacing", val=-5))
    target = ROOT / f"{STEM}.docx"
    doc.save(target)
    with tempfile.TemporaryDirectory(dir=ROOT) as profile:
        subprocess.run(["soffice", "-env:UserInstallation=" + Path(profile).as_uri(), "--headless",
                        "--convert-to", "pdf", "--outdir", str(profile), str(target)], check=True, capture_output=True)
        (Path(profile) / (STEM+".pdf")).replace(ROOT / (STEM+".pdf"))
    if not target.with_suffix(".pdf").is_file():
        raise RuntimeError("LibreOffice не создал PDF")


if __name__ == "__main__":
    main()
