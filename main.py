# -*- coding: utf-8 -*-
"""租屋爬蟲主程式。

用法：
  python main.py            # 正常執行（GitHub Actions 一天跑4次）
  python main.py --report   # 另外推一則「各網站讀到幾筆」的檢查報告
  python main.py --dry-run  # 不推 Telegram，只印在畫面上
"""
import argparse
import re
import datetime as dt
import sys
import time
import traceback
from zoneinfo import ZoneInfo

import config
from rentbot import state
from rentbot.fetch import Blocked, Fetcher
from rentbot.filters import evaluate
from rentbot.notify import Telegram, esc, format_listing
from rentbot.parse import parse_detail
from rentbot.sites import extract_ids, precheck

TPE = ZoneInfo("Asia/Taipei")


def run_site(key, site, fetcher, data, now, stats):
    st = stats[key] = {"name": site["name"], "list_ok": 0, "ids": 0, "new": 0, "checked": 0,
                       "passed": 0, "blocked": None, "left": 0}
    candidates = []
    for url in site["list_urls"]:
        try:
            if site.get("browser"):
                html = fetcher.get_rendered(url, site.get("clicks", ()))
            else:
                html = fetcher.get(url)
        except Blocked as e:
            st["blocked"] = f"搜尋頁{e}"
            break
        except Exception as e:  # noqa: BLE001
            st["blocked"] = f"搜尋頁錯誤（{type(e).__name__}）"
            continue
        if html is None:
            continue
        st["list_ok"] += 1
        try:
            candidates += extract_ids(html, site)
        except Exception as e:  # noqa: BLE001
            print(f"  搜尋頁解析失敗（{type(e).__name__}），略過這頁")
    st["ids"] = len(candidates)

    found = []
    done = set()
    for item_id, card in candidates:
        k = state.key(key, item_id)
        if k in data["seen"] or k in done:
            continue
        done.add(k)
        st["new"] += 1
        reason = None
        if site.get("card_require") and not re.search(site["card_require"], card or ""):
            reason = "不是雙北出租文"
        reason = reason or precheck(card, config.MAX_TOTAL_RENT, config.MIN_ROOMS,
                          config.ALLOWED_MRT | config.ALLOWED_TRA, config.MAX_WALK_MIN)
        if reason:
            data["seen"][k] = {"t": now.isoformat(), "r": reason}
            continue
        if st["checked"] >= config.MAX_DETAILS_PER_SITE_PER_RUN:
            st["left"] += 1      # 下次再看
            continue
        url = site["detail_url"].format(id=item_id)
        try:
            html = fetcher.get(url, referer=site["list_urls"][0])
        except Blocked as e:
            st["blocked"] = f"詳情頁{e}"
            break
        except Exception as e:  # noqa: BLE001
            print(f"{url} 失敗：{e}")
            continue
        st["checked"] += 1
        if html is None:
            data["seen"][k] = {"t": now.isoformat(), "r": "下架"}
            continue
        try:
            listing = parse_detail(html, url, today=now.date())
            mr = re.search(r"刊登身分:(\S+)", card or "")
            if not listing.get("role") and mr:
                listing["role"] = mr.group(1)
            if not listing.get("role") and site.get("default_role"):
                listing["role"] = site["default_role"]
            ok, reason, todo, score, station = evaluate(listing)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            continue
        if ok:
            sig = state.signature(listing, station)
            dup = k if k in data["sent"] else next((x for x, v in data["sent"].items() if sig and v.get("sig") == sig), None)
            if dup:
                ok, reason = False, f"推過了（{dup}）"
        data["seen"][k] = {"t": now.isoformat(), "r": "通過" if ok else reason}
        print(f"[{site['name']}] {item_id} {'✔' if ok else '✘ ' + reason}")
        if ok:
            data["sent"][k] = {"t": now.isoformat(), "sig": sig}
            st["passed"] += 1
            item = {"listing": listing, "station": station, "todo": todo}
            found.append({"score": score, "photos": listing["photos"], "url": url,
                          "title": listing["title"][:40], "site": site["name"],
                          "caption": format_listing("#RANK#", site["name"], item)})
    return found


def alert_once(tg, data, now, key, msg):
    today = now.date().isoformat()
    if data["alerts"].get(key) == today:
        return
    data["alerts"][key] = today
    tg.text(msg)


def send(tg, items, header):
    items.sort(key=lambda x: -x["score"])
    if not tg.text(header):
        return False
    top, rest = items[:config.MAX_TELEGRAM_ITEMS], items[config.MAX_TELEGRAM_ITEMS:]
    for i, it in enumerate(top, 1):
        tg.listing(it["caption"].replace("#RANK#", str(i)), it.get("photos") or it.get("photo"))
        time.sleep(1.5)
    if rest:
        lines = [f"其餘{len(rest)}筆（分數由高到低）："]
        lines += [f'{i}. <a href="{esc(it["url"])}">{esc(it["site"])} {esc(it["title"])}</a>'
                  for i, it in enumerate(rest, len(top) + 1)]
        tg.text("\n".join(lines))
    return True


