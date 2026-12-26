"""GenRank에 새 주 자료가 나왔을 때만 다시 받아 화면을 바꾼다.

실행: python refresh.py --site 공개된화면폴더 --base https://배포주소 [--force]
- 새 주가 없으면 저장해 둔 화면을 그대로 쓰고, 확인한 날짜만 적는다.
- 받지 못했거나 자료가 이상하게 적으면 지난 화면을 그대로 두고, 그 사실을 status.json에 적어 화면에 알린다.
"""
import argparse, json, pathlib, shutil
import build, fetch_genrank as g

FEWEST_REGIONS, FEWEST_PLACES = 20, 500  # 평소 25곳, 1,190개. 이보다 적으면 덜 받은 것으로 본다


def shown_week(site):
    try:
        return json.loads((site / "status.json").read_text(encoding="utf-8"))["week"]
    except (OSError, ValueError, KeyError):
        return ""


def check(out):
    places = sum(len(r["places"]) for r in out)
    if len(out) < FEWEST_REGIONS or places < FEWEST_PLACES:
        raise g.GenRankError(f"자료가 너무 적습니다: 지역 {len(out)}곳, 식당 {places}개")


def refresh(site, base, force=False):
    """돌려주는 값: "new"(화면을 바꿈), "same"(새 주 없음), "failed"(지난 화면 유지)"""
    old = shown_week(site)
    try:
        key = g.read_key()
        if not force and old and g.latest_week(g.get("/runs", key)["runs"]) <= old:
            (site / "status.json").write_text(build.status(old), encoding="utf-8")
            return "same"
        out, _ = g.fetch(key)
        check(out)
    except g.GenRankError as e:
        print(f"::warning::{e}")
        (site / "status.json").write_text(build.status(old, ok=False), encoding="utf-8")
        return "failed"
    g.save(out)
    build.build(base)
    shutil.copytree(build.HERE / "dist", site, dirs_exist_ok=True)
    return "new"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", type=pathlib.Path, required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    print(refresh(a.site, a.base, a.force))
