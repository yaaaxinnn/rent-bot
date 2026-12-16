# -*- coding: utf-8 -*-
"""用自己寫的假頁面測試解析、篩選、通勤計算（不連網）。執行：python -m unittest discover tests"""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402
from rentbot.filters import evaluate  # noqa: E402
from rentbot.notify import format_listing  # noqa: E402
from rentbot.parse import parse_detail  # noqa: E402
from rentbot.sites import extract_ids, precheck  # noqa: E402
from rentbot.stations import commute_minutes, find_station_mentions, ride_minutes  # noqa: E402

TODAY = dt.date(2026, 12, 11)

GOOD = """<html><head><title>x</title>
<meta property="og:title" content="近捷運三分鐘 兩房一廳大陽台">
<meta property="og:image" content="https://img.example/a.jpg"></head><body>
<h1>近捷運三分鐘 兩房一廳大陽台</h1>
<div>租金 22,000 元/月 管理費：1,500元 押金二個月</div>
<div>格局 2房1廳1衛 坪數 25坪 樓層 5F/12F 電梯大樓</div>
<div>可遷入日：2027/01/20</div>
<ul><li>冰箱</li><li>洗衣機</li><li>冷氣</li><li>床</li><li>衣櫃</li>
<li class="service-item del">沙發</li></ul>
<p>可開伙，有流理台、抽油煙機、瓦斯爐。前後陽台可放桌椅。採光佳。有管理員。可申請租金補貼。附近公園。</p>
<p>距板南線-江子翠站 240公尺</p>
</body></html>"""


