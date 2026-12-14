# -*- coding: utf-8 -*-
"""從搜尋結果頁找出物件編號，順便看列表卡片上的租金和房數，先刷掉明顯不符的。"""
import re

from bs4 import BeautifulSoup

import config
from .parse import in_district as _in_district, parse_layout, parse_rent
from .stations import find_station_mentions, normalize


_DD_ROLE = {"individual": "屋主", "broker": "仲介", "agent": "仲介", "escrow": "代管業者"}


def _ddroom_ids(raw, site):
    """租租通的搜尋 API：只看 search.items（recommend 是別縣市的推薦），把欄位組成卡片文字給 precheck。"""
    import json
    items = (json.loads(raw).get("data") or {}).get("search", {}).get("items") or []
    skip = set(site.get("skip_areas", ()))
    out = []
    for it in items:
        ad, pt = it.get("address") or {}, it.get("pattern") or {}
        if ad.get("city") not in ("臺北市", "新北市") or ad.get("area") in skip:
            continue
        space = it.get("type_space_name") or ("整層" if it.get("type_space") == "whole" else "")
        card = (f"{ad.get('complete', '')} {space} {pt.get('bedroom', '')}房{pt.get('living_room', '')}廳 "
                f"{it.get('rent', '')}元/月 刊登身分:{_DD_ROLE.get(it.get('role'), '')} {it.get('title', '')}")
        out.append((it["object_id"], card))
    return out


def extract_ids(html, site):
    """回傳 [(物件編號, 卡片文字或空字串)]，照頁面順序、不重複。"""
    if site.get("api") == "ddroom":
        return _ddroom_ids(html, site)
    rx = re.compile(site["detail_regex"])
    ids, seen = [], set()
    soup = BeautifulSoup(html, "lxml")
    for a in soup.find_all("a", href=True):
        m = rx.search(a["href"])
        if not m or m.group(1) in seen:
            continue
        seen.add(m.group(1))
        ids.append((m.group(1), a.get_text(" ", strip=True) if site.get("card_from_link") else _card_text(a, rx)))
    # 連結藏在 JSON 或 script 裡的情況
    for m in rx.finditer(html):
        if m.group(1) not in seen:
            seen.add(m.group(1))
            ids.append((m.group(1), ""))
    if not ids and site.get("fallback_id_regex"):
        for m in re.finditer(site["fallback_id_regex"], html):
            if m.group(1) not in seen:
                seen.add(m.group(1))
                ids.append((m.group(1), ""))
    return ids


def _card_text(a, rx):
    """往上找最近一個有租金的區塊當卡片；區塊裡如果有好幾個物件就放棄（避免張冠李戴）。"""
    node = a
    for _ in range(6):
        if node.parent is None:
            break
        node = node.parent
        t = normalize(node.get_text(" ", strip=True))
        if parse_rent(t):
            ids = {m.group(1) for x in node.find_all("a", href=True) for m in [rx.search(x["href"])] if m}
            return t[:600] if len(ids) <= 1 else ""
    return ""


def precheck(card_text, max_rent, min_rooms, allowed=None, max_walk=None):
    """列表卡片就看得出不符合的，回傳原因；看不出來回傳 None（要點進詳情頁）。"""
    if not card_text:
        return None
    rent = parse_rent(card_text)
    if rent and rent > max_rent:
        return f"列表租金{rent}"
    if re.search(r"獨立套房|分租套房|雅房|大套房", card_text):
        return "套房/雅房"
    if re.search(r"店面|店辦|商辦|辦公室|廠房|車位出租|整棟", card_text):
        return "店面/辦公"
    for d in getattr(config, "EXCLUDE_DISTRICTS", []):
        if _in_district(card_text, d):
            return f"列表{d}"
    rooms, living, _ = parse_layout(card_text)
    if rooms is not None and rooms < min_rooms:
        return f"列表{rooms}房"
    if rooms == 1 and living is not None and living < config.ONE_ROOM_MIN_LIVING:
        return f"列表1房{living}廳"
    if rooms == 1 and rent and rent > getattr(config, "ONE_ROOM_MAX_TOTAL_RENT", max_rent):
        return f"列表1房租金{rent}"
    if allowed:
        mentions = find_station_mentions(card_text)
        if mentions and not any(st in allowed and (w is None or w <= max_walk) for st, w in mentions):
            return "列表上的站不符合或太遠"
    return None
