"""Офлайн-проверка плана спринта и фактической выгрузки Jira."""
import argparse
import csv
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COLUMNS = (
    "key", "role", "summary", "job_story", "effort", "effort_rationale",
    "hypothesis_key", "depends_on", "day", "acceptance",
)
ROLES = {
    "Product Manager": ("PM", "role-pm"),
    "Product Designer": ("Design", "role-design"),
    "UX Researcher": ("UX Research", "role-ux-research"),
}
DAYS = ("Пн", "Вт", "Ср", "Чт", "Пт")
ISSUE_KEY = r"CDP-[1-9]\d*"
DRAFT_KEY = r"(?:PM|DESIGN|UX)-\d{2}"


def load_plan(draft):
    with (ROOT / "sprint.csv").open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        assert tuple(reader.fieldnames or ()) == COLUMNS, "Колонки CSV расходятся с ТЗ"
        rows = list(reader)
    assert all(set(row) == set(COLUMNS) and None not in row.values() for row in rows), (
        "Длина строки расходится с колонками CSV"
    )
    tasks = {row["key"]: row for row in rows}
    assert 12 <= len(rows) <= 18 and len(tasks) == len(rows), "Число задач или уникальность ключей"
    assert {row["role"] for row in rows} == ROLES.keys(), "Должно быть ровно три заданных роли"

    totals = Counter()
    efforts = {role: [] for role in ROLES}
    prerequisites = {}
    for key, row in tasks.items():
        task_format = f"(?:{DRAFT_KEY}|{ISSUE_KEY})" if draft else ISSUE_KEY
        assert re.fullmatch(task_format, key), f"{key}: формат ключа задачи"
        hypothesis = row["hypothesis_key"]
        expected_format = r"(?:H\d{2}|CDP-[1-9]\d*)" if draft else ISSUE_KEY
        assert re.fullmatch(expected_format, hypothesis), f"{key}: формат ключа гипотезы"
        assert hypothesis not in tasks, f"{key}: гипотеза должна быть вне спринта"
        assert row["summary"].strip(), f"{key}: нет названия"
        assert re.fullmatch(r"Когда .+, я хочу .+, чтобы .+\.?", row["job_story"]), (
            f"{key}: нарушен формат Job Story"
        )
        sentences = re.split(r"(?<=[.!?])\s+", row["effort_rationale"].strip())
        assert 2 <= len(sentences) <= 4 and all(s and s[-1] in ".!?" for s in sentences), (
            f"{key}: аргументация должна занимать 2–4 предложения"
        )
        criteria = [item.strip() for item in row["acceptance"].split(" • ")]
        assert 2 <= len(criteria) <= 4 and all(criteria), f"{key}: ожидается 2–4 критерия готовности"
        assert row["effort"] in {"1", "2", "3", "5", "8"}, f"{key}: недопустимый Effort"
        role, effort = row["role"], int(row["effort"])
        totals[role] += effort
        efforts[role].append(effort)

        assert row["day"] in DAYS, f"{key}: день вне спринта"
        deps = row["depends_on"].split(",") if row["depends_on"] else []
        assert len(set(deps)) == len(deps) and set(deps) <= tasks.keys(), (
            f"{key}: повтор или неизвестная зависимость"
        )
        assert all(DAYS.index(tasks[dep]["day"]) <= DAYS.index(row["day"]) for dep in deps), (
            f"{key}: задача запланирована раньше необходимого входа"
        )
        prerequisites[key] = deps

    try:
        list(TopologicalSorter(prerequisites).static_order())
    except CycleError as error:
        raise AssertionError(f"Цикл в зависимостях: {' → '.join(error.args[1])}") from error

    for role in ROLES:
        assert 16 <= totals[role] <= 24, f"{role}: {totals[role]} SP вне диапазона 16–24"
        assert efforts[role].count(8) <= 1, f"{role}: более одной задачи на 8 SP"
        assert len(set(efforts[role])) > 1, f"{role}: задачи одной сложности"
    return tasks, totals


def load_export(name):
    return json.loads((ROOT / "jira-export" / f"{name}.json").read_text(encoding="utf-8"))


