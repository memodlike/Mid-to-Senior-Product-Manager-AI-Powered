"""Проверка сохранённых файлов без повторного построения расписания."""

import csv
import json
import sys
from dataclasses import replace
from decimal import Decimal, InvalidOperation
from math import ceil

from final_model import FINAL_CASES, LEVERS, prepare_final
from model import FIRST, PRIORITY, ROOT, base_steps, durations, read_tasks


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_case(source, case, rows, summary):
    tasks, cut = prepare_final(source, case)
    by_id = {r["id"]: r for r in rows}
    require(len(by_id) == len(rows) and by_id.keys() == tasks.keys(),
            "пропущена, добавлена или продублирована задача")
    lengths = durations(tasks, 0)
    free = {}
    for row in sorted(rows, key=lambda r: r["start"]):
        key, owner = row["id"], row["owner"]
        task = tasks[key]
        start, end = row["start"], row["end"]
        require(owner == task["owner"] and row["task"] == task["task"],
                f"{key} изменены исполнитель или название")
        require(start < end and start % 0.5 == end % 0.5 == 0,
                f"{key} неверный интервал")
        require(start >= free.get(owner, 0), f"{key} пересечение работ у {owner}")
        free[owner] = end
        if owner == "iOS" and case.away:
            require(end <= 1 or start >= 1 + case.away, f"{key} iOS в период отсутствия")
        require(2 * start >= FIRST[task["phase"]], f"{key} работа раньше начала фазы")
        deps = task["predecessors"].split()
        require(deps == row["predecessors"], f"{key} изменены зависимости")
        for dep in deps:
            require(by_id[dep]["end"] <= start, f"{key} начата до завершения {dep}")
        require(2 * (end - start) == lengths[key], f"{key} неверная длительность")

    # Считаем даты непосредственно по интервалам в JSON, включая оба
    # условия выдачи. Проверяем и отрицательный запас, и срок самого показа.
    ends = {k: row["end"] for k, row in by_id.items()}
    probe = by_id["P3"]
    ready = max(ends["P2"], ends["13"], ends["03"])
    require(probe["owner"] == "CTO" and probe["start"] == ready,
            "CTO должен начать замер сразу после готовности голоса и фильтра")
    # В итоговом плане неделя замера следует из графика, а не задаётся вручную.
    require(float(summary["probe_week"]) == ends["P3"], "неверная дата пробы")
    require(summary["label_ru"] == case.label_ru and case.label_ru, "неверное описание")
    require(ends["P3"] <= by_id["18"]["start"], "проба позже начала полного теста")
    require(ends["P3"] == ready + 0.5, "замер должен занять полнедели")
    for key, part in (("10", "P1"), ("11", "P2")):
        work = sum(ends[k] - by_id[k]["start"] for k in (key, part))
        require(work == float(source[key]["effort_weeks"]),
                f"{key} изменилась суммарная работа G1")
    if case.repair:
        early = case.name in {"F2e", "F4e"}
        detection = "P3" if early else "18"
        require(by_id["A1"]["predecessors"] == [detection], "неверный момент обнаружения")
        if early:
            require(ends["A3"] <= by_id["18"]["start"], "полный тест раньше перепроверки")
        else:
            require(ends["18"] <= by_id["A1"]["start"], "исправление до полного теста")
    if case.early_prep:
        require(by_id["23"]["start"] == by_id["21"]["start"],
                "подготовка раздачи должна идти параллельно с приёмкой")

    release = max(ends["21"], ends["23"])
    reserve = 13 - max(ends.values())
    require("growth_pct" not in summary, "лишний столбец growth_pct")
    expected = dict(android_test=ends["16"], demo_ready=ends["22"],
                    release=release, reserve=reserve, absence_weeks=case.away)
    if "b" in case.levers:
        require(not summary["ios_test"] and all(r["owner"] != "iOS" for r in rows),
                "в первом выпуске только Android")
    else:
        expected["ios_test"] = ends["17"]
    for field, value in expected.items():
        require(float(summary[field]) == value, f"{field} должно быть {value:g}")
    require(summary["demo_deadline"] == ("" if case.demo_by is None else str(case.demo_by)),
            "неверный срок показа")
    require(summary["cut"].split() == cut, "неверный список снятых задач")
    result = "в срок" if release <= 12 else "резерв N13"
    if reserve < 0:
        result = "позже N13"
    if case.demo_by is not None and ends["22"] > case.demo_by:
        result += ", срыв показа"
    require(summary["result"] == result, "неверный итог")


def check_levers(case, gantt):
    """Сравниваем длительности с тем же планом без мер."""
    def weeks(name):
        return {r["id"]: r["end"] - r["start"] for r in gantt[name]}

    expected = weeks(case.name[:-len(case.levers)])
    if "b" in case.levers:
        for key in ("06", "07", "08", "17"):
            del expected[key]
    if "c" in case.levers:
        expected["14"] = ceil(expected["14"]) / 2
        expected["19"] = 0.5
    if "d" in case.levers:
        for key in ("24", "25", "26"):
            del expected[key]
    require(weeks(case.name) == expected, "мера изменила посторонние работы или их оценки")


