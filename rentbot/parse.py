# -*- coding: utf-8 -*-
"""從物件詳情頁的 HTML 抓出租金、格局、樓層、設備等資訊。

各網站版面不同又常改版，所以這裡用「找關鍵字」的通用寫法，
抓不到的欄位標成 None，通知裡會寫「待確認」。
"""
import datetime as dt
import re

from bs4 import BeautifulSoup

from .stations import find_station_mentions, normalize

CN_NUM = {"一": 1, "二": 2, "兩": 2, "三": 3, "四": 4, "五": 5, "六": 6}
# 設備被標成「沒有」時常見的 class 寫法（例如灰色、刪除線）
_OFF_CLASS = re.compile(r"(?:^|[-_\s])(del|disable|disabled|gray|grey|off|none|not|no|lack|unavail)", re.I)


def _num(s):
    return int(s.replace(",", ""))


def _cn_or_int(s):
    return CN_NUM.get(s) or int(s)


def page_text(soup):
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    return normalize(soup.get_text(" ", strip=True))


def _meta(soup, prop):
    tag = soup.find("meta", attrs={"property": prop}) or soup.find("meta", attrs={"name": prop})
    return tag.get("content", "").strip() if tag else ""


def facility_present(soup, word):
    """設備詞出現在頁面上，而且不在「沒有」的灰色樣式裡 → True；完全沒出現 → None。"""
    hits = soup.find_all(string=re.compile(re.escape(word)))
    if not hits:
        return None
    for h in hits:
        off = False
        node = h.parent
        for _ in range(3):
            if node is None:
                break
            cls = " ".join(node.get("class", []) or [])
            if _OFF_CLASS.search(cls):
                off = True
                break
            node = node.parent
        if not off:
            return True
    return False


# ---------- 591 這類有固定欄位的版面 ----------
_BOILERPLATE = re.compile(r"附近有[^。]{0,150}。|生活機能(?:\s*\|?\s*(?:便利商店|超市|小吃店|停車場|公園|夜市|傳統市場|醫院|醫療機構|學校|捷運站|公車站|銀行|郵局|百貨公司|餐廳|加油站|藥局))+")
_NEARBY = re.compile(r"距\s*([^\s]{1,30}?)\s*(\d{1,5})\s*公尺")


def _desc_items(soup):
    """591「租住說明」：開伙、可遷入日等，label→value。"""
    d = {}
    for it in soup.select("div.desc-item"):
        lab, val = it.select_one(".desc-label"), it.select_one(".desc-value")
        if lab and val:
            d[lab.get_text(strip=True)] = val.get_text(" ", strip=True)
    for li in soup.find_all("li"):  # 信義：<li><span>開伙：</span><p>可</p></li>
        sp, pv = li.find("span", recursive=False), li.find("p", recursive=False)
        if sp and pv:
            lab = sp.get_text(strip=True).rstrip("：:")
            if lab and len(lab) <= 6:
                d.setdefault(lab, pv.get_text(" ", strip=True))
    return d


def _prop_items(soup):
    """591「房屋資料」：電梯 無、陽台 1陽台 這類。"""
    d = {}
    for it in soup.select("div.item"):
        val = it.select_one("span.value")
        if not val:
            continue
        v = val.get_text(" ", strip=True)
        lab = it.get_text(" ", strip=True).replace(v, "", 1).strip()
        if lab and len(lab) <= 8:
            d.setdefault(lab, v)
    return d


def _facility_block(soup):
    """591「提供設備」：每個設備一個 dl，沒有的會加 class del。回傳 {設備: 有/沒有} 或 None。"""
    dls = soup.select("div.facility dl")
    spans = soup.select("span.tableData")
    if not dls and spans:  # 好房網：每個設備一個 span，有的是 has、沒有的是 nohas
        return {normalize(sp.get_text("", strip=True)): "has" in (sp.get("class") or []) for sp in spans}
    if not dls:
        labels = soup.select("li span.label-chars")  # 信義：打勾的 checkbox 才是有
        if not labels:
            return None
        out = {}
        for lab in labels:
            li = lab.find_parent("li")
            name = normalize(lab.get_text("", strip=True))
            if name:
                out[name] = bool(li and li.find("input", attrs={"checked": True}))
        return out
    out = {}
    for dl in dls:
        name = normalize(dl.get_text("", strip=True))
        if not name:
            continue
        off = any(_OFF_CLASS.search(c) for c in (dl.get("class") or []))
        out[name] = not off
    return out


