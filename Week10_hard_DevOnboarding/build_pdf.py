"""Собирает итоговый PDF формата A4 из README.md, рисунков и приложений через Markdown + headless Chrome."""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent
PDF_PATH = ROOT / "Karimov_Muhamedzhan_Week10_Onboarding.pdf"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
TMP_DIR = Path(os.path.expanduser("~/.local/share/week10-tools/tmp_w10/pdf_build"))


def extract_appendix_protocol() -> str:
    text = (ROOT / "research_protocol.md").read_text(encoding="utf-8")
    # Compact executive protocol excerpt for appendix (full version in research_protocol.md)
    parts = [
        "**Объект и цель:** адаптация нового разработчика Р5 в команде «Старт» (редактор для совместной работы) в первые 10 рабочих дней. Полный текст протокола — в `research_protocol.md`.",
        "",
        "### Вопросы исследования (И1–И7) и гипотезы (Г1–Г5)",
    ]
    q_m = re.search(r"## 1\. Вопросы исследования.*?\n(.*?)\n---", text, re.S)
    h_m = re.search(r"## 2\. Рабочие гипотезы.*?\n(.*?)\n---", text, re.S)
    c_m = re.search(r"(### 3\.4 Критерии включения.*?)(?=\n### 3\.5)", text, re.S)
    t_m = re.search(r"(## 4\. Угрозы валидности.*?)$", text, re.S)
    if q_m:
        parts.append(q_m.group(1).strip())
    if h_m:
        parts.append("\n### Рабочие гипотезы (проверка — Приложение Б)\n")
        parts.append(h_m.group(1).strip())
    if c_m:
        parts.append("\n" + c_m.group(1).strip().replace("### 3.4 ", "### "))
    if t_m:
        parts.append("\n" + t_m.group(1).strip().replace("## 4. ", "### "))
    return "\n".join(parts).strip()


def extract_appendix_prisma_and_hypotheses() -> str:
    text = (ROOT / "research.md").read_text(encoding="utf-8")
    prisma_match = re.search(r"(## 3\. Схема отбора источников \(PRISMA\).*?)(?=\n## 4\. Синтез)", text, re.S)
    hyp_match = re.search(r"(## 5\. Проверка гипотез \(Г1–Г5\).*?)(?=\n## 6\. Ограничения)", text, re.S)
    skills_match = re.search(r"(## 2\. Применение научных навыков по этапам.*?)(?=\n## 3\. Схема отбора)", text, re.S)
    parts = []
    if prisma_match:
        parts.append(prisma_match.group(1).replace("## 3. ", "### Б.1 "))
    if hyp_match:
        parts.append(hyp_match.group(1).replace("## 5. ", "### Б.2 "))
    if skills_match:
        parts.append(skills_match.group(1).replace("## 2. ", "### Б.3 "))
    return "\n\n".join(parts)


def highlight_tags(html: str) -> str:
    # Subtle inline badge styling matching Week 9 editorial tone
    for tag, cls in [
        ("[факт]", "tag-fact"),
        ("[план]", "tag-plan"),
        ("[допущение]", "tag-assump"),
        ("[гипотеза]", "tag-hyp"),
        ("[иллюстрация]", "tag-illus"),
    ]:
        html = html.replace(tag, f'<span class="tag {cls}">{tag}</span>')
    # Convert <!-- page --> markers safely
    html = re.sub(r"<p>\s*<!-- page -->\s*</p>|<!-- page -->", '<div class="page-break"></div>', html)
    # Turn italic takeaway paragraphs right after figures into figure captions
    html = re.sub(r"<p><em>(Вывод:.*?)</em></p>", r'<p class="fig-caption">\1</p>', html)
    return html


