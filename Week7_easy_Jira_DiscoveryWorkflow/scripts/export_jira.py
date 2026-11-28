import json
from concurrent.futures import ThreadPoolExecutor

from check import EXPORT
from configure_fields import CONFIG
from configure_workflow import read_workflow
from create_project import NAME, PROJECT
from jira_api import request
from seed_issues import issue_rows


def export():
    project = request("GET", f"{CONFIG}/project/{PROJECT}")
    assert project["name"] == NAME and project["style"] == "classic"
    result = request("GET", "/rest/agile/1.0/board", projectKeyOrId=PROJECT)
    board, = [row for row in result["values"] if row["type"] == "kanban"]
    board_id = board["id"]
    pull = {
        "workflow": read_workflow,
        "statuses": lambda: request("GET", f"{CONFIG}/project/{PROJECT}/statuses"),
        "issues": issue_rows,
        "board": lambda: request("GET", f"/rest/agile/1.0/board/{board_id}/configuration"),
    }
    with ThreadPoolExecutor() as pool:
        data = dict(zip(pull, pool.map(lambda read: read(), pull.values()), strict=True))
    EXPORT.mkdir(exist_ok=True)
    for name, value in data.items():
        path = EXPORT / f"{name}.json"
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(path.name)


if __name__ == "__main__":
    export()
