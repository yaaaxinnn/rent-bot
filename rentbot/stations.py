# -*- coding: utf-8 -*-
"""站名辨識和通勤時間估算（捷運每站約2分鐘、台鐵每站約4分鐘、轉乘5分鐘）。"""
import heapq
import re

LINES = {
    "板南線": ("mrt", ["頂埔", "永寧", "土城", "海山", "亞東醫院", "府中", "板橋", "新埔", "江子翠",
                     "龍山寺", "西門", "台北車站", "善導寺", "忠孝新生", "忠孝復興", "忠孝敦化",
                     "國父紀念館", "市政府", "永春", "後山埤", "昆陽", "南港", "南港展覽館"]),
    "淡水信義線": ("mrt", ["廣慈/奉天宮", "象山", "台北101/世貿", "信義安和", "大安", "大安森林公園",
                       "東門", "中正紀念堂", "台大醫院", "台北車站", "中山", "雙連", "民權西路", "圓山",
                       "劍潭", "士林", "芝山", "明德", "石牌", "唭哩岸", "奇岩", "北投", "復興崗",
                       "忠義", "關渡", "竹圍", "紅樹林", "淡水"]),
    "松山新店線": ("mrt", ["新店", "新店區公所", "七張", "大坪林", "景美", "萬隆", "公館", "台電大樓",
                       "古亭", "中正紀念堂", "小南門", "西門", "北門", "中山", "松江南京", "南京復興",
                       "台北小巨蛋", "南京三民", "松山"]),
    "中和新蘆線": ("mrt", ["南勢角", "景安", "永安市場", "頂溪", "古亭", "東門", "忠孝新生", "松江南京",
                       "行天宮", "中山國小", "民權西路", "大橋頭", "台北橋", "菜寮", "三重", "先嗇宮",
                       "頭前庄", "新莊", "輔大", "丹鳳", "迴龍"]),
    "中和新蘆線蘆洲": ("mrt", ["大橋頭", "三重國小", "三和國中", "徐匯中學", "三民高中", "蘆洲"]),
    "文湖線": ("mrt", ["動物園", "木柵", "萬芳社區", "萬芳醫院", "辛亥", "麟光", "六張犁", "科技大樓",
                     "大安", "忠孝復興", "南京復興", "中山國中", "松山機場", "大直", "劍南路", "西湖",
                     "港墘", "文德", "內湖", "大湖公園", "葫洲", "東湖", "南港軟體園區", "南港展覽館"]),
    "台鐵": ("tra", ["山佳", "樹林", "浮洲", "板橋", "萬華", "台北車站", "松山", "南港", "汐科",
                   "汐止", "五堵", "百福", "七堵"]),
}
HOP_MIN = {"mrt": 2, "tra": 4}
TRANSFER_MIN = 5
WAIT_MIN = 4
EXIT_MIN = 3

ALL_STATIONS = sorted({s for _, (_, ss) in LINES.items() for s in ss})

# 文字裡可能的寫法 → 標準站名
ALIASES = {
    "台北101": "台北101/世貿", "世貿": "台北101/世貿", "101/世貿": "台北101/世貿",
    "廣慈": "廣慈/奉天宮", "奉天宮": "廣慈/奉天宮", "廣慈奉天宮": "廣慈/奉天宮",
    "小巨蛋": "台北小巨蛋", "北車": "台北車站", "台北": "台北車站", "台北火車": "台北車站",
    "南港火車": "南港", "板橋火車": "板橋", "松山火車": "松山", "樹林火車": "樹林",
    "汐止火車": "汐止", "萬華火車": "萬華", "南港展覽": "南港展覽館",
}


def normalize(text):
    return (text or "").replace("臺", "台").replace("　", " ")


def _keys():
    keys = {}
    for s in ALL_STATIONS:
        keys[s] = s
        if s.endswith("站"):
            keys[s[:-1]] = s   # 「台北車站」文字會被拆成「台北車」+「站」
    keys.update(ALIASES)
    return sorted(keys.items(), key=lambda kv: -len(kv[0]))


_KEYS = _keys()


def match_station(fragment):
    """fragment 是「站」字前面的一段字，取最長的站名結尾。"""
    fragment = normalize(fragment).strip()
    for k, std in _KEYS:
        if fragment.endswith(k):
            return std
    return None


_DIST_RE = re.compile(
    r"([一-鿿0-9/\-－]{1,14}?)(?:捷運站|火車站|車站|站)[\s:：]*(?:\d{1,2}\s*號)?(?:出口)?\s*(?:約|步行|距離|距)?\s*"
    r"(\d{2,4})\s*(?:公尺|米|m(?![a-z]))", re.I)
