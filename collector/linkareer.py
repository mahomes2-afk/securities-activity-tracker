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


def _post(query, variables, tries=5):
    """요청 사이에 쉬고, 요청이 너무 많다는 응답(RATE_LIMITED)이면 기다렸다 다시 시도한다."""
    for attempt in range(tries):
        time.sleep(1.5)
        try:
            r = requests.post(API, headers=HEADERS, json={"query": query, "variables": variables}, timeout=30)
            body = r.json()
        except (requests.ConnectionError, requests.Timeout, ValueError):
            time.sleep(10 * (attempt + 1))  # 연결이 끊기면 잠시 쉬고 다시 시도
            continue
        errs = body.get("errors") or []
        if any((e.get("extensions") or {}).get("code") == "RATE_LIMITED" for e in errs):
            time.sleep(20 * (attempt + 1))
            continue
        if errs:
            raise RuntimeError(f"linkareer graphql error: {errs[:2]}")
        return body["data"]
    raise RuntimeError("linkareer: failed after retries (rate limit or connection)")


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


DETAIL_Q = 'query($id: ID!) { activity(id: $id) { id detailText { text } } }'


def detail_text(aid):
    data = _post(DETAIL_Q, {"id": str(aid)})["activity"] or {}
    return ((data.get("detailText") or {}).get("text")) or ""
