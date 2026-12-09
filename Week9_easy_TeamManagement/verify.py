"""Check the coursework against its sources. Run in a Python environment with Pillow and pypdf."""
import contextlib
import csv
import hashlib
import io
import re
import sys
import unicodedata
from pathlib import Path
from statistics import mean, median, stdev
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from pypdf import PdfReader

sys.dont_write_bytecode = True
import analysis

ROOT = Path(__file__).resolve().parent
STEM = "Karimov_Muhamedzhan_Week9_TeamManagement"
NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
TAG = r"\[(?:факт|гипотеза|допущение|иллюстрация|план)\]"
PHASES = ["Стабилизация", "Диагностика", "Эксперименты", "Закрепление"]
NAMES = ["Velocity", "Predictability", "Доля незапланированной работы", "Cycle time",
         "Carry-over", "Change failure rate", "Шкала Edmondson", "Участники ретро",
         "Идеи ретро", "Выполнение action items", "Сигнал истощения"]


def check(condition, issue):
    if not condition:
        raise ValueError(issue)


def read_csv(name):
    with (ROOT / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def parse_csv_text(text):
    return list(csv.DictReader(io.StringIO(text)))


def parse_sprints(rows):
    """Convert raw CSV sprint rows into the numeric structure expected by analysis.metrics."""
    strings = {"data_status", "sprint", "phase", "edmondson_total_counts"}
    return [
        {key: (value if key in strings else (float(value) if value else None)) for key, value in row.items()}
        for row in rows
    ]


def rows_of(markdown):
    return [[v.strip() for v in line.strip("|").split("|")]
            for line in markdown.splitlines() if line.startswith("|") and "---" not in line]


def fixed(value, precision=0):
    return f"{value:.{precision}f}".replace(".", ",")


def compact(s):
    return re.sub(r"[\s\u00ad]+", "", unicodedata.normalize("NFKC", s))


def displayed(s):
    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s).replace(chr(96), "")


def check_links(md, research):
    """Verify all non-image Markdown links use absolute http(s) URLs."""
    for name, text in (("README.md", md), ("research.md", research)):
        for bang, label, url in re.findall(r"(!?)\[([^\]]+)\]\(([^)]+)\)", text):
            if not bang:
                check(re.match(r"^https?://", url), f"Относительная или не-HTTP ссылка в {name}: {url}")


