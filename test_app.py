import json, pathlib, tempfile, unittest
from unittest import mock
import build as b
import fetch_genrank as g
import match as m
import refresh as f

SHOPS = [
    ["월화식당 마포본점", "마포구", "가길 1", 90.0, "한식"], ["마포옥", "마포구", "나길 2", 120.0, "한식"],
    ["진진", "마포구", "다길 3", 50.0, "중국식"], ["진진", "마포구", "라길 4", 80.0, "중국식"],
    ["옥동식", "강남구", "마길 5", 30.0, "한식"],
]


class Match(unittest.TestCase):
    def setUp(self):
        self.t = m.index(SHOPS)

    def test_same_name(self):
        self.assertEqual(m.find("월화식당 마포본점", "마포", self.t)[3], 90.0)

    def test_branch_word_removed(self):
        self.assertEqual(m.find("마포옥 본점", "마포", self.t)[3], 120.0)

    def test_two_shops_same_name_is_not_guessed(self):
        self.assertIsNone(m.find("진진", "마포", self.t))

    def test_other_district_is_not_used(self):
        self.assertIsNone(m.find("옥동식", "마포", self.t))

    def test_registered_name_has_plain_suffix(self):
        t = m.index([["개나리아구찜 본점", "송파구", "a", 74.7, "한식"], ["중앙참치식당", "영등포구", "b", 58.6, "일식"],
                     ["(주)거대곰탕", "서초구", "c", 373.7, "한식"], ["사생활 신림점", "관악구", "d", 34.5, "기타"]])
        self.assertEqual(m.find("개나리아구찜", "송파", t)[3], 74.7)
        self.assertEqual(m.find("중앙참치", "영등포", t)[3], 58.6)
        self.assertEqual(m.find("거대곰탕 서초", "서초", t)[3], 373.7)
        self.assertEqual(m.find("사생활", "신림", t)[3], 34.5)

    def test_other_branch_and_shorter_name_are_refused(self):
        t = m.index([["강남교자 스타필드 코엑스몰점", "강남구", "a", 219.7, "한식"], ["고깃집", "강남구", "b", 49.0, "한식"]])
        self.assertIsNone(m.find("강남교자", "강남", t))
        self.assertIsNone(m.find("고깃집열", "강남", t))


class Capacity(unittest.TestCase):
    def test_price_and_menu_are_not_capacity(self):
        for t in ["1인 14,900원", "2인 세트", "멜팅샵 & 퍼프룸", "4.9점(70명)", "2인 이상 주문", "룸이 있어 회식에 좋아요"]:
            self.assertFalse(b.CAPACITY.search(t), t)

    def test_seat_numbers_are_capacity(self):
        for t in ["최대 20명까지", "30명 수용", "총 48석", "좌석 60석 규모", "12인 룸", "10인 이상 단체", "8인실"]:
            self.assertTrue(b.CAPACITY.search(t), t)


class Fetch(unittest.TestCase):
    def test_compact_counts_each_ai_once_and_skips_empty(self):
        r = {"question": {"text": "마포 맛집 추천해 줘"}, "week_start": "2026-12-20",
             "models": [{"model_id": "a", "name": "A"}, {"model_id": "b", "name": "B"}],
             "responses": [
                 {"model_id": "a", "status": "ok", "response_text": "답", "entities": [{"id": "1", "name": "마포옥", "slug": "마포옥-seoul-mapo"}]},
                 {"model_id": "a", "status": "ok", "response_text": "답", "entities": [{"id": "1", "name": "마포옥", "slug": "마포옥-seoul-mapo"}]},
                 {"model_id": "b", "status": "empty", "response_text": None, "entities": []}]}
        c = g.compact(r, {"slug": "seoul-mapo", "name_ko": "마포"})
        self.assertEqual(c["places"], [{"name": "마포옥", "slug": "마포옥-seoul-mapo", "ai": ["A"]}])
        self.assertEqual(len(c["answers"]), 2)

    def test_only_seoul_with_dining(self):
        rs = [{"slug": "seoul-mapo", "leaves": [{"key": g.LEAF}]}, {"slug": "seoul-x", "leaves": []},
              {"slug": "busan", "leaves": [{"key": g.LEAF}]}]
        self.assertEqual([r["slug"] for r in g.seoul_dining(rs)], ["seoul-mapo"])

    def test_running_week_is_not_new_yet(self):
        runs = [{"week_start": "2026-12-27", "status": "running", "language": "ko"}, {"week_start": "2026-12-20", "status": "completed", "language": "ko"}]
        self.assertEqual(g.latest_week(runs), "2026-12-20")


class Links(unittest.TestCase):
    def test_every_shop_and_unmatched_name_links_to_its_genrank_page(self):
        r = {"name": "마포", "question": "마포 맛집 추천해 줘", "answers": [{"text": "답"}], "week": "2026-12-20", "url": "https://x/r", "ask": "https://x/q"}
        out = b.static_list(r, [["마포옥", "나길 2", 120.0, "한식", "", ["A"], "마포옥-seoul-mapo"]], [["진진", "진진-seoul-mapo"]], 0)
        for s in (b.brand_url("마포옥-seoul-mapo"), b.brand_url("진진-seoul-mapo"), "https://x/q", "https://x/r"):
            self.assertIn(f'href="{s}"', out)


class Refresh(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.site = pathlib.Path(self.dir.name)
        (self.site / "status.json").write_text('{"week": "2026-12-20"}', encoding="utf-8")

    def run_with(self, week, fetched):
        runs = {"runs": [{"week_start": week, "status": "completed", "language": "ko"}]}
        with mock.patch.object(g, "read_key", return_value="k"), mock.patch.object(g, "get", return_value=runs), \
             mock.patch.object(g, "fetch", side_effect=fetched) as fetch, mock.patch.object(g, "save") as save, \
             mock.patch.object(b, "build"), mock.patch.object(f.shutil, "copytree") as copy:
            return f.refresh(self.site, "https://x"), fetch.called, save.called and copy.called, json.loads((self.site / "status.json").read_text(encoding="utf-8"))

    def test_same_week_is_not_fetched_again(self):
        got, fetched, copied, st = self.run_with("2026-12-20", AssertionError)
        self.assertEqual((got, fetched, copied, st["ok"], st["week"]), ("same", False, False, True, "2026-12-20"))

    def test_new_week_replaces_pages(self):
        out = [{"places": [0] * 40}] * 25
        self.assertEqual(self.run_with("2026-12-27", lambda k: (out, []))[:3], ("new", True, True))

    def test_error_or_thin_data_keeps_old_pages_and_says_so(self):
        for bad in (g.GenRankError("503"), lambda k: ([{"places": [0]}] * 25, [])):
            got, _, copied, st = self.run_with("2026-12-27", bad)
            self.assertEqual((got, copied, st["ok"], st["week"]), ("failed", False, False, "2026-12-20"))


if __name__ == "__main__":
    unittest.main()
