"""Воспроизвести учебный ряд, графики и сценарии: python3 analysis.py (Pillow)."""
import csv
from pathlib import Path
from statistics import mean, median, stdev

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
BLUE, GREEN, INK, MUTED, GRID = "#285989", "#007A70", "#173044", "#496071", "#D6E0E6"
PALE = "#E5EFF7"
W = 1400


def read_sprints():
    with (ROOT / "sprints.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    strings = {"data_status", "sprint", "phase", "edmondson_total_counts"}
    for row in rows:
        for key, value in row.items():
            if key not in strings:
                row[key] = float(value) if value else None
    return rows


def percentage(numerator, denominator):
    return 100 * numerator / denominator if denominator else None


def safety(histogram):
    scores = []
    for entry in filter(None, histogram.split("|")):
        total, count = map(int, entry.split(":"))
        if not 7 <= total <= 49 or count < 1:
            raise ValueError("Неверная сумма или частота ответов на шкалу Edmondson")
        scores.extend([total / 7] * count)
    return (median(scores) if len(scores) >= 5 else None), len(scores)


def metrics(rows):
    """Доли объединяем по знаменателю, спринтовые медианы — по медиане."""
    def pooled(numerator, denominator):
        return percentage(sum(r[numerator] for r in rows), sum(r[denominator] for r in rows))

    waves = [r["edmondson_total_counts"] for r in rows if r["edmondson_total_counts"]]
    # До и после считаются отдельно: сводная по двум волнам не имеет смысла.
    score = safety(waves[0])[0] if len(waves) == 1 else None
    # Суммируем только волны, которые допускают публикацию по отдельности.
    publishable = [r for r in rows if r["pulse_responses"] >= 5]
    exhaustion = percentage(sum(r["exhausted_responses"] for r in publishable),
                            sum(r["pulse_responses"] for r in publishable))
    return {
        "Velocity": mean(r["done_sp"] for r in rows),
        "Predictability": pooled("done_committed_sp", "committed_sp"),
        "Доля незапланированной работы": pooled("unplanned_person_days", "worked_person_days"),
        "Cycle time": median(r["cycle_time_median_days"] for r in rows),
        "Carry-over": pooled("carryover_sp", "committed_sp"),
        "Change failure rate": pooled("failed_deployments", "deployments"),
        "Шкала Edmondson": score,
        "Участники ретро": median(r["retro_attendees"] for r in rows),
        "Идеи ретро": median(r["retro_ideas"] for r in rows),
        "Выполнение action items": pooled("actions_done_on_time", "actions_due"),
        "Сигнал истощения": exhaustion,
    }


def capacity_parts(row, days_per_sp):
    planned = row["done_committed_sp"] * days_per_sp
    unplanned = row["unplanned_person_days"]
    residual = row["worked_person_days"] - planned - unplanned
    if residual < 0:
        raise ValueError(f"{row['sprint']}: распределение превышает доступные дни")
    return planned, unplanned, residual


def sensitivity(capacity, plan, share, losses, days_per_sp):
    available = max(0, capacity * (1 - share) - losses)
    return min(100, 100 * available / days_per_sp / plan)


def stress_case(rows):
    b3 = next(r for r in rows if r["sprint"] == "B3")
    reference = rows[0]
    days_per_sp = reference["reference_person_days"] / reference["reference_done_sp"]
    _, previous_unplanned, residual = capacity_parts(b3, days_per_sp)
    capacity = b3["worked_person_days"] * .8
    incidents = 2 * b3["incidents"]
    days_per_extra_incident = 1
    unplanned = previous_unplanned + (incidents - b3["incidents"]) * days_per_extra_incident
    plan = next(r["committed_sp"] for r in rows if r["sprint"] == "S1")
    planned_sp = max(0, capacity - unplanned - residual) / days_per_sp
    gap = plan - planned_sp
    daily = capacity / reference["sprint_workdays"]
    return dict(period="Стресс", status="[иллюстрация] условный стресс-сценарий", reference_sp=plan,
                planned_done_sp=planned_sp, stress_capacity_days=capacity, incidents=incidents,
                extra_incident_cost_days=days_per_extra_incident, unplanned_days=unplanned,
                residual_days=residual, predictability_pct=100 * planned_sp / plan,
                gap_sp=gap, equivalent_person_days=gap * days_per_sp, person_days_per_sp=days_per_sp,
                delivery_person_days_per_workday=daily, capacity_workdays=gap*days_per_sp/daily,
                critical_share=1, buffer_days=0, delay_workdays=gap*days_per_sp/daily)


def scale(rows):
    reference = rows[0]
    base = [r for r in rows if r["phase"] == "Базовая линия"]
    ref_sp = reference["reference_done_sp"]
    calibration = reference["reference_person_days"] / ref_sp
    daily_capacity = reference["reference_person_days"] / reference["sprint_workdays"]
    velocity = [r["done_sp"] for r in base]
    trend = (velocity[-1] - velocity[0]) / (len(velocity) - 1)
    projected = [velocity[-1] + step * trend for step in (1, 2)]
    scenarios = []

    def record(period, volumes, *, projection=False, share=None):
        reference_volume = ref_sp * len(volumes)
        gap = reference_volume - sum(volumes)
        equivalent = gap * calibration
        capacity_days = equivalent / daily_capacity
        scenarios.append(dict(
            period=period, reference_sp=reference_volume, volume_sp=sum(volumes),
            trend_sp_per_sprint=trend if projection else "", gap_sp=gap,
            person_days_per_sp=calibration, equivalent_person_days=equivalent,
            delivery_person_days_per_workday=daily_capacity, capacity_workdays=capacity_days,
            critical_share=share if share is not None else "",
            buffer_days=0 if share is not None else "",
            delay_workdays=max(0, capacity_days * share) if share is not None else "",
            status="[иллюстрация] условная проекция" if projection else "[иллюстрация] условная база"))

    for row in base:
        record(row["sprint"], [row["done_sp"]])
    record("B1–B3", velocity)
    for step, volume in enumerate(projected, 1):
        record(f"B3+{step}", [volume], projection=True)
    record("B3+1…B3+2", projected, projection=True)
    for share in (0, 0.5, 1):
        record("B3: критический путь", velocity[-1:], share=share)
    scenario = stress_case(rows)
    scenarios.append(scenario)
    columns = list(dict.fromkeys(key for r in scenarios for key in r))
    with (ROOT / "scale.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(scenarios)
    return scenarios


def fmt(value):
    return "—" if value is None else f"{value:.1f}".removesuffix(".0").replace(".", ",")


def font(size, bold=False):
    # Имена FreeType охватывают типовые установки Linux/Windows; последний путь — macOS.
    candidates = (["DejaVuSans-Bold.ttf", "arialbd.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"]
                  if bold else ["DejaVuSans.ttf", "arial.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf"])
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    raise RuntimeError("Для графиков нужен один из системных шрифтов Arial или DejaVu Sans")


def label(draw, position, text, size=22, fill=INK, anchor="la", bold=False):
    draw.text(position, text, font=font(size, bold), fill=fill, anchor=anchor)


def canvas(height, title, subtitle):
    image = Image.new("RGB", (W, height), "white")
    draw = ImageDraw.Draw(image)
    label(draw, (50, 25), title, 36, bold=True)
    label(draw, (50, 78), subtitle, 31, MUTED)
    return image, draw


def dot(draw, x, y, color, radius=8):
    draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=color, outline="white", width=2)


MODEL = "[иллюстрация]  Макет на условных данных"


def flow_chart(rows, per, target):
    image, draw = canvas(790, "Velocity и выполнение исходного плана", MODEL)
    xs = [150 + i*157 for i in range(len(rows))]
    for metric, unit, top, bottom, high, step in [
        ("Velocity", "SP", 180, 365, 40, 10),
        ("Predictability", "%", 490, 675, 100, 20),
    ]:
        values = [m[metric] for m in per]
        avg, sigma = mean(values[:3]), stdev(values[:3])
        def y(value):
            return bottom - value/high * (bottom-top)
        label(draw, (48, top-55), f"{metric}, {unit}", 32, bold=True)
        label(draw, (1320, top-54), f"База {fmt(avg)}   ·   σ {fmt(sigma)}", 28, MUTED, "ra")
        draw.rectangle((xs[0], y(avg+sigma), xs[-1], y(avg-sigma)), fill=PALE)
        for tick in range(0, high+1, step):
            draw.line((xs[0], y(tick), xs[-1], y(tick)), fill=GRID, width=2)
            label(draw, (118,y(tick)), str(tick), 28, MUTED, "rm")
        if metric == "Predictability":
            for x in range(xs[0], xs[-1], 31):
                draw.line((x, y(80), min(x+18, xs[-1]), y(80)), fill="#A74716", width=4)
        points = [(x,y(v)) for x,v in zip(xs,values)]
        draw.line(points[:3], fill=BLUE, width=5)
        draw.line(points[2:], fill=GREEN, width=5)
        for i, ((x,py), row) in enumerate(zip(points, rows)):
            dot(draw, x, py, BLUE if i<3 else GREEN)
            label(draw, (x, bottom+29), row["sprint"], 27, anchor="mm")
    label(draw, (48,743), "Заливка — база ±1σ.  Пунктир — порог 80%.  S1–S5 — макет дашборда.", 30, MUTED)
    image.save(target)


def scatter_chart(rows, per, target):
    image, draw = canvas(480, "Velocity и доля незапланированной работы", MODEL)
    x = lambda v: 135+(v-15)/30*1080
    y = lambda v: 382-v/40*216
    for tick in range(0,41,10):
        draw.line((135,y(tick),1215,y(tick)), fill=GRID,width=2)
        label(draw,(108,y(tick)),str(tick),29,MUTED,"rm")
    # Разводим близкие пары B1/S4 и S1/B3 выносками, чтобы подписи не касались точек и друг друга.
    offsets = {
        "S5": (-20, 30, "mm"),
        "B1": (-26, -28, "rm"),
        "S4": (24, 30, "lm"),
        "S1": (24, -28, "lm"),
        "B3": (24, 30, "lm"),
    }
    callouts = {"B1", "S4", "S1", "B3"}
    for row, m in zip(rows, per):
        px,py=x(m["Доля незапланированной работы"]),y(m["Velocity"])
        color = BLUE if row["phase"]=="Базовая линия" else GREEN
        dx, dy, anchor = offsets.get(row["sprint"], (14, -22, "lm"))
        if row["sprint"] in callouts:
            lx = px + dx + (6 if anchor == "rm" else -6)
            ly = py + dy + (4 if dy < 0 else -4)
            draw.line((px, py, lx, ly), fill=color, width=2)
        dot(draw,px,py,color)
        label(draw,(px+dx,py+dy),row["sprint"],28,color,anchor,True)
    for tick in range(15,46,5):
        label(draw,(x(tick),411),str(tick),28,MUTED,"mm")
    label(draw,(50,123),"Velocity, SP",29,bold=True)
    label(draw,(680,451),"Доля незапланированной работы, %",29,anchor="mm")
    image.save(target)


def safety_chart(rows, target):
    image,draw=canvas(355,"Шкала Edmondson до и после пилота",MODEL)
    left,right=310,1290
    for tick in range(1,8):
        x=left+(tick-1)*(right-left)/6
        draw.line((x,142,x,276),fill=GRID,width=2)
        label(draw,(x,306),str(tick),29,MUTED,"mm")
    waves=[r for r in rows if r["edmondson_total_counts"]]
    for i,row in enumerate(waves):
        score,n=safety(row["edmondson_total_counts"])
        y=173+78*i
        if score is None:
            label(draw,(52,y),"Итог скрыт",28,MUTED)
            continue
        label(draw,(52,y),f"{row['sprint']}, ответов: {n}",28,anchor="lm")
        x=left+(score-1)*(right-left)/6
        dot(draw,x,y,BLUE if not i else GREEN,13)
        label(draw,(x+23,y),fmt(score),32,anchor="lm",bold=True)
    image.save(target)


def capacity_chart(rows, target):
    image, draw=canvas(449, "Куда ушли 40 человеко-дней", MODEL)
    colors=(BLUE, GREEN, "#9A4E1D")
    for x, name, color in zip((90,410,765), ("Исходный план","Внеплан","Остаток: ожидание и переключения"),colors):
        draw.rectangle((x,128,x+28,155),fill=color)
        label(draw,(x+39,141),name,27,anchor="lm")
    ref=rows[0]
    cost=ref["reference_person_days"]/ref["reference_done_sp"]
    for i,row in enumerate(rows[:3]):
        y=189+83*i
        label(draw,(48,y+24),row["sprint"],29,anchor="lm",bold=True)
        x=140
        for value,color in zip(capacity_parts(row,cost),colors):
            w=value*27
            if value:
                draw.rectangle((x,y,x+w,y+49),fill=color)
                label(draw,(x+w/2,y+25),fmt(value),29,"white","mm",True)
            else:
                label(draw,(x+18,y+25),"0",29,"#9A4E1D","mm",True)
            x+=w
    image.save(target)


def main():
    rows = read_sprints()
    per = [metrics([row]) for row in rows]
    baseline = [row for row in rows if row["phase"] == "Базовая линия"]
    base = metrics(baseline)
    print("[иллюстрация] Макет на условных данных. Показатель | B1–B3 | " + " | ".join(r["sprint"] for r in rows))
    for key in base:
        print(" | ".join([key, fmt(base[key])] + [fmt(m[key]) for m in per]))
    for key in ("Velocity", "Predictability"):
        sample = [metrics([r])[key] for r in baseline]
        print(f"{key}: σ = {fmt(stdev(sample))}; полоса {fmt(mean(sample)-stdev(sample))}…{fmt(mean(sample)+stdev(sample))}")
    for scenario in scale(rows):
        if scenario["period"] == "Стресс":
            print(f"Стресс: {fmt(scenario['planned_done_sp'])} SP плана, Predictability "
                  f"{fmt(scenario['predictability_pct'])}%, задержка до {scenario['delay_workdays']:.2f} раб. дн.")
            continue
        share = scenario["critical_share"]
        if share != "":
            print(f"B3, {share:.0%} на критическом пути: сдвиг {fmt(scenario['delay_workdays'])} раб. дн.")
            continue
        print(f"{scenario['period']} ({scenario['status']}): суммарная Velocity {fmt(scenario['volume_sp'])} SP; "
              f"разрыв {fmt(scenario['gap_sp'])} SP ≈ {fmt(scenario['equivalent_person_days'])} чел.-дн. "
              f"≈ {fmt(scenario['capacity_workdays'])} раб. дн. ёмкости")
    cost = rows[0]["reference_person_days"] / rows[0]["reference_done_sp"]
    capacity = rows[0]["worked_person_days"]
    losses = capacity_parts(baseline[-1], cost)[2]
    print("[иллюстрация] Максимум Predictability. План 36/40 SP, потери 0 и как в B3")
    for share in (.15,.2,.25,.3,.4):
        values = [sensitivity(capacity, p, share, lost, cost) for lost in (0,losses) for p in (36,40)]
        print(f"{share:.0%}: " + " | ".join(fmt(v)+"%" for v in values))
    target = ROOT / "figures"
    target.mkdir(exist_ok=True)
    capacity_chart(rows, target / "capacity.png")
    flow_chart(rows, per, target / "flow.png")
    scatter_chart(rows, per, target / "interruptions.png")
    safety_chart(rows, target / "safety.png")


if __name__ == "__main__":
    main()
