# -*- coding: utf-8 -*-
"""租屋條件設定。要改條件就改這個檔案，改完存檔、commit 即可。"""

# ---------- 硬性條件（不符合就不通知） ----------
MAX_TOTAL_RENT = 30000          # 租金＋管理費上限（元/月）
MAX_DEPOSIT_MONTHS = 2          # 押金最多幾個月
MIN_ROOMS = 1                   # 至少幾房
ONE_ROOM_NEEDS = True           # 1房的要2廳以上、有廚房、陽台（文字沒寫清楚的照推，標「待確認」）
ONE_ROOM_MIN_LIVING = 2         # 1房至少幾廳
ONE_ROOM_MAX_TOTAL_RENT = 24000 # 1房的租金＋管理費上限
EXCLUDE_DISTRICTS = ["內湖區", "汐止區"]   # 這些行政區的物件不要
MAX_WALK_MIN = 10               # 走到捷運/火車站最多幾分鐘（約80公尺/分鐘）
MAX_WALKUP_FLOOR = 4            # 沒電梯時最高樓層
MOVE_IN_LATEST = "2027-02-28"   # 可遷入日晚於這天就不要
MOVE_IN_EARLIEST = "2027-01-15" # 早於這天的照常通知，但會標「要跟房東談起租日」

# 通勤：誰到哪一站，最多幾分鐘（估算值：走路＋等車4分＋搭車＋出站3分）
COMMUTE_TARGETS = {
    "我": ("台北車站", 45),
    "室友": ("南港", 45),
}

# 文字出現這些詞就直接濾掉
REJECT_WORDS = {
    "地下室": ["地下室出租", "位於地下室", "地下一樓出租"],  # 樓層寫B1也會濾掉
    "無對外窗": ["無窗", "暗房", "無對外窗", "沒有對外窗"],
    "不可開伙": ["不可開伙", "禁止開伙", "不能開伙", "無法開伙"],
    "沒附家具": ["無家具", "無傢俱", "不附家具", "空屋出租", "家具自備", "傢俱自備"],
    "嫌惡設施": ["殯儀館", "墓園", "公墓", "靈骨塔", "納骨塔", "工廠", "夜市"],
}

# ---------- 站點 ----------
# 可以接受的捷運站（已經排除你說不要的：龍山寺、海山、土城、永寧、頂埔、圓山以北、
# 萬隆以南、南勢角、三和國中往蘆洲、先嗇宮往迴龍）
ALLOWED_MRT = {
    # 板南線（藍線，優先）
    "亞東醫院", "府中", "板橋", "新埔", "江子翠", "西門", "台北車站", "善導寺",
    "忠孝新生", "忠孝復興", "忠孝敦化", "國父紀念館", "市政府", "永春", "後山埤",
    "昆陽", "南港", "南港展覽館",
    # 淡水信義線（紅線）：廣慈/奉天宮、象山到圓山
    "廣慈/奉天宮", "象山", "台北101/世貿", "信義安和", "大安", "大安森林公園", "東門",
    "中正紀念堂", "台大醫院", "中山", "雙連", "民權西路", "圓山",
    # 松山新店線（綠線）：萬隆到松山
    "萬隆", "公館", "台電大樓", "古亭", "小南門", "北門", "松江南京", "南京復興",
    "台北小巨蛋", "南京三民", "松山",
    # 中和新蘆線（橘線）
    "景安", "永安市場", "頂溪", "行天宮", "中山國小", "大橋頭", "台北橋", "菜寮",
    "三重", "三重國小",
    # 文湖線（棕線）：你沒排除，一樣要兩人通勤都在45分鐘內
    "動物園", "木柵", "萬芳社區", "萬芳醫院", "辛亥", "麟光", "六張犁", "科技大樓",
    "中山國中", "松山機場", "大直", "劍南路", "西湖", "港墘", "文德", "內湖", "大湖公園",
    "葫洲", "東湖", "南港軟體園區",
}
BLUE_LINE = {
    "亞東醫院", "府中", "板橋", "新埔", "江子翠", "西門", "台北車站", "善導寺",
    "忠孝新生", "忠孝復興", "忠孝敦化", "國父紀念館", "市政府", "永春", "後山埤",
    "昆陽", "南港", "南港展覽館",
}
# 台鐵站（附近的好物件也收，通勤一樣要在45分鐘內）
ALLOWED_TRA = {"樹林", "浮洲", "板橋", "萬華", "台北車站", "松山", "南港"}

# ---------- 排序加分 ----------
# 分數越高排越前面。前三優先：租金便宜、離站近、陽台大
SCORE = {
    "rent_per_1000_saved": 3,   # 比上限每便宜1000元加3分
    "walk_per_min_saved": 2,    # 比10分鐘每近1分鐘加2分
    "balcony_big": 10,          # 大陽台／露台／陽台2坪以上
    "balcony": 4,               # 有陽台
    "living_room": 3,
    "elevator": 2,
    "subsidy": 2,
    "ac": 2,
    "manager": 1,
    "park": 1,
    "blue_line": 3,
}