class T(unittest.TestCase):
    def test_ride(self):
        self.assertEqual(ride_minutes("江子翠", "台北車站"), 6)       # 3站
        self.assertEqual(ride_minutes("南港", "南港"), 0)
        self.assertIsNotNone(ride_minutes("景安", "南港"))
        self.assertEqual(ride_minutes("汐止", "南港"), 8)            # 台鐵2站

    def test_commute(self):
        self.assertEqual(commute_minutes("江子翠", 3, "台北車站"), 3 + 4 + 6 + 3)

    def test_station_text(self):
        got = dict(find_station_mentions("距捷運南港展覽館站約350公尺，近台北車站步行8分鐘"))
        self.assertEqual(got["南港展覽館"], 5)
        self.assertEqual(got["台北車站"], 8)
        self.assertNotIn("南港", got)

    def test_good_listing(self):
        L = parse_detail(GOOD, "https://rent.591.com.tw/12345678", today=TODAY)
        self.assertEqual(L["rent"], 22000)
        self.assertEqual(L["mgmt_fee"], 1500)
        self.assertEqual(L["deposit_months"], 2)
        self.assertEqual((L["rooms"], L["living_rooms"], L["baths"]), (2, 1, 1))
        self.assertEqual((L["floor"], L["total_floors"]), (5, 12))
        self.assertTrue(L["elevator"])
        self.assertTrue(L["furnished"])
        self.assertFalse(L["basement"])
        self.assertEqual(L["balcony"], "big")
        self.assertEqual(L["move_in"], dt.date(2027, 1, 20))
        self.assertTrue(L["subsidy"])
        ok, reason, todo, score, st = evaluate(L)
        self.assertTrue(ok, reason)
        self.assertEqual(st["station"], "江子翠")
        self.assertEqual(st["walk"], 3)
        self.assertLessEqual(st["commutes"]["我"], 45)
        self.assertLessEqual(st["commutes"]["室友"], 45)
        cap = format_listing(1, "591", {"listing": L, "station": st, "todo": todo})
        print("\n" + cap)
        self.assertIn("23,500元/月", cap)

    def _variant(self, old, new):
        L = parse_detail(GOOD.replace(old, new), "u", today=TODAY)
        return evaluate(L)

    def test_rejects(self):
        self.assertFalse(self._variant("22,000", "29,000")[0])             # 加管理費超過3萬
        self.assertFalse(self._variant("押金二個月", "押金三個月")[0])
        self.assertFalse(self._variant("5F/12F 電梯大樓", "5F/5F 公寓")[0])  # 沒電梯5樓
        self.assertFalse(self._variant("5F/12F", "B1/12F")[0])
        self.assertFalse(self._variant("採光佳", "後面房間無對外窗")[0])
        self.assertFalse(self._variant("可開伙", "不可開伙")[0])
        self.assertFalse(self._variant("附近公園", "附近夜市")[0])
        self.assertFalse(self._variant("2027/01/20", "2027/04/01")[0])
        self.assertFalse(self._variant("2房1廳", "1房0廳")[0])             # 1房沒客廳
        self.assertFalse(self._variant("江子翠站", "龍山寺站")[0])           # 排除的站
        self.assertFalse(self._variant("江子翠站 240公尺", "江子翠站 1200公尺")[0])
        self.assertFalse(self._variant("板南線-江子翠站", "淡水信義線-劍潭站")[0])

    def test_one_room(self):
        def ev(*pairs):
            h = GOOD.replace("2房1廳", "1房2廳").replace("兩房一廳大陽台", "一房兩廳").replace("22,000", "21,000")
            for a, b in pairs:
                assert a in h, a
                h = h.replace(a, b)
            return evaluate(parse_detail(h, "u", today=TODAY))
        ok, reason, todo, _, _ = ev()
        self.assertTrue(ok, reason)                                       # 1房2廳有廚房有陽台、22,500元
        self.assertFalse(ev(("1房2廳", "1房1廳"))[0])                    # 1房1廳不要
        self.assertFalse(ev(("21,000", "23,000"))[0])                    # 1房加管理費超過24000
        self.assertFalse(ev(("江子翠站", "內湖區 江子翠站"))[0])           # 內湖區不要
        self.assertFalse(ev(("江子翠站", "汐止區 江子翠站"))[0])           # 汐止區不要
        self.assertFalse(ev(("前後陽台可放桌椅。", "無陽台。"))[0])
        self.assertFalse(ev(("有流理台", "無廚房，有流理台"))[0])
        ok, _, todo, _, _ = ev(("前後陽台可放桌椅。", ""))
        self.assertTrue(ok)
        self.assertIn("陽台", todo)
        ok, _, todo, _, _ = self._variant("前後陽台可放桌椅。", "")       # 2房沒寫陽台照舊不用確認
        self.assertNotIn("陽台", todo)

    def test_unknown_marked(self):
        ok, _, todo, _, _ = self._variant("採光佳。", "")
        self.assertTrue(ok)
        self.assertIn("採光", todo)
        ok, _, todo, _, _ = self._variant("2027/01/20", "隨時")
        self.assertTrue(ok)
        self.assertTrue(any("起租日" in t for t in todo))

    def test_list_extract(self):
        html = """<div class="item"><a href="https://rent.591.com.tw/11111111">A</a>
        <span>2房1廳</span><strong>25,000</strong>元/月 江子翠站</div>
        <div class="item"><a href="/x">x</a><a href="https://rent.591.com.tw/22222222">B</a>
        <span>3房2廳</span><strong>45,000</strong>元/月 台北車站 好物件出租</div>
        <script>var d={"url":"https:\\/\\/rent.591.com.tw\\/33333333"}</script>"""
        ids = extract_ids(html, config.SITES["591"])
        self.assertEqual([i for i, _ in ids], ["11111111", "22222222", "33333333"])
        self.assertIsNone(precheck(ids[0][1], 30000, 2))
        self.assertIn("租金", precheck(ids[1][1], 30000, 2))
        allowed = config.ALLOWED_MRT | config.ALLOWED_TRA
        self.assertIsNone(precheck("2房 25,000元/月 距江子翠站300公尺", 30000, 2, allowed, 10))
        self.assertIsNotNone(precheck("2房 25,000元/月 距淡水站300公尺", 30000, 2, allowed, 10))
        self.assertIsNotNone(precheck("2房 25,000元/月 距江子翠站1500公尺", 30000, 2, allowed, 10))

    def test_rakuya_housefun_regex(self):
        r = extract_ids('<a href="https://rent.rakuya.com.tw/item/061e24365566614?from=list_regular">x</a>',
                        config.SITES["rakuya"])
        self.assertEqual(r[0][0], "061e24365566614")
        h = extract_ids('<a href="https://rent.housefun.com.tw/rent/house/1234567/">x</a>',
                        config.SITES["housefun"])
        self.assertEqual(h[0][0], "1234567")


