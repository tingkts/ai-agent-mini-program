# mumuloctracker — Google 地圖即時位置追蹤與軌跡圖工具

定時從 Google 地圖「即時位置分享」頁面抓取指定對象的即時位置，當位置變動 **>= 100 公尺** 時自動記錄至本地 SQLite 資料庫，並提供互動式網頁軌跡圖。

## 事前設定（`.env`）

請先將 `.env.example` 複製為 `.env`，並填入你自己的目標分享連結與名稱（`.env` 已列入 `.gitignore`，不會上傳至 Git）：

```powershell
Copy-Item .env.example .env
```

`.env` 內容範例：

```env
TARGET_URL=https://www.google.com.tw/maps/@25.0330,121.5654,15z/data=...
TARGET_NAME=Target Person
TARGET_GAIA_ID=000000000000000000000
```

## 使用步驟

### 方式 A：圖形介面（GUI，最推薦）

直接**雙擊**專案資料夾內的 `啟動軌跡追蹤器.bat`，或在終端機執行：

```powershell
uv run python gui.py
```

在視窗內即可完成所有操作：
1. 點擊 **「1. 登入 Google 帳號」**，在開啟的 Chrome 視窗中登入並確認看得到目標對象的即時位置後，關閉 Chrome。
2. 點擊 **「⚡ 即時更新並記錄」**，可隨時忽略輪詢間隔與距離門檻，立即抓取並強制記錄目前位置（即使正在背景持續追蹤中也可以直接按）。
3. 點擊 **「▶ 開始持續追蹤」** 開始背景記錄（預設每 3 分鐘檢查一次、變動 >= 100 公尺記錄）；隨時可按 **「■ 停止追蹤」** 或直接關閉視窗安全停止全部服務。
4. 視窗上方會即時顯示 **「上次更新（幾分鐘前）」** 與 **「每次更新間距（分鐘）」**；下方即時執行紀錄會以**綠底高亮**標示已記錄項目、淡灰顯示未達門檻、紅底警示錯誤。
5. 點擊 **「🗺 開啟軌跡圖網頁」** 瀏覽互動式 Google 地圖軌跡圖（網頁左上角也提供 **「⚡ 立即更新」** 按鈕，各點位亦支援逐筆刪除）。
6. 預設已勾選「遇到 Google 登入過期／驗證時自動停止」，避免觸發風控。

---

### 方式 B：命令列（CLI）

#### 1. 首次登入 Google 帳號（僅需執行一次）

```powershell
uv run python tracker.py --login
```

這會使用專案內的獨立設定檔（`browser_profile/`）開啟 Google Chrome：
1. 登入已被目標對象分享位置的 Google 帳號。
2. 確認地圖上已正常顯示目標對象的即時位置。
3. 直接關閉該 Chrome 視窗即可完成設定。

#### 2. 測試單次抓取

```powershell
uv run python tracker.py --once
```

若要忽略距離門檻強制記錄，可加上 `--force`；若想查看瀏覽器畫面或除錯，可加上 `--headed --debug-dump`。

#### 3. 開始持續追蹤 + 瀏覽軌跡圖

**一鍵同時啟動追蹤器與軌跡圖網頁（推薦）：**

```powershell
uv run python run_all.py --open
```

或分開執行：

- 僅啟動追蹤器（預設每 180 秒／3 分鐘檢查一次，附 ±15 秒隨機抖動，變動 >= 100 公尺才記錄）：
  ```powershell
  uv run python tracker.py --interval 180 --threshold 100
  ```
- 僅啟動軌跡圖網頁（預設網址 `http://127.0.0.1:8765`）：
  ```powershell
  uv run python viewer.py --open
  ```

## 如何停止／結束程式

- **GUI 模式（推薦）**：
  - 僅暫停定位追蹤（保留軌跡圖網頁）：點擊視窗上的 **「■ 停止追蹤」**。
  - 完全結束全部服務：直接關閉 GUI 視窗（點右上角 **`X`**），系統會自動安全關閉追蹤器、背景 Chrome 與本機網頁伺服器。
- **CLI 模式**：
  - 在執行中的終端機按 **`Ctrl + C`** 即可安全停止。
- **若不小心關掉視窗或有背景殘留程序**：
  在 PowerShell 執行以下指令，可只結束本專案相關的 Python 程序：
  ```powershell
  Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
    Where-Object { $_.CommandLine -match 'gui\.py|tracker\.py|viewer\.py|run_all\.py' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
  ```

> 所有已記錄的軌跡都即時儲存在 `data/locations.db`，停止或關閉程式皆不會遺失資料。

## 網頁軌跡圖功能

- 預設顯示 **今天** 的軌跡，標題旁即時同步顯示 GUI 當下的 **`輪詢 * 分鐘 / 距離門檻 * 米`** 設定
- 預設使用 **繁體中文 Google 地圖** 底圖繪製完整移動路線、**亮橘色方向箭頭**與編號標記（綠點＝起點、藍點＝中途點、紅點＝最新紀錄、紫點＝最新即時位置），右上角也可切換「Google 衛星混合」或「OpenStreetMap」
- 上方狀態卡即時顯示 **「上次更新（幾分鐘前）」**（每 10 秒自動更新）與 **「更新間距（分鐘）」**
- 支援依日期區間篩選（今天 / 近 7 天 / 全部 / 自訂日期）
- **Save to History 與歷史管理**：
  - 點擊 **「💾 Save to History」** 可將目前所有軌跡以時間戳（`YYYYMMDDHHMMSS`）存成歷史紀錄，清空目前軌跡與 GUI 視窗紀錄後，會**自動立即抓取並記錄新的起點**
  - 「今天」按鈕旁提供下拉選單，可快速切換瀏覽已儲存的歷史軌跡
  - 點擊 **「📂 管理 History」** 可另開獨立網頁（`/history`）列出所有歷史紀錄，支援**逐筆刪除、多選批次刪除、全部清空**、檢視軌跡與個別匯出 CSV
- 左側時間軸與地圖彈窗顯示每筆點位的時間、**距前一點時間間距（分鐘）**、繁體中文地址、移動距離與電量，並支援逐筆刪除與一鍵跳轉至 Google 地圖查看
- 支援每 30 秒自動更新資料、網頁即時觸發抓取與匯出 CSV（UTF-8 BOM，可直接以 Excel 開啟）

## 隱私與安全說明

- 所有個人設定（`.env`）、登入狀態（`browser_profile/`）與位置資料庫（`data/locations.db`）皆僅存於本機，並已列入 `.gitignore` 避免誤上傳。
- 網頁伺服器預設僅監聽 `127.0.0.1`（僅本機可瀏覽），Leaflet 函式庫亦已本地化（`web/vendor/leaflet/`），僅在顯示地圖底圖時載入 Google Maps / OpenStreetMap 圖磚。
