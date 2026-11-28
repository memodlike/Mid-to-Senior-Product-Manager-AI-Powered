import base64
import json
import os
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

SITE = "https://memodlike.atlassian.net"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def request(method, path, body=None, **query):
    if urlsplit(path).netloc or not path.startswith("/rest/"):
        raise ValueError("Ожидался путь REST на сайте Jira")
    email = os.environ["JIRA_EMAIL"]
    key = os.environ["JIRA_API_TOKEN"]
    credentials = base64.b64encode(f"{email}:{key}".encode()).decode()
    if query:
        path += "?" + urlencode(query, doseq=True)
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode()
    req = Request(
        SITE + path, method=method, data=data,
        headers={
            "Authorization": f"Basic {credentials}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    try:
        with build_opener(NoRedirect()).open(req, timeout=30) as response:
            payload = response.read()
            return json.loads(payload) if payload else None
    except HTTPError as error:
        payload = error.read(8192).decode(errors="replace")
        for secret in (email, key, credentials):
            payload = payload.replace(secret, "[скрыто]")
        raise RuntimeError(f"{method} {path}: HTTP {error.code} {payload}") from None
