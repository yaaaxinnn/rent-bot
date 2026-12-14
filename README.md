# 租屋爬蟲：新物件推到Telegram

一天4次去591、信義房屋、好房網、租租通、PTT租屋版看新物件，符合條件的推到你的Telegram。台北時間8、12、16、20點各跑一次，8點那次會把前一晚20點之後上架的一起送。

條件都在 `config.py`，要改租金上限、站點、排序加分都改那個檔案。

## 一、建Telegram機器人（約5分鐘）

1. 打開Telegram，搜尋 `@BotFather`（有藍色勾勾的那個），按「開始」。
2. 傳 `/newbot`。
3. 它問名字，取一個你看得懂的，例如「我的租屋通知」。
4. 它問帳號，要用 `bot` 結尾，例如 `my_rent_bot`（被用過就換一個）。
5. 它會回一串像 `1234567890:AAH...` 的金鑰。這串等一下貼到GitHub，不要傳給任何人，也不用傳給我。
6. 在Telegram搜尋你剛取的機器人帳號，按「開始」，隨便傳一句話給它，例如「hi」。
7. 用瀏覽器打開下面這個網址，把 `金鑰` 換成第5步那串：
   `https://api.telegram.org/bot金鑰/getUpdates`
8. 畫面會出現一堆文字，找 `"chat":{"id":` 後面那串數字（例如 `987654321`），這是你的chat id。畫面只有 `{"ok":true,"result":[]}` 的話，回第6步再傳一句話，重新整理。

## 二、放到GitHub（約10分鐘，建議用電腦）

程式已經由Claude幫你推上GitHub的話，直接跳到第5步。

1. 登入 GitHub，右上角「+」→「New repository」。
2. Repository name 打 `rent-bot`，選 **Private**（私人），按「Create repository」。
3. 在新的repo頁面按「uploading an existing file」。把 `rental-scraper.zip` 解壓縮，把裡面的 `config.py`、`main.py`、`requirements.txt`、`README.md` 和 `rentbot`、`tests`、`data` 三個資料夾一起拖進去，按「Commit changes」。
4. 排程檔要另外建（`.github` 開頭的資料夾在電腦上常被隱藏，拖不進去）：按「Add file」→「Create new file」，檔名欄打 `.github/workflows/rent.yml`（打斜線會自動變成資料夾），內容貼上解壓後 `.github/workflows/rent.yml` 的全部文字（或直接複製本說明最後面附的內容），按「Commit changes」。
5. 設定金鑰：repo上方「Settings」→ 左邊「Secrets and variables」→「Actions」→「New repository secret」，建兩個：
   - Name：`TELEGRAM_BOT_TOKEN`，Secret：第一部分第5步的金鑰
   - Name：`TELEGRAM_CHAT_ID`，Secret：第一部分第8步的數字
## 三、手動測一次

1. repo上方「Actions」→ 左邊「租屋爬蟲」→ 右邊「Run workflow」→ 綠色「Run workflow」。
2. 一兩分鐘後Telegram會收到「檢查報告」，每個網站一行，寫讀到幾筆、看了幾筆詳情、符合幾筆。有符合的物件會另外一則一則推給你。
3. 報告的意思：
   - 「正常」而且「物件」有數字：這個網站OK。
   - 「物件0筆」：搜尋網址要換，看下面第四部分。
   - 「被擋」或「連不上」：網站擋了GitHub的機器（GitHub的機器在國外，台灣網站有時會擋）。把報告截圖給我，我改做法。

之後不用管它，一天會自己跑4次。

## 四、讀到0筆怎麼辦

預設的搜尋網址是我照網站慣用格式寫的，還沒實際連上網站驗證過，第一次跑可能有網站讀不到。換網址的方法：

1. 用電腦瀏覽器打開那個網站的租屋搜尋。
2. 設好條件：台北市（新北市另外一條）、整層住家、1房以上、租金3萬以下、依刊登時間新到舊。
3. 把網址列整串網址複製。
4. GitHub repo打開 `config.py` → 右上鉛筆圖示 → 找到那個網站的 `list_urls`，把引號裡的網址換掉 → 「Commit changes」。
5. 回第三部分再手動跑一次。

換了還是0筆，代表那個網站的物件是網頁開起來後才用程式載入的，跟我說，我再改。

好房網就是這種網站，所以程式會用無頭瀏覽器（看不到畫面的Chrome）打開列表、點「1房」「2房」「3房」篩選，再讀出物件。每次執行多花大約1分鐘安裝瀏覽器。

