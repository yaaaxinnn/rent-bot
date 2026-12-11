# -*- coding: utf-8 -*-
"""找出你的 Telegram chat id，直接傳到你的 Telegram。先傳一句話給機器人再執行。"""
import os
import sys

import requests

token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
if not token:
    sys.exit("還沒設定 TELEGRAM_BOT_TOKEN。")
api = f"https://api.telegram.org/bot{token}/"
me = requests.get(api + "getMe", timeout=30).json()
if not me.get("ok"):
    sys.exit(f"金鑰不對：{me.get('description')}。請確認貼的是 BotFather 最新給的金鑰。")
bot = me["result"]
print(f"這把金鑰屬於機器人：{bot.get('first_name')}（@{bot.get('username')}）")
hook = requests.get(api + "getWebhookInfo", timeout=30).json().get("result", {})
print(f"webhook：{hook.get('url') or '無'}，待讀訊息：{hook.get('pending_update_count')}")
r = requests.get(api + "getUpdates", timeout=30).json()
print(f"讀到 {len(r.get('result', []))} 則更新")
chats = {}
for u in r.get("result", []):
    msg = u.get("message") or u.get("edited_message") or {}
    chat = msg.get("chat") or {}
    if chat.get("type") == "private":
        chats[chat["id"]] = chat.get("first_name", "")
if not chats:
    sys.exit(f"@{bot.get('username')} 還沒收到訊息。請在 Telegram 搜尋 @{bot.get('username')}，按「開始」，傳一句 hi，再執行一次。")
for chat_id in chats:
    requests.post(api + "sendMessage", data={
        "chat_id": chat_id,
        "text": f"你的 chat id 是：\n{chat_id}\n\n把這串數字貼到 GitHub 的 TELEGRAM_CHAT_ID。"}, timeout=30)
    print("找到 chat id，已傳到你的 Telegram。")
