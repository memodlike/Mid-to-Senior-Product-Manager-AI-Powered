"""Снять публичную сверочную выгрузку Scrum-доски и спринта CDP из Jira."""
import argparse
import base64
import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://memodlike.atlassian.net"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, stream, code, message, headers, new_url):
        return None


def read_jira(path, **query):
    auth = f"{os.environ['JIRA_EMAIL']}:{os.environ['JIRA_API_TOKEN']}"
    headers = {
        "Authorization": "Basic " + base64.b64encode(auth.encode()).decode(),
        "Accept": "application/json",
    }
    url = SITE + path
    if query:
        url += "?" + urlencode(query)
    try:
        with build_opener(NoRedirect()).open(Request(url, headers=headers), timeout=25) as result:
            return json.load(result)
    except HTTPError as error:
        raise SystemExit(f"Jira: GET {path} вернул HTTP {error.code}") from None


def keep(data, names):
    return {name: data[name] for name in names}


def collect_issues(sprint_id, estimate_field):
    path = f"/rest/software/1.0/sprint/{sprint_id}/issue"
    fields = (
        "summary", "status", "labels", "components", "issuelinks", "sprint",
        "description", "issuetype", "assignee", estimate_field,
    )
    query = {"maxResults": 50, "fields": ",".join(fields)}
    sprint_issues = []
    while True:
        result = read_jira(path, **query)
        sprint_issues.extend(result["issues"])
        if result["isLast"]:
            break
        query["nextPageToken"] = result["nextPageToken"]

    owner = read_jira("/rest/api/3/myself")["accountId"]
    projected = []
    for issue in sprint_issues:
        values = issue["fields"]
        assert (values["assignee"] or {}).get("accountId") == owner, issue["key"]
        assert values["sprint"]["id"] == sprint_id, issue["key"]
        kept = keep(values, ("summary", "labels", "description", estimate_field))
        kept["status"] = {
            **keep(values["status"], ("id", "name")),
            "statusCategory": keep(values["status"]["statusCategory"], ("key",)),
        }
        kept["issuetype"] = keep(values["issuetype"], ("id", "name"))
        kept["sprint"] = keep(values["sprint"], ("id",))
        kept["components"] = [keep(component, ("name",)) for component in values["components"]]
        kept["issuelinks"] = []
        for link in values["issuelinks"]:
            sanitized = {"type": keep(link["type"], ("name", "inward", "outward"))}
            for direction in ("inwardIssue", "outwardIssue"):
                if direction in link:
                    sanitized[direction] = keep(link[direction], ("key",))
            kept["issuelinks"].append(sanitized)
        projected.append({"key": issue["key"], "fields": kept})
    return {"sprintId": sprint_id, "issues": projected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--board", type=int, required=True)
    parser.add_argument("--sprint", type=int, required=True)
    args = parser.parse_args()

    board_path = f"/rest/agile/1.0/board/{args.board}"
    details = read_jira(board_path)
    config = read_jira(f"{board_path}/configuration")
    assert details["type"] == "scrum" and config["location"]["key"] == "CDP"
    board = {
        **keep(details, ("id", "name", "type")),
        **keep(config, ("estimation", "columnConfig")),
    }
    filter_details = read_jira(f'/rest/api/3/filter/{config["filter"]["id"]}')
    board["filter"] = keep(filter_details, ("id", "name", "jql"))

    sprint = read_jira(f"/rest/agile/1.0/sprint/{args.sprint}")
    assert sprint["originBoardId"] == args.board
    sprint = keep(sprint, ("id", "name", "state", "startDate", "endDate", "originBoardId", "goal"))
    issues = collect_issues(args.sprint, board["estimation"]["field"]["fieldId"])

    destination = ROOT / "jira-export"
    destination.mkdir(exist_ok=True)
    for name, data in (("board", board), ("sprint", sprint), ("issues", issues)):
        (destination / f"{name}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(f"Выгружены Scrum-доска {args.board}, спринт {args.sprint} и {len(issues['issues'])} задач Jira.")


if __name__ == "__main__":
    main()
