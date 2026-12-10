"""Fetch candidate source URLs and save raw responses so we can learn their structure."""
import json, pathlib, sys, requests

OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "probe/out")
OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept-Language": "ko-KR,ko;q=0.9"}
URLS = {
  "linkareer_search": "https://linkareer.com/search?keyword=%EC%A6%9D%EA%B6%8C",
  "linkareer_list_activity": "https://linkareer.com/list/activity",
  "linkareer_list_recruit": "https://linkareer.com/list/recruit",
  "linkareer_list_club": "https://linkareer.com/list/club",
  "linkareer_detail": "https://linkareer.com/activity/357802",
  "campuspick_club": "https://www.campuspick.com/club",
  "campuspick_activity": "https://www.campuspick.com/activity",
  "catch_search": "https://www.catch.co.kr/Search/SearchList?Keyword=%EC%A6%9D%EA%B6%8C",
  "catch_recruit": "https://www.catch.co.kr/NCS/RecruitSearch",
  "nh": "https://nhqv.recruiter.co.kr/career/home",
  "kb": "https://kbsec.recruiter.co.kr/career/home",
  "shinhan": "https://shinhansec.recruiter.co.kr/career/home",
  "meritz": "https://meritz.recruiter.co.kr/career/home",
  "kiwoom": "https://kiwoom.recruiter.co.kr/career/home",
  "truefriend": "https://recruit.truefriend.com",
  "mirae": "https://career.miraeasset.com",
  "samsung": "https://www.samsungpop.com",
  "hana": "https://hanaw.recruiter.co.kr/career/home",
}
summary = {}
for name, url in URLS.items():
    try:
        r = requests.get(url, headers=UA, timeout=25, allow_redirects=True)
        (OUT / f"{name}.html").write_text(r.text, encoding="utf-8")
        summary[name] = {"status": r.status_code, "final_url": r.url, "bytes": len(r.text)}
    except Exception as e:
        summary[name] = {"error": repr(e)}
# linkareer graphql introspection attempt
try:
    r = requests.post("https://api.linkareer.com/graphql", headers={**UA, "Content-Type": "application/json", "Origin": "https://linkareer.com"},
                      json={"query": "{ __schema { queryType { fields { name args { name type { name kind ofType { name } } } } } } }"}, timeout=25)
    (OUT / "linkareer_graphql.json").write_text(r.text, encoding="utf-8")
    summary["linkareer_graphql"] = {"status": r.status_code, "bytes": len(r.text)}
except Exception as e:
    summary["linkareer_graphql"] = {"error": repr(e)}
(OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(summary, ensure_ascii=False, indent=2))
