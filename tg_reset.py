# -*- coding: utf-8 -*-
"""清掉機器人對話裡的訊息（Telegram 只允許刪48小時內的訊息）。"""
import json
import os

import requests

API = "https://api.telegram.org/bot{token}/{method}"
token = os.environ["TELEGRAM_BOT_TOKEN"]
chat = os.environ["TELEGRAM_CHAT_ID"]


def call(method, **data):
    r = requests.post(API.format(token=token, method=method), data={"chat_id": chat, **data}, timeout=30)
    return r.ok, (r.json() if r.headers.get("content-type", "").startswith("application/json") else {})


ok, res = call("sendMessage", text="清理中…")
last = res.get("result", {}).get("message_id", 0)
print("最新訊息編號", last)
done = 0
for start in range(1, last + 1, 100):
    ids = list(range(start, min(start + 100, last + 1)))
    ok, res = call("deleteMessages", message_ids=json.dumps(ids))
    if ok:
        done += len(ids)
    else:  # 整批失敗就一則一則刪
        for i in ids:
            if call("deleteMessage", message_id=i)[0]:
                done += 1
print("已處理", done, "則")
