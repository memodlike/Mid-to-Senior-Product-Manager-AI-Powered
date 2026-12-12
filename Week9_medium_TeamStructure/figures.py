"""Схема и динамика состава по данным команды."""
import csv
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "figures"
INK, TEAL, PALE = "#18334A", "#176B63", "#EDF4F5"


def read(name):
    with (ROOT / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.reader(f))


def canvas(h):
    image = Image.new("RGB", (1680, h), "white")
    draw = ImageDraw.Draw(image)

    boxes = []

    def label(x, y, value, size=34, color=INK, bold=False, width=1600, inside=None):
        name = "Arial Bold" if bold else "Arial"
        font = Path("/System/Library/Fonts/Supplemental") / (name + ".ttf")
        fallback = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        face = ImageFont.truetype(str(font) if font.exists() else fallback, size)
        box = draw.textbbox((x, y), value, font=face, anchor="mm")
        if box[2]-box[0] > width or min(box[:2]) < 0 or box[2] > 1680 or box[3] > h:
            raise ValueError("Проверьте подпись " + value)
        if inside and not (inside[0] < box[0] and inside[1] < box[1]
                           and box[2] < inside[2] and box[3] < inside[3]):
            raise ValueError("Текст вышел за границу метки " + value)
        for a, b, c, d in boxes:
            if box[0] < c and box[2] > a and box[1] < d and box[3] > b:
                raise ValueError("Пересечение подписей у " + value)
        boxes.append(box)
        draw.text((x, y), value, fill=color, font=face, anchor="mm")
    return image, draw, label


def members(team, unit):
    order = ["Менеджер продукта", "Дизайнер", "QA", "Техлид", "Разработчик"]
    return sorted((r for r in team if r[5] == unit), key=lambda r: order.index(r[1]))


def structure():
    image, draw, label = canvas(686)
    team = read("team")[1:]
    colors = {"0": INK, "4": "#096E66", "5": "#A54C0C", "6": "#65419A"}
    draw.rounded_rectangle((10, 5, 1670, 124), 25, fill=INK)
    label(840, 40, "CPO   ·   Общая цель продукта", 40, "white", True)
    label(840, 91, "Доля новых пространств, где та же пара вернулась к документу  ·  R/N", 34, "white")
    draw.line([(840, 124), (840, 163)], INK, 6)
    draw.line([(420, 205), (420, 162), (1260, 162), (1260, 205)], INK, 6)
    for x, (unit, result, _) in zip((420, 1260), read("units")[1:]):
        people = members(team, unit)
        draw.rounded_rectangle((x-410, 199, x+410, 492), 24, fill=PALE)
        label(x, 244, f"«{unit}»   ·   {len(people)} человек", 44, TEAL, True, 790)
        label(x, 305, result.split(".")[0] + "  ·  " + result.split()[-1].strip("."), 33, INK, True, 795)
        widths = [158 if person[1]=="Техлид" else 90 for person in people]
        gap = 10
        span = sum(widths) + gap*(len(widths)-1)
        if span > 790:
            raise ValueError("Метки не помещаются в карточку " + unit)
        left = x - span//2
        for person, width in zip(people, widths):
            code, role, _, _, month, _, _ = person
            chip = (left, 348, left+width, 418)
            draw.rounded_rectangle(chip, 17, fill=colors[month])
            caption = code + (" · ТЛ" if role=="Техлид" else "")
            label(left+width//2, 382, caption, 35, "white", True, width-10, inside=chip)
            left += width+gap
        core = sum(p[2]=="Ядро" for p in people)
        label(x, 455, f"Исходный состав: {core}   /   Новички: {len(people)-core}", 33, TEAL)
    draw.line([(420, 492), (420, 530), (545, 530)], TEAL, 6)
    draw.line([(1135, 530), (1236, 530)], TEAL, 6)
    draw.polygon([(1232, 514), (1260, 530), (1232, 546)], fill=TEAL)
    draw.line([(1260, 492), (1260, 530)], TEAL, 6)
    label(840, 530, "Контракт события первой правки", 32, TEAL, True, 566)
    for left, (month, color) in zip((70, 500, 790, 1080), colors.items()):
        draw.rounded_rectangle((left, 580, left+36, 616), 8, fill=color)
        legend = "Исходный состав" if month == "0" else "Месяц " + month
        label(left+(197 if month=="0" else 132), 598, legend, 32, INK, True,
              308 if month=="0" else 165)
    label(1490, 598, "ТЛ — техлид", 32, INK, True, 250)
    label(840, 657, "[иллюстрация]  Месяц 6   ·   Техлиды входят в число разработчиков", 32)
    return image


def growth():
    image, draw, label = canvas(615)
    rows = read("growth")[1:]
    label(840, 34, "[иллюстрация]  Численность и возможные связи по месяцам", 39, INK, True)
    for i, title, color, step in [(1, "Человек", TEAL, 5), (2, "Пар", INK, 25)]:
        start = 110 + (i-1)*840
        label(start+340, 105, title, 35, color, True)
        top = max(int(r[i]) for r in rows)
        upper = ((top+step-1)//step)*step
        for v in range(0, upper+1, step):
            y = 503-300*v/upper
            draw.line((start, y, start+689, y), "#CBD9DC", 3)
            label(start-57, y, str(v), 30, width=95)
        for j, r in enumerate(rows):
            x, v = start+58+j*114, int(r[i])
            y = 503-300*v/upper
            draw.rectangle((x-37, y, x+37, 503), color)
            label(x, y-30, str(v), 36, color, True, 103)
            label(x, 536, r[0], 31)
        label(start+340, 590, "Месяц", 30)
    return image


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for func in (structure, growth):
        func().save(OUT / (func.__name__ + ".png"))
