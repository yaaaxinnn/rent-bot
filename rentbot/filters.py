# -*- coding: utf-8 -*-
"""硬性條件篩選和排序分數。"""
import re
import datetime as dt

import config
from .parse import in_district
from .stations import commute_minutes


def _date(s):
    return dt.date.fromisoformat(s)


def best_station(listing):
    """在提到的站裡，挑走路10分鐘內、兩人通勤都過關、走路最短的站。"""
    options = []
    for st, walk in listing["stations"]:
        if st not in config.ALLOWED_MRT and st not in config.ALLOWED_TRA:
            continue
        if walk is not None and walk > config.MAX_WALK_MIN:
            continue
        commutes = {}
        ok = True
        for who, (dest, limit) in config.COMMUTE_TARGETS.items():
            c = commute_minutes(st, walk, dest)
            commutes[who] = c
            if c is None or c > limit:
                ok = False
        if ok:
            options.append((walk if walk is not None else 99, st, walk, commutes))
    if not options:
        return None
    options.sort(key=lambda o: o[0])
    _, st, walk, commutes = options[0]
    return {"station": st, "walk": walk, "commutes": commutes}


def evaluate(listing):
    """回傳 (是否通過, 不通過原因, 待確認清單, 分數, 站點資訊)。"""
    text = listing.get("reject_text", listing["text"])
    for reason, words in config.REJECT_WORDS.items():
        for w in words:
            if w in text:
                return False, f"{reason}（{w}）", [], 0, None
    for place in listing.get("nearby", []):
        for w in config.REJECT_WORDS["嫌惡設施"]:
            if w in place:
                return False, f"嫌惡設施（300公尺內有{place}）", [], 0, None
    if listing["basement"]:
        return False, "地下室", [], 0, None
    for d in getattr(config, "EXCLUDE_DISTRICTS", []):
        if in_district(listing.get("title", "") + " " + (listing.get("text") or ""), d):
            return False, f"在{d}", [], 0, None

    rent = listing["rent"]
    if rent is None:
        return False, "找不到租金", [], 0, None
    fee = listing["mgmt_fee"] or 0
    total = rent + fee
    listing["total_rent"] = total
    if total > config.MAX_TOTAL_RENT:
        return False, f"租金加管理費{total}", [], 0, None

    if listing["rooms"] is not None and listing["rooms"] < config.MIN_ROOMS:
        return False, f"{listing['rooms']}房", [], 0, None
    one_room = listing["rooms"] == 1 and getattr(config, "ONE_ROOM_NEEDS", True)
    if one_room and total > getattr(config, "ONE_ROOM_MAX_TOTAL_RENT", config.MAX_TOTAL_RENT):
        return False, f"1房租金加管理費{total}", [], 0, None
    if one_room:
        if listing["living_rooms"] is not None and listing["living_rooms"] < config.ONE_ROOM_MIN_LIVING:
            return False, f"1房{listing['living_rooms']}廳", [], 0, None
        if listing.get("kitchen") is False:
            return False, "1房沒廚房", [], 0, None
        if listing.get("balcony_none"):
            return False, "1房沒陽台", [], 0, None
    if listing["deposit_months"] and listing["deposit_months"] > config.MAX_DEPOSIT_MONTHS:
        return False, f"押金{listing['deposit_months']}個月", [], 0, None
    if listing["furnished"] is False:
        return False, "沒附家具家電", [], 0, None
    if listing["cook"] is False:
        return False, "不可開伙", [], 0, None
    if listing["elevator"] is False and listing["floor"] and listing["floor"] > config.MAX_WALKUP_FLOOR:
        return False, f"沒電梯{listing['floor']}樓", [], 0, None
    if listing["move_in"] and listing["move_in"] > _date(config.MOVE_IN_LATEST):
        return False, f"可遷入日{listing['move_in']}太晚", [], 0, None

    st = best_station(listing)
    if st is None:
        return False, "附近沒有符合的捷運/火車站，或通勤超過45分鐘", [], 0, None

    todo = []
    if listing["rooms"] is None:
        todo.append("房數")
    if one_room:
        if listing["living_rooms"] is None:
            todo.append("廳數（要2廳）")
        if not listing["balcony"]:
            todo.append("陽台")
    if listing["mgmt_fee"] is None and not listing["mgmt_included"]:
        todo.append("管理費")
    if listing["deposit_months"] is None:
        todo.append("押金")
    if listing["furnished"] is None:
        todo.append("家具家電")
    if listing["cook"] is None or listing["range_hood"] is None or listing["counter"] is None:
        todo.append("開伙/流理台/抽油煙機")
    if listing["elevator"] is None and (listing["floor"] or 0) > config.MAX_WALKUP_FLOOR:
        todo.append("有無電梯")
    if listing["floor"] is None:
        todo.append("樓層")
    if st["walk"] is None:
        todo.append("走到站幾分鐘")
    if not listing["daylight_good"]:
        todo.append("採光")
    own = re.sub(r"社宅包租代管(?:節稅試算|專區)|社會住宅包租代管專區", "", listing.get("text") or "")  # 租租通選單的字
    if re.search(r"社會住宅|社宅|包租代管", own):
        todo.append("社宅包租代管，要符合承租資格（所得、名下無房）")
    if listing["move_in"] and listing["move_in"] < _date(config.MOVE_IN_EARLIEST):
        todo.append(f"起租日（房東寫{listing['move_in_raw']}可入住）")

    s = config.SCORE
    score = (config.MAX_TOTAL_RENT - total) / 1000 * s["rent_per_1000_saved"]
    if st["walk"] is not None:
        score += (config.MAX_WALK_MIN - st["walk"]) * s["walk_per_min_saved"]
    if listing["balcony"] == "big":
        score += s["balcony_big"]
    elif listing["balcony"] == "yes":
        score += s["balcony"]
    if listing["living_rooms"]:
        score += s["living_room"]
    if listing["elevator"]:
        score += s["elevator"]
    if listing["subsidy"]:
        score += s["subsidy"]
    if listing["ac"]:
        score += s["ac"]
    if listing["manager"]:
        score += s["manager"]
    if listing["park"]:
        score += s["park"]
    if st["station"] in config.BLUE_LINE:
        score += s["blue_line"]
    return True, "", todo, round(score, 1), st
