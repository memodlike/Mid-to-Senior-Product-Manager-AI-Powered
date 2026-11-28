from uuid import NAMESPACE_URL, uuid5

from check import workflow_spec
from configure_fields import CONFIG, SCREEN
from create_project import NAME, PROJECT
from jira_api import SITE, request

WORKFLOW = "CDP · Customer Discovery Workflow"
SCHEME = "CDP · Discovery Workflow Scheme"
WORKFLOW_DESCRIPTION = "Гипотезы по B2B-поставкам. Интервью, эксперимент и документированное решение."


def required_field(field_id, message):
    return {
        "ruleKey": "system:validate-field-value",
        "parameters": {
            "ruleType": "fieldRequired",
            "fieldsRequired": field_id,
            "ignoreContext": "false",
            "errorMessage": message,
        },
    }


def field_id(name):
    item, = [
        item for item in request("GET", f"{CONFIG}/field/search", query=name)["values"]
        if item["name"] == name and item["description"].startswith("CDP · ")
    ]
    return item["id"]


def build_payload():
    statuses, transitions, _ = workflow_spec()
    refs = {name: str(uuid5(NAMESPACE_URL, f"{SITE}/{PROJECT}/status/{name}")) for name in statuses}
    positions = [
        (0, 260), (260, 260), (520, 260), (780, 260), (1040, 260),
        (1300, 260), (1560, 260), (1840, 100), (1840, 420),
    ]
    criterion = field_id("Критерий успеха")
    learning = field_id("Вывод / learning")
    screen, = [row for row in request("GET", f"{CONFIG}/screens")["values"] if row["name"] == SCREEN]

    rules = []
    for index, (source, target, name) in enumerate(transitions):
        initial = source == "Начало"
        row = {
            "id": "1" if initial else str(10 * index + 1),
            "name": name,
            "type": "INITIAL" if initial else "DIRECTED",
            "links": [] if initial else [{"fromStatusReference": refs[source]}],
            "toStatusReference": refs[target],
            "actions": [],
            "triggers": [],
            "validators": [],
            "properties": {},
        }
        if target == "Experiment":
            row["validators"] = [required_field(criterion, "Заполните поле «Критерий успеха».")]
        elif statuses[target] == "DONE":
            row["transitionScreen"] = {
                "ruleKey": "system:transition-screen",
                "parameters": {"screenId": str(screen["id"])},
            }
            row["validators"] = [required_field(learning, "Заполните поле «Вывод / learning».")]
        rules.append(row)

    return {
        "scope": {"type": "GLOBAL"},
        "statuses": [
            {"name": name, "statusReference": refs[name], "statusCategory": category}
            for name, category in statuses.items()
        ],
        "workflows": [{
            "name": WORKFLOW,
            "description": WORKFLOW_DESCRIPTION,
            "startPointLayout": {"x": -240, "y": 260},
            "statuses": [
                {"statusReference": refs[name], "properties": {}, "layout": {"x": x, "y": y}}
                for name, (x, y) in zip(statuses, positions, strict=True)
            ],
            "transitions": rules,
        }],
    }


def read_workflow(*, expand=True):
    query = {"queryString": WORKFLOW}
    if expand:
        query["expand"] = "values.transitions"
    return request("GET", f"{CONFIG}/workflows/search", **query)


def configure_workflow():
    project = request("GET", f"{CONFIG}/project/{PROJECT}")
    assert project["name"] == NAME and project["style"] == "classic"
    project_id = project["id"]

    existing = read_workflow()["values"]
    if existing:
        workflow, = existing
        assert workflow["name"] == WORKFLOW and workflow["description"] == WORKFLOW_DESCRIPTION
    else:
        payload = build_payload()
        validation = request("POST", f"{CONFIG}/workflows/create/validation", {"payload": payload})
        if any(validation.get(key) for key in ("errors", "errorMessages")):
            raise RuntimeError(f"Jira не приняла workflow: {validation}")
        workflow, = request("POST", f"{CONFIG}/workflows/create", payload)["workflows"]

    schemes = request("GET", f"{CONFIG}/workflowscheme", maxResults=100)["values"]
    matches = [row for row in schemes if row["name"] == SCHEME]
    if matches:
        scheme, = matches
        assert scheme["defaultWorkflow"] == WORKFLOW
    else:
        scheme = request("POST", f"{CONFIG}/workflowscheme", {
            "name": SCHEME,
            "description": "Назначает Customer Discovery workflow типам задач проекта CDP.",
            "defaultWorkflow": WORKFLOW,
        })
    associations = request("GET", f"{CONFIG}/workflowscheme/project", projectId=project_id)["values"]
    if not any(str(row["workflowScheme"]["id"]) == str(scheme["id"]) for row in associations):
        request("PUT", f"{CONFIG}/workflowscheme/project", {
            "projectId": project_id, "workflowSchemeId": str(scheme["id"]),
        })
    print(f"Workflow {workflow['id']}. Scheme {scheme['id']}. Проект {project_id}.")


if __name__ == "__main__":
    configure_workflow()
