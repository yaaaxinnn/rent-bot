# -*- coding: utf-8 -*-
"""記住看過的物件，避免重複通知。存在 data/seen.json，由 GitHub Actions 自動 commit 回 repo。"""
import datetime as dt
import json
import os

PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "seen.json")
KEEP_DAYS = 90


def load():
    try:
        with open(PATH, encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        data = {}
    data.setdefault("seen", {})
    data.setdefault("alerts", {})
    data.setdefault("sent", {})      # 推過的物件，重新抓也不會再推
    data.setdefault("pending", [])   # 夜間找到、等早上8點彙整的物件
    return data


def save(data, now):
    cutoff = (now - dt.timedelta(days=KEEP_DAYS)).isoformat()
    data["seen"] = {k: v for k, v in data["seen"].items() if v.get("t", "") >= cutoff}
    data["sent"] = {k: v for k, v in data["sent"].items() if v.get("t", "") >= cutoff}
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)


def key(site, item_id):
    return f"{site}:{item_id}"


def signature(listing, station):
    """同一間房子在不同網站、或重新刊登換了編號時，用租金、房數、樓層、坪數、車站認出來。"""
    ping = listing.get("ping")
    if not (ping and listing.get("floor") and listing.get("total_rent")):
        return ""  # 資料不夠，不拿來比對，免得認錯
    return "|".join(str(x) for x in (listing.get("total_rent"), listing.get("rooms"), listing.get("floor"),
                                     listing.get("total_floors"), round(ping) if ping else None,
                                     station.get("station")))
