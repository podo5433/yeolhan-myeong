"""서울 지역 식당 질문의 AI 답을 GenRank API로 받아 data/genrank.json에 저장한다.

쓰는 경로: GET /runs(새 주가 나왔는지), GET /regions, GET /questions/results (질문 하나가 1건으로 세어진다)
실행: python fetch_genrank.py
키는 .env의 GENRANK_API_KEY 또는 같은 이름의 환경 변수에서 읽으며, 결과 파일에는 남기지 않는다.
"""
import json, os, pathlib, sys, time, urllib.error, urllib.parse, urllib.request

HERE = pathlib.Path(__file__).parent
API = "https://www.genrank.com/api/v2"
SITE = "https://www.genrank.com/ko-kr"
LEAF = "places-dining"


class GenRankError(Exception):
    """GenRank에서 자료를 받지 못했다. 부르는 쪽이 지난 자료를 그대로 쓸지 정한다."""


def read_key(env=HERE / ".env"):
    if os.environ.get("GENRANK_API_KEY"):
        return os.environ["GENRANK_API_KEY"]
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("GENRANK_API_KEY="):
                return line.split("=", 1)[1].strip()
    raise GenRankError("GenRank API 키가 없습니다. set_key.ps1을 먼저 실행하세요.")


def get(path, key, **query):
    url = f"{API}{path}?{urllib.parse.urlencode({'language': 'ko', **query})}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}", "User-Agent": "contest-app/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            try:
                body = json.loads(e.read() or b"{}")
            except ValueError:
                body = {}
            wait = int(e.headers.get("Retry-After") or 5)
            if attempt < 2 and e.code in (429, 503) and body.get("code") != "QUOTA_EXCEEDED" and wait <= 60:
                time.sleep(wait + 1)
                continue
            raise GenRankError(f"GenRank 응답 {e.code}: {body.get('error', '')}") from None
        except (OSError, ValueError) as e:  # 연결 끊김, 시간 초과, 깨진 응답
            if attempt == 2:
                raise GenRankError(f"GenRank에 연결하지 못했습니다: {type(e).__name__}") from None
            time.sleep(3)


def latest_week(runs):
    """측정이 끝난 가장 새로운 주. 아직 재는 중인 주는 세지 않는다."""
    return max((r["week_start"] for r in runs if r["status"] == "completed" and r["language"] == "ko"), default="")


def seoul_dining(regions):
    """서울 안에서 식당 질문이 있는 지역만 고른다."""
    return [r for r in regions if r["slug"].startswith("seoul") and any(l["key"] == LEAF for l in r["leaves"])]


FRIENDLY = [("GPT", "ChatGPT"), ("Claude", "Claude"), ("Gemini", "Gemini"), ("Google AI Overviews", "구글 AI 개요"),
            ("Naver AI Briefing", "네이버 AI 브리핑"), ("Naver AI Tab", "네이버 AI탭")]


def friendly(name):
    return next((ko for head, ko in FRIENDLY if name.startswith(head)), name)


def compact(result, region):
    """앱에 필요한 것만 남긴다: 이름, 그 이름을 말한 AI, 측정 주, 답 원문."""
    names = {m["model_id"]: friendly(m["name"]) for m in result["models"]}
    places, answers = {}, []
    for r in result["responses"]:
        if r["status"] != "ok":
            continue
        ai = names.get(r["model_id"], r["model_id"])
        answers.append({"ai": ai, "text": r["response_text"]})
        for e in r["entities"]:
            place = places.setdefault(e["id"], {"name": e["name"], "slug": e["slug"], "ai": []})
            if ai not in place["ai"]:
                place["ai"].append(ai)
    return {
        "slug": region["slug"], "gu": region["name_ko"], "name": result["question"]["text"].split()[0], "question": result["question"]["text"],
        "week": result["week_start"], "url": f"{SITE}/c/{LEAF}/r/{region['slug']}", "ask": f"{SITE}/q/{LEAF}--{region['slug']}",
        "places": sorted(places.values(), key=lambda p: -len(p["ai"])), "answers": answers,
    }


def fetch(key):
    regions = seoul_dining(get("/regions", key)["regions"])
    by_slug = {f"{LEAF}--{r['slug']}": r for r in regions}
    got = get("/questions/results", key, slugs=",".join(by_slug))
    out = [compact(x, by_slug[x["question"]["slug"]]) for x in got["results"]]
    return out, got["missing"]


def save(out):
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data/genrank.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    try:
        out, missing = fetch(read_key())
    except GenRankError as e:
        sys.exit(str(e))
    save(out)
    print(f"지역 {len(out)}곳, 식당 이름 {sum(len(x['places']) for x in out)}개, 빠진 질문 {len(missing)}개")


if __name__ == "__main__":
    main()