_WALK_RE = re.compile(
    r"([一-鿿0-9/\-－]{1,14}?)(?:捷運站|火車站|車站|站)[\s:：,，]*(?:\d{1,2}\s*號)?(?:出口)?[\s,，]*(?:約)?\s*(?:步行|走路)\s*(?:約)?\s*(\d{1,2})\s*分")
_WALK_RE2 = re.compile(
    r"(?:步行|走路)\s*(?:到|至)?\s*([一-鿿0-9/\-－]{1,14}?)(?:捷運站|火車站|車站|站|捷運)\s*(?:約|只要|僅)?\s*(\d{1,2})\s*分")
_WALK_RE3 = re.compile(  # 好房網：「近捷運站：（大安），步行約6分鐘」
    r"近(?:捷運|火車|台鐵)?站[\s:：]*[（(]([^）)]{1,10})[）)][\s,，]*(?:步行|走路)\s*約?\s*(\d{1,2})\s*分")
_NAME_RE = re.compile(r"([一-鿿0-9/]{1,10}?)(?:捷運站|火車站|車站|站|捷運(?!站))")


_HF_NEAR = re.compile(r"近(捷運|火車|高鐵|公車)站[\s:：]*[（(]([^）)]{1,40})[）)]([\s,，]*(?:步行|走路)\s*約?\s*\d{1,2}\s*分)?")


def _hf_transit(m):
    """好房網「附近交通」：沒寫走幾分鐘的火車站、高鐵站常常很遠，不算；捷運站拆成一個一個站名。"""
    kind, names, walk = m.group(1), m.group(2), m.group(3)
    if walk:
        return m.group(0)
    if kind == "捷運":
        out = []
        for n in re.split(r"[\s、,，/]+", names):
            if n and not match_station(n):  # 「萬芳」這種簡稱，找開頭相同的站名
                n = next((std for k, std in _KEYS if k.startswith(n)), n)
            if n:
                out.append(n + "站")
        return " " + " ".join(out) + " "
    return " "


def find_station_mentions(text):
    """回傳 [(站名, 走路分鐘或None)]。"""
    text = _HF_NEAR.sub(_hf_transit, normalize(text))
    found = {}
    for m in _DIST_RE.finditer(text):
        st = match_station(m.group(1))
        if st:
            mins = max(1, -(-int(m.group(2)) // 80))
            found[st] = min(found.get(st) or 999, mins)
    for m in _WALK_RE.finditer(text):
        st = match_station(m.group(1))
        if st:
            found[st] = min(found.get(st) or 999, int(m.group(2)))
    for m in _WALK_RE3.finditer(text):
        st = match_station(m.group(1))
        if st:
            found[st] = min(found.get(st) or 999, int(m.group(2)))
    for m in _WALK_RE2.finditer(text):
        st = match_station(m.group(1))
        if st:
            found[st] = min(found.get(st) or 999, int(m.group(2)))
    for m in _NAME_RE.finditer(text):
        st = match_station(m.group(1))
        if st and st not in found:
            found[st] = None
    return list(found.items())


def _build_graph():
    g = {}
    for line, (kind, ss) in LINES.items():
        for a, b in zip(ss, ss[1:]):
            for x, y in ((a, b), (b, a)):
                g.setdefault((x, line), []).append(((y, line), HOP_MIN[kind]))
    by_station = {}
    for node in g:
        by_station.setdefault(node[0], []).append(node)
    for nodes in by_station.values():
        for x in nodes:
            for y in nodes:
                if x != y:
                    g[x].append((y, TRANSFER_MIN))
    return g, by_station


_G, _BY_STATION = _build_graph()


def ride_minutes(src, dst):
    if src == dst:
        return 0
    if src not in _BY_STATION or dst not in _BY_STATION:
        return None
    dist = {n: 0 for n in _BY_STATION[src]}
    pq = [(0, n) for n in _BY_STATION[src]]
    targets = set(_BY_STATION[dst])
    while pq:
        d, n = heapq.heappop(pq)
        if n in targets:
            return d
        if d > dist.get(n, 1e9):
            continue
        for nxt, w in _G.get(n, []):
            nd = d + w
            if nd < dist.get(nxt, 1e9):
                dist[nxt] = nd
                heapq.heappush(pq, (nd, nxt))
    return None


def commute_minutes(station, walk_min, dest):
    ride = ride_minutes(station, dest)
    if ride is None:
        return None
    walk = walk_min if walk_min is not None else 10
    if ride == 0:
        return walk + EXIT_MIN
    return walk + WAIT_MIN + ride + EXIT_MIN


def line_names(station):
    return [line.replace("蘆洲", "") for line, (_, ss) in LINES.items() if station in ss]
