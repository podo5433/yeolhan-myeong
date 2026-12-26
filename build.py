"""dist/ 에 첫 화면과 서울 25개 지역 화면을 만든다.
실행: python build.py [--base https://배포주소] [--genrank 파일]"""
import argparse, html, json, pathlib, re, shutil
import match

HERE = pathlib.Path(__file__).parent
# 몇 명이 앉을 수 있는지 숫자로 적은 말. "1인 14,900원", "2인 세트" 같은 값과 메뉴는 세지 않는다.
CAPACITY = re.compile(r"(?<![\d,])(?:\d{1,3}\s*석(?![가-힣]*갈비)|\d{1,3}\s*(?:명|인)\s*(?:까지|정도까지|수용|규모|룸|실|석|단체)|\d{2,3}\s*(?:명|인)\s*이상)")


def load(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def week(w):
    y, m, d = w.split("-")
    return f"{y}년 {int(m)}월 {int(d)}일에 시작한 주"


def half_taken(area, people=11):
    """화면과 같은 셈으로, 일행이 가게 상의 절반 이상을 쓰는지"""
    return -(-people // 4) / max(1, int(area * .65 / 4.8 + .5)) >= .5


def region_block(r, table):
    """GenRank 답 하나를 화면용으로: 크기를 찾은 식당, 못 찾은 이름, 인원 이야기를 한 답의 수"""
    shops, missing, seen = [], [], set()
    for p in r["places"]:
        s = match.find(p["name"], r["name"], table)
        if not s or s[3] < 10:  # 10㎡보다 작은 신고 면적은 매장 크기로 보기 어려워 쓰지 않는다
            missing.append(p["name"])
        elif (s[0], s[2]) not in seen:
            seen.add((s[0], s[2]))
            shops.append([s[0], s[2], s[3], s[4], s[5], p["ai"]])
    return shops, missing, sum(bool(CAPACITY.search(a["text"] or "")) for a in r["answers"])


def static_list(r, shops, missing, told):
    e = html.escape
    items = "".join(
        f'<li><button type="button"><span><b>{e(s[0])}</b><small>{e(s[1])} · {s[2]:g}㎡ · {e(", ".join(s[5]))}</small></span><span></span></button></li>'
        for s in shops)
    out = (f'  <h2 class="sec">AI가 {e(r["name"])}에서 추천한 식당 {len(shops)}곳</h2>'
           f'<p class="fact">"{e(r["question"])}"에 AI가 쓴 답 {len(r["answers"])}편 중 자리가 몇 개인지 숫자로 말한 답은 {f'{told}편뿐이에요' if told else '한 편도 없어요'}. '
           f'<a href="{e(r["url"])}">GenRank.com에서 답 보기</a>({week(r["week"])})</p><ul id="all">{items}</ul>')
    if missing:
        out += f'<p class="fact">크기를 찾지 못한 이름: {e(", ".join(missing))}</p>'
    return out


def home_static(data, table):
    blocks = {n: region_block(r, table) for n, r in data.items()}
    shops = {(s[0], s[1]): s for b in blocks.values() for s in b[0]}.values()
    answers, told = sum(len(r["answers"]) for r in data.values()), sum(b[2] for b in blocks.values())
    half = sum(half_taken(s[2]) for s in shops)
    links = " ".join(f'<a href="./{match.SLUG[n]}/">{n}</a>' for n in match.GU if n in data)
    return (f'  <h2 class="sec">AI에게 맛집을 물으면 자리 수는 거의 안 알려 줘요</h2>'
            f'<p class="fact">서울 {len(data)}개 지역에서 "맛집 추천해 줘"에 AI가 쓴 답 {answers}편을 읽어 보니, 자리가 몇 개인지 숫자로 말한 답은 {told}편이었어요. '
            f'크기를 찾은 추천 식당 {len(shops)}곳 중 {half}곳은 열한 명이 앉으면 상의 절반 이상을 써요.</p>'
            f'<p class="fact">{week(next(iter(data.values()))["week"])} 자료예요. 자리 수는 어림이에요.</p>'
            f'<p class="areas">{links}</p>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="")
    ap.add_argument("--genrank", default=HERE / "data/genrank.json")
    a = ap.parse_args()
    tpl, st = (HERE / "template.html").read_text(encoding="utf-8"), load(HERE / "data/stats.json")
    data = {r["name"]: r for r in load(a.genrank)} if pathlib.Path(a.genrank).exists() else {}
    dist = HERE / "dist"
    (dist / "shops").mkdir(parents=True, exist_ok=True)
    shutil.copy(HERE / "assets/og.png", dist / "og.png")
    (dist / ".nojekyll").touch()
    every = []
    for f in sorted((HERE / "data/shops").glob("*.json")):
        shutil.copy(f, dist / "shops" / f.name)
        every += [[s[0], f.stem, *s[1:]] for s in load(f)]
    table = match.index(every)
    base = a.base.rstrip("/")

    for name in [None, *match.GU]:
        root, path = ("./", "") if name is None else ("../", match.SLUG[name] + "/")
        r, shops, static, credit = data.get(name), [], "", "<p>아직 AI 추천 식당은 들어 있지 않습니다.</p>"
        if r:
            shops, missing, told = region_block(r, table)
            static = static_list(r, shops, missing, told)
        elif data:
            static = home_static(data, table)
        if data:
            credit = '<p>AI 추천 식당 출처: <a href="https://www.genrank.com/ko-kr">GenRank.com</a>. AI가 이름을 말한 것이며 맛이나 품질 순위가 아닙니다. 답에서 자리 수를 세고 식당 크기와 이은 것은 이 앱이 한 일이며 GenRank.com의 결과가 아닙니다.</p>'
        title = "열한 명인데요 - 여럿이 갈 식당, 전화하기 전에 앉혀 보기" if name is None else f"{name}에서 여럿이 갈 식당 - 열한 명인데요"
        desc = f"{name or '서울'} 식당의 신고 면적에 맞춰 일행을 앉혀 보고, 전화로 물어볼 말을 적어 줍니다."
        head = ""
        if base:
            head = "\n".join([f'<link rel="canonical" href="{base}/{path}">', f'<meta property="og:title" content="{title}">',
                f'<meta property="og:description" content="{desc}">', f'<meta property="og:url" content="{base}/{path}">',
                f'<meta property="og:image" content="{base}/og.png">', '<meta property="og:image:width" content="1200">', '<meta property="og:image:height" content="630">',
                '<meta property="og:image:alt" content="식당 평면도에 열한 명이 앉아 있는 그림">', '<meta property="og:type" content="website">',
                '<meta name="twitter:card" content="summary_large_image">'])
        opts = f'<option value="{root}"{" selected" if name is None else ""}>서울 어디서 모이세요?</option>' + "".join(
            f'<option value="{root}{match.SLUG[k]}/"{" selected" if k == name else ""}>{k}</option>' for k in match.GU)
        page = json.dumps({"region": name, "gus": match.GU.get(name, []), "root": root, "shops": shops},
                          ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
        y, m, d = st["updated"].split("-")
        out = tpl
        for k, v in {"__TITLE__": title, "__DESC__": desc, "__HEAD__": head, "__OPTIONS__": opts, "__STATIC__": static,
                     "__FORMHIDE__": " hidden" if name is None else "", "__NAME__": name or "", "__GENRANK__": credit,
                     "__UPDATED__": f"{y}년 {int(m)}월 {int(d)}일", "__N__": f"{st['open']:,}", "__MEDIAN__": f"{st['median']:g}",
                     "__PAGE__": page}.items():
            out = out.replace(k, v)
        (dist / path).mkdir(exist_ok=True)
        (dist / path / "index.html").write_text(out, encoding="utf-8")
    print(f"화면 {len(match.GU) + 1}개, AI 추천이 들어간 지역 {len(data)}곳")


if __name__ == "__main__":
    main()
