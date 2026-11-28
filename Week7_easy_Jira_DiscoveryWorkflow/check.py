import json
import re
from collections import Counter, defaultdict, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXPORT = ROOT / "jira-export"
CATEGORIES = {
    "TO DO · серый": "TODO",
    "IN PROGRESS · синий": "IN_PROGRESS",
    "DONE · зелёный": "DONE",
}
CATEGORY_KEYS = {"TODO": "new", "IN_PROGRESS": "indeterminate", "DONE": "done"}
COLORS = {"TODO": "blue-gray", "IN_PROGRESS": "yellow", "DONE": "green"}


def table(markdown, heading):
    section = markdown.split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0]
    rows = [line.strip("|").split("|") for line in section.splitlines() if line.startswith("|")]
    return [tuple(cell.strip() for cell in row) for row in rows[2:]]


def workflow_spec():
    doc = (ROOT / "workflow.md").read_text(encoding="utf-8")
    statuses = {name: CATEGORIES[category] for name, category, *_ in table(doc, "Статусы")}
    transitions = [(source, target, name) for _, source, target, name, *_ in table(doc, "Переходы")]
    board = {name: set(statuses.split(", ")) for name, statuses in table(doc, "Доска")}

    diagram = doc.split("```mermaid\n", 1)[1].split("```", 1)[0]
    states = dict((alias, name) for name, alias in re.findall(r'state "([^"]+)" as (\w+)', diagram))
    assert set(states.values()) == set(statuses), "Имена статусов в Mermaid отличаются"
    states["[*]"] = "Начало"
    links = re.findall(r"^\s*(\S+) --> (\S+) : (.+)$", diagram, re.MULTILINE)
    assert Counter((states[a], states[b], n) for a, b, n in links) == Counter(transitions), (
        "Переходы в Mermaid отличаются"
    )
    return statuses, transitions, board


def load(name):
    return json.loads((EXPORT / (name + ".json")).read_text(encoding="utf-8"))


def main():
    expected, expected_transitions, expected_board = workflow_spec()
    export = load("workflow")
    workflow, = export["values"]
    assert workflow["name"] == "CDP · Customer Discovery Workflow"
    refs = {status["statusReference"]: status for status in export["statuses"]}
    by_ref = {link["statusReference"]: refs[link["statusReference"]] for link in workflow["statuses"]}
    statuses = {status.get("rawName", status["name"]): status["statusCategory"] for status in by_ref.values()}
    ids = {status["id"]: status.get("rawName", status["name"]) for status in by_ref.values()}
    assert 7 <= len(by_ref) <= 10 and len(statuses) == len(by_ref), "Число или уникальность статусов"
    assert statuses == expected, "Статусы Jira отличаются от workflow.md"
    counts = Counter(statuses.values())
    assert counts["TODO"] >= 2 and counts["IN_PROGRESS"] >= 4 and counts["DONE"] >= 2

    name_by_ref = {ref: ids[status["id"]] for ref, status in by_ref.items()}
    graph = defaultdict(set)
    actual = []
    initial = []
    for transition in workflow["transitions"]:
        kind = transition["type"]
        name = transition["name"]
        assert name.strip(), "Найден переход без имени"
        assert kind in {"DIRECTED", "INITIAL"}, f"Неявный переход {name}"
        target = name_by_ref[transition["toStatusReference"]]
        links = transition["links"]
        if kind == "INITIAL":
            assert not links, "Системный вход содержит источник"
            initial.append(target)
            source = "Начало"
        else:
            assert len(links) == 1 and links[0].get("fromStatusReference") in name_by_ref, (
                f"Переход {name} должен иметь ровно один явный источник"
            )
            source = name_by_ref[links[0]["fromStatusReference"]]
            graph[source].add(target)
        actual.append((source, target, name))
    assert Counter(actual) == Counter(expected_transitions), "Переходы Jira отличаются от workflow.md"

    first, = initial
    order = {name: index for index, name in enumerate(expected)}
    assert sum(order[b] < order[a] for a, b, _ in actual if a != "Начало") >= 2
    reached = {first}
    queue = deque([first])
    while queue:
        for target in graph[queue.popleft()] - reached:
            reached.add(target)
            queue.append(target)
    assert reached == set(statuses), "Есть недостижимые статусы"
    assert all(graph[name] or category == "DONE" for name, category in statuses.items()), (
        "Нет выхода из промежуточного статуса"
    )

    project_types = {issue_type["id"]: issue_type for issue_type in load("statuses")}
    project_statuses = {status["id"]: status for item in project_types.values() for status in item["statuses"]}
    assert set(project_statuses) == set(ids), "Статусы проекта и workflow различаются"
    for status_id, status in project_statuses.items():
        category = status["statusCategory"]
        expected_category = statuses[ids[status_id]]
        assert status["name"] == ids[status_id], "Имя статуса проекта отличается от workflow"
        expected_key = CATEGORY_KEYS[expected_category]
        assert category["key"] == expected_key, f"Неверная категория статуса {ids[status_id]}"
        # Jira REST сохраняет исторические ключи цветов. Цвета интерфейса проверяются по снимку.
        assert category["colorName"] == COLORS[expected_category], f"Неверный ключ цвета Jira для {ids[status_id]}"

    result = load("issues")
    assert result["isLast"], "Экспорт задач неполный"
    issues = result["issues"]
    assert 8 <= len(issues) <= 10 and len({issue["key"] for issue in issues}) == len(issues)
    occupied = Counter(issue["fields"]["status"]["id"] for issue in issues)
    assert set(occupied) <= set(ids)
    for issue in issues:
        item = issue["fields"]
        assert issue["key"].startswith("CDP-") and item["summary"].strip()
        issue_type = item["issuetype"]
        assert issue_type["id"] in project_types
        assert issue_type["name"] == "Hypothesis" or (
            issue_type["name"] in {"Task", "Задача"} and "discovery" in item["labels"]
        )

    board = load("board")
    assert board["type"] == "kanban" and board["location"]["key"] == "CDP"
    mapped = {}
    used_ids = []
    for position, column in enumerate(board["columnConfig"]["columns"]):
        column_ids = [item["id"] for item in column["statuses"]]
        if position == 0 and column["name"] in {"Kanban Backlog", "Backlog", "Бэклог"} and not column_ids:
            # Неиспользуемый служебный Kanban backlog в ответе API доски.
            continue
        assert any(occupied[id_] for id_ in column_ids), f"Пустая колонка {column['name']}"
        used_ids.extend(column_ids)
        mapped[column["name"]] = {ids[id_] for id_ in column_ids}
    assert list(mapped.items()) == list(expected_board.items()), "Маппинг колонок Jira отличается от workflow.md"
    assert Counter(used_ids) == Counter(ids.keys()), "Статусы пропущены или назначены несколько раз"
    assert all(occupied[id_] for id_, name in ids.items() if statuses[name] == "DONE"), (
        "Нужно по одной задаче в каждом DONE"
    )

    print("Все критерии workflow выполнены")


if __name__ == "__main__":
    main()
