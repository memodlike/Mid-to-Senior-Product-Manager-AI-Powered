import re
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor

from check import ROOT, workflow_spec
from configure_fields import CONFIG
from configure_workflow import field_id, read_workflow
from create_project import NAME, PROJECT
from jira_api import request

STATUS = "status"
CRITERION = "Критерий успеха"
LEARNING = "Вывод / learning"
DEMO_NOTE = "Учебная карточка. Статус демонстрирует маршрут в Jira. Полевые данные ещё предстоит собрать."


def paragraph(value):
    parts = []
    offset = 0
    for match in re.finditer(r"\[([^\]]+)\]\((https://[^)]+)\)", value):
        if match.start() > offset:
            parts.append({"type": "text", "text": value[offset:match.start()]})
        label, url = match.groups()
        parts.append({"type": "text", "text": label, "marks": [{"type": "link", "attrs": {"href": url}}]})
        offset = match.end()
    if offset < len(value):
        parts.append({"type": "text", "text": value[offset:]})
    return {"type": "paragraph", "content": parts}


def adf(*lines):
    return {"type": "doc", "version": 1, "content": [paragraph(line) for line in lines]}


def hypotheses():
    markdown = (ROOT / "backlog.md").read_text(encoding="utf-8")
    parts = re.split(r"^### (H\d+) · (.+)\n", markdown, flags=re.MULTILINE)[1:]
    for number, title, body in zip(parts[0::3], parts[1::3], parts[2::3], strict=True):
        bullets = [line[2:] for line in body.splitlines() if line.startswith("- ")]
        target = next(line.split(" · ", 1)[1] for line in bullets if line.startswith("ID и статус"))
        criterion = next(line.split(" — ", 1)[1] for line in bullets if line.startswith(CRITERION))
        learning = next((line.split(" — ", 1)[1] for line in bullets if line.startswith(LEARNING)), None)
        yield number, title, target, bullets, criterion, learning


def issue_rows():
    data = request("POST", f"{CONFIG}/search/jql", {
        "jql": f"project = {PROJECT} ORDER BY key ASC",
        "fields": ["summary", "status", "issuetype", "labels"],
        "maxResults": 50,
    })
    assert data["isLast"]
    return data


def path_to(graph, source, target):
    queue = deque([(source, [])])
    visited = {source}
    while queue:
        name, path = queue.popleft()
        if name == target:
            return path
        for destination, transition_id in graph[name]:
            if destination not in visited:
                visited.add(destination)
                queue.append((destination, [*path, (destination, transition_id)]))
    raise RuntimeError(f"Нет пути {source} → {target}")


def transition(path, transition_id, fields=None):
    body = {"transition": {"id": transition_id}}
    if fields:
        body["fields"] = fields
    request("POST", path + "/transitions", body)


def assert_blocked(path, transition_id, field_name):
    try:
        transition(path, transition_id)
    except RuntimeError as error:
        if "HTTP 400" in str(error) and field_name in str(error):
            print(f"{path.split('/')[-1]}: Jira заблокировала переход без поля «{field_name}».", flush=True)
            return
        raise
    raise RuntimeError(f"Переход {transition_id} неожиданно разрешён без поля «{field_name}».")


def seed():
    project = request("GET", f"{CONFIG}/project/{PROJECT}")
    assert project["name"] == NAME
    type_id, = [item["id"] for item in project["issueTypes"] if item["name"] == "Hypothesis"]
    criterion_id, learning_id = field_id(CRITERION), field_id(LEARNING)
    expected, _, _ = workflow_spec()
    actual = read_workflow()
    refs = {item["statusReference"]: item["name"] for item in actual["statuses"]}
    id_to_name = {item["id"]: item["name"] for item in actual["statuses"]}
    workflow, = actual["values"]
    first, = [refs[t["toStatusReference"]] for t in workflow["transitions"] if t["type"] == "INITIAL"]
    graph = defaultdict(list)
    for row in workflow["transitions"]:
        if row["type"] == "DIRECTED":
            source, = row["links"]
            graph[refs[source["fromStatusReference"]]].append((refs[row["toStatusReference"]], row["id"]))
    rows = issue_rows()["issues"]
    assert all("demo-workflow" in row["fields"]["labels"] for row in rows), (
        "В проекте есть задачи за пределами учебного набора"
    )
    by_number = {}
    for row in rows:
        number = row["fields"]["summary"].split("]", 1)[0].lstrip("[")
        assert number not in by_number
        by_number[number] = row

    def handle(item):
        number, title, target, bullets, criterion, learning = item
        assert len(criterion) <= 255
        summary = f"[{number}] {title}"
        if number in by_number:
            row = by_number[number]
            assert row["fields"]["summary"] == summary and row["fields"]["issuetype"]["id"] == type_id
            key = row["key"]
            current = id_to_name[row["fields"][STATUS]["id"]]
            new = False
        else:
            fields = {
                "project": {"key": PROJECT},
                "issuetype": {"id": type_id},
                "summary": summary,
                "description": adf("[гипотеза]", DEMO_NOTE, *bullets),
                "labels": ["discovery", "demo-workflow", number.lower()],
            }
            if number != "H07":
                fields[criterion_id] = criterion
            key = request("POST", f"{CONFIG}/issue", {"fields": fields})["key"]
            current = first
            new = True
        path = f"{CONFIG}/issue/{key}"
        destinations = [target]
        if new and number == "H05":
            destinations = ["Synthesis", target]
        if new and number == "H06":
            destinations = ["Experiment", target]
        for destination in destinations:
            for step, transition_id in path_to(graph, current, destination):
                if new and number == "H07" and step == "Experiment":
                    assert_blocked(path, transition_id, CRITERION)
                    request("PUT", path, {"fields": {criterion_id: criterion}})
                extra = None
                if expected[step] == "DONE":
                    options = request("GET", path + "/transitions", expand="transitions.fields")["transitions"]
                    screen, = [entry for entry in options if entry["id"] == transition_id]
                    assert screen["hasScreen"] and learning_id in screen["fields"]
                    if new and number == "H08":
                        assert_blocked(path, transition_id, LEARNING)
                    extra = {learning_id: adf(learning)}
                transition(path, transition_id, extra)
                current = step
        result = request("GET", path, fields=f"status,{criterion_id},{learning_id}")["fields"]
        assert id_to_name[result[STATUS]["id"]] == target and result[criterion_id] == criterion
        if learning:
            assert result[learning_id]["content"][0]["content"][0]["text"] == learning
        print(f"{number} → {key} · {target}", flush=True)

    items = list(hypotheses())
    assert len(items) == len({item[0] for item in items}) == 9
    # После создания карточек переходы разных задач независимы.
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(handle, items))


if __name__ == "__main__":
    seed()
