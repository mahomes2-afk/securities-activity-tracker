"""링커리어 GraphQL에서 공고를 가져온다."""
import time
import requests

API = "https://api.linkareer.com/graphql"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Content-Type": "application/json",
    "Origin": "https://linkareer.com",
    "Referer": "https://linkareer.com/",
}
FIELDS = "id title organizationName activityTypeID jobTypes recruitStartAt recruitCloseAt createdAt status regions { name }"

SEARCH_Q = """query($q: String!, $page: Int!, $closed: Boolean!) {
  activitySearch(filterBy: {isClosed: $closed, query: $q},
                 orderBy: {direction: DESC, field: RELEVANCE},
                 pagination: {page: $page, pageSize: 50}) {
    totalCount
    nodes { source { %s } }
  }
}""" % FIELDS

LIST_Q = """query($type: ID!, $page: Int!) {
  activities(filterBy: {activityTypeID: $type, status: OPEN},
             orderBy: {direction: DESC, field: CREATED_AT},
             pagination: {page: $page, pageSize: 50}) {
    nodes { %s }
  }
}""" % FIELDS


def _post(query, variables):
    r = requests.post(API, headers=HEADERS, json={"query": query, "variables": variables}, timeout=30)
    body = r.json()
    if body.get("errors"):
        raise RuntimeError(f"linkareer graphql error: {body['errors'][:2]}")
    return body["data"]


def search(q, pages=2, closed=False):
    """closed=True 이면 마감된 공고를 가져온다."""
    out = []
    for page in range(1, pages + 1):
        data = _post(SEARCH_Q, {"q": q, "page": page, "closed": closed})["activitySearch"]
        nodes = [n["source"] for n in data["nodes"] if n.get("source")]
        out += nodes
        if len(nodes) < 50:
            break
        time.sleep(0.5)
    return out


def list_type(type_id, pages=4):
    out = []
    for page in range(1, pages + 1):
        nodes = _post(LIST_Q, {"type": str(type_id), "page": page})["activities"]["nodes"]
        out += nodes
        if len(nodes) < 50:
            break
        time.sleep(0.5)
    return out
