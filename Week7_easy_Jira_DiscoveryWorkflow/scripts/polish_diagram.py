from check import workflow_spec
from configure_fields import CONFIG
from configure_workflow import WORKFLOW, read_workflow
from jira_api import request

POSITIONS = (
    (40, 280), (370, 165), (700, 280), (1030, 165), (1360, 280),
    (1690, 165), (2020, 280), (2360, 100), (2360, 455),
)
REVERSE = {"Добрать интервью", "Пересмотреть тест"}


def polish_diagram():
    current = read_workflow()
    workflow, = current["values"]
    assert workflow["name"] == WORKFLOW
    names, _, _ = workflow_spec()
    positions = dict(zip(names, POSITIONS, strict=True))
    status_names = {item["statusReference"]: item["name"] for item in current["statuses"]}
    statuses = []
    for item in workflow["statuses"]:
        ref = item["statusReference"]
        x, y = positions[status_names[ref]]
        statuses.append({
            "statusReference": ref,
            "properties": item["properties"],
            "layout": {"x": x, "y": y},
        })
    transitions = workflow["transitions"]
    for row in transitions:
        if row["name"] in REVERSE:
            link, = row["links"]
            link.update(fromPort=0, toPort=0)
    payload = {
        "statuses": [
            {k: item[k] for k in ("id", "statusReference", "name", "statusCategory", "description")}
            for item in current["statuses"]
        ],
        "workflows": [{
            "id": workflow["id"],
            "version": workflow["version"],
            "description": workflow["description"],
            "startPointLayout": {"x": -245, "y": 260},
            "statuses": statuses,
            "transitions": transitions,
        }],
    }
    validation = request("POST", f"{CONFIG}/workflows/update/validation", {"payload": payload})
    if any(validation.get(key) for key in ("errors", "errorMessages")):
        raise RuntimeError(f"Jira не приняла раскладку: {validation}")
    request("POST", f"{CONFIG}/workflows/update", payload)
    print("Раскладка диаграммы сохранена.")


if __name__ == "__main__":
    polish_diagram()