# ---------- 要爬的網站 ----------
# list_urls：搜尋結果頁網址。預設是我猜的網址，還沒實測。
#   如果手動測試回報某站「讀到0筆」，請在電腦瀏覽器打開那個網站，
#   設好「台北市或新北市、整層住家、1房以上、3萬以下、依刊登時間新到舊」，
#   把網址列的網址整串複製，貼來換掉下面的網址。
# detail_regex：物件詳情頁的網址樣式，第一個括號是物件編號。
SITES = {
    "591": {
        "name": "591",
        "list_urls": [
            "https://rent.591.com.tw/list?region=1&kind=1&layout=1,2,3,4&price=0_30000&sort=posttime_desc",
            "https://rent.591.com.tw/list?region=3&kind=1&layout=1,2,3,4&price=0_30000&sort=posttime_desc",
        ],
        "detail_regex": r"rent\.591\.com\.tw(?:\\?/home)?\\?/(?:rent-detail-)?(\d{7,9})",
        "detail_url": "https://rent.591.com.tw/{id}",
        # 列表頁如果是用 JSON 帶資料、沒有連結，改抓這個樣式
        "fallback_id_regex": r'"(?:post_id|houseid|id)"\s*:\s*"?(\d{7,9})',
    },
    "sinyi": {
        "name": "信義",
        "default_role": "仲介",
        "list_urls": [
            "https://www.sinyi.com.tw/rent/list/Taipei-city/20000-30000-price/time-desc/index.html",
            "https://www.sinyi.com.tw/rent/list/Taipei-city/10000-20000-price/time-desc/index.html",
            "https://www.sinyi.com.tw/rent/list/NewTaipei-city/20000-30000-price/time-desc/index.html",
            "https://www.sinyi.com.tw/rent/list/NewTaipei-city/10000-20000-price/time-desc/index.html",
        ],
        "detail_regex": r"houseno/([A-Z]\d{5,7})",
        "detail_url": "https://www.sinyi.com.tw/rent/houseno/{id}",
    },
    "rakuya": {
        # 2026/12 測試：樂屋擋掉 GitHub 的主機（403），先關掉
        "enabled": False,
        "name": "樂屋網",
        "list_urls": [
            "https://rent.rakuya.com.tw/result?city=0",
            "https://rent.rakuya.com.tw/result?city=1",
        ],
        "detail_regex": r"rent\.rakuya\.com\.tw\\?/item\\?/([0-9a-z]{10,20})",
        "detail_url": "https://rent.rakuya.com.tw/item/{id}",
    },
    "housefun": {
        # 列表是網頁開啟後才用程式載入，所以用無頭瀏覽器開，先點「1房」「2房」「3房」篩選（點不到的略過）；詳情頁直接讀得到
        "name": "好房網",
        "browser": True,
        "clicks": ["1房", "2房", "3房"],
        "list_urls": [
            "https://rent.housefun.com.tw/region/%E5%8F%B0%E5%8C%97%E5%B8%82/",
            "https://rent.housefun.com.tw/region/%E6%96%B0%E5%8C%97%E5%B8%82/",
        ],
        "detail_regex": r"\\?/rent\\?/house\\?/(\d{3,9})\\?/",
        "detail_url": "https://rent.housefun.com.tw/rent/house/{id}/",
    },
    "ddroom": {
        # 租租通（DDRoom）：搜尋結果用網站自己的公開 API 讀（JSON），條件已設好整層、3萬以下、最新排前面；詳情頁直接讀得到
        "name": "租租通",
        "api": "ddroom",
        "list_urls": [
            f"https://api.dd-room.com/api/v1/search?category=house&city={city}&space=whole&max_rent=30000&order=latest&sort=desc&page={n}"
            for city, pages in (("%E8%87%BA%E5%8C%97%E5%B8%82", 4), ("%E6%96%B0%E5%8C%97%E5%B8%82", 8))
            for n in range(1, pages + 1)
        ],
        # 這些區沒有你能接受的站，列表上就略過，不點進去看
        "skip_areas": ["內湖區", "汐止區", "北投區", "淡水區", "三芝區", "石門區", "金山區", "萬里區", "林口區", "八里區", "五股區",
                       "泰山區", "三峽區", "鶯歌區", "深坑區", "石碇區", "坪林區", "烏來區", "平溪區", "雙溪區",
                       "貢寮區", "瑞芳區", "土城區", "蘆洲區", "新莊區"],
        "detail_regex": r"([a-z0-9]{16,24})",
        "detail_url": "https://www.dd-room.com/object/{id}",
    },
    "ptt": {
        # PTT 租屋版（整層住家，全台都有）：用站內搜尋抓台北、新北的最新文章，只看標題是 [無/台北…] 的出租文
        "name": "PTT租屋版",
        "list_urls": [
            "https://www.ptt.cc/bbs/Rent_apart/search?q=%E5%8F%B0%E5%8C%97",
            "https://www.ptt.cc/bbs/Rent_apart/search?q=%E6%96%B0%E5%8C%97",
        ],
        "card_from_link": True,
        "card_require": r"^\[無/(?:台北|臺北|新北)",
        "detail_regex": r"/bbs/Rent_apart/(M\.\d+\.A\.[0-9A-F]{3})\.html",
        "detail_url": "https://www.ptt.cc/bbs/Rent_apart/{id}.html",
    },
    # 住商：列表固定那幾筆、多半是售屋兼租或車位土地，物件頁也沒有家具、押金、開伙，不加
    # 中信：擋掉 GitHub 的主機（403），不加
}

# ---------- 禮貌爬取 ----------
REQUEST_DELAY_SEC = (3, 6)        # 每次請求之間隨機等幾秒
MAX_DETAILS_PER_SITE_PER_RUN = int(__import__("os").environ.get("MAX_DETAILS", "60"))  # 每次每站最多點開幾個新物件的詳情頁，沒看完的下次繼續
                                  # （列表上已經看得出租金、房數、站點不符的不算在內）
MAX_TELEGRAM_ITEMS = 15           # 一次最多推幾筆，其餘列成連結清單

# ---------- 時間（台北時間） ----------
RUN_HOURS = (8, 12, 16, 20)  # 排程跑的時間，要跟 .github/workflows/rent.yml 的 cron 一致
QUIET_START_HOUR = 23  # 手動在23點到8點跑：照常檢查，但先不推，存起來
DIGEST_HOUR = 8        # 8點那次把晚上到早上的物件一起推