def _fac(block, word):
    hits = [v for k, v in block.items() if word in k]
    return any(hits) if hits else False


# 「騎車7分鐘到樂華夜市」這種要搭車才到的地點不算在附近
_BY_VEHICLE = re.compile(r"(?:騎車|騎機車|機車|開車|搭車|搭公車|搭捷運|車程)\s*(?:約|只要|僅)?\s*\d{1,2}(?:\s*[~～-]\s*\d{1,2})?\s*分(?:鐘)?\s*(?:到|至|可到|即達|就到)?[^，。,、\s]{0,15}")


def reject_scope(text):
    """拿來檢查嫌惡字的文字：去掉網站自動產生的「附近有…夜市」、「距 X N公尺」周邊清單，和要搭車才到的地點。"""
    text = _BY_VEHICLE.sub(" ", _BOILERPLATE.sub(" ", text))
    return _NEARBY.sub(" ", text)


def nearby_places(text):
    """周邊清單裡 300 公尺內的地點名稱。"""
    return [name for name, d in _NEARBY.findall(_BOILERPLATE.sub(" ", text)) if int(d) <= 300]


def main_soup(soup):
    """只留物件本身的區塊，避免導覽列、頁尾的站名和字眼混進來。"""
    for t in soup.select("header, footer, nav"):
        t.decompose()
    for t in soup.select("div.push, #topbar-container, div.article-metaline-right"):
        t.decompose()  # PTT：推文是別人寫的，不算物件內容
    return (soup.select_one("section.main-content") or soup.select_one("#main-content")
            or soup.find("main") or soup.body or soup)


_GENERIC_IMG = re.compile(r"og_img|logo|no-photo|/map/|icon|RentFB", re.I)


def parse_photos(soup, html, url):
    """物件照片網址，最多10張（Telegram 一組相簿的上限）。"""
    out = []

    def add(u):
        u = (u or "").strip()
        if u.startswith("//"):
            u = "https:" + u
        if u.startswith("http") and not _GENERIC_IMG.search(u) and u not in out:
            out.append(u)

    for tag in soup.find_all("script", attrs={"type": "application/ld+json"}):
        for m in re.finditer(r'"image"\s*:\s*(\[[^\]]*\]|"[^"]+")', tag.string or ""):
            for u in re.findall(r'"(https?:[^"]+)"', m.group(1)):
                add(u.replace("\\/", "/"))
    m = re.search(r"/houseno/([A-Za-z0-9]+)", url)
    if m:  # 信義：照片放在 res.sinyi.com.tw/rent/物件編號/
        for u in re.findall(r"https://res\.sinyi\.com\.tw/rent/%s/[^\"'\s]+?\.(?:jpg|jpeg|png)" % m.group(1), html):
            add(u)
    best = {}  # 好房網：同一張照片有好幾種尺寸，每張取最寬的
    for w, h, path in re.findall(r"https://pic\.hfcdn\.com/res/DrawImage/ShowPic/(\d+)/(\d+)/(HFRENT[^\"'\s<>]+)", html):
        path = path.replace("&amp;", "&")
        if path not in best or int(w) > best[path][0]:
            best[path] = (int(w), h)
    for path, (w, h) in best.items():
        add(f"https://pic.hfcdn.com/res/DrawImage/ShowPic/{w}/{h}/{path}")
    add(_meta(soup, "og:image"))
    return out[:10]


def parse_contact(text, raw):
    """回傳 (身分, 服務費說明)。身分：屋主／代理人／仲介；抓不到是 None。"""
    role = None
    fee = None
    m = re.search(r"聯絡人身分[\s:：]*(屋主|房東|代理人|仲介)\s*(?:\(([^)]{1,6})\))?", text)
    if m:  # 好房網：「聯絡人身分：仲介(收費)」
        role = {"房東": "屋主"}.get(m.group(1), m.group(1))
        if m.group(2) and "不" in m.group(2):
            fee = "不收服務費"
        elif m.group(2) and "收費" in m.group(2):
            fee = "要收服務費"
    m = re.search(r"租屋狀況[\s:：]*(房東自租|屋主自租|自租|仲介|代租|代管|二房東)", text)
    if not role and m:  # PTT 租屋版範本
        role = "屋主" if "自租" in m.group(1) else "代管業者" if "代管" in m.group(1) else "仲介" if m.group(1) in ("仲介", "代租") else None
    if role:
        pass
    elif re.search(r"屋主直租|屋主[:：]|仲介勿擾", text):
        role = "屋主"
    elif re.search(r"代理人[:：]", text):
        role = "代理人"
    elif re.search(r"(?:仲介|經紀人)[:：]|經紀人員|仲介公司|房仲", text):
        role = "仲介"
    both = text + " " + raw
    if fee:
        pass
    elif re.search(r"不收服務費|免服務費|免仲介費|無仲介費|不收仲介費", both):
        fee = "不收服務費"
    else:
        m = re.search(r"(?:服務費|仲介費)[\s:：]*(?:為|收)?\s*(半個月|[一二兩1-2]個月|[0-9.]+\s*個?月(?:租金)?|[\d,]{3,}\s*元)", both)
        if m:
            fee = "服務費" + m.group(1).replace(" ", "")
    return role, fee