def build_html() -> Path:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    app_a = extract_appendix_protocol()
    app_b = extract_appendix_prisma_and_hypotheses()

    full_md = (
        readme.strip()
        + "\n\n<!-- page -->\n\n## Приложение А. Краткий протокол исследования\n\n"
        + app_a
        + "\n\n<!-- page -->\n\n## Приложение Б. Отбор источников, гипотезы и научные навыки\n\n"
        + app_b
        + "\n"
    )

    body_html = markdown.markdown(full_md, extensions=["tables", "fenced_code"])
    body_html = highlight_tags(body_html)
    # Remove forced page breaks inside README body so Chrome flows naturally without orphan pages; keep breaks before Appendices
    # Restore page-break strictly before Приложение А and Приложение Б
    body_html = body_html.replace('<div class="page-break"></div>', '')
    body_html = body_html.replace('<h2>Приложение А.', '<div class="page-break"></div><div class="appendix"><h2>Приложение А.')
    body_html = body_html.replace('<h2>Приложение Б.', '</div><div class="page-break"></div><div class="appendix"><h2>Приложение Б.')
    body_html += '</div>'

    # Set base href to Week10_hard_DevOnboarding so relative figures/*.png resolve cleanly
    base_url = ROOT.as_uri() + "/"

    html = f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<base href="{base_url}">
