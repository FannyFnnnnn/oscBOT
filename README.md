\# ========== 專案 1：☻台水群管.v1 ==========

spec1 = """# ☻ 晴天云.v1 — 台水群管.v1 可執行規格書



> \*\*Bot 名稱\*\*：☻台水群管.v1

> \*\*Username\*\*：@KooTinLBoT

> \*\*Bot ID\*\*：`8655512341`

> \*\*技術棧\*\*：Python + Pyrogram + SQLite + APScheduler

> \*\*運行環境\*\*：Windows（`start.bat` 啟動）

> \*\*負責話題\*\*：聊天版（話題 2）、簽到版（話題 4）



\---



\## 1. 系統總覽



\### 1.1 群組資訊

| 項目 | 值 |

|------|-----|

| 群組名稱 | ☻ 晴天云.v1 |

| 群組 ID | `-1003701373819` |

| 永久鏈結 | `https://t.me/+NNdBlOUDtcRkNzBl` |

| 公開鏈結 | `https://t.me/Taiwan\_Games` |

| 創建者 ID | `8755009995` |

| 管理員 ID | `8589198195`, `8495356432` |



\### 1.2 本 Bot 負責話題

| 話題 ID | 話題名稱 | 用途 |

|---------|---------|------|

| 1 | 廣告板 | 公告、廣告輪播（僅發送，實際管理由 ☻台水娛樂.v1 負責） |

| 2 | 聊天版 | 日常聊天（需解鎖後發言） |

| 4 | 簽到版 | 每日簽到、積分、輪盤 |



\### 1.3 其他 Bot 協作

| Bot 名稱 | Username | Bot ID | 負責話題 |

|---------|----------|--------|---------|

| ☻OSC－智能機器人 | @OSC\_SmartRobot | `7652766255` | 話題 6（菠菜版） |

| ☻台水娛樂.v1 | @TaiwanGames\_Bot | `8107091351` | 話題 212（骰子版） |



\---



\## 2. 資料庫 Schema (SQLite)



資料庫路徑：`./logs/bot.db`（與其他 Bot 共用同一資料庫檔案，SQLite 支援多進程讀取）



\### 2.1 users 表（用戶資料）

| 欄位 | 類型 | 約束 | 說明 |

|-----|------|------|------|

| user\_id | INTEGER | PRIMARY KEY | Telegram User ID |

| username | TEXT | | Telegram 用戶名 |

| full\_name | TEXT | | 顯示名稱 |

| verify\_status | INTEGER | DEFAULT 0 | `0`=入群, `1`=關注, `2`=簽到, `3`=解鎖 |

| points | INTEGER | DEFAULT 0 | 當前積分 |

| streak\_days | INTEGER | DEFAULT 0 | 連續簽到天數 |

| last\_checkin | TIMESTAMP | | 上次簽到時間 |

| created\_at | TIMESTAMP | DEFAULT CURRENT\_TIMESTAMP | 註冊時間 |



\### 2.2 checkin\_logs 表（簽到紀錄）

| 欄位 | 類型 | 約束 | 說明 |

|-----|------|------|------|

| log\_id | INTEGER | PRIMARY KEY AUTOINCREMENT | |

| user\_id | INTEGER | | 用戶 ID |

| checkin\_date | DATE | | 簽到日期 |

| points\_earned | INTEGER | DEFAULT 1 | 獲得積分 |

| created\_at | TIMESTAMP | DEFAULT CURRENT\_TIMESTAMP | |



\### 2.3 warnings 表（警告系統）

| 欄位 | 類型 | 約束 | 說明 |

|-----|------|------|------|

| warning\_id | INTEGER | PRIMARY KEY AUTOINCREMENT | |

| user\_id | INTEGER | | 被警告者 ID |

| admin\_id | INTEGER | | 執行管理員 ID |

| reason | TEXT | | 原因 |

| count | INTEGER | DEFAULT 0 | 累計警告次數 |

| last\_warning | TIMESTAMP | | 上次警告時間 |



\---



\## 3. 環境變數配置 (.env)



```env

\# ==========================================

\# Bot Token（從 @BotFather 取得）

\# ==========================================

BOT\_TOKEN=8655512341:AAEDKm1i5CQlPbWXlqaxhcHhW\_vOvkNgQb0



\# ==========================================

\# 群組配置

\# ==========================================

GROUP\_ID=-1003701373819

ADMIN\_IDS=8589198195,8495356432,8755009995

OWNER\_ID=8755009995



\# ==========================================

\# 話題配置

\# ==========================================

TOPIC\_CHAT=2

TOPIC\_CHECKIN=4

TOPIC\_AD=1



\# ==========================================

\# 資料庫與日誌

\# ==========================================

DB\_PATH=./logs/bot.db

LOG\_PATH=./logs/bot.log



\# ==========================================

\# 其他配置

\# ==========================================

AUTO\_DELETE\_WELCOME\_SECONDS=300

AD\_SCHEDULE\_INTERVAL\_MINUTES=60

```



\---



\## 4. 核心狀態機



\### 4.1 用戶驗證狀態機 (VerifyStatus)

```

\[入群] --(觸發歡迎)--> STATUS\_0\_JOINED

&#x20; |

&#x20; v

\[點擊開始/驗證] --> STATUS\_1\_FOLLOWED（檢查是否關注頻道）

&#x20; |

&#x20; v

\[點擊簽到] --> STATUS\_2\_CHECKED\_IN

&#x20; |

&#x20; v

\[積分達標/管理員解鎖] --> STATUS\_3\_UNLOCKED（可於聊天版發言）

```



| 狀態碼 | 狀態名稱 | 說明 | 可執行操作 |

|--------|---------|------|-----------|

| 0 | `JOINED` | 剛入群 | 查看驗證提示 |

| 1 | `FOLLOWED` | 已關注頻道 | 進行簽到 |

| 2 | `CHECKED\_IN` | 已簽到 | 查看積分、轉輪盤 |

| 3 | `UNLOCKED` | 已解鎖 | 於聊天版自由發言 |



\---



\## 5. 訊息模板定義



\### 5.1 入群歡迎訊息

```python

WELCOME\_MSG = """<b>你好 ! {full\_name} <code>{user\_id}</code> 歡迎來到台水群！</b>