def parse_rent(text):
    m = re.search(r"(\d{1,3}(?:,\d{3})+|\d{4,6})\s*(?:元)?\s*/\s*月", text)
    if not m:
        m = re.search(r"(?:租金|月租)[\s:：]*(\d{1,3}(?:,\d{3})+|\d{4,6})", text)
    return _num(m.group(1)) if m else None


def parse_management_fee(text):
    """回傳 (金額, 已含在租金內?)。"""
    if re.search(r"(含[\s:：]*管理費|管理費[\s:：]*(?:已含|含|無|免|0元|包含))", text):
        return 0, True
    m = re.search(r"管理費[\s:：]*(?:約|每月)?\s*(\d{1,3}(?:,\d{3})*|\d+)\s*元", text)
    if m:
        return _num(m.group(1)), False
    return None, False


def parse_deposit_months(text):
    m = re.search(r"押金[\s:：]*(?:為|收)?\s*([一二兩三四五六1-6])\s*個?月", text)
    if m:
        return _cn_or_int(m.group(1))
    m = re.search(r"押金[\s:：][^。]{0,12}?([一二兩三四五六1-6])\s*個?月", text)
    if m:  # 好房網：「押金：實際押金依租金的兩個月為上限」
        return _cn_or_int(m.group(1))
    m = re.search(r"押([一二兩三四五六1-6])付", text)
    return _cn_or_int(m.group(1)) if m else None


def deposit_from_amount(text, rent):
    """租租通：「押金 29,000元」寫金額，換成幾個月（四捨五入到0.5個月）。"""
    m = re.search(r"押金[\s:：]*\$?\s*([\d,]{4,})\s*元", text)
    if not m or not rent:
        return None
    months = round(_num(m.group(1)) / rent * 2) / 2
    return int(months) if months == int(months) else months


def in_district(text, district):
    """物件在不在這個行政區：地址寫「內湖區」，或PTT標題寫「[無/台北/內湖]」。"""
    short = district[:-1] if district.endswith("區") else district
    return district in (text or "") or bool(re.search(rf"[北]/{short}[\]/]", text or ""))


def parse_layout(text):
    m = re.search(r"(\d)\s*房\s*(?:\(室\))?\s*(\d)\s*廳\s*(?:(\d)\s*衛)?", text)
    if m:
        return int(m.group(1)), int(m.group(2)), int(m.group(3)) if m.group(3) else None
    m = re.search(r"([一二兩三四1-6])\s*房(?!東)", text)
    return (_cn_or_int(m.group(1)), None, None) if m else (None, None, None)


def parse_ping(text):
    m = re.search(r"(\d{1,3}(?:\.\d{1,2})?)\s*坪", text)
    return float(m.group(1)) if m else None


def parse_floor(text):
    """回傳 (所在樓層, 總樓層, 是否地下室)。"""
    m = re.search(r"(B\d|地下\d?|頂層加蓋|頂樓加蓋|頂加|\d{1,2})\s*F?\s*/\s*(\d{1,2})\s*F", text, re.I)
    if not m:
        m = re.search(r"樓層[\s:：]*(B\d|地下\d?|頂加|\d{1,2})\s*(?:樓|F)?\s*/\s*共?\s*(\d{1,2})", text, re.I)
    if not m:
        m1 = re.search(r"樓層[\s:：]*(B\d|地下\d?|\d{1,2})\s*(?:樓|F)(?!\s*/)", text, re.I)  # PTT：「租屋樓層: 8樓」沒寫總樓層
        if m1:
            f = m1.group(1).upper()
            return (None, None, True) if f.startswith(("B", "地下")) else (int(f), None, False)
        return None, None, False
    f, total = m.group(1).upper(), int(m.group(2))
    if f.startswith("B") or f.startswith("地下"):
        return None, total, True
    if f in ("頂加", "頂層加蓋", "頂樓加蓋"):
        return total + 1, total, False
    return int(f), total, False


