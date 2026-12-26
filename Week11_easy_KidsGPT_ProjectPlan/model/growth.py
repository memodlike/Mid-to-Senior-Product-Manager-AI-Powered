"""Точный расчёт роста оценок по событиям: 100 единиц = половина недели."""

import csv
from dataclasses import replace

from final_model import F0, FINAL_CASES, LEVERS, prepare_final
from model import FIRST, PRIORITY, ROOT, base_steps, read_tasks

UNIT = 100
WEEK = 2 * UNIT
MEASURES = ("none", *LEVERS, "ac")
F4PC = next(plan for plan in FINAL_CASES if plan.name == "F4pc")


def measure_plan(base, measures):
    if measures == "none":
        return base
    return replace(base, early_prep="a" in measures,
                   levers="".join(key for key in measures if key != "a"))


def exact_lengths(tasks, percent):
    if percent < 0:
        raise ValueError("Процент роста не может быть отрицательным")
    # effort * (1 + percent / 100) выражается точно в целых единицах.
    return {key: base_steps(task) * (100 + percent) for key, task in tasks.items()}


def schedule_exact(tasks, plan, percent):
    """Те же правила, что в model.schedule, но с переходом от события к событию."""
    def order(task):
        urgent = plan.early_probe and task["id"] in ("A1", "A2", "A3")
        return (not urgent, PRIORITY.index(task["priority"]), task["id"])

    todo = sorted(tasks.values(), key=order)
    lengths = exact_lengths(tasks, percent)
    phase_starts = {FIRST[task["phase"]] * UNIT for task in todo}
    back = (2 + int(2 * plan.away)) * UNIT
    busy_until, ends = {}, {}
    now = 0
    while todo:
        started = []
        for task in todo:
            owner, key = task["owner"], task["id"]
            if now < FIRST[task["phase"]] * UNIT or now < busy_until.get(owner, 0):
                continue
            deps = task["predecessors"].split()
            if any(dep not in ends or ends[dep] > now for dep in deps):
                continue
            end = now + lengths[key]
            if plan.away and owner == "iOS" and now < back and end > 2 * UNIT:
                continue
            busy_until[owner] = ends[key] = end
            started.append(task)
        for task in started:
            todo.remove(task)
        if not todo:
            break
        events = [t for t in busy_until.values() if t > now]
        events.extend(t for t in phase_starts if t > now)
        if plan.away and back > now:
            events.append(back)
        if not events:
            raise ValueError(f"Цикл или отсутствующий предшественник у {todo[0]['id']}")
        now = min(events)
    return ends


def release_units(tasks, plan, percent):
    ends = schedule_exact(tasks, plan, percent)
    return max(ends["21"], ends["23"])


def format_exact(units):
    # Округляем половину вверх: при 100 ед. = 0.5 нед. одна сотая недели равна 2 ед.
    hundredths = (units + 1) // 2
    return f"{hundredths // 100}.{hundredths % 100:02d}"


def ceil_half(units):
    return ((units + 99) // 100) / 2


def max_growth(tasks, plan):
    return max(
        (p for p in range(101) if release_units(tasks, plan, p) <= 13 * WEEK),
        default=None,
    )


def main():
    source = read_tasks()
    cases = (
        *((measure_plan(F0, m), m, (0, 15, 20, 30, 40)) for m in MEASURES),
        (F4PC, "ac", (0, 4, 5, 30)),
    )
    rows, limits = [], []
    for plan, measures, percents in cases:
        # Меры применяем к базовым оценкам, и только потом растим все задачи.
        tasks, _ = prepare_final(source, plan)
        for pct in percents:
            units = release_units(tasks, plan, pct)
            release = ceil_half(units)
            rows.append(dict(
                scenario=plan.name,
                measures=measures,
                growth_pct=pct,
                release_exact=format_exact(units),
                release=release,
                reserve=13 - release,
            ))
        limits.append((plan.name, measures, max_growth(tasks, plan)))
    with (ROOT / "growth.csv").open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for scenario, measures, limit in limits:
        label = f"F0 {'без мер' if measures == 'none' else measures}" if scenario == "F0" else scenario
        if limit is None:
            print(f"{label} — выходит за N13 уже при 0%.")
        else:
            print(f"{label} — выдача до конца N13 при росте до +{limit}%.")


if __name__ == "__main__":
    main()