租租通（DDRoom）用網站自己的公開搜尋資料讀，只看台北、新北的整層住家、3萬以下；北投、淡水、林口、新莊、蘆洲、土城這類沒有你能接受的站的區，列表上就略過。社會住宅包租代管的物件會標「要符合承租資格」。

PTT租屋版（Rent_apart）用站內搜尋抓標題有「台北」「新北」的文章，只看標題開頭是 [無/台北…] 或 [無/新北…] 的出租文。PTT的範本沒有走路分鐘、開伙、可遷入日，這幾項多半會列在「待確認」。

試過但沒加的網站：樂屋網、永慶、中信、優租網會擋GitHub的機器，住商的列表固定是同一批、多半是售屋兼租，物件頁也沒有家具、押金、開伙資訊；崔媽媽蝸牛租屋只做社宅包租代管，沒有公開的物件列表。好房網上其實有不少永慶、住商的物件，會一起讀到。

## 五、通知長這樣

```
#1 江子翠捷運三分鐘 兩房一廳大陽台
💰 23,500元/月（租金22,000＋管理費1,500）｜押2個月
🏠 2房1廳1衛 25坪 5F/12F 電梯大樓
🚇 江子翠站 走路3分｜通勤估算：我16分、室友29分
✅ 大陽台、電梯、可申請補貼、冷氣、管理員、家具家電
❓ 待確認：採光
591看物件
```

- 一次超過15筆時，前15筆一則一則送，其餘列成連結清單。
- 通勤是估算：走路＋等車4分＋每站捷運2分、台鐵4分＋轉乘5分＋出站3分，我到台北車站、室友到南港站。
- 「待確認」是物件頁沒寫清楚的項目，例如採光、家具家電、管理費，要你看照片或問房東。

## 六、篩選規則（改 `config.py`）

會直接濾掉的：租金加管理費超過3萬、押金超過2個月、1房或套房雅房、不可開伙、寫明沒附家具、地下室、沒電梯又超過4樓、可遷入日晚於2027年2月28日、寫到無窗或暗房、寫到殯儀館墓地工廠夜市、附近沒有可接受的站、走到站超過10分鐘、任一人通勤超過45分鐘。

可接受的站在 `ALLOWED_MRT` 和 `ALLOWED_TRA`。三和國中和先嗇宮這兩站本身我也排除了，想收的話把站名加進 `ALLOWED_MRT`。

排序：比3萬每便宜1000元加3分、比10分鐘每近1分鐘加2分、大陽台加10分（有陽台加4分），獨立客廳、電梯、可申請補貼、冷氣、管理員、近公園、藍線另外加分。分數在 `SCORE` 可以調。

## 七、要知道的事

- 591的使用條款可能不允許自動抓取。這支程式一天才跑4次、每次每站最多點開60個新物件的詳情頁（列表上就看得出不符的不算）、每次請求間隔3到6秒，算低頻個人使用，但網站還是有權擋。
- 判斷靠物件頁文字的關鍵字，房東寫法五花八門，會有漏判和誤判。例如物件頁下方「推薦物件」裡的字也可能被讀進來。
- GitHub私人repo每個月有2000分鐘免費額度，這支程式一次大約1到3分鐘，每天17次，一個月大約900到1500分鐘。可以在GitHub右上頭像 →「Settings」→「Billing and plans」看用量。
- 想暫停：「Actions」→「租屋爬蟲」→ 右上「⋯」→「Disable workflow」。

## 本機測試（有裝Python的話）

```
pip install -r requirements.txt
python -m unittest discover tests
python main.py --dry-run --report
```

## 附：`.github/workflows/rent.yml` 內容

```yaml
name: 租屋爬蟲

on:
  schedule:
    # GitHub 用 UTC 時間。一天跑4次，台北時間8、12、16、20點過7分（UTC 0、4、8、12點）。
    # GitHub 的排程常會延遲幾分鐘到半小時，屬正常。
    - cron: "7 0,4,8,12 * * *"
  workflow_dispatch:
    inputs:
      report:
        description: "另外推一則各網站讀到幾筆的檢查報告"
        type: boolean
        default: true

permissions:
  contents: write

concurrency:
  group: rent-scraper
  cancel-in-progress: false

jobs:
  run:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip
      - run: pip install -r requirements.txt
      - name: 爬物件、推 Telegram
        env:
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
        run: python main.py ${{ github.event_name == 'workflow_dispatch' && inputs.report && '--report' || '' }}
      - name: 存下看過的物件
        if: always()
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add data/seen.json
          git diff --cached --quiet || (git commit -m "更新已看過的物件" && git push)
```