def parse_building_type(text):
    for t in ("電梯大樓", "華廈", "公寓", "透天厝", "透天", "別墅", "大樓"):
        if t in text:
            return t
    return None


def parse_move_in(text, today=None):
    """回傳 (日期或None, 原始字串)。'隨時' 回傳 (today, '隨時')。"""
    today = today or dt.date.today()
    m = re.search(r"(?:可遷入|入住|遷入|起租)(?:日期|日|時間)?[\s:：]*(隨時|即可|立即|"
                  r"\d{4}[/\-.]\d{1,2}[/\-.]\d{1,2}|\d{1,2}[/\-.]\d{1,2}|\d{1,2}\s*月\s*\d{1,2}\s*日?|\d{1,2}\s*月(?:初|中|底)?)",
                  text)
    if not m:
        return None, None
    raw = m.group(1)
    if raw in ("隨時", "即可", "立即"):
        return today, raw
    nums = [int(x) for x in re.findall(r"\d+", raw)]
    try:
        if len(nums) == 3:
            return dt.date(nums[0], nums[1], nums[2]), raw
        month = nums[0]
        day = nums[1] if len(nums) > 1 else (25 if "底" in raw else 15 if "中" in raw else 1)
        year = today.year if month >= today.month else today.year + 1
        return dt.date(year, month, day), raw
    except ValueError:
        return None, raw


def parse_balcony(text):
    """回傳 'big' / 'yes' / None，以及陽台坪數。"""
    m = re.search(r"(?:陽台|露台)[^\d。,，]{0,6}(\d{1,2}(?:\.\d)?)\s*坪", text)
    size = float(m.group(1)) if m else None
    if size and size >= 2 or re.search(r"大陽台|大露台|露台|景觀陽台|前後陽台|超大陽台", text):
        return "big", size
    if "陽台" in text and "無陽台" not in text:
        return "yes", size
    return None, size


