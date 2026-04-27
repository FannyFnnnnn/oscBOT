# ☻ 台水娛樂城系統架構 V2.0
## 核心設計理念：真實感 + 抗風險 + 自動化營運

---

## 一、會員驗證系統 (Verification System)

### 1.1 入群流程
```
用戶加入群組
    ↓
自動限制發話權限
    ↓
發送歡迎訊息 + 驗證按鈕
    ↓
點擊驗證 → 追蹤機器人 @KooTinLBoT
    ↓
點擊「開始」→ 完成驗證
    ↓
自動解除限制 + 發送聊天版歡迎訊息
```

### 1.2 驗證後的價值
- **雙向綁定**：會員追蹤機器人，群主保留聯絡管道
- **抗風險機制**：群組被翻/被禁時，可通過機器人重新集結會員
- **數據沉澱**：簽到積分、遊戲記錄全部保存在機器人資料庫

---

## 二、簽到積分系統 (Check-in & Points)

### 2.1 核心邏輯
| 項目 | 說明 |
|------|------|
| 每日簽到 | 獲得 1 點基礎積分 |
| 連續簽到 | 連續天數越多，獎勵倍數越高 |
| 斷簽懲罰 | 中斷一天，連續天數歸零 |
| 積分用途 | 累積 20 點可轉動幸運輪盤 |

### 2.2 連續簽到獎勵機制
```
第 1-7 天：基礎 1 點/天
第 8-14 天：1.2 倍獎勵 (1.2 點/天)
第 15-21 天：1.5 倍獎勵 (1.5 點/天)
第 22-30 天：2 倍獎勵 (2 點/天)
滿 30 天：額外 10 點大禮包
```

### 2.3 簽到流程
```
會員點擊「📆今日簽到」
    ↓
檢查今日是否已簽到
    ↓
計算連續天數 + 獎勵倍數
    ↓
更新積分總額
    ↓
發送簽到成功訊息（含積分詳情）
    ↓
顯示「🎲幸運輪盤」按鈕（若積分≥20）
```

---

## 三、積分轉盤系統 (Lucky Wheel)

### 3.1 轉盤規則
| 條件 | 說明 |
|------|------|
| 啟動條件 | 積分 ≥ 20 點 |
| 每次消耗 | 20 積分 |
| 前置任務 | 轉盤前需分享指定文章到群組 |
| 結果公布 | 群組內公開顯示（營造真實感） |

### 3.2 獎項設定
| 獎項 | 機率 | 內容 |
|------|------|------|
| 頭獎 | 0.01% | 100 USDT |
| 二獎 | 0.10% | 50 USDT |
| 三獎 | 0.50% | 30 USDT |
| 四獎 | 1.00% | 10 USDT |
| 帳號包 A | 3.00% | TG/FB 帳號組合 |
| 帳號包 B | 3.00% | IG/WA/Line 帳號組合 |
| 大點數 | 7.00% | 100 積分 |
| 中點數 | 15.00% | 50 積分 |
| 小點數 | 29.39% | 15 積分 |
| 銘謝惠顧 | 40.00% | 再接再厲 |

### 3.3 轉盤流程
```
會員點擊「🎲幸運輪盤」
    ↓
檢查積分是否 ≥ 20
    ↓
檢查是否已完成分享任務
    ↓
扣除 20 積分
    ↓
隨機抽取獎項（按權重計算）
    ↓
群組公開發布中獎訊息
    ↓
更新會員積分/獎項記錄
    ↓
私訊發送領獎方式
```

---

## 四、廣告輪播系統 (Ad Rotation)

### 4.1 收費模式
| 項目 | 說明 |
|------|------|
| 投放費用 | 按月收費 |
| 輪播頻率 | 每 30 分鐘自動發送一則 |
| 月度上限 | 最多 20 組廣告同時輪播 |
| 時段控制 | 夜間（00:00-07:00）暫停發送 |

### 4.2 廣告管理流程
```
廣告主聯繫管理員
    ↓
審核廣告內容
    ↓
確認付款
    ↓
加入廣告輪播池
    ↓
機器人每 30 分鐘自動抽取一則發送
    ↓
記錄發送次數與時間
```

---

## 五、遊戲對賭系統 (Dice Game)

### 5.1 觸發方式
```
格式 1：@☻台水群管.v1 @對手 金額 方式
格式 2：@☻台水群管.v1 金額 方式（等待配對）
範例：@☻台水群管.v1 @user123 50 比大
```

### 5.2 遊戲流程
```
會員 A 觸發對賭
    ↓
機器人收取場費（10% 水錢）
    ↓
顯示對賭資訊 + 確認按鈕
    ↓
雙方確認後開始
    ↓
輪流擲骰子（每人一次）
    ↓
比較點數，判定勝負
    ↓
扣除水錢後，獲勝者收取賭金
    ↓
發送結果至群組
```

### 5.3 遊戲模式
| 模式 | 說明 |
|------|------|
| 單場 | 一局定勝負 |
| 五場 | 五局三勝制 |
| 包台 | 30 分鐘內無限對戰 |

---

## 六、註冊彩金系統 (Registration Bonus)

### 6.1 領取流程
```
新會員註冊娛樂城帳號
    ↓
截圖「分享 + 訂閱」證明
    ↓
發送至群組或私訊機器人
    ↓
管理員/機器人審核
    ↓
發放彩金至會員錢包
    ↓
群組公開公布中獎名單
```