if __name__ == "__main__":
    unittest.main()


HTML_591 = """<html><head><meta property="og:title" content="近東湖捷運站/2房1廳"></head><body>
<header><a>台北車站租屋</a></header>
<section class="main-content">
<section class="block info-board"><div class="house-label"><span class="label-item">可開伙</span></div>
<div>2房1廳1衛 16坪 3F/5F 公寓 22,900 元/月 押金二個月租金</div></section>
<div class="desc-list"><div class="desc-item"><span class="desc-label">可遷入日</span><span class="desc-value">可隨時遷入</span></div>
<div class="desc-item"><span class="desc-label">開伙</span><span class="desc-value">{cook}</span></div></div>
<section class="block service"><div class="facility">
<dl class=""><dd class="text">冰箱</dd></dl><dl class=""><dd class="text">洗衣機</dd></dl>
<dl class=""><dd class="text">冷氣</dd></dl><dl class=""><dd class="text">床</dd></dl>
<dl class="{wardrobe}"><dd class="text">衣櫃</dd></dl><dl class="del"><dd class="text">陽台</dd></dl>
<dl class="del"><dd class="text">電梯</dd></dl></div></section>
<div class="row"><div class="item"><span class="label">電梯</span><span class="value">無</span></div>
<div class="item"><span class="label">陽台</span><span class="value">1陽台</span></div></div>
<div>租金 22,900元/月 押金 二個月租金 管理費 無</div>
<div>交通 距 康樂街站 150 公尺 距 東湖國中站 152 公尺 生活 距 饒河夜市 2000 公尺</div>
<section class="block house-condition"><div class="article t5-rich-editor">屋況好，步行到東湖捷運站約5分鐘。
附近有便利商店、傳統市場、夜市。</div></section>
</section><footer>台北車站</footer></body></html>"""


def test_591_structured():
    import datetime as dt
    from rentbot.parse import parse_detail
    from rentbot.filters import evaluate
    it = parse_detail(HTML_591.format(cook="可開伙", wardrobe=""), "u", dt.date(2026, 12, 11))
    assert it["cook"] is True
    assert it["elevator"] is False and it["floor"] == 3
    assert it["balcony"] == "yes"
    assert it["furnished"] is True
    assert it["deposit_months"] == 2 and it["mgmt_included"]
    assert dict(it["stations"]).get("東湖") == 5, it["stations"]
    assert "台北車站" not in dict(it["stations"])
    ok, reason, todo, score, st = evaluate(it)
    assert reason == "" or "夜市" not in reason, reason
    it2 = parse_detail(HTML_591.format(cook="不可開伙", wardrobe=""), "u", dt.date(2026, 12, 11))
    assert it2["cook"] is False
    ok2, reason2, *_ = evaluate(it2)
    assert not ok2 and "開伙" in reason2