<i>驗證請➡️ @KooTinLBoT，並點選下方開始按鈕！</i>"""



WELCOME\_KEYBOARD = InlineKeyboardMarkup(\[

&#x20;   \[InlineKeyboardButton("🔰前往驗證", url="https://t.me/KooTinLBoT")]

])

```



\### 5.2 簽到 Bot 歡迎訊息

```python

SIGNIN\_WELCOME\_MSG = """🌟 驗證成功！請先幫我關注頻道後！

每日簽到，好禮轉不停！

每日登入領點數，連續簽到積分多更多

每滿 20 積分，即可轉動輪盤乙次

⚠️ 斷簽歸零：記得天天來，中斷一天積分重算

👇 點擊按鈕即可簽到"""



SIGNIN\_WELCOME\_KEYBOARD = InlineKeyboardMarkup(\[

&#x20;   \[

&#x20;       InlineKeyboardButton("➕關注頻道", url="https://t.me/OSC\_SmartChannel"),

&#x20;       InlineKeyboardButton("🗯️前往簽到", callback\_data="goto\_checkin")

&#x20;   ],

&#x20;   \[

&#x20;       InlineKeyboardButton("📵申請解封", callback\_data="apply\_unban"),

&#x20;       InlineKeyboardButton("👤聯繫專人", url="https://t.me/Fanny891010")

&#x20;   ]

])

```



\### 5.3 簽到成功訊息

```python

CHECKIN\_SUCCESS\_MSG = """🔰{admin\_name} 🚧 整修中（轉帳先通話確認）({admin\_id})  ✅簽到成功

\-

<b>🌟{date}</b>

<code>👛此次積分 1 點</code>

<code>📆連續簽到 {streak} 日</code>