def check_files(source, cases, prefix):
    with (ROOT / f"{prefix}scenarios.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    summaries = {s["scenario"]: s for s in rows}
    gantt = json.loads((ROOT / f"{prefix}gantt.json").read_text(encoding="utf-8"))
    require(len(rows) == len(cases) and summaries.keys() == gantt.keys() ==
            {case.name for case in cases}, "состав сценариев расходится")
    for case in cases:
        try:
            check_case(source, case, gantt[case.name], summaries[case.name])
            if case.levers:
                check_levers(case, gantt)
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"{case.name} — {error}") from error
    print(f"OK — {prefix}scenarios.csv, сценариев {len(rows)}, интервалов {sum(map(len, gantt.values()))}.")
    return summaries


def longest_chain_units(tasks, target, percent):
    """Длиннейшая цепочка предшественников до задачи с учётом начала фаз."""
    memo, active = {}, set()

    def finish(key):
        if key in memo:
            return memo[key]
        require(key in tasks and key not in active, f"цикл или отсутствует задача {key}")
        active.add(key)
        task = tasks[key]
        earliest = max((finish(dep) for dep in task["predecessors"].split()), default=0)
        earliest = max(earliest, FIRST[task["phase"]] * 100)
        memo[key] = earliest + base_steps(task) * (100 + percent)
        active.remove(key)
        return memo[key]

    return finish(target)


def plan_for(by_name, scenario, measures):
    require(scenario in by_name, f"неизвестный сценарий {scenario}")
    require(measures in ("none", *LEVERS, "ac"), f"{scenario} неизвестный набор мер {measures}")
    plan = by_name[scenario]
    if scenario == "F0" and measures != "none":
        return replace(plan, early_prep="a" in measures,
                       levers="".join(key for key in measures if key != "a"))
    return plan


def check_growth(source, final_summaries):
    columns = ["scenario", "measures", "growth_pct", "release_exact", "release", "reserve"]
    with (ROOT / "growth.csv").open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        require(reader.fieldnames == columns, "неверные столбцы growth.csv")
        rows = list(reader)
    require(rows, "growth.csv пуст")
    by_name = {plan.name: plan for plan in FINAL_CASES}
    tasks_cache, groups, matched_zero = {}, {}, set()
    for row in rows:
        scenario, measures = row["scenario"], row["measures"]
        pct = int(row["growth_pct"])
        label = f"{scenario}/{measures}+{pct}%"
        require(pct >= 0, f"{label} отрицательный рост")
        raw_exact = row["release_exact"]
        require(len(raw_exact.partition(".")[2]) == 2, f"{label} release_exact без двух знаков")
        exact = Decimal(raw_exact)
        release = Decimal(row["release"])
        reserve = Decimal(row["reserve"])
        require(exact.is_finite() and release.is_finite() and reserve.is_finite() and exact > 0,
                f"{label} неверные числовые значения")
        expected_release = Decimal(ceil(exact * 2)) / 2
        require(release == expected_release, f"{label} release должно быть {expected_release}")
        require(reserve == 13 - release, f"{label} reserve должно быть {13 - release}")
        if pct == 0 and (scenario != "F0" or measures == "none"):
            require(exact == Decimal(final_summaries[scenario]["release"]),
                    f"{label} release_exact не совпадает с final_scenarios.csv")
            matched_zero.add(scenario)
        group_key = (scenario, measures)
        if group_key not in tasks_cache:
            tasks_cache[group_key], _ = prepare_final(source, plan_for(by_name, scenario, measures))
        chain_units = longest_chain_units(tasks_cache[group_key], "21", pct)
        require(exact * 200 >= chain_units, f"{label} release_exact меньше цепочки задачи 21")
        groups.setdefault(group_key, []).append((pct, exact, release))
    require({"F0", "F4pc"} <= matched_zero, "нет строк с ростом 0% для F0 или F4pc")
    for (scenario, measures), points in groups.items():
        ordered = sorted(points)
        for (prev_pct, prev_exact, prev_rel), (pct, exact, rel) in zip(ordered, ordered[1:]):
            require(pct > prev_pct, f"{scenario}/{measures} повтор процента {pct}")
            require(exact >= prev_exact and rel >= prev_rel,
                    f"{scenario}/{measures} при +{pct}% выдача раньше, чем при +{prev_pct}%")
    print(f"OK — growth.csv, строк {len(rows)}.")


def main():
    source = read_tasks()
    require(18 <= len(source) <= 26, "ожидается от 18 до 26 исходных задач")
    for key, task in source.items():
        require(task["owner"] in {"iOS", "Android", "G1", "G2", "Design", "PM", "CTO", "CEO"}
                and task["priority"] in PRIORITY
                and task["needed_for"] in {"android_test", "ios_test", "demo", "both"},
                f"{key} неизвестная роль, приоритет или назначение")
    summaries = check_files(source, FINAL_CASES, "final_")
    check_growth(source, summaries)
    print("Пересечений и нарушений зависимостей, фаз или отсутствия iOS нет.")
    print("Даты проб, момент обнаружения и параллельная подготовка приглашений проверены.")
    print("Длительности, сроки, запас, сокращения и итоги согласованы с графиком.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, InvalidOperation, csv.Error) as exc:
        print(f"Ошибка проверки — {exc}", file=sys.stderr)
        sys.exit(1)
