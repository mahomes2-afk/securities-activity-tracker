"""매일 실행: 공고를 모아 docs/data/postings.json 을 갱신한다."""
import json, pathlib, sys, traceback
from datetime import datetime, timezone, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import config, linkareer  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "data" / "postings.json"
CLUBS_IN = ROOT / "data" / "clubs.json"
CLUBS_OUT = ROOT / "docs" / "data" / "clubs.json"
KST = timezone(timedelta(hours=9))
TYPE_NAMES = {1: "대외활동", 2: "동아리", 3: "공모전", 4: "교육", 5: "채용"}


def ms_to_date(ms):
    return datetime.fromtimestamp(ms / 1000, KST).strftime("%Y-%m-%d") if ms else None


def firm_of(text, org):
    for firm, names in config.FIRMS.items():
        if any(n in text for n in names):
            return firm
    if org.endswith("증권") or "투자증권" in org:
        return org
    return None


def is_finance(text):
    for w in config.NOISE_WORDS:
        text = text.replace(w, " ")
    if any(k in text for k in config.FINANCE_KEYWORDS):
        return True
    return False


MAX_DETAIL_FETCH = 150  # 한 번 실행에서 수료증 확인을 위해 여는 상세 페이지 수 상한


def is_edu_candidate(a):
    title = a.get("title") or ""
    return int(a.get("activityTypeID") or 0) in (1, 4) and any(k in title for k in config.EDU_KEYWORDS)


def is_pb(text):
    text = text.upper()
    return any(k.upper() in text for k in config.PB_KEYWORDS)


def classify(a):
    """반환: (카테고리, 회사) 또는 None(관심 밖)."""
    title, org = a.get("title") or "", a.get("organizationName") or ""
    text = f"{org} {title}"
    tid = int(a.get("activityTypeID") or 0)
    firm = firm_of(text, org)
    finance = is_finance(text)
    if tid == 2:
        regions = [r["name"] for r in (a.get("regions") or [])]
        seoulish = not regions or any(r in ("서울", "온라인", "전국") for r in regions)
        is_union = "연합" in text
        if is_union and seoulish and any(k in text for k in config.CLUB_FIELD_KEYWORDS):
            return "연합학회", firm
        return None
    if firm:
        if tid == 5:
            return ("증권사 인턴" if "INTERN" in (a.get("jobTypes") or []) or "인턴" in title else "증권사 채용"), firm
        return "증권사 대외활동", firm
    if tid == 5 and finance and ("INTERN" in (a.get("jobTypes") or []) or "인턴" in title):
        return "금융 인턴", None
    if tid in (1, 3, 4) and finance:
        return "금융 대외활동", None
    return None


def main():
    now = datetime.now(KST)
    today = now.strftime("%Y-%m-%d")
    prev = {}
    if OUT.exists():
        prev = {p["id"]: p for p in json.loads(OUT.read_text(encoding="utf-8")).get("postings", [])}

    raw, errors = {}, []
    for q in config.SEARCH_QUERIES:
        try:
            for a in linkareer.search(q):
                raw[a["id"]] = a
            # 마감된 공고도 모아서 '지난 공고'로 보관 (하루 한 번)
            if "--with-closed" in sys.argv:
                for a in linkareer.search(q, pages=4, closed=True):
                    raw.setdefault(a["id"], a)
        except Exception as e:
            errors.append(f"search '{q}': {e}")
    for q in config.EDU_SEARCH_QUERIES:
        try:
            for a in linkareer.search(q):
                raw[a["id"]] = a
        except Exception as e:
            errors.append(f"search '{q}': {e}")
    for tid in (2, 5):
        try:
            for a in linkareer.list_type(tid):
                raw[a["id"]] = a
        except Exception as e:
            errors.append(f"list type {tid}: {e}")

    merged = dict(prev)
    fetched = 0
    for aid, a in raw.items():
        c = classify(a)
        if not c:
            merged.pop(aid, None)
            continue
        cat, firm = c
        # 금융 교육: 수료증을 주는지 상세 내용에서 확인 (한 번 확인한 결과는 저장해 두고 재사용)
        cert = prev.get(aid, {}).get("cert")
        if cert is None and is_edu_candidate(a) and fetched < MAX_DETAIL_FETCH:
            try:
                text = linkareer.detail_text(aid)
                cert = any(k in text for k in config.CERT_KEYWORDS)
                fetched += 1
            except Exception as e:
                errors.append(f"detail {aid}: {e}")
        if cert and is_edu_candidate(a):
            cat = "금융 교육"
        merged[aid] = {
            "id": aid,
            "title": a.get("title"),
            "org": a.get("organizationName"),
            "firm": firm,
            "category": cat,
            "type": TYPE_NAMES.get(int(a.get("activityTypeID") or 0), "기타"),
            "start": ms_to_date(a.get("recruitStartAt")),
            "close": ms_to_date(a.get("recruitCloseAt")),
            "url": f"https://linkareer.com/activity/{aid}",
            "source": "링커리어",
            "first_seen": prev.get(aid, {}).get("first_seen", today),
            "cert": cert,
            "pb": is_pb(f"{a.get('organizationName') or ''} {a.get('title') or ''}"),
        }

    # 마감된 공고도 지우지 않고 모두 보관한다
    postings = list(merged.values())
    postings.sort(key=lambda p: (p["close"] or "9999", p["title"] or ""))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "updated_at": now.strftime("%Y-%m-%d %H:%M"),
        "firm_career_urls": config.FIRM_CAREER_URLS,
        "errors": errors,
        "postings": postings,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    CLUBS_OUT.write_text(CLUBS_IN.read_text(encoding="utf-8"), encoding="utf-8")

    new = [p for p in postings if p["id"] not in prev and (not p["close"] or p["close"] >= today)]
    print(f"detail_fetched={fetched}")
    print(f"raw={len(raw)} kept={len(postings)} new={len(new)} errors={len(errors)}")
    for e in errors:
        print("ERROR", e)
    from collections import Counter
    print(Counter(p["category"] for p in postings))
    for p in new[:40]:
        print("NEW", p["category"], p["close"], p["org"], "|", p["title"])
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    notice = pathlib.Path(args[0]) if args else None
    if notice and new:
        lines = [f"오늘 새로 올라온 공고 {len(new)}건이에요.", ""]
        for p in new:
            close = f" (~{p['close']})" if p["close"] else ""
            lines.append(f"- **[{p['category']}]** [{p['title']}]({p['url']}){close}")
        notice.write_text("\n".join(lines), encoding="utf-8")
    if errors and not raw:
        sys.exit(1)


if __name__ == "__main__":
    main()
