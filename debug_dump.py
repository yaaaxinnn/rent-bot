# -*- coding: utf-8 -*-
"""除錯用：印出網站頁面的關鍵字前後文，方便調整解析規則。"""
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept-Language": "zh-TW,zh;q=0.9"}
KW = ["夜市", "公尺", "捷運", "家具"]


def ctx(text, kw, n=3, w=40):
    out = []
    for m in re.finditer(re.escape(kw), text):
        out.append(text[max(0, m.start() - w):m.end() + w].replace("\n", " "))
        if len(out) >= n:
            break
    return out


def dump_detail(url):
    r = requests.get(url, headers=UA, timeout=25)
    print(f"\n===== {url} status={r.status_code} len={len(r.text)}")
    soup = BeautifulSoup(r.text, "lxml")
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    print("  facility:", [(" ".join(dl.get("class") or []), dl.get_text("", strip=True)) for dl in soup.select("div.facility dl")])
    sys.path.insert(0, ".")
    from rentbot.parse import parse_detail
    it = parse_detail(r.text, url)
    from rentbot import parse as P
    s2 = BeautifulSoup(r.text, "lxml")
    print("  fblock:", P._facility_block(s2))
    print("  desc:", P._desc_items(s2))
    print("  parsed:", {k: it[k] for k in ("rent", "rooms", "floor", "elevator", "furnished", "cook", "balcony", "stations", "nearby", "building_type", "role", "agent_fee")})
    text = soup.get_text(" ", strip=True)
    for kw in KW:
        for c in ctx(text, kw):
            print(f"[{kw}] …{c}…")
    for kw in ("開伙", "夜市", "冰箱"):
        for el in soup.find_all(string=re.compile(kw))[:4]:
            chain = []
            node = el.parent
            for _ in range(4):
                if node is None:
                    break
                chain.append(f"{node.name}.{'.'.join(node.get('class', []) or [])}")
                node = node.parent
            print(f"<{kw}> {' < '.join(chain)}")


def dump_list(url):
    r = requests.get(url, headers=UA, timeout=25)
    print(f"\n===== LIST {url} status={r.status_code} final={r.url} len={len(r.text)}")
    soup = BeautifulSoup(r.text, "lxml")
    hrefs = [a["href"] for a in soup.find_all("a", href=True)]
    print(f"links={len(hrefs)}")
    for h in [h for h in hrefs if re.search(r"rent|house|item|detail", h, re.I)][:25]:
        print("  href:", h[:150])
    for m in list(re.finditer(r"(?:houseid|house_id|ehid|objectid|hid)[\"']?\s*[:=]\s*[\"']?[\w-]+", r.text, re.I))[:10]:
        print("  json:", m.group(0)[:100])
    print("  title:", soup.title.get_text(strip=True) if soup.title else "")
    raw = r.text
    seen = set()
    for m in re.finditer(r"[\"'](/?[\w./-]*(?:api|ajax|ashx|json|search|list|rent/house|houseid)[\w./?=&%-]*)[\"']", raw, re.I):
        v = m.group(1)
        if v not in seen and len(seen) < 40:
            seen.add(v)
            print("  path:", v[:160])
    for m in list(re.finditer(r"/rent/house/[\w-]+|/house/\d{5,}|HouseID[^,]{0,40}", raw, re.I))[:10]:
        print("  idpat:", m.group(0)[:100])
    i = raw.find("元")
    print("  first元:", raw[max(0, i-300):i+100].replace("\n", " ") if i >= 0 else "none")


def dump_raw(url):
    r = requests.get(url, headers=UA, timeout=25)
    print(f"\n===== RAW {url} status={r.status_code} len={len(r.text)}")
    for m in re.finditer(r"<script[^>]+src=[\"']([^\"']+)", r.text):
        print("  script:", m.group(1)[:160])
    for m in list(re.finditer(r"[\w/]*\.ashx[^\"' ]{0,60}", r.text, re.I))[:20]:
        print("  ashx:", m.group(0))
    n = 0
    for m in re.finditer(r"(url\s*:|\$http\.\w+\(|\.ajax\(|\.post\(|\.get\()", r.text):
        print("  ctx:", r.text[max(0, m.start() - 80):m.end() + 220].replace("\n", " ")[:300])
        n += 1
        if n >= 30:
            break


def dump_grep(arg):
    url, pat = arg.split("|", 1)
    r = requests.get(url, headers=UA, timeout=25)
    print(f"\n===== GREP {url} /{pat}/ status={r.status_code} len={len(r.text)}")
    for i, m in enumerate(re.finditer(pat, r.text)):
        if i >= 8:
            break
        print("  hit:", re.sub(r"\s+", " ", r.text[max(0, m.start() - 150):m.end() + 450]))


def dump_json(url):
    import json
    r = requests.get(url, headers=UA, timeout=25)
    print(f"\n===== JSON {url} status={r.status_code} len={len(r.text)}")
    d = r.json()
    data = d.get("data", d) if isinstance(d, dict) else d
    if isinstance(data, dict):
        data.pop("ads", None)
        for k, v in data.items():
            print("  key:", k, type(v).__name__, len(v) if hasattr(v, "__len__") else v)
            if isinstance(v, list) and v and isinstance(v[0], dict):
                print("  first:", json.dumps(v[0], ensure_ascii=False)[:5000])
                for it in v[:30]:
                    print("  row:", json.dumps({k2: it.get(k2) for k2 in list(it)[:14] if not isinstance(it.get(k2), (dict, list))}, ensure_ascii=False)[:400])
            elif isinstance(v, dict):
                print("   ", json.dumps({a: b for a, b in v.items() if a != "items"}, ensure_ascii=False)[:1500])
                for it in v.get("items") or []:
                    ad = it.get("address") or {}
                    print("  item:", it.get("object_id"), it.get("type_space"), it.get("rent"), it.get("role"),
                          ad.get("city"), ad.get("area"), ad.get("road"), json.dumps(it.get("pattern"), ensure_ascii=False),
                          it.get("published_date"), it.get("title"))
    else:
        print(json.dumps(data, ensure_ascii=False)[:4000])


for arg in sys.argv[1:]:
    if arg.startswith("JSON:"):
        try:
            dump_json(arg[5:])
        except Exception as e:  # noqa: BLE001
            print("ERR", arg, e)
        continue
    if arg.startswith("GREP:"):
        try:
            dump_grep(arg[5:])
        except Exception as e:  # noqa: BLE001
            print("ERR", arg, e)
        continue
    if arg.startswith("RAW:"):
        try:
            dump_raw(arg[4:])
        except Exception as e:  # noqa: BLE001
            print("ERR", arg, e)
        continue
    try:
        (dump_list if arg.startswith("LIST:") else dump_detail)(arg.replace("LIST:", "", 1))
    except Exception as e:  # noqa: BLE001
        print("ERR", arg, e)
    time.sleep(4)
