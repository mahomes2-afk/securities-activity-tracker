import json, sys
sys.path.insert(0, "collector")
import linkareer
out = {}
q = 'query($id: ID!) { activity(id: $id) { id title activityTypeID benefits { __typename } detailText { __typename text } } }'
for aid in ["357802"]:
    try: out["detail"] = linkareer._post(q, {"id": aid})
    except Exception as e: out["detail_err"] = str(e)
q2 = 'query($id: ID!) { activity(id: $id) { id detailText { text } } }'
try: out["detail2"] = linkareer._post(q2, {"id": "357802"})
except Exception as e: out["detail2_err"] = str(e)
try:
    nodes = linkareer.list_type(4, pages=1)
    out["type4"] = [(n["title"], n["organizationName"]) for n in nodes[:15]]
except Exception as e: out["type4_err"] = str(e)
try:
    out["search_edu"] = [(n["title"], n["organizationName"], n["activityTypeID"]) for n in linkareer.search("금융 교육 수료증", pages=1)[:20]]
except Exception as e: out["search_err"] = str(e)
print(json.dumps(out, ensure_ascii=False, indent=1))
