"""AI가 말한 식당 이름을 서울시 인허가 자료의 식당과 잇는다. 확실하지 않으면 잇지 않는다."""
import re

# GenRank 지역 이름 -> 그 지역이 걸친 자치구
GU = {
    "가산": ["금천구"], "강남": ["강남구"], "강동": ["강동구"], "강서": ["강서구"], "건대": ["광진구"],
    "구로": ["구로구"], "노원": ["노원구"], "도봉": ["도봉구"], "마포": ["마포구"], "목동": ["양천구"],
    "사당": ["동작구", "서초구", "관악구"], "서초": ["서초구"], "성북": ["성북구"], "성수": ["성동구"],
    "송파": ["송파구"], "수유": ["강북구"], "신림": ["관악구"], "신촌": ["서대문구", "마포구"],
    "영등포": ["영등포구"], "용산": ["용산구"], "은평": ["은평구"], "을지로": ["중구"], "종로": ["종로구"],
    "중랑": ["중랑구"], "청량리": ["동대문구"],
}
BRANCH = re.compile(r"\s+\S*(?:본점|직영점|지점|역점|점)$")


def norm(name):
    name = re.sub(r"\([^)]*\)|주식회사|유한회사", "", name)
    return re.sub(r"[^0-9a-z가-힣]", "", name.lower())


def index(shops):
    """shops: [이름, 구, 주소, 면적, 업태] 목록 -> 구마다 {다듬은 이름: [식당]}"""
    table = {}
    for s in shops:
        table.setdefault(s[1], {}).setdefault(norm(s[0]), []).append(s)
    return table


def find(name, region, table):
    """맞는 식당이 딱 하나일 때만 돌려준다. 정확한 이름, 지점을 뗀 이름, 흔한 꼬리말이 붙은 이름 순서로 찾는다."""
    gus = GU.get(region, [])
    places = [region] + [g[:-1] for g in gus] + gus
    whole, bare = norm(name), norm(BRANCH.sub("", name))
    plain = next((bare[:-len(p)] for p in places if bare.endswith(p) and len(bare) > len(p) + 1), bare)
    tails = ["본점", "점", "식당", "집", "직영점"] + [p + t for p in places for t in ("", "점", "본점", "직영점", "역점")]
    tries = [[whole], [bare], [plain], [whole + t for t in tails], [plain + t for t in tails]]
    for names in tries:
        hits = {id(s): s for n in names if len(n) >= 2 for g in gus for s in table.get(g, {}).get(n, [])}
        if hits:
            return next(iter(hits.values())) if len(hits) == 1 else None
    return None

SLUG = {
    "가산": "gasan", "강남": "gangnam", "강동": "gangdong", "강서": "gangseo", "건대": "kondae", "구로": "guro",
    "노원": "nowon", "도봉": "dobong", "마포": "mapo", "목동": "mokdong", "사당": "sadang", "서초": "seocho",
    "성북": "seongbuk", "성수": "seongsu", "송파": "songpa", "수유": "suyu", "신림": "sillim", "신촌": "sinchon",
    "영등포": "yeongdeungpo", "용산": "yongsan", "은평": "eunpyeong", "을지로": "euljiro", "종로": "jongno",
    "중랑": "jungnang", "청량리": "cheongnyangni",
}