def send_sample(tg, url, now):
    key = next((k for k, v in config.SITES.items() if v["detail_url"].split("/")[2] in url), "591")
    site = config.SITES[key]
    html = Fetcher().get(url)
    if not html:
        print("讀不到", url)
        return 1
    listing = parse_detail(html, url, today=now.date())
    if not listing.get("role") and site.get("default_role"):
        listing["role"] = site["default_role"]
    ok, reason, todo, score, station = evaluate(listing)
    if station is None:
        from rentbot.filters import best_station
        station = best_station(listing) or {"station": "?", "walk": None, "commutes": {}}
        listing.setdefault("total_rent", (listing["rent"] or 0) + (listing["mgmt_fee"] or 0))
    print("sample:", ok, reason, len(listing["photos"]), "張照片", listing["role"], listing["agent_fee"])
    tg.text("<b>排版範例</b>（不是新物件，只是給你看新的樣子）")
    tg.listing(format_listing(1, site["name"], {"listing": listing, "station": station, "todo": todo}),
               listing["photos"])
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--reset", action="store_true", help="忘掉看過的物件，全部重新檢查")
    ap.add_argument("--sample", default="", help="把這個物件網址用新排版推一則範例，不管有沒有符合條件")
    ap.add_argument("--sites", default=",".join(k for k, v in config.SITES.items() if v.get("enabled", True)))
    args = ap.parse_args()

    now = dt.datetime.now(TPE)
    tg = Telegram(dry_run=args.dry_run)
    if tg.dry_run and not args.dry_run:
        # 金鑰還沒設好就不跑，免得物件被記成「看過」卻沒通知到你
        print("還沒設定 TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID，這次不執行。")
        return 0
    if args.sample:
        return send_sample(tg, args.sample, now)
    quiet = (now.hour >= config.QUIET_START_HOUR or now.hour < config.DIGEST_HOUR) and not args.report
    if quiet:
        print(f"台北時間{now:%H:%M}，夜間照常檢查但不推，早上{config.DIGEST_HOUR}點一起彙整。")

    data = state.load()
    if args.reset:
        data["seen"], data["pending"], data["alerts"] = {}, [], {}  # 推過的（sent）保留，不會重推
    fetcher = Fetcher()
    stats, found = {}, []
    for key in args.sites.split(","):
        site = config.SITES[key]
        found += run_site(key, site, fetcher, data, now, stats)
        s = stats[key]
        print(f"{site['name']}：{s}")
        if quiet:
            continue  # 夜間不發提醒，早上那次還是被擋會再提醒
        if s["blocked"]:
            alert_once(tg, data, now, f"blocked:{key}",
                       f"{esc(site['name'])}這次沒讀到，可能被網站擋了或連不上（{esc(s['blocked'])}）。"
                       f"下次排程照常再試一次，今天不會重複提醒。連續好幾天都這樣就要換做法。")
        elif s["list_ok"] and s["ids"] == 0:
            alert_once(tg, data, now, f"empty:{key}",
                       f"{esc(site['name'])}的搜尋頁讀到0筆物件，可能網站改版或搜尋網址要換。"
                       f"換網址的方法寫在說明檔的「讀到0筆怎麼辦」。")
    fetcher.close()

    pending = data["pending"] + found
    if quiet:
        data["pending"] = pending
        pending = []
    if pending:
        digest = config.DIGEST_HOUR <= now.hour < config.DIGEST_HOUR + 2
        when = (f"昨晚{config.RUN_HOURS[-1]}點到今早{config.DIGEST_HOUR}點的" if digest
                else f"這{config.RUN_HOURS[1] - config.RUN_HOURS[0]}小時的")
        by_site = {}
        for it in pending:
            by_site[it["site"]] = by_site.get(it["site"], 0) + 1
        header = (f"<b>{when}新物件 {len(pending)} 筆</b>\n"
                  + "、".join(f"{k} {v}筆" for k, v in by_site.items()) + "\n照便宜、近站、陽台大排序")
        data["pending"] = [] if send(tg, pending, header) else pending

    if args.report:
        lines = [f"<b>檢查報告 {now:%m/%d %H:%M}</b>"]
        for s in stats.values():
            status = f"被擋：{s['blocked']}" if s["blocked"] else "正常"
            lines.append(f"{s['name']}：{status}｜搜尋頁{s['list_ok']}頁、物件{s['ids']}筆、"
                         f"新的{s['new']}筆、看了詳情{s['checked']}筆、符合{s['passed']}筆"
                         + (f"、下次再看{s['left']}筆" if s["left"] else ""))
        tg.text("\n".join(lines))

    state.save(data, now)
    return 0


if __name__ == "__main__":
    sys.exit(main())
