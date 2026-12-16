# -*- coding: utf-8 -*-
"""低頻、禮貌地抓網頁。被擋（403/429/驗證頁）就停，不硬重試。"""
import random
import time

import requests

import config

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
BLOCK_HINTS = ("captcha", "recaptcha", "cf-challenge", "Just a moment", "驗證您是否為真人",
               "存取被拒", "Access Denied", "請稍後再試")



def clean_text(html):
    """網頁偶爾夾著壞掉的字元（單獨的surrogate），lxml會整個當掉，先換成問號。"""
    return html.encode("utf-8", "replace").decode("utf-8") if html else html

class Blocked(Exception):
    pass


class Fetcher:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update({
            "User-Agent": UA,
            "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.6",
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
        })
        self._last = 0.0
        self.requests = 0
        self._pw = self._browser = None

    def get_rendered(self, url, clicks=()):
        """用無頭瀏覽器打開列表頁（給要等程式載入物件的網站用），可先點篩選條件。"""
        from playwright.sync_api import sync_playwright
        if self._browser is None:
            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch()
        page = self._browser.new_page(user_agent=UA, locale="zh-TW")
        try:
            resp = page.goto(url, wait_until="load", timeout=60000)
            self.requests += 1
            if resp is not None and resp.status in (401, 403, 429, 503):
                raise Blocked(f"HTTP {resp.status}")
            page.wait_for_timeout(5000)
            for label in clicks:
                try:
                    page.get_by_text(label, exact=True).first.click(timeout=10000)
                    page.wait_for_timeout(4000)
                except Exception:
                    print(f"  篩選「{label}」點不到，略過")
            html = page.content()
        finally:
            page.close()
        self._last = time.time()
        if any(h.lower() in html[:5000].lower() for h in BLOCK_HINTS) and len(html) < 20000:
            raise Blocked("出現驗證頁")
        return clean_text(html)

    def close(self):
        if self._browser is not None:
            self._browser.close()
            self._pw.stop()
            self._browser = self._pw = None

    def get(self, url, referer=None):
        lo, hi = config.REQUEST_DELAY_SEC
        wait = self._last + random.uniform(lo, hi) - time.time()
        if wait > 0:
            time.sleep(wait)
        headers = {"Referer": referer} if referer else {}
        for attempt in range(2):   # 網路錯誤最多再試一次
            try:
                r = self.s.get(url, headers=headers, timeout=25)
                break
            except requests.RequestException as e:
                if attempt == 1:
                    raise Blocked(f"連不上（{type(e).__name__}）")
                time.sleep(10)
        self._last = time.time()
        self.requests += 1
        if r.status_code in (401, 403, 429, 503):
            raise Blocked(f"HTTP {r.status_code}")
        if r.status_code == 404:
            return None
        r.raise_for_status()
        r.encoding = r.apparent_encoding if not r.encoding or r.encoding.lower() == "iso-8859-1" else r.encoding
        head = r.text[:5000]
        if any(h.lower() in head.lower() for h in BLOCK_HINTS) and len(r.text) < 20000:
            raise Blocked("出現驗證頁")
        return clean_text(r.text)
