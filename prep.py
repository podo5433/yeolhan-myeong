"""서울시 일반음식점 인허가 정보 CSV -> 구별 data/shops/*.json 과 data/stats.json
실행: python prep.py  (data/raw/seoul.csv 필요)"""
import collections, csv, json, pathlib, re, statistics

HERE = pathlib.Path(__file__).parent


def area(row):
    for col in ("시설총규모", "소재지면적"):
        try:
            v = float(row[col].replace(",", ""))
        except ValueError:
            continue
        if v > 0:
            return round(v, 1)
    return None


def phone(raw):
    """가게 번호만 남긴다. 휴대전화와 자릿수가 안 맞는 번호는 버린다."""
    d = re.sub(r"\D", "", raw)
    return d if re.fullmatch(r"02\d{7,8}|0[3-6]\d{8,9}|070\d{8}|050\d{8,9}", d) else ""


def short(addr):
    return re.sub(r"\s*[(,].*$", "", re.sub(r"^서울특별시\s+\S+구\s+", "", addr)).strip()


def rows(path):
    with open(path, encoding="cp949", errors="replace", newline="") as f:
        yield from csv.DictReader(f)


def main():
    gu, n, skipped, updated = collections.defaultdict(list), 0, 0, ""
    for r in rows(HERE / "data/raw/seoul.csv"):
        n += 1
        if r["영업상태코드"].strip() != "01":
            continue
        addr = r["도로명주소"].strip() or r["지번주소"].strip()
        g = re.search(r"서울특별시\s+(\S+구)", addr)
        a = area(r)
        if not g or not a:
            skipped += 1
            continue
        updated = max(updated, r["데이터갱신일자"][:10])
        gu[g[1]].append([r["사업장명"].strip(), short(addr), a, r["업태구분명"].strip(), phone(r["전화번호"])])
    (HERE / "data/shops").mkdir(parents=True, exist_ok=True)
    for g, s in gu.items():
        (HERE / f"data/shops/{g}.json").write_text(json.dumps(s, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    v = [x[2] for s in gu.values() for x in s]
    q = [round(x, 1) for x in statistics.quantiles(v, n=20)]
    st = {"rows": n, "open": len(v), "skipped": skipped, "updated": updated, "median": statistics.median(v), "q20": q}
    (HERE / "data/stats.json").write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    print(st)
    print({g: len(s) for g, s in sorted(gu.items())})
    print("전화 있음", sum(bool(x[4]) for s in gu.values() for x in s), "최대", sorted(v)[-5:])


if __name__ == "__main__":
    main()