def check_jira(tasks):
    board = load_export("board")
    sprint = load_export("sprint")
    results = load_export("issues")
    assert board["name"] == "CDP · Discovery Sprints" and board["type"] == "scrum", (
        "Выгружена другая доска"
    )
    assert sprint["name"] == "Discovery Sprint 1" and sprint["state"] in {"future", "active"}
    assert sprint["originBoardId"] == board["id"] and results["sprintId"] == sprint["id"], (
        "Спринт, доска и экспорт задач не связаны"
    )
    assert sprint["goal"].strip(), "В Jira отсутствует цель спринта"
    almaty = timezone(timedelta(hours=5))
    start = datetime.fromisoformat(sprint["startDate"])
    end = datetime.fromisoformat(sprint["endDate"])
    assert start.tzinfo is not None and end.tzinfo is not None, "Даты Jira без смещения UTC"
    assert start.astimezone(almaty).date() == date(2026, 11, 30), "Неверное начало спринта"
    assert end.astimezone(almaty).date() == date(2026, 12, 4), "Неверное окончание спринта"

    issues = {issue["key"]: issue["fields"] for issue in results["issues"]}
    assert len(issues) == len(results["issues"]) and issues.keys() == tasks.keys(), (
        "Ключи задач из CSV расходятся с составом спринта Jira"
    )

    estimate_field = board["estimation"]["field"]["fieldId"]
    assert re.fullmatch(r"customfield_\d+", estimate_field), "Не определено поле Story Points доски"
    todo_count = 0
    for key, row in tasks.items():
        fields = issues[key]
        todo_count += fields["status"]["statusCategory"]["key"] == "new"
        assert fields["summary"] == row["summary"], f"{key}: название расходится с CSV"
        assert fields["sprint"]["id"] == sprint["id"], f"{key}: задача в другом спринте"
        description = fields["description"]
        for expected in (
            row["job_story"], row["effort_rationale"], f"Effort · {row['effort']} SP",
            "Артефакт и план", *row["acceptance"].split(" • "),
            *(row["depends_on"].split(",") if row["depends_on"] else ()),
        ):
            assert expected in description, f"{key}: в описании Jira не найден фрагмент {expected!r}"
        assert fields[estimate_field] == int(row["effort"]), f"{key}: Story Points расходятся с CSV"
        labels = set(fields["labels"])
        assert {"discovery", "sprint-1", "discovery-sprints"} <= labels, f"{key}: пропущены метки спринта"
        components = {component["name"] for component in fields.get("components", [])}
        found_roles = {
            role for role, (component, label) in ROLES.items()
            if component in components or label in labels
        }
        assert found_roles == {row["role"]}, f"{key}: роль Jira расходится с CSV"
        related_hypotheses = {
            link.get(direction, {}).get("key")
            for link in fields["issuelinks"]
            if link["type"]["name"].casefold() in {"relates", "relates to", "tests"}
            or any(link["type"].get(side, "").casefold() in {"relates to", "tests"}
                   for side in ("inward", "outward"))
            for direction in ("inwardIssue", "outwardIssue")
        }
        assert row["hypothesis_key"] in related_hypotheses, f"{key}: нет ссылки на гипотезу"
    if sprint["state"] == "future":
        assert todo_count > len(tasks) / 2, "В будущем спринте большинство задач должны быть в To Do"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", action="store_true", help="Проверить предварительный CSV без Jira")
    draft = parser.parse_args().draft
    if not draft:
        missing = [
            f"jira-export/{name}.json"
            for name in ("board", "sprint", "issues")
            if not (ROOT / "jira-export" / f"{name}.json").is_file()
        ]
        if missing:
            parser.exit(1, f"Нет фактической выгрузки Jira: {', '.join(missing)}.\n")
    tasks, totals = load_plan(draft)
    if draft:
        print(f"План: {len(tasks)} задач, {sum(totals.values())} SP. "
              + ", ".join(f"{role} — {totals[role]} SP" for role in ROLES) + ".")
        print("План спринта проходит локальные проверки. Jira не сверена.")
    else:
        check_jira(tasks)
        print("Спринт проходит все проверки")


if __name__ == "__main__":
    main()
