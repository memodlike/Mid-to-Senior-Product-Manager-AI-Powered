"""План внутреннего выпуска. В расчёте один такт равен половине недели."""

import csv
import json
from dataclasses import dataclass, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Такт 0 открывает N1. Фазы задают самый ранний старт, сдвиг вправо разрешён.
FIRST = {"Инициация": 0, "Планирование": 2, "Разработка": 6,
         "Тестирование": 16, "Выпуск": 22}
PRIORITY = ("must", "should", "could")


@dataclass(frozen=True)
class Case:
    name: str
    away: float = 0
    handoff: bool = False
    repair: str = ""
    demo_by: float | None = None
    growth: int = 0
    early_prep: bool = False
    early_probe: bool = False


BASE = Case("S0")
HANDOFF = Case("S1", away=4, handoff=True)
COMBINED = replace(HANDOFF, name="S123", repair="replace", demo_by=12)
WORST = replace(COMBINED, name="W1", away=6, demo_by=11)
RECOVERY = replace(WORST, name="R", early_prep=True)
COMBINED_PREP = replace(COMBINED, name="S123-R", early_prep=True)
COMBINED_PROBE = replace(COMBINED, name="S123-рано", early_probe=True)
CASES = (
    BASE, Case("S1-ждать", away=4), HANDOFF,
    Case("S2-всё", repair="rewrite"), Case("S2", repair="replace"),
    Case("S3", demo_by=12), COMBINED, WORST, replace(WORST, name="W2", demo_by=10),
    *(replace(c, name=f"{c.name}+{p}%", growth=p)
      for c in (BASE, COMBINED) for p in (15, 30)),
    RECOVERY,
    Case("S2-рано", repair="replace", early_probe=True),
    COMBINED_PROBE, COMBINED_PREP, Case("S0+проба", early_probe=True),
)


def read_tasks():
    with (ROOT / "tasks.csv").open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    tasks = {row["id"]: row for row in rows}
    if len(tasks) != len(rows):
        raise ValueError("Номера задач должны быть уникальны")
    return tasks


def prepare(source, case):
    """Меняем только затронутые работы. Исходная таблица общая для всех прогонов."""
    tasks = {key: row.copy() for key, row in source.items()}
    cut = []
    if case.handoff:
        for key in ("06", "07"):
            tasks[key]["owner"] = "G1"
    if case.demo_by is not None:
        # С начала N9 замораживаем функции. Остаётся один проверенный путь.
        cut = ["25", "26"]
        for key in cut:
            del tasks[key]
    else:
        # Внутреннюю демоверсию собираем с обоими сценариями.
        tasks["22"]["predecessors"] += " 25 26"

    def add(key, owner, weeks, pred, title):
        phase = "Разработка" if case.early_probe else "Тестирование"
        tasks[key] = dict(id=key, task=title, owner=owner, phase=phase,
                          effort_weeks=weeks, predecessors=pred,
                          priority="must", needed_for="both")

    if case.early_probe:
        # Из работ 10 и 11 выделяем один сквозной запрос без мобильного клиента.
        # Остаток остаётся у G1. Фильтр 13 нужен уже для первого замера.
        add("P1", "G1", 1, "03", "Провести один запрос через шлюз к модели и получить ответ")
        add("P2", "G1", 0.5, "P1", "Подключить распознавание и озвучивание одного запроса")
        for key, part in (("10", "P1"), ("11", "P2")):
            tasks[key]["effort_weeks"] = float(source[key]["effort_weeks"]) - tasks[part]["effort_weeks"]
        tasks["10"]["predecessors"] += " P2"
        tasks["10"]["task"] = "Завершить ядро чата и шлюз после первого запроса"
        tasks["11"]["task"] = "Завершить голосовой ввод и озвучивание для клиентов"
        add("P3", "CTO", 0.5, "P2 13",
            "Замерить задержку по пути голос → фильтр → модель → фильтр → озвучивание")
    if case.repair:
        # Проблема видна только после первого замера. До повторной проверки
        # нельзя ни показывать сборку, ни начинать пробу с семьями.
        detection = "P3" if case.early_probe else "18"
        add("A1", "G1", 0.5, detection, "Локализовать причину задержки в отведённое время")
        if case.repair == "rewrite":
            add("A2", "G1", 4, "A1", "Переписать весь сервис чата со шлюзом и голосом")
        else:
            add("A2", "G1", 1, "A1", "Заменить медленный компонент за прежним интерфейсом")
        add("A3", "CTO", 0.5, "A2", "Повторить замер скорости и проверку защиты")
        if case.early_probe:
            # Сборки включают исправление. Полный тест 18 по-прежнему обязателен.
            for key in ("16", "17"):
                tasks[key]["predecessors"] += " A2"
            tasks["18"]["predecessors"] += " A3"
        for key in ("19", "22"):
            tasks[key]["predecessors"] += " A3"
    if not case.early_prep:
        # Обычно PM ждёт приёмки перед подготовкой списка. В R подготовка
        # идёт параллельно, но выдача всё равно требует обеих задач 21 и 23.
        tasks["23"]["predecessors"] += " 21"
    return tasks, cut


def base_steps(task):
    steps = float(task["effort_weeks"]) * 2
    if steps <= 0 or not steps.is_integer():
        raise ValueError(f"Проверьте оценку {task['id']}")
    return int(steps)