def test_housefun_structured():
    from rentbot.parse import parse_detail
    html = """<html><head><title>近捷運兩房 | 好房快租</title></head><body><section class="main-content">
    租　　金： 26,000 元 / 月 押　　金： 實際押金依租金的兩個月為上限 樓　　層： 3 / 7 樓
    建物格局： 2房(室)1廳1衛 型　　態： 電梯大樓 可遷入日： 隨時
    <table><tr><td>開　　伙</td><td>可</td></tr>
    <tr><td>設備</td><td><span class="tableData has">冰箱</span><span class="tableData has">洗衣機</span>
    <span class="tableData has">冷氣</span><span class="tableData has">雙人床</span><span class="tableData has">衣櫃</span></td></tr>
    <tr><td>生活機能</td><td><span class="tableData nohas">夜市</span><span class="tableData has">公園綠地</span></td></tr>
    <tr><td>附近交通</td><td>近捷運站：（六張犁），步行約5分鐘</td></tr></table>
    生活機能 便利商店 | 超市 | 夜市
    聯絡人身分： 仲介(收費)
    <img src="https://pic.hfcdn.com/res/DrawImage/ShowPic/400/300/HFRENT05/123/1?t=1"><img src="https://pic.hfcdn.com/res/DrawImage/ShowPic/600/0/HFRENT05/123/1?t=1">
    </section></body></html>"""
    L = parse_detail(html, "https://rent.housefun.com.tw/rent/house/123/")
    assert L["rent"] == 26000 and L["deposit_months"] == 2 and L["rooms"] == 2
    assert L["floor"] == 3 and L["elevator"] is True and L["furnished"] is True and L["cook"] is True
    assert ("六張犁", 5) in L["stations"]
    assert "夜市" not in L["reject_text"]
    assert L["role"] == "仲介" and L["agent_fee"] == "要收服務費"
    assert L["photos"] == ["https://pic.hfcdn.com/res/DrawImage/ShowPic/600/0/HFRENT05/123/1?t=1"]


def test_far_night_market_not_rejected():
    from rentbot.parse import reject_scope
    assert "夜市" not in reject_scope("✅騎車7分鐘到樂華夜市 ✅廚房可炊")
    assert "夜市" in reject_scope("樓下就是夜市")


def test_office_ceiling_flag():
    from rentbot.parse import parse_detail
    L = parse_detail("<html><body><main>2房1廳 租金 25,000元/月 全室輕鋼架天花板</main></body></html>", "https://x/1")
    assert L["office_ceiling"] == ["輕鋼架"]


def test_ddroom_api_ids():
    import json
    import config
    from rentbot.sites import extract_ids, precheck
    raw = json.dumps({"data": {"search": {"items": [
        {"object_id": "ceesartwpxzw2ucd", "type_space": "whole", "type_space_name": "整層", "rent": 28800,
         "role": "broker", "title": "松山捷運站/兩房",
         "address": {"city": "臺北市", "area": "信義區", "complete": "臺北市信義區永吉路"},
         "pattern": {"bedroom": 2, "living_room": 1}},
        {"object_id": "zzzzzzzzzzzzzzzz", "rent": 20000, "address": {"city": "新北市", "area": "淡水區"}},
        {"object_id": "yyyyyyyyyyyyyyyy", "type_space": "whole", "rent": 20000, "title": "",
         "address": {"city": "臺北市", "area": "大安區"}, "pattern": {"bedroom": 1, "living_room": 1}}]},
        "recommend": [{"object_id": "iqckxt5aaqbykyec"}]}})
    ids = extract_ids(raw, config.SITES["ddroom"])
    assert [i for i, _ in ids] == ["ceesartwpxzw2ucd", "yyyyyyyyyyyyyyyy"]
    assert "刊登身分:仲介" in ids[0][1]
    args = (config.MAX_TOTAL_RENT, config.MIN_ROOMS, config.ALLOWED_MRT | config.ALLOWED_TRA, config.MAX_WALK_MIN)
    assert precheck(ids[0][1], *args) is None
    assert precheck(ids[1][1], *args) == "列表1房1廳"             # 1房要2廳
    assert precheck(ids[1][1].replace("1廳", "2廳"), *args) is None


def test_ptt_template():
    from rentbot.parse import parse_detail
    html = """<html><head><meta property="og:title" content="[無/台北/大安] 2房1廳"></head><body>
    <div id="main-content">房屋類型: 公寓
租屋樓層: 3樓
每月租金: 25000元
租屋押金: 兩個月
格    局: 2房1廳1衛
提供設備: 床組/衣櫥/冰箱/冷氣/洗衣機
租屋狀況: 房東自租
捷運大安站2號出口步行5分鐘
<div class="push">推 很近夜市</div></div></body></html>"""
    L = parse_detail(html, "https://www.ptt.cc/bbs/Rent_apart/M.1.A.ABC.html")
    assert (L["floor"], L["rooms"], L["deposit_months"], L["role"]) == (3, 2, 2, "屋主")
    assert L["stations"] == [("大安", 5)]
    assert "夜市" not in L["text"]