def parse_detail(html, url, today=None):
    html = html.replace("\u3000", "")  # 好房網的欄位名稱用全形空白對齊：「租　　金」
    soup = BeautifulSoup(html, "lxml")
    title = _meta(soup, "og:title") or (soup.title.get_text(strip=True) if soup.title else "")
    photos = parse_photos(soup, html, url)
    desc = _desc_items(soup)
    props = _prop_items(soup)
    fblock = _facility_block(soup)
    main = main_soup(soup)
    for t in main(["script", "style", "noscript"]):
        t.decompose()  # 網頁程式碼裡的字（例如租租通的篩選選項「有電梯」）不算
    for sp in main.select("div.opacity-40"):
        sp.decompose()  # 租租通：沒有的設備是淡灰色加刪除線
    for sp in main.select("span.tableData.nohas"):
        sp.decompose()  # 好房網：沒有的設備、周邊不算進文字（不然「夜市」會被當成附近有夜市）
    if fblock is not None:
        facilities = {w: _fac(fblock, w) for w in
                      ("冰箱", "洗衣機", "冷氣", "床", "衣櫃", "熱水器", "電梯", "沙發", "桌椅", "瓦斯", "陽台")}
    else:
        facilities = {w: facility_present(main, w) for w in
                      ("冰箱", "洗衣機", "冷氣", "床", "衣櫃", "熱水器", "電梯", "沙發", "桌椅", "瓦斯")}
    text = page_text(main)
    role, fee_note = parse_contact(text, html)
    rooms, living, baths = parse_layout(text)
    floor, total_floors, basement = parse_floor(text)
    fee, fee_included = parse_management_fee(text)
    mf = desc.get("管理費", "")
    mm = re.search(r"\$?\s*([\d,]+)\s*元", mf)
    if mm and fee is None and not fee_included:
        fee = _num(mm.group(1))
    if "可遷入日" in desc:
        move_in, move_in_raw = parse_move_in("可遷入日 " + desc["可遷入日"].replace("可隨時遷入", "隨時"), today)
    else:
        move_in, move_in_raw = parse_move_in(text, today)
    balcony, balcony_ping = parse_balcony(text)
    if fblock is not None and balcony == "yes" and not facilities.get("陽台"):
        balcony = None  # 591 設備清單是固定範本，「陽台」字樣不代表真的有
    if "陽台" in props:
        pv = props["陽台"]
        if re.search(r"[1-9]", pv) and balcony is None:
            balcony = "yes"
        elif re.search(r"無|0陽台", pv):
            balcony = None
    balcony_none = bool(re.search(r"無陽台|沒有陽台", text)) or bool(
        "陽台" in props and re.search(r"無|0陽台", props["陽台"]))
    if balcony:
        balcony_none = False
    if re.search(r"無廚房|沒有廚房|無廚具", text):
        kitchen = False
    elif re.search(r"廚房|流理台|廚具|中島", text):
        kitchen = True
    else:
        kitchen = None
    form = desc.get("型態", "")
    if not form:
        mform = re.search(r"型態[\s:：]+([^\s]{2,12})", text)
        form = mform.group(1) if mform else ""  # 信義：「大樓(11層含以上有電梯)」「公寓(5樓含以下無電梯)」
    btype = parse_building_type(form) or parse_building_type(text)
    elevator = None
    ev = props.get("電梯", "") or ("有" if "有電梯" in form else "無" if "無電梯" in form else "")
    if ev.startswith("無") or re.search(r"無電梯|沒有電梯|沒電梯", text):
        elevator = False
    elif ev.startswith("有") or btype in ("電梯大樓", "華廈", "大樓") or facilities.get("電梯"):
        elevator = True
    elif btype in ("公寓", "透天", "透天厝"):
        elevator = False
    appliance_hits = sum(1 for w in ("冰箱", "洗衣機", "冷氣", "床", "衣櫃") if facilities.get(w))
    if re.search(r"家具家電齊全|家電家具齊全|全配|附家具|附傢俱|家具齊全|傢俱齊全|拎包入住", text) or appliance_hits >= 4:
        furnished = True
    elif fblock is not None and appliance_hits <= 1:
        furnished = False
    else:
        furnished = None
    cook_v = desc.get("開伙", "")
    if "不" in cook_v:
        cook = False
    elif "可" in cook_v:
        cook = True
    else:
        cook = False if re.search(r"不可開伙|禁止開伙|不能開伙", text) else (True if re.search(r"可開伙|開伙", text) else None)
    return {
        "url": url,
        "title": title,
        "photo": photos[0] if photos else "",
        "photos": photos,
        "role": role,
        "agent_fee": fee_note,
        "text": text,
        "reject_text": reject_scope(text),
        "nearby": nearby_places(text),
        "rent": parse_rent(text),
        "mgmt_fee": fee,
        "mgmt_included": fee_included,
        "deposit_months": parse_deposit_months(text) or deposit_from_amount(text, parse_rent(text)),
        "rooms": rooms,
        "living_rooms": living,
        "baths": baths,
        "ping": parse_ping(text),
        "floor": floor,
        "total_floors": total_floors,
        "basement": basement,
        "building_type": btype,
        "elevator": elevator,
        "furnished": furnished,
        "cook": cook,
        "range_hood": True if "抽油煙機" in text else None,
        "counter": True if re.search(r"流理台|流理臺", text) else None,
        "balcony": balcony,
        "balcony_ping": balcony_ping,
        "balcony_none": balcony_none,
        "kitchen": kitchen,
        "move_in": move_in,
        "move_in_raw": move_in_raw,
        "subsidy": False if re.search(r"不可申請(?:租屋|租金)?補(?:貼|助)|不能申請補", text)
                   else (True if re.search(r"(?:可申請|可|能申請)\s*(?:租屋|租金)?補(?:貼|助)|租金補貼|租屋補助", text) else None),
        "ac": facilities.get("冷氣"),
        "manager": True if re.search(r"管理員|警衛|物業管理|管理室", text) else None,
        "park": True if "公園" in text else None,
        # 辦公室感的天花板：輕鋼架、礦纖板這類格子天花板
        "office_ceiling": sorted({m for m in re.findall(
            r"輕鋼架|礦纖板|礦纖天花板|明架天花板|系統天花板|方格天花板|辦公室裝潢|辦公室格局|商辦格局", text)}),
        "daylight_good": True if re.search(r"採光(?:佳|好|良好|極佳)|明亮", text) else None,
        "stations": find_station_mentions(text),
    }
