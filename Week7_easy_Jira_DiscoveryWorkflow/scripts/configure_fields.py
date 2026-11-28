from jira_api import request
from create_project import NAME, PROJECT

CONFIG = "/rest/api/3"
FIELDS = {
    "Критерий успеха": ("textfield", "Порог и знаменатель, зафиксированные перед экспериментом."),
    "Вывод / learning": ("textarea", "Результат проверки, границы вывода и следующее решение."),
}
SCREEN = "CDP · Решение по гипотезе"


def add_to_screen(screen_id, field_id):
    tabs = request("GET", f"{CONFIG}/screens/{screen_id}/tabs")
    tab_id = tabs[0]["id"]
    path = f"{CONFIG}/screens/{screen_id}/tabs/{tab_id}/fields"
    if field_id not in {field["id"] for field in request("GET", path)}:
        request("POST", path, {"fieldId": field_id})


def get_field(name, kind, description, project_id, type_id):
    matches = [
        row for row in request("GET", f"{CONFIG}/field/search", query=name)["values"]
        if row["name"] == name
    ]
    scoped_description = f"CDP · {description}"
    if matches:
        if len(matches) != 1 or matches[0].get("description") != scoped_description:
            raise SystemExit(f"Поле «{name}» уже существует. Сверьте его назначение.")
        field = matches[0]
    else:
        field = request("POST", f"{CONFIG}/field", {
            "name": name,
            "type": f"com.atlassian.jira.plugin.system.customfieldtypes:{kind}",
            "description": scoped_description,
        })
    field_id = field["id"]
    context = f"{CONFIG}/field/{field_id}/context"
    if not any(row["name"] == "CDP · Hypothesis" for row in request("GET", context)["values"]):
        request("POST", context, {
            "name": "CDP · Hypothesis",
            "projectIds": [project_id],
            "issueTypeIds": [type_id],
        })
    return field_id


def configure_fields():
    project = request("GET", f"{CONFIG}/project/{PROJECT}")
    if project["name"] != NAME or project["style"] != "classic":
        raise SystemExit("Проект не совпадает с заданием.")
    project_id = project["id"]
    types = [row for row in request("GET", f"{CONFIG}/issuetype") if row["name"] == "Hypothesis" and not row.get("scope")]
    if len(types) > 1 or any(row["subtask"] or row["hierarchyLevel"] != 0 for row in types):
        raise SystemExit("Найден несовместимый тип Hypothesis.")
    issue_type = types[0] if types else request("POST", f"{CONFIG}/issuetype", {
        "name": "Hypothesis",
        "description": "Проверяемая гипотеза Discovery. Сегмент, проблема, метод, порог и риск.",
        "hierarchyLevel": 0,
    })
    type_id = issue_type["id"]
    scheme_rows = request("GET", f"{CONFIG}/issuetypescheme/project", projectId=project_id)["values"]
    scheme, = [row["issueTypeScheme"] for row in scheme_rows if row["projectIds"] == [project_id]]
    assert scheme["name"].startswith("CDP:")
    if type_id not in {row["id"] for row in project["issueTypes"]}:
        request("PUT", f"{CONFIG}/issuetypescheme/{scheme['id']}/issuetype", {"issueTypeIds": [type_id]})
    if type_id != scheme["defaultIssueTypeId"]:
        request("PUT", f"{CONFIG}/issuetypescheme/{scheme['id']}", {
            "name": scheme["name"], "description": scheme["description"], "defaultIssueTypeId": type_id,
        })

    screen_rows = request("GET", f"{CONFIG}/issuetypescreenscheme/project", projectId=project_id)["values"]
    issue_screen_scheme, = [
        row["issueTypeScreenScheme"] for row in screen_rows if row["projectIds"] == [project_id]
    ]
    assert issue_screen_scheme["name"].startswith("CDP:")
    mapping = request("GET", f"{CONFIG}/issuetypescreenscheme/mapping",
                      issueTypeScreenSchemeId=issue_screen_scheme["id"])["values"]
    default_id, = [row["screenSchemeId"] for row in mapping if row["issueTypeId"] == "default"]
    project_screens, = request("GET", f"{CONFIG}/screenscheme", id=default_id)["values"]
    assert project_screens["name"].startswith("CDP:")
    assert set(project_screens["screens"]) == {"default"}
    project_screen = project_screens["screens"]["default"]

    field_ids = {name: get_field(name, *spec, project_id, type_id) for name, spec in FIELDS.items()}
    screens = [row for row in request("GET", f"{CONFIG}/screens")["values"] if row["name"] == SCREEN]
    if screens:
        decision_screen, = screens
        assert decision_screen["description"] == "CDP · Ввод вывода при завершении Discovery."
    else:
        decision_screen = request("POST", f"{CONFIG}/screens", {
            "name": SCREEN, "description": "CDP · Ввод вывода при завершении Discovery.",
        })
    for field_id in field_ids.values():
        add_to_screen(project_screen, field_id)
    add_to_screen(decision_screen["id"], field_ids["Вывод / learning"])
    print(f"Hypothesis {type_id}. Поля {field_ids}. Экран решения {decision_screen['id']}.")


if __name__ == "__main__":
    configure_fields()
