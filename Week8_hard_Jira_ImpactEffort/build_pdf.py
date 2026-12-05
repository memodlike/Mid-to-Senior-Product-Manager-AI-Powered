"""Build Week8_Jabu_Impact-Effort.pdf from the data files and Jira screenshots.

Run from this folder: python3 build_pdf.py
Needs Google Chrome (headless print to PDF). Standard library only.
"""
import csv
import html
import json
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "Week8_Jabu_Impact-Effort.pdf"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
REPO = "https://github.com/memodlike/Mid-to-Senior-Product-Manager-AI-Powered/tree/main/Week8_hard_Jira_ImpactEffort"
JQL = ("https://memodlike.atlassian.net/issues/?jql=project%20%3D%20CDP%20AND%20labels"
       "%20%3D%20discovery-sprints%20ORDER%20BY%20Rank%20ASC")
DOCS = "https://docs.google.com/document/d/19vdrwXbxXPSZs0YJYebQwBLx4tPmzR2prPvsHSCehZ8/edit?usp=drivesdk"
PORTFOLIO = "https://memodlike.github.io/portfolio-site/#w8-l3"
E = html.escape


def rows(name):
    with (ROOT / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ratio(i, e):
    q = Fraction(i, e)
    if q.denominator == 1:
        return f"{i}/{e} = {q.numerator}"
    text = f"{float(q):.3f}".rstrip("0").rstrip(".").replace(".", ",")
    exact = Fraction(text.replace(",", ".")) == q
    return f"{i}/{e} {'=' if exact else '≈'} {text}"


def pill(priority):
    return f'<span class="pill p-{priority.lower()}">{priority}</span>'


def table(head, body, cls=""):
    th = "".join(f"<th>{h}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in body)
    return f'<table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>'


def main():
    matrix = rows("matrix.csv")
    sched = {r["key"]: r for r in rows("schedule.csv")}
    order = list(sched)
    result = json.loads((ROOT / "evidence/analysis.json").read_text(encoding="utf-8"))
    mc = result["monte_carlo"]["places"]
    alt = result["alternative_rankings"]
    shots = sorted((ROOT / "screenshots").glob("[0-9][0-9]-CDP-*.png"))
    extra_shots = sorted((ROOT / "screenshots").glob("00-*.png"))

    ranking = table(
        ["#", "Jira", "Job Story", "Impact", "Effort, SP", "Impact/Effort", "Priority"],
        [[r["rank"], f'<b>{r["jira_key"]}</b>', E(r["job_story"]), r["impact"], r["effort_sp"],
          ratio(int(r["impact"]), int(r["effort_sp"])), pill(r["jira_priority"])] for r in matrix],
        "rank")
    plan = table(
        ["Шаг", "Jira", "Место I/E", "Старт, SP", "Резерв, SP", "Открывает", "ΣI/ΣSP цепочки", "Гипотезы"],
        [[s["feasible_step"], f'<b>{k}</b>', s["ie_rank"], s["earliest_start_sp"],
          (f'<b class="warn">{s["slack_sp"]}</b>' if s["slack_sp"] != "0" else "0 · крит."),
          s["unblocks"], ratio(*map(int, s["closure_ratio"].split("/"))),
          s["hypotheses"].upper()] for k, s in sched.items()], "num")
    keys = [r["jira_key"] for r in matrix]
    robust = table(
        ["Jira", "База", "Медиана", "80% прогонов", "Топ-3", "I×E", "I²/E"],
        [[f"<b>{k}</b>", i + 1, f'{mc[k]["median"]:g}', f'{mc[k]["p10"]}–{mc[k]["p90"]}',
          f'{(round(mc[k]["top3_share"] * 1000) + 5) // 10}%', alt["i_times_e"][k],
          alt["i_squared_over_e"][k]] for i, k in enumerate(keys)], "num")

    cards = []
    for p in shots:
        rank, key = p.stem.split("-", 1)
        r = matrix[int(rank) - 1]
        s = sched[key]
        cards.append(f'''<section class="shot">
<h3><span class="num">{int(rank)}</span> {key} · {E(r["jira_priority"])} · {ratio(int(r["impact"]), int(r["effort_sp"]))}
<small>шаг {s["feasible_step"]} из 15 · резерв {s["slack_sp"]} SP · {s["hypotheses"].upper()}</small></h3>
<img src="{p.as_uri()}"></section>''')
    overview = "".join(f'<figure class="wide"><img src="{p.as_uri()}"><figcaption>{E(p.stem)}</figcaption></figure>'
                       for p in extra_shots)
    h04 = ROOT / "screenshots/16-jql-labels-h04.png"
    slice_page = f'''<section class="page">
<h2>7. Jira: срез по гипотезе H04</h2>
<p>JQL <code>project = CDP AND labels = h04 ORDER BY Rank ASC</code> возвращает карточку гипотезы CDP-4 и 11 задач, которые на неё работают. Список Jira сворачивает метки до «первая + N»; все метки видны на карточках ниже.</p>
<figure class="wide"><img src="{h04.as_uri()}"><figcaption>{E(h04.stem)}</figcaption></figure>
</section>''' if h04.exists() else ""

    doc = f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>Jabu · Impact/Effort · Week 8</title>
<style>
@page {{ size: A4 landscape; margin: 12mm 13mm 13mm; }}
* {{ box-sizing: border-box; }}
body {{ font: 9.6pt/1.42 -apple-system, "Helvetica Neue", Arial, sans-serif; color: #17202b; margin: 0; }}
h1 {{ font-size: 30pt; line-height: 1.08; margin: 0 0 8pt; letter-spacing: -.5pt; }}
h2 {{ font-size: 15pt; margin: 0 0 6pt; color: #0b3d5c; }}
h3 {{ font-size: 11pt; margin: 0 0 5pt; }}
p {{ margin: 0 0 6pt; }}
a {{ color: #0a62a8; text-decoration: none; }}
.page {{ page-break-after: always; }}
.cover {{ display: flex; flex-direction: column; justify-content: space-between; height: 180mm; }}
.kicker {{ text-transform: uppercase; letter-spacing: 1.5pt; font-size: 8.5pt; color: #0a62a8; font-weight: 700; }}
.lead {{ font-size: 12.5pt; max-width: 210mm; color: #2c3a48; }}
.tiles {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 7pt; margin: 10pt 0; }}
.tile {{ border: 1px solid #d6e0ea; border-radius: 8pt; padding: 8pt 10pt; background: #f6f9fc; }}
.tile b {{ display: block; font-size: 19pt; color: #0b3d5c; }}
.cols {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14pt; }}
table {{ width: 100%; border-collapse: collapse; font-size: 8.4pt; }}
th {{ text-align: left; background: #0b3d5c; color: #fff; padding: 4pt 5pt; font-weight: 600; }}
td {{ border-bottom: 1px solid #e2e8ef; padding: 3.4pt 5pt; vertical-align: top; }}
tr:nth-child(even) td {{ background: #f7f9fb; }}
table.num td:not(:last-child), table.rank td:not(:nth-child(3)) {{ white-space: nowrap; }}
table.rank {{ font-size: 8pt; }} table.rank td {{ padding: 2.6pt 5pt; line-height: 1.3; }}
.pill {{ display: inline-block; padding: 1pt 6pt; border-radius: 8pt; font-weight: 700; font-size: 7.8pt; color: #fff; }}
.p-highest {{ background: #c62828; }} .p-high {{ background: #ef6c00; }} .p-medium {{ background: #b58b00; }}
.p-low {{ background: #2e7d32; }} .p-lowest {{ background: #546e7a; }}
.warn {{ color: #c62828; }}
.note {{ border-left: 3pt solid #0a62a8; background: #f1f6fb; padding: 6pt 9pt; margin: 6pt 0; }}
ul {{ margin: 0 0 6pt 14pt; padding: 0; }} li {{ margin-bottom: 3pt; }}
.shot {{ page-break-after: always; }}
.shot h3 small {{ display: block; font-weight: 400; color: #546e7a; font-size: 8.5pt; }}
.shot .num {{ display: inline-block; min-width: 18pt; background: #0b3d5c; color: #fff; border-radius: 4pt; text-align: center; }}
.shot img {{ display: block; max-width: 100%; max-height: 165mm; margin: 0 auto; border: 1px solid #cfd8e3; border-radius: 4pt; }}
figure.wide {{ margin: 0; }} figure.wide img {{ max-width: 100%; max-height: 160mm; display: block; margin: 0 auto; border: 1px solid #cfd8e3; }}
figcaption {{ color: #546e7a; font-size: 8pt; margin-top: 3pt; }}
.links a {{ display: block; margin-bottom: 4pt; }}
</style></head><body>

<section class="page cover">
<div>
<div class="kicker">Mid to Senior Product Manager (AI-Powered) · неделя 8 · уровень Hard</div>
<h1>Jabu: какие задачи Discovery<br>делать первыми</h1>
<p class="lead">15 историй Discovery Sprint 1 ранжированы по Impact / Effort в Jira. Effort — Story Points по шкале 1, 2, 3, 5, 8, Impact — от 1 до 5. Отдельная матрица в Google Docs, порядок выполнения по критическому пути и проверка устойчивости рейтинга.</p>
<div class="tiles">
<div class="tile"><b>15</b>историй CDP-10–CDP-24 · 60 SP</div>
<div class="tile"><b>38 SP</b>критический путь; 35 SP, если CDP-19 сократить до 5</div>
<div class="tile"><b>71%</b>прогонов держат CDP-23 в топ-3 при ошибках всех оценок</div>
<div class="tile"><b>37</b>связей Relates с гипотезами H02, H04, H06</div>
</div>
<div class="note" style="font-size:10.5pt;max-width:250mm"><b>Решение PM.</b> Первыми — дешёвые задачи с высоким влиянием: CDP-23 (сверка с порогами), CDP-21 (покрытие выборки), CDP-10 (пороги решений). Последней — CDP-19: прототип на 8 SP с Impact 3. Но выполнять по одному рейтингу нельзя: CDP-23 ждёт тестов, а CDP-19 лежит на критическом пути. Поэтому PM фиксирует пороги в CDP-10, режет прототип CDP-19 до минимума, нужного для наблюдения, и держит CDP-18 в буфере.</div>
</div>
<div class="cols links">
<div><a href="{JQL}">Jira: 15 задач в порядке Rank →</a><a href="{DOCS}">Google Docs: матрица Job Story · Impact · Effort · Impact/Effort →</a></div>
<div><a href="{REPO}">GitHub: данные, скрипты, исследование →</a><a href="{PORTFOLIO}">Портфолио: раздел 8.3 →</a></div>
</div>
<p style="color:#546e7a;font-size:8pt">Учебный кейс. Срез Jira и Google Docs от 5 декабря 2026. Jabu — компания YC S21; сценарий доставки задан курсом и не описывает её текущие операции.</p>
</section>

<section class="page">
<h2>1. Матрица Impact / Effort</h2>
<p>Сортировка по точной дроби; при равенстве выше задача с бо́льшим Impact, затем с меньшим номером. Priority в Jira: Highest от 2, High от 1,25, Medium от 1, Low от 0,6, Lowest ниже 0,6.</p>
{ranking}
</section>

<section class="page">
<h2>2. Как читать оценки</h2>
<div class="cols"><div>
<h3>Impact — насколько результат меняет решение о следующем тесте</h3>
<ul><li><b>5</b> — результат прямо определяет следующий шаг.</li>
<li><b>4</b> — проверяется существенное допущение или качество свидетельств.</li>
<li><b>3</b> — задача готовит материал для проверки.</li>
<li><b>2</b> — упрощает работу, у команды есть обходной путь.</li>
<li><b>1</b> — перенос почти не влияет на ближайшее решение.</li></ul>
<p>Обоснование каждой оценки записано в карточке Jira и в matrix.csv.</p>
</div><div>
<h3>Effort — исходные Story Points команды</h3>
<p>Шкала 1, 2, 3, 5, 8; в этом наборе использованы 2, 3, 5 и 8. В каждой карточке объяснено, почему оценка выше соседнего меньшего шага и ниже большего.</p>
<h3>Где это видно в Jira</h3>
<p>Поле Story Points — Effort. Метка <code>impact-N-…</code> — Impact. Поле Priority — диапазон частного. Rank — точное место. Метки <code>h02/h04/h06</code> и связи Relates — гипотезы, на которые работает задача.</p>
</div></div>
<div class="note"><b>Главная оговорка.</b> Impact и SP — порядковые шкалы. Деление задаёт правило сортировки, а не измерение «ценности на единицу усилия». Поэтому рейтинг проверен на ничьи, альтернативные формулы и одновременные ошибки всех оценок (раздел 4).</div>
</section>

<section class="page">
<h2>3. Рейтинг ценности ≠ порядок выполнения</h2>
<p>CDP-23 первая по I/E, но сверяет наблюдения CDP-18 и CDP-20. В начале спринта готовы только CDP-10 и CDP-12. Допустимый порядок берёт лучшую по I/E задачу из готовых; критический путь посчитан в SP.</p>
{plan}
<div class="cols" style="margin-top:6pt">
<div class="note"><b>CDP-19 — главный рычаг сроков.</b> Последняя по I/E, но на критическом пути и открывает 5 задач. Прототип на 5 SP вместо 8 сокращает спринт с 38 до 35 SP.</div>
<div class="note"><b>CDP-18 можно сдвигать.</b> 8 SP резерва — буфер на набор в Ошакати. Высокий I/E CDP-23 и CDP-21 — ценность последнего шага: с цепочкой предшественников 49/51 и 43/46.</div>
</div>
</section>

<section class="page">
<h2>4. Насколько устойчив рейтинг</h2>
<p>5000 прогонов, seed 42: у всех 15 задач одновременно Impact ±1 и Effort на соседний шаг шкалы. Справа — места по альтернативным формулам.</p>
<div class="cols"><div>{robust}</div><div>
<div class="note"><b>Три устойчивые группы.</b> Верх — CDP-23, CDP-21, CDP-10. Низ — CDP-19 при любом сочетании оценок (медиана 15). Места 4–14 — одна корзина: соседние позиции меняются местами, их упорядочивает критический путь, а не дробь.</div>
<div class="note"><b>Ничьи.</b> 11 из 15 задач делят частное: 1 (пять задач), 4/5 (четыре), 4/3 (две). 2/2 = 5/5, поэтому при равенстве первым сравнивается Impact.</div>
<div class="note"><b>Формула важна.</b> I×E почти переворачивает рейтинг — CDP-18 первая, CDP-23 12-я: умножение вознаграждает дорогие задачи. I²/E сохраняет верх: CDP-23, CDP-10, CDP-21, CDP-12, CDP-15.</div>
<div class="note"><b>Порог «2 из 2».</b> При реальной доле успеха 70% обе сессии пройдут лишь в 49% случаев, при 50% — в 25%. Первая волна ищет критические сбои; доли проверяются расширенным тестом.</div>
</div></div>
</section>

<section class="page">
<h2>5. Когда план ломается и что делает PM</h2>
<div class="cols"><div>
<h3>Сценарии недобора</h3>
<ul><li><b>Нет закупщиков в Ошакати к среде.</b> H04 замораживается, CDP-18 снимается (5 SP вне критического пути). В CDP-14, 16, 17 остаются Соуэто и Лусака. CDP-24 фиксирует пробел.</li>
<li><b>Нет закупщиков в Соуэто или Лусаке.</b> Отдельной задачи для снятия нет: только CDP-18 обслуживает одну гипотезу. CDP-19 сокращается до одного сценария (~5 SP, путь 35 SP), CDP-20 проводит одну серию.</li>
<li><b>Одна критическая ошибка</b> — повторная оплата или неверная точка. Сценарий останавливается до правки, даже если остальные попытки успешны.</li></ul>
</div><div>
<h3>Что изменилось после аудита</h3>
<ul><li>Связи со всеми обслуживаемыми гипотезами: 22 новые Relates (всего 37) и метки h02/h04/h06.</li>
<li>В каждой карточке — строка «Граф исполнения»: резерв, сколько задач открывает, шаг в допустимом порядке.</li>
<li>Критический путь, совместный Monte Carlo, проверка порядковой шкалы и альтернативных формул.</li>
<li>Исследование: порог «2 из 2», пол и устройство в покрытии CDP-21, позиция Jabu по BNPL; исправлены битые ссылки.</li>
<li><code>python3 verify.py</code> пересчитывает всё офлайн.</li></ul>
</div></div>
</section>

<section class="page">
<h2>6. Jira: 15 задач в порядке Rank</h2>
<p>Срез JQL <code>project = CDP AND labels = discovery-sprints ORDER BY Rank ASC</code>: Priority, статус, метки и Story Points. Далее — срез по гипотезе и карточки всех 15 задач в порядке рейтинга.</p>
{overview}
</section>
{slice_page}

{"".join(cards)}

<section>
<h2>Ссылки и проверка</h2>
<div class="links">
<a href="{JQL}">Jira — project = CDP AND labels = discovery-sprints ORDER BY Rank ASC</a>
<a href="{DOCS}">Google Docs — отдельная матрица Impact/Effort</a>
<a href="{REPO}">GitHub — README, matrix.csv, schedule.csv, research.md, analysis.py, verify.py</a>
<a href="{PORTFOLIO}">Портфолио — раздел 8.3</a>
</div>
<p>Оценки Impact, пороги Priority и сценарии чувствительности — решения автора кейса. Полевые пороги — критерии будущих тестов, а не результаты.</p>
</section>
</body></html>'''
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "week8.html"
        src.write_text(doc, encoding="utf-8")
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        "--allow-file-access-from-files", f"--print-to-pdf={OUT}", src.as_uri()],
                       check=True, capture_output=True, timeout=180)
    print(f"{OUT.name}: {OUT.stat().st_size // 1024} KB, {len(shots)} card screenshots")


if __name__ == "__main__":
    main()
