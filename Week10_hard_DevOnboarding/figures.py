"""Строит 4 рисунка для плана онбординга Р5 напрямую из CSV-файлов."""
from __future__ import annotations

import csv
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parent
FIG_DIR = ROOT / "figures"

INK = "#18334A"
TEAL = "#176B63"
AMBER = "#B45309"
SLATE = "#496071"
MUTED = "#6B7C8A"
BG_GRID = "#E5EBEF"
BLUE_SOFT = "#3B6E8C"
PURPLE_SOFT = "#5B507A"

plt.rcParams.update({
    "font.family": ["PT Sans", "Helvetica Neue", "DejaVu Sans"],
    "axes.unicode_minus": False,
    "axes.edgecolor": "#CBD5DC",
    "axes.linewidth": 0.8,
    "xtick.color": INK,
    "ytick.color": INK,
    "text.color": INK,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def load_csv(name: str) -> list[dict[str, str]]:
    with (ROOT / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def style_axes(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color=BG_GRID, linestyle="--", linewidth=0.8)
    ax.set_axisbelow(True)


def fig_calendar_10days() -> None:
    rows = load_csv("days.csv")
    days = [f"Д{r['день']}" for r in rows]
    mins = [int(r["минуты_встреч"]) for r in rows]
    types = [r["тип_активности"] for r in rows]

    color_map = {
        "старт": INK,
        "продукт": BLUE_SOFT,
        "код": BLUE_SOFT,
        "ревью": TEAL,
        "контроль": AMBER,
        "фокус": "#6A8EA4",
        "приёмка": PURPLE_SOFT,
    }
    colors = [color_map.get(t, SLATE) for t in types]

    fig, ax = plt.subplots(figsize=(8.0, 3.35), dpi=180)
    bars = ax.bar(days, mins, color=colors, width=0.62, zorder=3)
    style_axes(ax)

    # Divider between Week 1 and Week 2
    ax.axvline(4.5, color=SLATE, linestyle=":", linewidth=1.1, zorder=2)
    w1 = sum(m for r, m in zip(rows, mins) if r["неделя"] == "Н1")
    w2 = sum(m for r, m in zip(rows, mins) if r["неделя"] == "Н2")
    ax.text(2.0, 140, f"Неделя 1 · {w1} мин", ha="center", va="bottom",
            fontsize=8.5, fontweight="bold", color=INK)
    ax.text(7.0, 140, f"Неделя 2 · {w2} мин", ha="center", va="bottom",
            fontsize=8.5, fontweight="bold", color=TEAL)

    # Reference line: 10% of 8h/day = 48 min (лимит недели 9 в пересчёте на день)
    ax.axhline(48.0, color=TEAL, linestyle="--", linewidth=1.0, zorder=2)
    ax.text(6.5, 53.0, "ориентир: 10% дня = 48 мин", ha="center", va="bottom",
            fontsize=8.0, color=TEAL, zorder=6)

    for b, m in zip(bars, mins):
        inside = 24 <= m <= 45
        y_pos = m - 8.5 if inside else m + 3.5
        txt_col = "white" if inside else INK
        va = "center" if inside else "bottom"
        ax.text(b.get_x() + b.get_width() / 2, y_pos, f"{m}",
                ha="center", va=va, fontsize=8.0, fontweight="bold", color=txt_col, zorder=5)

    ax.set_ylim(0, 156)
    ax.set_ylabel("Синхронные встречи, мин", fontsize=8.8, color=INK)
    fig.text(0.088, 0.915, "Календарь встреч Р5 на 10 рабочих дней (по типам дней)",
             fontsize=11.4, fontweight="bold", color=INK)
    fig.text(0.088, 0.842, f"Встречи собраны в Д1, Д5 и Д10 — всего {w1 + w2} мин за спринт; в остальные дни остаются длинные блоки для кода.",
             fontsize=8.1, color=SLATE)

    legend_items = [
        Patch(facecolor=INK, label="Знакомство и запуск"),
        Patch(facecolor=BLUE_SOFT, label="Продукт и код"),
        Patch(facecolor="#6A8EA4", label="Фокус-дни"),
        Patch(facecolor=TEAL, label="Ревью с Р2"),
        Patch(facecolor=PURPLE_SOFT, label="Приёмка QA"),
        Patch(facecolor=AMBER, label="Контроль (Д5, Д10)"),
    ]
    ax.legend(handles=legend_items, loc="upper center", bbox_to_anchor=(0.5, -0.14),
              ncol=3, frameon=False, fontsize=7.6)

    fig.subplots_adjust(left=0.088, right=0.97, top=0.77, bottom=0.22)
    fig.savefig(FIG_DIR / "calendar_10days.png", dpi=180)
    plt.close(fig)


def fig_meetings_share() -> None:
    rows = load_csv("meetings.csv")
    w1_min = sum(int(r["длительность_мин"]) * int(r["раз_н1"]) for r in rows)
    w2_min = sum(int(r["длительность_мин"]) * int(r["раз_н2"]) for r in rows)
    w1_pct = w1_min / 2400 * 100
    w2_pct = w2_min / 2400 * 100
    sp_min = w1_min + w2_min
    sp_pct = sp_min / 4800 * 100

    labels = [f"Неделя 1\n({w1_min} мин)", f"Неделя 2\n({w2_min} мин)", f"Спринт\n({sp_min} мин)", "Среднее MSFT\n(Meyer et al., 2021)"]
    vals = [w1_pct, w2_pct, sp_pct, 19.5]
    colors = [AMBER, TEAL, INK, "#9AA8B2"]

    fig, ax = plt.subplots(figsize=(7.6, 3.25), dpi=180)
    bars = ax.bar(labels, vals, color=colors, width=0.50, zorder=3)
    style_axes(ax)

    ax.axhline(10.0, color=INK, linestyle="--", linewidth=1.25, zorder=4)
    ax.text(1.5, 10.5, "Лимит недели 9: 10% спринта (480 мин)", ha="center", va="bottom",
            fontsize=7.8, fontweight="bold", color=INK,
            bbox=dict(boxstyle="round,pad=0.16", fc="white", ec="none", alpha=0.92), zorder=5)

    for b, v in zip(bars, vals):
        label = f"{v:.2f}%" if abs(v - sp_pct) < 1e-9 else f"{v:.1f}%"
        ax.text(b.get_x() + b.get_width() / 2, min(v / 2, 5.0), label.replace(".", ","),
                ha="center", va="center", fontsize=9.4, fontweight="bold", color="white", zorder=5)

    ax.set_ylim(0, 24.5)
    ax.set_ylabel("Доля рабочего времени, %", fontsize=8.8, color=INK)
    fig.text(0.088, 0.915, "Доля времени на встречи Р5: недели, спринт и ориентиры",
             fontsize=11.4, fontweight="bold", color=INK)
    fig.text(0.088, 0.84, f"За спринт {sp_pct:.2f}%".replace(".", ",") + " — в лимите недели 9 (10%) и вдвое ниже среднего по исследованию дня разработчиков (19,5%).",
             fontsize=8.1, color=SLATE)

    fig.subplots_adjust(left=0.088, right=0.97, top=0.76, bottom=0.19)
    fig.savefig(FIG_DIR / "meetings_share.png", dpi=180)
    plt.close(fig)


def parse_hours(size_str: str) -> float:
    m = re.search(r"(\d+(?:[.,]\d+)?)", size_str)
    return float(m.group(1).replace(",", ".")) if m else 2.0


def fig_tasks_ladder() -> None:
    rows = load_csv("tasks.csv")
    labels = []
    hours = []
    colors = []
    notes = []

    for r in rows:
        tid = r["id"]
        short_names = {
            "T1": "T1 · Безопасный вклад",
            "T2": "T2 · Дефект в паре с Р2",
            "T3": "T3 · Своё изменение",
        }
        labels.append(short_names.get(tid, tid))
        hours.append(parse_hours(r["размер"]))
        fmt = r["формат"].lower()
        if fmt.startswith("в паре"):
            colors.append(TEAL)
        elif fmt.startswith("самостоятельно"):
            colors.append(INK)
        else:
            colors.append(BLUE_SOFT)
        short_fmt = {
            "T1": "сам + ревью Р2",
            "T2": "в паре с Р2 + ревью",
            "T3": "сам; ревью Р2, приёмка К1, показ",
        }.get(tid, r["формат"])
        notes.append(f"{r['дни']} · {r['размер']} · {short_fmt}")

    y = list(range(len(labels)))
    fig, ax = plt.subplots(figsize=(8.0, 3.25), dpi=180)
    bars = ax.barh(y, hours, color=colors, height=0.58, zorder=3)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8.5)
    ax.invert_yaxis()
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", color=BG_GRID, linestyle="--", linewidth=0.8)
    ax.set_axisbelow(True)

    for b, n in zip(bars, notes):
        ax.text(b.get_width() + 0.35, b.get_y() + b.get_height() / 2, n,
                va="center", ha="left", fontsize=7.6, color=SLATE)

    ax.set_xlim(0, 17.5)
    ax.set_xlabel("Ориентировочный объём задачи, часы", fontsize=8.8, color=INK)
    fig.text(0.285, 0.915, "Лестница первых задач Р5 в редакторе для совместной работы",
             fontsize=11.3, fontweight="bold", color=INK)
    fig.text(0.285, 0.84, "Самостоятельность растёт от безопасной правки (T1) через дефект в паре (T2) к своему изменению (T3).",
             fontsize=7.9, color=SLATE)

    legend_items = [
        Patch(facecolor=BLUE_SOFT, label="Сам + ревью Р2"),
        Patch(facecolor=TEAL, label="В паре с Р2"),
        Patch(facecolor=INK, label="Самостоятельно до приёмки QA"),
    ]
    ax.legend(handles=legend_items, loc="upper center", bbox_to_anchor=(0.45, -0.19),
              ncol=3, frameon=False, fontsize=7.5)

    fig.subplots_adjust(left=0.285, right=0.97, top=0.76, bottom=0.24)
    fig.savefig(FIG_DIR / "tasks_ladder.png", dpi=180)
    plt.close(fig)


def fig_evidence_levels() -> None:
    rows = load_csv("sources.csv")
    levels = ["A", "B", "C", "D"]
    se_ids = {"S05", "S06", "S07", "S08", "S09", "S10", "S11"}

    se_counts = [sum(1 for r in rows if r["уровень"] == lv and r["id"] in se_ids) for lv in levels]
    gen_counts = [sum(1 for r in rows if r["уровень"] == lv and r["id"] not in se_ids) for lv in levels]

    x_labels = [
        "A · Метаанализ /\nSLR",
        "B · Рецензир.\nисследование",
        "C · Отраслевая\nрамка / отчёт",
        "D · Handbook\n(только пример)",
    ]

    fig, ax = plt.subplots(figsize=(7.6, 3.15), dpi=180)
    b1 = ax.bar(x_labels, se_counts, color=TEAL, width=0.52, label="Разработка ПО (SE, n=7)", zorder=3)
    b2 = ax.bar(x_labels, gen_counts, bottom=se_counts, color=INK, width=0.52, label="Общие / межотраслевые (n=9)", zorder=3)
    style_axes(ax)

    for i in range(len(levels)):
        tot = se_counts[i] + gen_counts[i]
        if se_counts[i] > 0:
            ax.text(i, se_counts[i] / 2, str(se_counts[i]), ha="center", va="center",
                    fontsize=9.0, fontweight="bold", color="white")
        if gen_counts[i] > 0:
            ax.text(i, se_counts[i] + gen_counts[i] / 2, str(gen_counts[i]), ha="center", va="center",
                    fontsize=9.0, fontweight="bold", color="white")
        ax.text(i, tot + 0.18, f"всего {tot}", ha="center", va="bottom",
                fontsize=8.2, fontweight="bold", color=INK)

    ax.set_ylim(0, 7.6)
    ax.set_ylabel("Число источников", fontsize=8.8, color=INK)
    fig.text(0.088, 0.915, "Распределение 16 проверенных источников по уровням доказательности",
             fontsize=11.1, fontweight="bold", color=INK)
    fig.text(0.088, 0.84, "12 из 16 источников (75%) — уровни A–B; все 16 открыты и проверены (12 полных текстов + 4 офиц. аннотации).",
             fontsize=7.8, color=SLATE)
    ax.legend(loc="upper right", frameon=False, fontsize=8.0)

    fig.subplots_adjust(left=0.088, right=0.97, top=0.76, bottom=0.19)
    fig.savefig(FIG_DIR / "evidence_levels.png", dpi=180)
    plt.close(fig)


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig_calendar_10days()
    fig_meetings_share()
    fig_tasks_ladder()
    fig_evidence_levels()
    for p in sorted(FIG_DIR.glob("*.png")):
        print(f"GENERATED {p.name} ({p.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
