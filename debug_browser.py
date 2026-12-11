# -*- coding: utf-8 -*-
"""除錯用：用無頭瀏覽器打開頁面，印出載入後的物件連結。"""
import os
import re
import sys

import requests

from playwright.sync_api import sync_playwright

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(user_agent=UA, locale="zh-TW")
    reqs = []
    pg.on("request", lambda rq: reqs.append(rq.method + " " + rq.url) if rq.resource_type in ("xhr", "fetch") else None)
    os.makedirs("dump", exist_ok=True)
    for n, arg in enumerate(sys.argv[1:]):
        url, _, cl = arg.partition("|")
        clicks = [c for c in cl.split(",") if c]
        try:
            r = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "zh-TW,zh;q=0.9"}, timeout=25)
            open(f"dump/p{n}.html", "w").write(f"<!-- {url} {r.status_code} -->\n" + r.text)
        except Exception as e:  # noqa: BLE001
            print("plain ERR", e)
        print(f"\n===== {url}")
        try:
            resp = pg.goto(url, wait_until="load", timeout=60000)
            pg.wait_for_timeout(5000)
            for lab in clicks:
                try:
                    pg.get_by_text(lab, exact=True).first.click(timeout=8000)
                    pg.wait_for_timeout(4000)
                    print("clicked", lab, "->", pg.url)
                except Exception as e:  # noqa: BLE001
                    print("click ERR", lab, str(e)[:120])
            open(f"dump/b{n}.html", "w").write(f"<!-- {url} -->\n" + pg.content())
            for q in reqs[:25]:
                print("  xhr:", q[:220])
            reqs.clear()
            print("status", resp.status if resp else None, "final", pg.url, "title", pg.title())
            ids = sorted(set(re.findall(r"/rent/house/(\\d+)|sn=([A-Z]{2}\\d+)", pg.content())))
            print("ids", len(ids), ids[:12])
            hrefs = pg.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
            print("links", len(hrefs))
            pat = re.compile(r"house|item|detail|rent|object", re.I)
            seen = []
            for h in hrefs:
                if pat.search(h) and h not in seen:
                    seen.append(h)
            for h in seen[:12]:
                print("  href:", h[:160])
            txt = pg.inner_text("body")
            i = txt.find("元/月")
            if i < 0:
                i = txt.find("萬")
            print("  text:", re.sub(r"\s+", " ", txt[max(0, i - 400):i + 400]))
        except Exception as e:  # noqa: BLE001
            print("ERR", e)
    b.close()
