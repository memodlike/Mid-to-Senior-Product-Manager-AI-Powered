from jira_api import request

PROJECT = "CDP"
NAME = "Customer Discovery — B2B Food Retail Africa"
DESCRIPTION = "Customer Discovery для B2B-поставок продуктов питания в магазины у дома в Намибии, Замбии и ЮАР."


def create_project():
    if request("GET", "/rest/api/3/project/search", keys=PROJECT)["values"]:
        raise SystemExit("Ключ CDP уже занят. Сверьте происхождение проекта перед изменениями.")
    lead = request("GET", "/rest/api/3/myself")["accountId"]
    result = request("POST", "/rest/api/3/project", {
        "key": PROJECT,
        "name": NAME,
        "description": DESCRIPTION,
        "projectTypeKey": "software",
        "projectTemplateKey": "com.pyxis.greenhopper.jira:gh-simplified-kanban-classic",
        "leadAccountId": lead,
        "assigneeType": "UNASSIGNED",
    })
    print(f"Создан {result['key']} (ID {result['id']}).")


if __name__ == "__main__":
    create_project()