⚡️目前總分 {total} 點</code>"""



CHECKIN\_SUCCESS\_KEYBOARD = InlineKeyboardMarkup(\[

&#x20;   \[

&#x20;       InlineKeyboardButton("🗯️前往聊天", callback\_data="goto\_chat"),

&#x20;       InlineKeyboardButton("🎯幸運輪盤", callback\_data="lucky\_wheel"),

&#x20;       InlineKeyboardButton("👤個人詳情", callback\_data="profile")

&#x20;   ]

])

```



\### 5.4 簽到失敗（今日已簽）

```python

CHECKIN\_ALREADY\_MSG = """🔰{admin\_name} 🚧 整修中（轉帳先通話確認）({admin\_id})  🛑今日已簽

\-

<b>🌟{date}</b>

<code>👛此次積分 1 點</code>

<code>📆連續簽到 {streak} 日</code>

⚡️目前總分 {total} 點</code>"""

```



\### 5.5 個人詳情（未簽到）

```python

PROFILE\_MSG = """🔰{admin\_name} 🚧 整修中（轉帳先通話確認）({admin\_id})  ‼️尚未簽到

\-

<b>🌟{date}</b>

<code>📆連續簽到 {streak} 日</code>

<code>⚡️目前總分 {total} 點</code>



<i>今日尚未簽到，請點擊下方按鈕進行簽到以免損失權益</i>"""



PROFILE\_KEYBOARD = InlineKeyboardMarkup(\[

&#x20;   \[

&#x20;       InlineKeyboardButton("📆今日簽到", callback\_data="checkin\_today"),

&#x20;       InlineKeyboardButton("🎯幸運輪盤", callback\_data="lucky\_wheel"),

&#x20;       InlineKeyboardButton("👤個人詳情", callback\_data="profile")

&#x20;   ]

])

```



\### 5.6 幸運輪盤獎項

```python

LUCKY\_WHEEL\_MSG = """一等獎  0.01%  <code>100USDT</code>

二等獎  0.10%  <code>50USDT</code>

三等獎  0.50%  <code>30USDT</code>

四等獎  1.00%  <code>10USDT</code>

帳號獎  3.00%  <code>獎包 A (TG/FB)</code>

帳號獎  3.00%  <code>獎包 B (IG/WA/Line)</code>

點數獎  7.00%  <code>100點數</code>

點數獎  15.00%  <code>50點數</code>

點數獎  29.39%  <code>15點數</code>

再接再厲  40.00%  <code>銘謝惠顧</code>"""



LUCKY\_WHEEL\_KEYBOARD = InlineKeyboardMarkup(\[

&#x20;   \[

&#x20;       InlineKeyboardButton("🚩轉動輪盤", callback\_data="spin\_wheel"),

&#x20;       InlineKeyboardButton("⬅️返回上頁", callback\_data="back\_signin")

&#x20;   ]

])

```



\### 5.7 聊天版預設文宣

```python

CHAT\_BOARD\_MSG = """1️⃣ 關注官方人機：台水養你 🔰群管 ☻

2️⃣ 回群進行簽到：台水養你 🔰簽到版

3️⃣ 點擊解所限制：即可回到本群聊天版聊天



🚫 聊天版塊嚴禁事項：

• 嚴禁未經許可的私發廣告或導流連結。

• 涉及詐騙、造謠或惡意攻擊者，直接封禁。

• ☻ 轉帳交易請務必先與主帳 8755009995 通話確認，切勿私下匯款。



• 獲取積分請至：📅 簽到版

• 獲取最新聊天：📰 聊天版

━━━━━━━━━━━━━━