def durations(tasks, growth):
    # Округляем прибавку к нагрузке каждого человека один раз, половину вверх.
    # Распределяем добавочные такты пропорционально исходным оценкам. Следующий
    # такт получает работа, которой больше всего недостаёт до её доли (затем id).
    # При росте оценки уже выделенные такты остаются за теми же задачами.
    base = {key: base_steps(task) for key, task in tasks.items()}
    extra = dict.fromkeys(tasks, 0)
    for owner in sorted({task["owner"] for task in tasks.values()}):
        keys = sorted(k for k, t in tasks.items() if t["owner"] == owner)
        total = sum(base[k] for k in keys)
        count = (total * growth + 50) // 100
        for step in range(1, count + 1):
            key = max(keys, key=lambda k: step * base[k] - total * extra[k])
            extra[key] += 1
    return {k: base[k] + extra[k] for k in tasks}


def schedule(tasks, case):
    """На каждом такте свободный человек берёт первую доступную работу
    в порядке must → should → could, затем по id. Начатое не прерываем.
    """
    def order(task):
        # После раннего замера исправление идёт первым, как только человек свободен.
        urgent = case.early_probe and task["id"] in ("A1", "A2", "A3")
        return (not urgent, PRIORITY.index(task["priority"]), task["id"])

    todo = sorted(tasks.values(), key=order)
    lengths = durations(tasks, case.growth)
    busy_until, ends, rows = {}, {}, []
    back = 2 + int(2 * case.away)
    tick = 0
    while todo:
        started = []
        for task in todo:
            owner, key = task["owner"], task["id"]
            if tick < FIRST[task["phase"]] or tick < busy_until.get(owner, 0):
                continue
            deps = task["predecessors"].split()
            if any(dep not in ends or ends[dep] > tick for dep in deps):
                continue
            end = tick + lengths[key]
            if case.away and owner == "iOS" and tick < back and end > 2:
                continue
            busy_until[owner] = ends[key] = end
            rows.append(dict(id=key, task=task["task"], owner=owner,
                             start=tick / 2, end=end / 2, predecessors=deps))
            started.append(task)
        for task in started:
            todo.remove(task)
        if not started and tick >= max(back, max(FIRST.values()), max(ends.values(), default=0)):
            raise ValueError(f"Цикл или отсутствующий предшественник у {todo[0]['id']}")
        tick += 1
    return rows


def run(source, case):
    tasks, cut = prepare(source, case)
    rows = schedule(tasks, case)
    end = {row["id"]: row["end"] for row in rows}
    # При выпуске ждём и разрешения CTO, и готовой раздачи. Срок показа
    # проверяем отдельно от запаса до конца квартала.
    release = max(end["21"], end["23"])
    reserve = 13 - max(end.values())
    late = case.demo_by is not None and end["22"] > case.demo_by
    result = "позже N13" if reserve < 0 else ("резерв N13" if release > 12 else "в срок")
    if late:
        result += ", срыв показа"
    summary = dict(scenario=case.name, absence_weeks=case.away, growth_pct=case.growth,
                   android_test=end["16"], ios_test=end["17"], demo_ready=end["22"],
                   demo_deadline=case.demo_by, release=release, reserve=reserve,
                   cut=" ".join(cut), result=result)
    return summary, rows


def boundaries(source):
    """Ищем первое нарушение, меняя за прогон ровно один параметр."""
    def first_miss(base, field, values, quarter_only=False):
        for value in values:
            case = replace(base, **{field: value})
            row, _ = run(source, case)
            late_demo = case.demo_by is not None and row["demo_ready"] > case.demo_by
            if row["reserve"] < 0 or (late_demo and not quarter_only):
                return value
        raise ValueError("В диапазоне нет нарушения")

    for case in (HANDOFF, RECOVERY):
        absence = first_miss(case, "away", (i / 2 for i in range(1, 27)))
        print(f"В {case.name} первый срыв квартала при отсутствии iOS {absence:g} нед.")
    deadline = first_miss(RECOVERY, "demo_by", (12 - i / 2 for i in range(25)))
    print(f"В R первый срыв показа при переносе на {12 - deadline:g} нед. раньше конца N12.")
    for case in (BASE, RECOVERY):
        growth = first_miss(case, "growth", range(1, 101))
        print(f"В {case.name} первый срыв сроков при росте оценок на {growth}% (шаг 1 п.п.).")
    # Даже без роста оценок работа может выйти за N13. Срок показа здесь не учитываем.
    for case in (COMBINED, COMBINED_PREP, COMBINED_PROBE):
        growth = first_miss(case, "growth", range(101), quarter_only=True)
        if growth == 0:
            print(f"В {case.name} срок выходит за N13 уже при исходных оценках (рост 0%).")
        else:
            print(f"В {case.name} первый выход за N13 при росте оценок на {growth}% (шаг 1 п.п.).")


def main():
    source = read_tasks()
    gantt = {}
    print("Сроки от начала N1 в неделях. 8 = конец N8, 8.5 = середина N9.")
    print("Сценарий   Android   iOS  Демо  Срок  Выдача  Запас  Снято  Итог")
    with (ROOT / "scenarios.csv").open("w", encoding="utf-8", newline="") as output:
        for index, case in enumerate(CASES):
            s, gantt[case.name] = run(source, case)
            if index == 0:
                writer = csv.DictWriter(output, fieldnames=s.keys(), lineterminator="\n")
                writer.writeheader()
            writer.writerow(s)
            print(f"{case.name:<10} {s['android_test']:>7g} {s['ios_test']:>5g}"
                  f" {s['demo_ready']:>5g} {str(case.demo_by or '—'):>5}"
                  f" {s['release']:>7g} {s['reserve']:>6g}  {s['cut'] or '—':<5}  {s['result']}")
    (ROOT / "gantt.json").write_text(json.dumps(gantt, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8")
    print("25 и 26 — второй сценарий показа и его анимация.")
    boundaries(source)


if __name__ == "__main__":
    main()
