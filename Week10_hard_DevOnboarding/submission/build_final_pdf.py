"""Собирает итоговый 2-страничный PDF A4 из plan.md через Markdown + headless Chrome."""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent
SRC_MD = ROOT / "plan.md"
OUT_PDF = ROOT / "Karimov_Muhamedzhan_Week10_Onboarding_Final.pdf"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
TMP_DIR = Path(os.path.expanduser("~/.local/share/week10-tools/tmp_w10/submission"))


def build_html() -> Path:
    md_text = SRC_MD.read_text(encoding="utf-8")
    body = markdown.markdown(md_text, extensions=["tables"])
    body = re.sub(r"<p>\s*<!-- page -->\s*</p>|<!-- page -->", '<div class="page-break"></div>', body)

    html = f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>План онбординга разработчика на первые две недели</title>
<style>
  @page {{
    size: A4;
    margin: 12mm 13mm 12mm 13mm;
    @top-left {{
      content: "ОНБОРДИНГ РАЗРАБОТЧИКА  /  НЕДЕЛЯ 10  /  УРОВЕНЬ 3";
      font-family: "PT Sans", "Helvetica Neue", Arial, sans-serif;
      font-size: 7.5pt;
      letter-spacing: 0.05em;
      color: #496071;
      border-bottom: 0.6pt solid #D9D9D9;
      padding-bottom: 3pt;
    }}
    @top-right {{
      content: "PRODUCT MASTERS";
      font-family: "PT Sans", "Helvetica Neue", Arial, sans-serif;
      font-size: 7.5pt;
      letter-spacing: 0.05em;
      color: #496071;
      border-bottom: 0.6pt solid #D9D9D9;
      padding-bottom: 3pt;
    }}
    @bottom-left {{
      content: "МУХАМЕДЖАН КАРИМОВ  ·  КОМАНДА «СТАРТ»";
      font-family: "PT Sans", "Helvetica Neue", Arial, sans-serif;
      font-size: 7.5pt;
      letter-spacing: 0.04em;
      color: #496071;
      border-top: 0.6pt solid #D9D9D9;
      padding-top: 3pt;
    }}
    @bottom-right {{
      content: "Стр. " counter(page) " из " counter(pages);
      font-family: "PT Sans", "Helvetica Neue", Arial, sans-serif;
      font-size: 7.5pt;
      color: #496071;
      border-top: 0.6pt solid #D9D9D9;
      padding-top: 3pt;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "PT Sans", "Helvetica Neue", Arial, sans-serif;
    font-size: 10.1pt;
    line-height: 1.29;
    color: #17252E;
    margin: 0;
  }}
  h1 {{
    font-family: "PT Serif", Georgia, serif;
    font-size: 17.5pt;
    line-height: 1.15;
    color: #18334A;
    margin: 0 0 2.5pt 0;
    break-after: avoid;
  }}
  h1 + p {{
    font-size: 8.7pt;
    color: #496071;
    margin: 0 0 6pt 0;
    padding-bottom: 3.5pt;
    border-bottom: 1.5pt solid #18334A;
  }}
  h2 {{
    font-family: "PT Serif", Georgia, serif;
    font-size: 12.6pt;
    line-height: 1.18;
    color: #18334A;
    margin: 8.5pt 0 3.2pt 0;
    padding-left: 7.5pt;
    border-left: 3pt solid #176B63;
    break-after: avoid;
  }}
  h3 {{
    font-family: "PT Sans", "Helvetica Neue", Arial, sans-serif;
    font-size: 10.8pt;
    font-weight: 700;
    color: #176B63;
    margin: 9.5pt 0 3pt 0;
    break-after: avoid;
  }}
  p {{
    margin: 0 0 3.8pt 0;
    orphans: 3;
    widows: 3;
  }}
  ul, ol {{
    margin: 2pt 0 4.5pt 0;
    padding-left: 17pt;
  }}
  li {{
    margin-bottom: 2.2pt;
  }}
  ol + p {{
    margin-top: 8.5pt;
    padding-top: 5.5pt;
    border-top: 0.6pt solid #D4DCE2;
  }}
  strong {{
    color: #18334A;
  }}
  em {{
    color: #2A3F4E;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 3pt 0 4.8pt 0;
    font-size: 9.05pt;
    line-height: 1.22;
    break-inside: avoid;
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
    padding: 3.3pt 5pt;
    border: 0.5pt solid #18334A;
    vertical-align: bottom;
  }}
  td {{
    padding: 2.9pt 5pt;
    border: 0.5pt solid #D4DCE2;
    vertical-align: top;
  }}
  tbody tr:nth-child(even) td {{
    background: #F2F6F7;
  }}
  td:first-child {{
    white-space: nowrap;
  }}
  /* Таблица подготовки (первая в документе): длинные пункты переносятся, страница не сжимается */
  h2:first-of-type + table td:first-child {{
    white-space: normal;
  }}
  h2:first-of-type + table td:nth-child(2),
  h2:first-of-type + table td:last-child {{
    white-space: nowrap;
  }}
  /* Right-aligned narrow Мин column on calendar table (4th column on page 1) */
  table th:nth-child(4), table td:nth-child(4) {{
    text-align: right;
    white-space: nowrap;
    width: 7%;
  }}
  /* Summary row (Итого) on calendar table (7th tbody row) */
  table tbody tr:nth-child(7) td {{
    background: #E7EEF2;
    border-top: 1pt solid #18334A;
    font-weight: 600;
  }}
  /* Last table (tasks) has longer first column title, allow wrap and natural alignment */
  .page-break ~ table th:nth-child(4),
  .page-break ~ table td:nth-child(4) {{
    text-align: left;
    white-space: normal;
    width: 26%;
  }}
  .page-break ~ table td:first-child {{
    white-space: normal;
    width: 22%;
  }}
  .page-break ~ table th:nth-child(2) {{ width: 35%; }}
  .page-break ~ table th:nth-child(3) {{ width: 17%; }}
  .page-break {{
    break-before: page;
    page-break-before: always;
    height: 0;
  }}
</style>
</head>
<body>
{body}
</body>
</html>
"""
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    html_path = TMP_DIR / "final_onboarding.html"
    html_path.write_text(html, encoding="utf-8")
    return html_path


def main() -> None:
    html_path = build_html()
    cmd = [
        CHROME,
        "--headless",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={OUT_PDF}",
        html_path.as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    if not OUT_PDF.is_file() or OUT_PDF.stat().st_size < 10_000:
        raise RuntimeError(f"PDF не создан: {res.stderr}")
    info = subprocess.run(["/opt/homebrew/bin/pdfinfo", str(OUT_PDF)], capture_output=True, text=True)
    pages = re.search(r"^Pages:\s+(\d+)", info.stdout, re.M)
    size_line = re.search(r"^Page size:\s+(.+)", info.stdout, re.M)
    print(f"BUILT {OUT_PDF.name} | bytes={OUT_PDF.stat().st_size} | pages={pages.group(1) if pages else '?'} | {size_line.group(1) if size_line else ''}")


if __name__ == "__main__":
    main()
