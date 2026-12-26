"""Единый план с пробой во всех сценариях. Прежние выгрузки не перезаписываем."""

import csv
import json
from dataclasses import dataclass, replace

from model import Case, ROOT, durations, prepare, read_tasks, schedule


@dataclass(frozen=True)
class Plan(Case):
    early_probe: bool = True
    found_early: bool = False
    label_ru: str = ""
    levers: str = ""


F0 = Plan("F0", label_ru="Базовый план с пробой")
F1 = Plan("F1", away=4, handoff=True, label_ru="Четыре недели без iOS, подготовка у G1")
F2 = Plan("F2", repair="replace", label_ru="Замена компонента после полного теста")
F4 = replace(F1, name="F4", repair="replace", demo_by=12, label_ru="Три события, позднее обнаружение")
F5 = replace(F4, name="F5", away=6, demo_by=11, early_prep=True,
             label_ru="Шесть недель без инженера iOS, показ в N11, подготовка приглашений параллельно")
MAIN = (
    F0, replace(F1, name="F1w", handoff=False, label_ru="Четыре недели без iOS, ждём"), F1,
    replace(F2, name="F2w", repair="rewrite", label_ru="Переписываем весь сервис"), F2,
    replace(F2, name="F2p", early_prep=True, label_ru="Замена и параллельная подготовка приглашений"),
    replace(F2, name="F2e", found_early=True, label_ru="Замена после ранней пробы"),
    Plan("F3", demo_by=12, label_ru="Один сценарий для инвесторов в конце N12"),
    F4, replace(F4, name="F4p", early_prep=True, label_ru="Три события, подготовка приглашений параллельно"),
    replace(F4, name="F4pb", early_prep=True, levers="b", label_ru="Три события, параллельно, только Android"),
    replace(F4, name="F4pc", early_prep=True, levers="c", label_ru="Три события, параллельно, одна возрастная группа"),
    replace(F4, name="F4e", found_early=True, label_ru="Три события, раннее обнаружение"),
    F5, replace(F5, name="F5b", demo_by=10,
                label_ru="Шесть недель без инженера iOS, показ в N10, подготовка приглашений параллельно"),
)
FINAL_CASES = MAIN
LEVERS = {"a": "подготовка приглашений параллельно", "b": "только Android, iOS после квартала",
          "c": "одна возрастная группа", "d": "без задач 24–26"}


def prepare_final(source, plan):
    # Разделяем наличие пробы и момент обнаружения. При позднем обнаружении
    # оставляем цепочку 18 → A1 из прежней модели, добавляя только пробу G1 и CTO.
    late = bool(plan.repair) and not plan.found_early
    tasks, cut = prepare(source, replace(plan, early_probe=not late))
    if late:
        probe, _ = prepare(source, replace(plan, repair=""))
        for key in ("10", "11", "P1", "P2", "P3"):
            tasks[key] = probe[key]
    tasks["P3"]["task"] += " в длинном диалоге" if plan.found_early else " на коротких вопросах"

    # Длительности в тактах до применения мер (без роста оценок).
    lengths = durations(tasks, 0)
    if "b" in plan.levers:
        cut.extend(("06", "07", "08", "17"))
        # Убираем только сборку iOS. Проверка после ремонта, если она есть, остаётся.
        tasks["19"]["predecessors"] = " ".join(k for k in tasks["19"]["predecessors"].split() if k != "17")
        for key in ("19", "21"):
            tasks[key]["task"] = tasks[key]["task"].replace("на обеих платформах", "на Android")
    if "c" in plan.levers:
        # Половину оценки 14 округляем вверх до целого такта.
        lengths["14"] = (lengths["14"] + 1) // 2
        lengths["19"] = 1
        tasks["14"]["task"] = "Настроить ответы для одной возрастной группы"
        tasks["19"]["task"] += " в одной возрастной группе"
        tasks["24"]["task"] = "Разобрать журнал событий и причины затруднений в группе"
        if "25" in tasks:
            tasks["25"]["task"] = "Подготовить второй сценарий для выбранной группы"
    if "d" in plan.levers:
        cut.extend(("24", "25", "26"))
        tasks["22"]["predecessors"] = "18"
    for key in cut:
        tasks.pop(key, None)
    if "c" in plan.levers:
        cut.extend(("14↓", "19↓"))
    for key, task in tasks.items():
        task["effort_weeks"] = lengths[key] / 2
    return tasks, cut


def calculate(source, plan):
    tasks, cut = prepare_final(source, plan)
    # Все планы считаются без роста оценок.
    rows = schedule(tasks, replace(plan, growth=0))
    end = {r["id"]: r["end"] for r in rows}
    release = max(end["21"], end["23"])
    reserve = 13 - max(end.values())
    result = "позже N13" if reserve < 0 else ("резерв N13" if release > 12 else "в срок")
    if plan.demo_by is not None and end["22"] > plan.demo_by:
        result += ", срыв показа"
    return dict(scenario=plan.name, absence_weeks=plan.away,
                android_test=end["16"], ios_test=end.get("17"), demo_ready=end["22"],
                demo_deadline=plan.demo_by, release=release, reserve=reserve,
                cut=" ".join(cut), result=result, probe_week=end["P3"], label_ru=plan.label_ru), rows


def main():
    source = read_tasks()
    gantt, summaries = {}, []
    for plan in FINAL_CASES:
        summary, gantt[plan.name] = calculate(source, plan)
        summaries.append(summary)
    with (ROOT / "final_scenarios.csv").open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=summaries[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(summaries)
    (ROOT / "final_gantt.json").write_text(json.dumps(gantt, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    print(f"Рассчитано сценариев — {len(summaries)}. Проба включена во все планы.")


if __name__ == "__main__":
    main()