⚠️ 資訊繁雜，請自行甄別內容真偽！"""



CHAT\_BOARD\_KEYBOARD = InlineKeyboardMarkup(\[

&#x20;   \[

&#x20;       InlineKeyboardButton("🔰聯絡版主", url="https://t.me/Fanny891010"),

&#x20;       InlineKeyboardButton("📢廣告投放", url="https://t.me/Fanny891010")

&#x20;   ]

])

```



\---



\## 6. 核心功能規格



\### 6.1 歡迎與自動刪除

\- \*\*監聽事件\*\*: `on\_chat\_member\_updated`（入群事件）

\- \*\*行為\*\*:

&#x20; 1. 發送 `WELCOME\_MSG`（帶有前往驗證按鈕）

&#x20; 2. 將該訊息的 `message\_id` 存入暫存

&#x20; 3. 使用 `asyncio.sleep(AUTO\_DELETE\_WELCOME\_SECONDS)` 或 APScheduler 排程

&#x20; 4. 時間到後執行 `delete\_messages(chat\_id, message\_id)`

\- \*\*限制\*\*: 新入群成員自動限制發言權限（`restrict\_chat\_member`），直到 `verify\_status == 3`



\### 6.2 驗證機制

\- \*\*狀態機\*\*: 見 §4.1

\- \*\*流程\*\*:

&#x20; 1. 用戶入群 -> 收到歡迎訊息

&#x20; 2. 點擊「前往驗證」-> 私訊 @KooTinLBoT，點擊「開始」

&#x20; 3. Bot 檢查用戶是否已關注頻道（`get\_chat\_member`）

&#x20; 4. 已關注 -> `verify\_status = 1`，顯示簽到按鈕

&#x20; 5. 點擊「簽到」-> `verify\_status = 2`，發放積分

&#x20; 6. 管理員或自動判斷 -> `verify\_status = 3`，解除聊天版發言限制



\### 6.3 警告機制

\- \*\*資料表\*\*: `warnings`

\- \*\*行為\*\*:

&#x20; - 管理員發送 `/warn @user 原因`

&#x20; - 查詢 `warnings` 表，累計 `count`

&#x20; - `count == 1`: 警告提醒

&#x20; - `count == 2`: 禁言 1 小時（`restrict\_chat\_member`）

&#x20; - `count >= 3`: 踢出群組（`ban\_chat\_member`）

\- \*\*重置\*\*: 每月 1 日重置所有警告計數



\### 6.4 廣告輪播

\- \*\*工具\*\*: `apscheduler` + `CronTrigger`

\- \*\*排程\*\*:

&#x20; - 每天 07:00 開始

&#x20; - 間隔 `AD\_SCHEDULE\_INTERVAL\_MINUTES`（預設 60 分鐘）

&#x20; - 夜間 00:00-06:00 暫停

\- \*\*內容來源\*\*: `docs/prizes.json` 或資料庫中的廣告列表

\- \*\*發送目標\*\*: 話題 1（廣告板）



\### 6.5 日誌與開機告知

\- \*\*開機告知\*\*: Bot 啟動時，發送訊息給 `OWNER\_ID`

&#x20; ```python

&#x20; await client.send\_message(OWNER\_ID, "☻台水群管.v1 已成功啟動")

&#x20; ```

\- \*\*日誌系統\*\*: Python `logging` + `RotatingFileHandler`

&#x20; - 級別：`INFO` 以上

&#x20; - 單檔 10MB，保留 5 個備份

&#x20; - 路徑：`./logs/bot.log`



\### 6.6 熱重載

\- \*\*實現\*\*: `importlib.reload()`

\- \*\*觸發\*\*: 管理員發送 `/reload` 指令



\---



\## 7. 專案目錄結構



```

KooTinLBoT/

├── config/

│   ├── .env

│   └── .env.example

├── logs/

│   ├── bot.db          # 與其他 Bot 共用

│   └── bot.log

├── session/

│   └── .session

├── src/

│   ├── \_\_init\_\_.py

│   ├── main.py

│   ├── config.py

│   ├── database.py

│   ├── handlers/

│   │   ├── \_\_init\_\_.py

│   │   ├── welcome.py

│   │   ├── verify.py

│   │   ├── checkin.py

│   │   ├── admin.py

│   │   └── ads.py

│   ├── models/

│   │   ├── \_\_init\_\_.py

│   │   └── user.py

│   └── utils/

│       ├── \_\_init\_\_.py

│       ├── keyboards.py

│       ├── templates.py

│       └── helpers.py

├── docs/

│   └── SPEC.md

├── requirements.txt

├── start.bat

└── README.md

```



\---



\## 8. 依賴清單 (requirements.txt)



```txt

pyrogram>=2.0.0

tgcrypto>=1.2.0

apscheduler>=3.10.0

python-dotenv>=1.0.0

```



\---



\## 9. 快速啟動



```bash

pip install -r requirements.txt

copy config\\\\.env.example config\\\\.env

\# 編輯 config/.env

python src/main.py

\# 或雙擊 start.bat

```

"""