### 6.2 設計目的
- **公開透明**：所有領獎記錄群組可見，消除「到底送不送」的疑慮
- **真實營造**：持續公布大獎得主，增加娛樂城可信度
- **病毒傳播**：分享要求帶動自然流量

---

## 七、雙群引流系統 (Dual-Group Growth)

### 7.1 運作邏輯
```
甲群組（主群）累積足夠活躍會員
    ↓
舉辦「小活動」引流至乙群組（新群）
    ↓
真人會員迅速帶動乙群熱度
    ↓
乙群開始產生廣告收益
    ↓
複製模式至丙群、丁群...
```

### 7.2 效益
- 快速複製成功模式
- 分散風險（單一群組被禁不影響整體）
- 多群組廣告收益倍增

---

## 八、為什麼必須綁定機器人？

### 8.1 風險對比
| 情境 | 無機器人 | 有機器人 |
|------|---------|---------|
| 群組被惡意翻群 | 全部會員流失，從零開始 | 通過機器人重新集結 |
| 群組被檢舉封禁 | 聯絡方式全斷 | 機器人私訊通知新群連結 |
| 管理員帳號異常 | 無法管理群組 | 機器人可自動化運作 |
| 會員數據 | 無法留存 | 簽到、積分、遊戲記錄完整保存 |

### 8.2 核心價值
> **機器人 = 保險 + 備份 + 自動化管理員**
> 
> 即使今天群組沒了、頻道被鎖了、管理員帳號沒了，
> 你還有第二條命可以重新開始，而不是一切歸零。

---

## 九、系統資料夾結構

```
☻台水群管.v1/
├── assets/              # 圖片資源
│   └── nnn.png
├── docs/                # 文檔資料
│   ├── README.md
│   └── prizes.json      # 獎項配置
├── logs/                # 日誌記錄
│   ├── bot.db           # SQLite 資料庫
│   └── bot.log          # 運行日誌
├── script/              # 輔助腳本
├── session/             # 登入憑證
│   ├── .env             # 環境變數
│   └── .session         # Telegram Session
├── bot.py               # 主程式
└── start.bat            # 開機檔案
```

---

## 十、技術實現要點

### 10.1 資料庫設計
```sql
-- 會員表
CREATE TABLE users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    full_name TEXT,
    join_date TIMESTAMP,
    is_verified BOOLEAN DEFAULT FALSE,
    points INTEGER DEFAULT 0,
    streak_days INTEGER DEFAULT 0,
    last_checkin TIMESTAMP,
    total_wins INTEGER DEFAULT 0,
    total_losses INTEGER DEFAULT 0
);

-- 簽到記錄表
CREATE TABLE checkins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    checkin_date DATE,
    points_earned INTEGER,
    streak_at_checkin INTEGER,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

-- 轉盤記錄表
CREATE TABLE wheel_spins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    spin_time TIMESTAMP,
    prize_tier TEXT,
    prize_value TEXT,
    points_cost INTEGER DEFAULT 20,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

-- 廣告表
CREATE TABLE ads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    advertiser TEXT,
    content TEXT,
    image_path TEXT,
    start_date DATE,
    end_date DATE,
    max_shows INTEGER,
    current_shows INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE
);

-- 遊戲記錄表
CREATE TABLE games (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_a INTEGER,
    player_b INTEGER,
    bet_amount REAL,
    game_mode TEXT,
    winner INTEGER,
    dice_a INTEGER,
    dice_b INTEGER,
    fee_amount REAL,
    game_time TIMESTAMP
);
```

### 10.2 核心功能模組
```python
# bot.py 結構建議

# 1. 初始化模組
- 載入環境變數
- 初始化資料庫
- 設定機器人指令

# 2. 驗證模組
- handle_new_member()      # 新會員入群
- handle_verification()    # 驗證流程
- restrict_user()          # 限制發話
- unrestrict_user()        # 解除限制

# 3. 簽到模組
- checkin_command()        # 簽到指令
- calculate_streak()       # 計算連續天數
- award_points()           # 發放積分

# 4. 轉盤模組
- wheel_command()          # 轉盤指令
- check_share_task()       # 檢查分享任務
- spin_wheel()             # 抽取獎項
- announce_prize()         # 公布獎項

# 5. 遊戲模組
- game_trigger()           # 觸發對賭
- collect_fee()            # 收取水錢
- roll_dice()              # 擲骰子
- determine_winner()       # 判定勝負

# 6. 廣告模組
- ad_scheduler()           # 廣告排程
- rotate_ads()             # 輪播廣告
- add_advertiser()         # 新增廣告主

# 7. 管理模組
- reload_config()          # 熱重載
- broadcast_message()      # 廣播訊息
- export_data()            # 匯出數據
```

---

## 十一、營運數據指標

| 指標 | 目標值 | 監控方式 |
|------|--------|---------|
| 日活躍會員 | > 50% | 簽到記錄 |
| 連續簽到率 | > 30% | 連續天數統計 |
| 轉盤參與率 | > 20% | 轉盤記錄 |
| 遊戲場次/日 | > 10 場 | 遊戲記錄 |
| 廣告填充率 | > 80% | 廣告輪播記錄 |
| 群組留存率 | > 70% | 會員進出記錄 |

---

*系統版本：v2.0 | 最後更新：2026-04-22*
*設計理念：真實感 × 自動化 × 抗風險*