<title>Онбординг разработчика Р5 — Неделя 10 · Уровень 3</title>
<style>
  @page {{
    size: A4;
    margin: 12mm 11mm 12mm 11mm;
    @top-left {{
      content: "ОНБОРДИНГ РАЗРАБОТЧИКА   /   НЕДЕЛЯ 10   /   УРОВЕНЬ 3";
      font-family: "PT Sans", "Helvetica Neue", Arial, sans-serif;
      font-size: 6.7pt;
      letter-spacing: 0.06em;
      color: #496071;
      border-bottom: 0.5pt solid #D9D9D9;
      padding-bottom: 2.5pt;
      margin-bottom: 3pt;
    }}
    @top-right {{
      content: "PRODUCT MASTERS";
      font-family: "PT Sans", "Helvetica Neue", Arial, sans-serif;
      font-size: 6.7pt;
      letter-spacing: 0.06em;
      color: #496071;
      border-bottom: 0.5pt solid #D9D9D9;
      padding-bottom: 2.5pt;
      margin-bottom: 3pt;
    }}
    @bottom-left {{
      content: "КАРИМОВ МУХАМЕДЖАН   /   УРОВЕНЬ 3 · CASE 3";
      font-family: "PT Sans", "Helvetica Neue", Arial, sans-serif;
      font-size: 6.7pt;
      letter-spacing: 0.05em;
      color: #496071;
      border-top: 0.5pt solid #D9D9D9;
      padding-top: 2.5pt;
    }}
    @bottom-right {{
      content: "СТР. " counter(page) " / " counter(pages);
      font-family: "PT Sans", "Helvetica Neue", Arial, sans-serif;
      font-size: 6.7pt;
      letter-spacing: 0.05em;
      color: #496071;
      border-top: 0.5pt solid #D9D9D9;
      padding-top: 2.5pt;
    }}
  }}
  @page :first {{
    @top-left {{ content: "УПРАВЛЕНИЕ КОМАНДОЙ   /   НЕДЕЛЯ 10   /   УРОВЕНЬ 3"; }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "PT Sans", "Helvetica Neue", Arial, sans-serif;
    font-size: 7.9pt;
    line-height: 1.26;
    color: #17252E;
    margin: 0;
  }}
  h1 {{
    font-family: "PT Serif", Georgia, serif;
    font-size: 16.5pt;
    line-height: 1.14;
    color: #17252E;
    margin: 0 0 2.5pt 0;
    break-after: avoid;
  }}
  h1 + p {{
    font-size: 7.5pt;
    color: #496071;
    margin: 0 0 6pt 0;
    padding-bottom: 3.5pt;
    border-bottom: 1.2pt solid #18334A;
  }}
  h2 {{
    font-family: "PT Serif", Georgia, serif;
    font-size: 11.2pt;
    line-height: 1.18;
    color: #18334A;
    margin: 8pt 0 3pt 0;
    padding-bottom: 1.5pt;
    border-bottom: 0.75pt solid #CBD5DC;
    break-after: avoid;
  }}
  h3 {{
    font-family: "PT Sans", "Helvetica Neue", Arial, sans-serif;
    font-size: 8.8pt;
    font-weight: 700;
    color: #18334A;
    margin: 5.5pt 0 2pt 0;
    break-after: avoid;
  }}
  p {{
    margin: 0 0 2.8pt 0;
    orphans: 3;
    widows: 3;
  }}
  ul, ol {{
    margin: 1pt 0 3pt 0;
    padding-left: 13pt;
  }}
  li {{
    margin-bottom: 0.9pt;
  }}
  code {{
    font-family: "PT Mono", Menlo, monospace;
    font-size: 6.7pt;
    background: #F2F6F7;
    padding: 0.2pt 1.5pt;
    border-radius: 2pt;
    color: #18334A;
  }}
  pre {{
    font-family: "PT Mono", Menlo, monospace;
    font-size: 6.0pt;
    line-height: 1.22;
    background: #F5F8FA;
    border: 0.6pt solid #D9D9D9;
    border-left: 2.5pt solid #176B63;
    padding: 4.5pt 6pt;
    overflow-x: hidden;
    white-space: pre-wrap;
    word-break: break-word;
    break-inside: avoid;
    margin: 3pt 0 4.5pt 0;
  }}
  pre code {{
    background: transparent;
    padding: 0;
    font-size: inherit;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 3pt 0 4.5pt 0;
    font-size: 6.95pt;
    line-height: 1.20;
    table-layout: auto;
  }}
  thead {{
    display: table-header-group;
  }}
  tr {{
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  th {{
    background: #18334A;
    color: #FFFFFF;
    font-weight: 700;
    text-align: left;
    padding: 2.3pt 3.4pt;
    border: 0.5pt solid #18334A;
    vertical-align: bottom;
    word-wrap: break-word;
    overflow-wrap: break-word;
  }}
  td {{
    padding: 1.9pt 3.4pt;
    border: 0.5pt solid #D9D9D9;
    vertical-align: top;
    word-wrap: break-word;
    overflow-wrap: break-word;
  }}
  tbody tr:nth-child(even) td {{
    background: #F2F6F7;
  }}
  img {{
    display: block;
    max-width: 88%;
    max-height: 58mm;
    width: auto;
    height: auto;
    margin: 3.5pt auto 1pt auto;
    border: 0.5pt solid #E5EBEF;
    break-inside: avoid;
  }}
  .fig-caption {{
    font-size: 6.95pt;
    color: #496071;
    font-style: italic;
    text-align: center;
    margin: 0 12pt 4pt 12pt;
    break-before: avoid;
  }}
  a {{
    color: #176B63;
    text-decoration: underline;
    word-break: break-all;
  }}
  .tag {{
    font-weight: 700;
    font-size: 7.6pt;
    color: #176B63;
  }}
  .tag-assump {{ color: #92400E; }}
  .tag-hyp {{ color: #5B507A; }}
  .tag-illus {{ color: #496071; }}
  .page-break {{
    break-before: page;
    page-break-before: always;
    height: 0;
  }}
  .appendix {{
    font-size: 7.5pt;
    line-height: 1.21;
  }}
  .appendix h2 {{
    margin-top: 2pt;
    margin-bottom: 3pt;
  }}
  .appendix h3 {{
    margin: 4pt 0 1.5pt 0;
    font-size: 8.3pt;
  }}
  .appendix li {{
    margin-bottom: 0.45pt;
  }}
  .appendix table {{
    font-size: 6.75pt;
    line-height: 1.16;
    margin: 2pt 0 3.5pt 0;
  }}
  .appendix th, .appendix td {{
    padding: 1.6pt 3pt;
  }}
</style>
</head>
<body>
{body_html}
</body>
</html>
"""
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    html_path = TMP_DIR / "week10_onboarding.html"
    html_path.write_text(html, encoding="utf-8")
    return html_path


def main() -> None:
    html_path = build_html()
    cmd = [
        CHROME,
        "--headless",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_PATH}",
        html_path.as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    if not PDF_PATH.is_file() or PDF_PATH.stat().st_size < 10_000:
        raise RuntimeError(f"PDF не создан или слишком мал: {res.stderr}")
    info = subprocess.run(["/opt/homebrew/bin/pdfinfo", str(PDF_PATH)], capture_output=True, text=True)
    pages = re.search(r"^Pages:\s+(\d+)", info.stdout, re.M)
    size_line = re.search(r"^Page size:\s+(.+)", info.stdout, re.M)
    print(f"BUILT {PDF_PATH.name} | size={PDF_PATH.stat().st_size} bytes | pages={pages.group(1) if pages else '?'} | {size_line.group(1) if size_line else ''}")


if __name__ == "__main__":
    main()