def check_text(md, research, rows):
    check_links(md, research)
    headings = [line.lstrip("# ") for line in md.splitlines() if line.startswith("#")]
    check(headings[0] == "Velocity падает, ретро молчит: диагностика до действий", "Заголовок")
    for name in ("Карточка решения", "Часть 1", "Часть 2", "Вопросы", "Роли", "Меры",
                 "Отслеживание", "Чувствительность", "Ограничения метода", "Приложения",
                 "Полная проверка гипотез", "Метрики и пороги решений", "Ситуация 1", "Ситуация 3", "Источники"):
        check(any(name in h for h in headings), f"Нет раздела {name}")
    card = md.split("## 0. Карточка решения")[1].split("Метки:")[0]
    check(re.findall(TAG, card) == ["[факт]", "[гипотеза]", "[план]", "[план]", "[допущение]"], "Пять тезисов карточки")
    check(not any(re.search(TAG, cell) for row in rows for cell in row), "Повтор метки в строке таблицы")
    sources = set(re.findall(r"\*\*R(\d+)\. ", research))
    check(set(re.findall(r"\bR(\d+)\b", md)) == sources and len(sources) == 20, "Номера источников")
    main, appendix = md.split("## 5. Приложения")
    summary = [r for r in rows_of(main) if r[0] in {"Процесс", "Люди", "Измерение"}]
    details = [r for r in rows_of(appendix) if re.match(r"H\d+ · ", r[0])]
    check(len(summary) == len(details) == 9, "Девять гипотез в основе и в приложении")
    for i, (short, full) in enumerate(zip(summary, details), 1):
        branch = ["Процесс", "Люди", "Измерение"][(i-1)//3]
        check(short[0] == branch and short[1].startswith(f"H{i}. "), f"H{i}: ветвь")
        check(len(full) == 4 and full[0].startswith(f"H{i} · ") and "?" in full[1], f"H{i}: след или вопрос")
        check("За:" in full[2] and "Против:" in full[2], f"H{i}: критерии")
        shield, _, stop = full[3].partition(". ")
        check(len(shield) > 10 and re.search("Закрываем|Отменяем|Снимаем|Завершаем|Прекращаем", stop), f"H{i}: ранний выход")
    measures = [row for row in rows if re.match(r"M\d+ · ", row[0])]
    check(len(measures) == 6, "Шесть мер")
    for i, (first, owner, metric, decision) in enumerate(measures, 1):
        check(first.startswith(f"M{i} · ") and any(f"· {p} ·" in first for p in PHASES), f"M{i}: фаза")
        check(re.search(r"S[1-6]", first) and re.search(r"\bR\d+", first), f"M{i}: срок/источник")
        check(re.match("PM|Фасилитатор", owner) and ". " in owner, f"M{i}: владелец и эффект")
        measure, _, shield = metric.partition(". ")
        check(len(measure) > 10 and len(shield) > 12, f"M{i}: метрика и защита")
        check(all(term in decision for term in ("Продолжаем", "Меняем", "Останавливаем")), f"M{i}: решение")
    roles = [row for row in rows if len(row)==3 and row[1].startswith("A — ")]
    check(len(roles) == 5 and all("R — " in r[1] and "C — " in r[2] and "I — " in r[2] for r in roles), "RACI")
    check(any("резерв" in r[0] and "CPO" in r[1] for r in roles), "Когда эскалировать CPO")
    questions = [r for r in rows if len(r) == 3 and r[1].startswith("«") and "?" in r[1] and any(w in r[1] for w in ("Вспомни","Разбер","Расскажи","Опиши","Проследим","Пройдём","Покажи","Восстановим"))]
    check(len(questions) == 11 and all(re.search(r"H\d+", r[2]) for r in questions), "Вопросы и гипотезы")
    for term in ("анонимно до обсуждения", "с прошлых пунктов", "Фасилитатора меняем каждый спринт",
                 "Без владельца или срока", "≥5 полных ответах"):
        check(term in md, f"Правило ретро: {term}")
    print("OK  Карточка решения, 3 ветви, 9 кратких гипотез и полных проверок, 11 вопросов, 6 мер, 5 строк RACI, правила ретро и источники")


def check_scale(md, rows, data, scale_rows):
    base = data[:3]
    ref = float(base[0]["reference_done_sp"])
    days = float(base[0]["reference_person_days"])
    cost = days / ref
    capacity = days / float(base[0]["sprint_workdays"])
    velocity = [float(r["done_sp"]) for r in base]
    gaps = [ref-x for x in velocity]
    changes = [b-a for a, b in zip(velocity, velocity[1:])]
    trend = mean(changes)
    future = [velocity[-1]+trend, velocity[-1]+2*trend]
    future_gaps = [ref-x for x in future]
    check(all(x < 0 for x in changes) and ref > velocity[0], "Три последовательных снижения")

    def addition(values):
        return " + ".join(fixed(v) for v in values)

    def equivalent(gap):
        return f"{fixed(gap*cost)} человеко-дн"  # Russian case depends on the number.

    scale_table = [r for r in rows if len(r)==4 and r[0] in {"B3", "B1–B3 вместе", "Следующие два спринта без изменений"}]
    check(len(scale_table) == 3, "Три окна масштаба в README")
    for row, volumes, deficits in zip(scale_table, [velocity[-1:], velocity, future], [gaps[-1:], gaps, future_gaps]):
        gap = sum(deficits)
        detail = (addition(deficits)+" = ") if len(deficits)>1 else ""
        check(row[1] == addition(volumes) and row[2] == f"{detail}{fixed(gap)} SP", f"{row[0]}: Velocity и разрыв")
        check(row[3].startswith(equivalent(gap)) and f"≈ {fixed(gap*cost/capacity)} рабоч" in row[3], f"{row[0]}: перевод в дни")
    check(f"спад на {fixed(-trend)} SP за спринт" in md and f"{fixed(ref)} SP за спринт" in md, "База сравнения и тренд")
    records = [r for r in scale_rows if r["period"] != "Стресс"]
    expected = {r["sprint"]: [x] for r,x in zip(base, velocity)}
    expected.update({"B1–B3":velocity, "B3+1":future[:1], "B3+2":future[1:], "B3+1…B3+2":future})
    capacity_rows = [r for r in records if r["critical_share"] == ""]
    check(len(capacity_rows) == len(expected) and {r["period"] for r in capacity_rows} == set(expected), "Окна scale.csv")

    def compare(row, values):
        for key, value in values.items():
            check(abs(float(row[key])-value) < 1e-9, f"{row['period']}: {key}")

    for row in records:
        is_date = row["critical_share"] != ""
        name = row["period"]
        volumes = velocity[-1:] if is_date else expected[name]
        gap = ref*len(volumes)-sum(volumes)
        compare(row, dict(reference_sp=ref*len(volumes), volume_sp=sum(volumes), gap_sp=gap,
                          person_days_per_sp=cost, equivalent_person_days=gap*cost,
                          delivery_person_days_per_workday=capacity, capacity_workdays=gap*cost/capacity))
        if name.startswith("B3+"):
            compare(row, {"trend_sp_per_sprint": trend})
            check(row["status"] == "[иллюстрация] условная проекция", "Маркировка проекции")
        else:
            check(row["status"] == "[иллюстрация] условная база" and row["trend_sp_per_sprint"] == "", "Маркировка базового окна")
        if not is_date:
            check(row["buffer_days"] == row["delay_workdays"] == "", "Эквивалент ёмкости выдан за перенос вехи")
    paths = [r for r in records if r["critical_share"] != ""]
    check(sorted(float(r["critical_share"]) for r in paths) == [0, .5, 1], "Три доли критического пути")
    for row in paths:
        share = float(row["critical_share"])
        delay = gaps[-1]*cost/capacity*share
        compare(row, {"buffer_days": 0, "delay_workdays": delay})
        check(row["period"]=="B3: критический путь", "Окно критического пути")
        label = fixed(delay, 1).removesuffix(",0")
        check(re.search(f"{share:.0%} (?:дают|—) {label} д", md), "Сценарий задержки в README")
    print("OK  Разрыв в B3 и за B1–B3, Velocity и разрыв проекции на два спринта, перевод в человеко-дни и рабочие дни, три сценария вехи")


def check_data(md, rows, data, scale_rows):
    sprints = ["B1", "B2", "B3", "S1", "S2", "S3", "S4", "S5"]
    check([r["sprint"] for r in data] == sprints, "Неверное окно ряда")
    phase_order = ["Базовая линия"]*3 + PHASES[:2] + [PHASES[2]]*2 + [PHASES[3]]
    check([r["phase"] for r in data] == phase_order, "Названия/сроки фаз в CSV")
    for phrase in (f"S1 — {PHASES[0]}", f"S2 — {PHASES[1]}", f"S3–S4 — {PHASES[2]}", f"S5–S6 — {PHASES[3]}"):
        check(phrase in md, f"Названия/сроки фаз в README: {phrase}")
    series = [r for r in rows_of(md.split("### База и макет дашборда на условных данных")[1]) if r[0] in sprints]
    check([r[0] for r in series] == sprints, "Неполная таблица спринтов")
    numbers = [r for r in rows if " · " in r[0] and r[0].split(" · ")[0] in NAMES]
    check([r[0].split(" · ")[0] for r in numbers] == NAMES, "Названия метрик в таблице")
    parsed = parse_sprints(data)
    check(list(analysis.metrics(parsed)) == NAMES, "Названия метрик в расчёте")
    due_prev = None
    for row, ref in zip(data, series):
        num = lambda key: float(row[key])
        check(row["data_status"] == "[иллюстрация] " + ("условная база" if row["sprint"].startswith("B") else "макет дашборда на условных данных"), "Статус данных")
        done, planned, committed = map(num, ["done_sp", "done_committed_sp", "committed_sp"])
        check(0 <= planned <= min(done, committed) and num("carryover_sp") == committed-planned, "Состав исходного плана")
        for a, b in (("unplanned_person_days", "worked_person_days"), ("failed_deployments", "deployments"),
                     ("actions_done_on_time", "actions_due"), ("exhausted_responses", "pulse_responses"),
                     ("pulse_responses", "team_size"), ("retro_attendees", "team_size")):
            check(0 <= num(a) <= num(b), f"{row['sprint']}: {a}/{b}")
        if due_prev is not None:
            check(num("actions_due") == due_prev, "В модели срок новых пунктов — следующее ретро")
        due_prev = num("actions_created")
        expected = [row["sprint"], fixed(committed), fixed(planned), fixed(100*planned/committed, 1)+"%",
                    fixed(100*num("unplanned_person_days")/num("worked_person_days"), 1)+"%"]
        check(ref == expected, f"CSV расходится с README в {row['sprint']}")
    base = data[:3]

    def col(key, subset=base):
        return [float(r[key]) for r in subset]

    def ratio(a, b):
        return f"{fixed(sum(col(a)))}/{fixed(sum(col(b)))} = {fixed(100*sum(col(a))/sum(col(b)))}%"

    def wave(r):
        scores = []
        for pair in r["edmondson_total_counts"].split("|"):
            total, count = map(int, pair.split(":"))
            check(7 <= total <= 49 and count > 0, "Частоты шкалы")
            scores.extend([total/7]*count)
        check(5 <= len(scores) <= int(r["team_size"]), "Размер раскрываемой волны")
        return fixed(median(scores), 1), len(scores)

    waves = [r for r in data if r["edmondson_total_counts"]]
    check([r["sprint"] for r in waves] == ["B3", "S5"], "Волны до/после")
    (before, n1), (after, n2) = map(wave, waves)
    check(n1 == n2 == 6 and before == "4,0" and after == "5,0", "Условные волны шкалы")
    v = col("done_sp")
    pred = [100*a/b for a, b in zip(col("done_committed_sp"), col("committed_sp"))]
    baselines = [
        f"{fixed(mean(v))} SP за спринт, σ = {fixed(stdev(v))} SP",
        ratio("done_committed_sp", "committed_sp")+f", σ = {fixed(stdev(pred))} п.п.",
        ratio("unplanned_person_days", "worked_person_days"), fixed(median(col("cycle_time_median_days")))+" дней",
        ratio("carryover_sp", "committed_sp"), ratio("failed_deployments", "deployments"),
        f"{before} из 7, B3, {n1} ответов", f"Медиана {fixed(median(col('retro_attendees')))} из {data[0]['team_size']}",
        f"{fixed(median(col('retro_ideas')))} за спринт", ratio("actions_done_on_time", "actions_due"),
        ratio("exhausted_responses", "pulse_responses")]
    for row, wanted in zip(numbers, baselines):
        check(row[1].split(" → ")[0] == wanted, f"Baseline {row[0]} должен быть {wanted}")
    for record, std in ((pred, stdev(pred)), (v, stdev(v))):
        bounds = f"{fixed(mean(record)-std)}–{fixed(mean(record)+std)}"
        check(bounds in md, f"Полоса шума {bounds} отсутствует")
    check_scale(md, rows, data, scale_rows)
    check(analysis.safety("28:4")[0] is None and analysis.safety("28:5")[0] == 4, "Порог публикации 4/5")
    small = dict(parsed[0], pulse_responses=4, exhausted_responses=1)
    check(analysis.metrics([small])["Сигнал истощения"] is None, "Слишком малая волна нагрузки")
    check(analysis.percentage(0, 0) is None, "Деление на ноль")
    print("OK  8 спринтов, 4 фазы, 11 метрик, все базовые уровни, пропуски, 2 волны, обе полосы ±1σ и защита малых выборок")


def check_exports(md):
    pdf = PdfReader(ROOT / (STEM+".pdf"))
    check(9 <= len(pdf.pages) <= 11, "PDF должен занимать 9–11 страниц")
    pdftext = "\n".join(page.extract_text() for page in pdf.pages)
    with ZipFile(ROOT / (STEM+".docx")) as package:
        doc = ET.fromstring(package.read("word/document.xml"))
        paragraphs = ["".join(t.text or "" for t in p.findall(".//w:t", NS)) for p in doc.findall(".//w:p", NS)]
        media = [package.read(n) for n in package.namelist() if n.startswith("word/media/")]
        figures = [ROOT / f for f in re.findall(r"^!\[.*?\]\((.*?)\)", md, re.M)]
        check(len(media)==len(figures)==4 and set(media)=={f.read_bytes() for f in figures}, "Графики в DOCX устарели")
        paras = []
        for line in md.splitlines():
            if not line or line.startswith(("<!--", "![")) or (line.startswith("|") and "---" in line):
                continue
            if line.startswith("|"):
                paras.extend(displayed(cell.strip()) for cell in line.strip("|").split("|"))
            else:
                paras.append(displayed(line.lstrip("# ").removeprefix("- ")))
        check(paras == [p for p in paragraphs if p], "Текст или таблицы DOCX не совпали с README")
        check(len(doc.findall(".//w:tbl", NS)) == len(re.findall(r"^\| ---", md, re.M)), "Число таблиц в DOCX")
    normalized = compact(pdftext)
    for paragraph in paras:
        check(compact(paragraph) in normalized, f"В PDF не найден текст: {paragraph[:65]}")
    rendered = []
    for page in pdf.pages:
        for operands, operator in page.get_contents().operations:
            if operator == b"Do":
                image = page["/Resources"]["/XObject"][operands[0]]
                if image.get("/Subtype") == "/Image":
                    rendered.append((image["/Width"], image["/Height"]))
    from PIL import Image
    expected_sizes = []
    for path in figures:
        with Image.open(path) as figure:
            expected_sizes.append(figure.size)
    check(rendered == expected_sizes, "Четыре графика нужных размеров в порядке чтения PDF")
    uris = []
    for page in pdf.pages:
        for ref in page.get("/Annots") or []:
            annot = ref.get_object()
            action = annot.get("/A")
            if action and "/URI" in action:
                uris.append(str(action["/URI"]))
    check(uris and all(re.match(r"^https?://", u) for u in uris), "В PDF есть /URI без схемы http(s)")
    print(f"OK  README, DOCX и PDF: тексты и таблицы совпали, 4 графика, {len(uris)} http(s)-ссылок, страниц в PDF: {len(pdf.pages)}")
    return pdftext, "\n".join(paragraphs)


def privacy(contents, announce=True):
    # Fingerprints allow scanning without shipping the employer names in the assignment.
    deny = {"97b68edce756e3c36e6a":12,"b0c60dbf63e4814c00f9":17,"94ed431ac519e8b6fd2a":8,
            "1e6ac283c18648cf39e6":6,"20208caf7b911939879a":16,"5b83485ddeece4570eec":15,
            "5b2bbc57154677e64a75":14,"06533e1bd3d6b51efe33":14,"be9e6ffd919ae71efa1a":8,
            "ff4174e53c9428acc8d6":7}
    for content in contents:
        text = re.sub(r"[^a-zа-яё0-9]+", "", content.lower())
        for size in set(deny.values()):
            substrings = {text[i:i+size] for i in range(len(text)-size+1)}
            check(not any(hashlib.sha256(t.encode()).hexdigest()[:20] in deny for t in substrings),
                  "Найдено название из перечня вариантов работодателя")
    if announce:
        print("OK  Названия работодателя по списку русских и латинских вариантов в текстах и экспортах отсутствуют")


def check_labels(md, require_tags=False):
    context = ""
    for block in md.split("\n\n"):
        if not block or block.startswith(("Метки:", "<!--")):
            continue
        if block.startswith("#"):
            context = ""
        elif block.startswith("!["):
            check(context == "[иллюстрация]", "У графика нет метки [иллюстрация]")
        elif block.startswith("|"):
            if any(k in block.splitlines()[0] for k in ("База →", "Базовая линия →", "Эквивалент ёмкости", "36 SP, потери", "Из плана готово")):
                check(context == "[иллюстрация]", "Числовая таблица без метки [иллюстрация]")
        else:
            status = re.match(TAG, block)
            context = status[0] if status else ""
            if require_tags and not block.startswith(("Мухамеджан Каримов · ", "Объём работы: ")):
                check(bool(status), f"Абзац без метки статуса: {block[:60]}")
            if context == "[факт]":
                cleaned = block.replace("B2B", "")
                check(not re.search(r"\d|%|\bSP\b|человеко-д|потер[ия] ёмкости", cleaned),
                      "Число или условный расчёт под меткой [факт]")
            elif re.search(r"\b[BБ][123]\b.*(?:\d+ SP|\d+%|\d+/\d+)|\d+\s*(?:→|≈)\s*\d+", block):
                check(context == "[иллюстрация]", "Условный результат без маркировки")


def check_models(md, rows, data, scale_rows):
    base = data[:3]
    cost = float(base[0]["reference_person_days"]) / float(base[0]["reference_done_sp"])
    balances = []
    for row in data:
        planned = float(row["done_committed_sp"])*cost
        extra = float(row["unplanned_person_days"])
        residual = float(row["residual_person_days"])
        worked = float(row["worked_person_days"])
        check(residual >= 0 and planned+extra+residual == worked, f"Баланс {row['sprint']}")
        balances.append(residual)
    check(balances[:3] == [0, 2, 4], "Потери B1–B3")
    last = base[-1]
    cap = float(last["worked_person_days"])
    losses = balances[2]
    plans = [float(data[3]["committed_sp"]), float(last["committed_sp"])]
    table = [r for r in rows if len(r)==5 and re.fullmatch(r"\d+%", r[0])]
    check([r[0] for r in table] == ["15%","20%","25%","30%","40%"], "Пять долей внеплана")
    for row in table:
        share = int(row[0][:-1]) / 100
        cells = []
        for loss in (0, losses):
            for plan in plans:
                available = cap - cap*share - loss
                ratio = min(1, max(0, available)/(cost*plan))*100
                check(abs(analysis.sensitivity(cap,plan,share,loss,cost)-ratio)<1e-8, "Функция чувствительности")
                cells.append(fixed(ratio,1).removesuffix(",0")+"%")
        check(row[1:] == cells, f"Чувствительность при {row[0]}")
    limits = [(cap-loss-.8*plans[0]*cost)/cap*100 for loss in (0,losses)]
    check(f"≤{fixed(limits[0])}%" in md and f"граница — {fixed(limits[1])}%" in md, "Граница достижимости")

    stress = [r for r in scale_rows if r["period"] == "Стресс"]
    check(len(stress)==1, "Один стресс-сценарий в scale.csv")
    item = stress[0]
    actual_capacity = cap*.8
    incidents = int(last["incidents"])
    unplanned = float(last["unplanned_person_days"]) + incidents
    done = (actual_capacity-unplanned-losses)/cost
    plan = plans[0]
    deficit = plan-done
    rate = actual_capacity / float(base[0]["sprint_workdays"])
    delay = deficit*cost/rate
    for key, expected in dict(stress_capacity_days=actual_capacity, incidents=2*incidents,
            extra_incident_cost_days=1, unplanned_days=unplanned, residual_days=losses,
            planned_done_sp=done, predictability_pct=100*done/plan, reference_sp=plan, gap_sp=deficit,
            equivalent_person_days=deficit*cost, delivery_person_days_per_workday=rate,
            delay_workdays=delay, capacity_workdays=delay, critical_share=1, buffer_days=0).items():
        check(abs(float(item[key])-expected)<1e-8, f"Стресс, поле {key}")
    paragraph = next(b for b in md.split("\n\n") if b.startswith("[иллюстрация] Стресс"))
    for phrase in (f"с {fixed(cap)} до {fixed(actual_capacity)}",f"с {incidents} до {2*incidents}",
                   f"{fixed(actual_capacity)} − {fixed(unplanned)} − {fixed(losses)} = {fixed(done)} SP из {fixed(plan)}",
                   f"Predictability = {fixed(100*done/plan)}%",f"Разрыв — {fixed(deficit*cost)} чел.-дн.",
                   f"от 0 до {fixed(delay,2)}",f"{fixed(rate,1)} свободных", "CPO"):
        check(phrase in paragraph, f"Стресс в тексте: {phrase}")
    print("OK  20 ячеек чувствительности, две границы 80%, стресс в scale.csv и README, баланс каждого из восьми спринтов")


def check_sources_consistency(md, research):
    """Cross-check R1..R20 years and URLs between README.md and research.md."""
    entries = {}
    for block in research.split("\n\n"):
        match = re.match(r"^\*\*R(\d+)\.", block)
        if match:
            entries[match.group(1)] = block
    sec6 = md.split("## 6. Источники")[1]
    readme_refs = {}
    for num, label, url in re.findall(r"R(\d+)\s+\[([^\]]+)\]\(([^)]+)\)", sec6):
        readme_refs[num] = (label, url)
        entry = entries.get(num, "")
        check(entry, f"Источник R{num} отсутствует в research.md")
        check(url.split("#")[0] in entry, f"Ссылка R{num} расходится между README и research.md")
        year_match = re.search(r"\b((?:19|20)\d\d)\b", label)
        if year_match:
            year = year_match.group(1)
            check(year in entry, f"Год R{num} ({year}) расходится между README и research.md")
            header_year = re.match(r"^\*\*R\d+\.\s+[^*]*?\b((?:19|20)\d\d)\.", entry)
            if header_year and num != "11":
                check(header_year.group(1) == year, f"Год R{num} в заголовке research.md расходится с README ({year})")
    r20_label = readme_refs.get("20", ("", ""))[0]
    r20_entry = entries.get("20", "")
    check("2020" in r20_label and ", 2020." in r20_entry, "R20 Singhal: год публикации должен быть 2020")


def check_editorial(md, research, rows, sprints_rows):
    check_labels(md, require_tags=True)
    check_labels(research)
    sections = md.split("## 2. Часть 2")[1].split("## 3. Чувствительность")[0]
    headings = re.findall(r"^### (.+)$", sections, re.M)
    check(headings == ["Вопросы","Меры","Отслеживание"], "Три подзаголовка части 2")
    summary = rows_of(sections.split("### Отслеживание")[1].split("![")[0])
    names = ["Predictability","Доля незапланированной работы","Потери ёмкости","Change failure rate",
             "Идеи ретро / Выполнение action items","Шкала Edmondson"]
    check([r[0] for r in summary[1:]]==names and all(len(r)==4 and all(r) for r in summary), "Шесть сигналов, срок и решение")
    base = parse_sprints(sprints_rows)[:3]
    values = analysis.metrics(base)
    def fraction(numer,denom):
        return f"{fixed(sum(r[numer] for r in base))}/{fixed(sum(r[denom] for r in base))}"
    expected = [fraction("done_committed_sp","committed_sp")+" = "+fixed(values[names[0]])+"%",
                fraction("unplanned_person_days","worked_person_days")+" = "+fixed(values[names[1]])+"%",
                " / ".join(fixed(r["residual_person_days"]) for r in base)+" чел.-дн.",
                fraction("failed_deployments","deployments")+" = "+fixed(values[names[3]])+"%",
                f"{fixed(values['Идеи ретро'])} идей / "+fraction("actions_done_on_time","actions_due").replace("/"," из "),
                fixed(values[names[5]],1)+" из 7"]
    check([r[1].split(" → ")[0] for r in summary[1:]]==expected,"Базы шести сигналов")
    interpretations = rows_of(sections.split("| Если увидим |")[1])
    check(len(interpretations)>=4 and "Это не успех" in sections and "H6 не снята" in sections, "Четыре правила чтения")
    facts = re.findall(r"^\[факт\].+$", md,re.M)
    check(len(facts)==1 and "Jabu" in facts[0], "Факт ограничен исходным условием")
    for phrase in ("день 1","H7–H9","Дни 2–5","H1–H3","Недели 1–2","H4–H6","≥50% падения"):
        check(phrase in md, "Порядок диагностики: "+phrase)
    agenda = md.split("#### Первое новое ретро")[1].split("<!-- page -->")[0]
    windows=[(int(a),int(b)) for a,b in re.findall(r"\b(\d+)–(\d+) —",agenda)]
    check(windows == [(0,5),(5,12),(12,22),(22,32),(32,37),(37,45)],"Тайминг 45 минут")
    check("1-2-4-All" in agenda and "PM говорит последним" in agenda,"Формат ретро")
    onboarding = md.split("### Ситуация 3. Старожилы недовольны: обучение трёх новичков отвлекает")[1].split("<!-- page -->")[0]
    check(len(rows_of(onboarding))==4 and all(w in onboarding for w in ("фокус","цели","оценке","бадди","часов наставничества","часы вопросов","onboarding-документ","записанные разборы")),"Обе стороны адаптации, меры и три метрики")
    check(any(r[0]=="Провести ретро" and "A — Scrum Master / сменный фасилитатор" in r[1]
              and "C — PM" in r[2] for r in rows),"Ответственность за ретро")
    canonical = ["Зафиксировать план", "Сменить формат ретро", "Восстановить эпизоды",
                 "Один вход для срочных запросов", "Согласовать окно ответа", "Повторить с новым дежурным"]
    measures=[r for r in rows if re.match(r"M\d+ · ",r[0])]
    check([r[0].split(". ")[1] for r in measures]==canonical, "Канонические названия M1–M6")
    check([r[0].split(" · ")[1] for r in measures] == [PHASES[j] for j in (0,0,1,2,2,3)],
          "Фаза каждой из мер M1–M6")
    check({int(n) for n in re.findall(r"\bH(\d+)\b",md)} == set(range(1,10)), "Лишний или пропущенный ID гипотезы")
    check({int(n) for n in re.findall(r"\bM(\d+)\b",md)} == set(range(1,7)), "Лишний или пропущенный ID меры")
    declared = "9 гипотез, 6 мер, 11 основных метрик и 1 производный показатель"
    check(declared in md and "В обзоре 20 источников." in md and "из них 3 добавлены" not in md, "Декларация объёма")
    check(set(re.findall(r"^\*\*R(\d+)\.",research,re.M)) == {str(n) for n in range(1,21)}, "Реестр 20 источников")
    check_sources_consistency(md, research)
    for phrase in ("10.1037/h0061470","10.1177/0973258619875600","3.0.CO;2-4","www.liberatingstructures.com/1-2-4-all","www.informit.com/store/"):
        check(phrase in research, "Проверенный источник: "+phrase)
    print("OK  Маркировка, шесть сигналов в основе, RACI, нейтральные вопросы, правила чтения, 45 минут, адаптация и реестр источников")


def check_terminology(contents):
    forbidden = re.compile(r"\b(?:выпус[кч]\w*|верси\w*)\b", re.I)
    for name, content in contents.items():
        check(not forbidden.search(content), f"Неканонический термин: {name}")
        check(not re.search(r"\b(?!Velocity\b)(?i:velocity)\b",content) if name.endswith((".md",".docx",".pdf",".txt")) else True,
              f"Написание Velocity: {name}")


def verify_sources(md, research, sprints_rows, scale_rows, extra_texts=None):
    """Run all logical, mathematical, editorial, link, and privacy checks in memory."""
    rows = rows_of(md)
    check_editorial(md, research, rows, sprints_rows)
    check_text(md, research, rows)
    check_data(md, rows, sprints_rows, scale_rows)
    check_models(md, rows, sprints_rows, scale_rows)
    texts = {"README.md": md, "research.md": research, **(extra_texts or {})}
    check_terminology(texts)
    privacy(list(texts.values()), announce=False)


def replace_once(text, old, new, label):
    check(old in text, f"Не найден фрагмент для подмены {label}")
    return text.replace(old, new, 1)


def self_test():
    """Verify in memory that each controlled corruption causes source verification to fail."""
    md = (ROOT / "README.md").read_text(encoding="utf-8")
    research = (ROOT / "research.md").read_text(encoding="utf-8")
    sprints_csv = (ROOT / "sprints.csv").read_text(encoding="utf-8")
    scale_csv = (ROOT / "scale.csv").read_text(encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()):
        verify_sources(md, research, parse_csv_text(sprints_csv), parse_csv_text(scale_csv))

    cases = [
        ("a", lambda m, r, sp, sc: (m.replace("78/120 = 65%", "78/120 = 66%"), r, sp, sc)),
        ("b", lambda m, r, sp, sc: (m.replace("78/120", "79/120"), r, sp, sc)),
        ("c", lambda m, r, sp, sc: (replace_once(m, "| 20% | 88,9% |", "| 20% | 89,9% |", "c"), r, sp, sc)),
        ("d", lambda m, r, sp, sc: (replace_once(m, "32 − 19 − 4 = 9", "32 − 19 − 4 = 10", "d"), r, sp, sc)),
        ("e", lambda m, r, sp, sc: (replace_once(m, "8,44 рабочего дня", "8,5 рабочего дня", "e"), r, sp, sc)),
        ("f", lambda m, r, sp, sc: (m.replace("4,0 из 7", "4,5 из 7"), r, sp, sc)),
        ("g", lambda m, r, sp, sc: (replace_once(m, "[план] Одна команда, n ≈ 7.", "Одна команда, n ≈ 7.", "g"), r, sp, sc)),
        ("h", lambda m, r, sp, sc: (replace_once(
            m,
            "https://github.com/memodlike/Mid-to-Senior-Product-Manager-AI-Powered/blob/main/Week9_easy_TeamManagement/research.md",
            "research.md",
            "h",
        ), r, sp, sc)),
        ("i", lambda m, r, sp, sc: (
            replace_once(m, "R20 [Singhal и соавт., 2020]", "R20 [Singhal и соавт., 2019]", "i-md"),
            replace_once(r, "Peer Jacob Svenkerud, 2020.", "Peer Jacob Svenkerud, 2019.", "i-res"),
            sp,
            sc,
        )),
        ("j", lambda m, r, sp, sc: (m, r, replace_once(sp, ",2,2,2,2,6,,,,,,1", ",2,2,2,2,6,,,,,,2", "j"), sc)),
        ("k", lambda m, r, sp, sc: (m, r, sp, replace_once(sc, "32.0,6.0,1,19.0", "32.0,5.0,1,19.0", "k"))),
        ("l", lambda m, r, sp, sc: (replace_once(m, "условиям пилота.", "условиям новой версией пилота.", "l"), r, sp, sc)),
    ]

    for code, mutate in cases:
        m2, r2, sp2, sc2 = mutate(md, research, sprints_csv, scale_csv)
        check((m2, r2, sp2, sc2) != (md, research, sprints_csv, scale_csv), f"SELF-TEST {code}: подмена не изменила вход")
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                verify_sources(m2, r2, parse_csv_text(sp2), parse_csv_text(sc2))
        except (ValueError, KeyError, IndexError) as exc:
            print(f"SELF-TEST {code}: подмена отклонена — {exc}")
        else:
            raise ValueError(f"SELF-TEST {code}: порча не поймана проверкой")
    print(f"SELF-TEST PASS ({len(cases)}/{len(cases)})")


def main():
    md = (ROOT/"README.md").read_text(encoding="utf-8")
    research = (ROOT/"research.md").read_text(encoding="utf-8")
    sprints_rows = read_csv("sprints.csv")
    scale_rows = read_csv("scale.csv")
    files = [p for p in ROOT.iterdir() if p.suffix in {".md", ".py", ".csv", ".txt"}]
    extra = {p.name: p.read_text(encoding="utf-8") for p in files if p.name not in {"verify.py", "README.md", "research.md"}}
    verify_sources(md, research, sprints_rows, scale_rows, extra_texts=extra)
    exported = check_exports(md)
    check_terminology({"rendered.pdf": exported[0], "rendered.docx": exported[1]})
    privacy([*exported, md, research, *extra.values()])
    print("PASS")


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--self-test"]:
            self_test()
        elif not sys.argv[1:]:
            main()
        else:
            raise ValueError(f"Неизвестные аргументы: {' '.join(sys.argv[1:])}")
    except (ValueError, OSError, KeyError, IndexError) as exc:
        sys.exit(f"FAIL  {exc}")
