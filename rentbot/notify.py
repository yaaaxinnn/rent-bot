# -*- coding: utf-8 -*-
"""Telegram 推播。金鑰從環境變數讀（GitHub Secrets 帶進來），程式碼裡不放。"""
import html
import json
import os
import time

import re

import requests

API = "https://api.telegram.org/bot{token}/{method}"


class Telegram:
    def __init__(self, dry_run=False):
        self.token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
        self.chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
        self.dry_run = dry_run or not (self.token and self.chat_id)

    def _call(self, method, **data):
        if self.dry_run:
            print(f"[DRY RUN] {method}: {data.get('text') or data.get('caption')}\n")
            return True
        for attempt in range(3):
            try:
                r = requests.post(API.format(token=self.token, method=method),
                                  data={"chat_id": self.chat_id, **data}, timeout=30)
            except requests.RequestException as e:  # 網路斷線：等一下再試，不要整次當掉
                print(f"Telegram {method} 連線失敗（{type(e).__name__}），第{attempt + 1}次")
                time.sleep(5)
                continue
            if r.status_code == 429:
                time.sleep(int(r.json().get("parameters", {}).get("retry_after", 5)) + 1)
                continue
            if not r.ok:
                print(f"Telegram {method} 失敗：{r.status_code} {r.text[:200]}")
            return r.ok
        return False

    def text(self, msg):
        return self._call("sendMessage", text=msg, parse_mode="HTML", disable_web_page_preview="true")

    def listing(self, caption, photos=None):
        """照片2張以上用相簿（最多10張，說明放第一張），1張用單張，沒有就純文字。"""
        if isinstance(photos, str):
            photos = [photos]
        photos = [p for p in (photos or []) if p and p.startswith("http")][:10]
        if len(photos) >= 2:
            media = [{"type": "photo", "media": u} for u in photos]
            media[0].update(caption=caption[:1024], parse_mode="HTML")
            if self.dry_run:
                print(f"[DRY RUN] sendMediaGroup {len(photos)}張: {caption}\n")
                return True
            if self._call("sendMediaGroup", media=json.dumps(media, ensure_ascii=False)):
                return True
        if photos:
            if self._call("sendPhoto", photo=photos[0], caption=caption[:1024], parse_mode="HTML"):
                return True
        return self.text(caption)


def esc(s):
    return html.escape(str(s or ""), quote=False)


_TODO_SHORT = {"開伙/流理台/抽油煙機": "廚房設備", "走到站幾分鐘": "走路時間", "有無電梯": "電梯"}


def _short_todo(t):
    if t.startswith("起租日"):
        return "起租日"
    return _TODO_SHORT.get(t, t)


def _clean_title(t):
    return re.sub(r"\s*[-|｜]\s*(591租屋網|信義房屋|樂屋網|好房網|好房快租|租租通).*$", "", t or "").strip()


def contact_line(L):
    role, fee = L.get("role"), L.get("agent_fee")
    if role == "屋主":
        return "屋主直租，不用仲介費"
    if role == "代管業者":
        return f"包租代管業者，{fee}" if fee else "包租代管業者，服務費待確認"
    if role in ("仲介", "代理人"):
        return f"{role}，{fee}" if fee else f"{role}，服務費待確認"
    return fee or "屋主或仲介待確認"


def format_listing(rank, site_name, item):
    L, st = item["listing"], item["station"]
    total = L["total_rent"]
    walk = f"走{st['walk']}分" if st["walk"] is not None else "走路時間待確認"
    if L["mgmt_included"]:
        money = "含管理費"
    elif L["mgmt_fee"] == 0:
        money = "免管理費"
    elif L["mgmt_fee"]:
        money = f"租金{L['rent']:,}＋管理費{L['mgmt_fee']:,}"
    else:
        money = "管理費待確認"
    money += f"｜押金{L['deposit_months']}個月" if L["deposit_months"] else "｜押金待確認"
    spec = []
    if L["rooms"]:
        spec.append(f"{L['rooms']}房{L['living_rooms'] or 0}廳{L['baths'] or '?'}衛")
    if L["ping"]:
        spec.append(f"{L['ping']:g}坪")
    if L["floor"]:
        fl = f"{L['floor']}F/{L['total_floors']}F"
        if L["building_type"]:
            fl += f" {L['building_type']}"
        spec.append(fl)
    commute = "｜".join(f"{who}{m}分" for who, m in st["commutes"].items())
    perks = []  # 你的加分項目，用粗體
    if L["balcony"] == "big":
        perks.append("大陽台" + (f"{L['balcony_ping']:g}坪" if L["balcony_ping"] else ""))
    elif L["balcony"] == "yes":
        perks.append("陽台")
    if L.get("living_rooms"):
        perks.append("客廳")
    for key, word in (("elevator", "電梯"), ("subsidy", "可租補"), ("ac", "冷氣"),
                      ("manager", "管理員"), ("park", "近公園")):
        if L.get(key):
            perks.append(word)
    has = ["家具家電"] if L.get("furnished") else []
    if L.get("cook"):
        has.append("可開伙")
    todo = []
    for t in item["todo"]:
        t = _short_todo(t)
        if t not in todo:
            todo.append(t)
    lines = [
        f"<b>#{rank}｜{total:,}元/月｜{esc(st['station'])}站 {walk}</b>",
        "🏠 " + esc(_clean_title(L["title"])[:50]),
        "",
        "📐 " + (esc("｜".join(spec)) or "格局待確認"),
        "💰 " + esc(money),
        "🤝 " + esc(contact_line(L)),
        "🚇 通勤 " + esc(commute),
    ]
    if perks:
        lines.append("⭐ 加分：" + "・".join(f"<b>{esc(p)}</b>" for p in perks))
    if has:
        lines.append("🛋 " + "・".join(has))
    if L.get("office_ceiling"):
        lines.append("⚠️ 天花板：物件寫了「" + esc("、".join(L["office_ceiling"])) + "」，可能是辦公室那種格子天花板")
    if todo:
        lines.append("❓ 待確認：" + "・".join(esc(t) for t in todo[:4]))
    lines += ["", f'🔗 <a href="{esc(L["url"])}">到{esc(site_name)}看物件</a>']
    return "\n".join(lines)
