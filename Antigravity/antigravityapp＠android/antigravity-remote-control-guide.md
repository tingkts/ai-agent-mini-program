# Antigravity 手機 App 連線桌機操作手冊（`agy` CLI／Antigravity App／IDE 說明）

> 本手冊所有指令、設定路徑、版本與支援範圍皆已透過本機 `agy` CLI 實際驗證，並核對官方文件（`antigravity.google`）。

---

## 目錄（Outline）

- [一、事前確認（版本與帳號需求）](#sec-1)
- [二、桌機端設定：`agy` CLI（3 種啟動方式擇一）](#sec-2)
  - [方式 A：背景常駐服務（開機自動啟動，推薦）](#sec-2-a)
  - [方式 B：僅限本次登入期間的背景服務](#sec-2-b)
  - [方式 C：單次工作階段連線（不啟用背景常駐）](#sec-2-c)
- [三、桌機端設定：Antigravity App（桌面應用程式）](#sec-3)
- [四、桌機版 Antigravity IDE（獨立編輯器版）說明](#sec-4)
  - [實用替代做法](#sec-4-workaround)
- [五、手機端連線步驟](#sec-5)
- [六、常用管理與維護指令（`agy` CLI）](#sec-6)
  - [如何修改裝置名稱（Rename）](#sec-6-rename)
- [七、資源與儲存空間須知](#sec-7)
- [八、手機遠端操控能力與使用限制](#sec-8)
  - [可做到的事](#sec-8-can)
  - [使用限制與注意事項](#sec-8-limits)
- [九、簡易排錯](#sec-9)

---

<a id="sec-1"></a>
## 一、事前確認（版本與帳號需求）

| 項目 | 個人 Google 帳號 | Google Workspace / Gemini Team 帳號 |
| :--- | :--- | :--- |
| **桌機 `agy` CLI 版本** | **1.1.18 以上** | **1.5.28 以上** |
| **桌機 Antigravity App** | **2.11.0 以上** | **2.40.0 以上** |
| **桌機 Antigravity IDE（獨立版）** | 目前**不直接支援** Remote Control 主機 | 目前**不直接支援**（且 IDE 本身不支援工作帳號） |
| **管理員設定** | 無需額外設定（Free / Plus / Pro / Ultra 皆支援） | 預設關閉，需管理員於 Gemini Admin Console（`Developer tools > Antigravity > Remote Control`）啟用 |
| **不支援的帳號** | — | Gemini Enterprise、獨立 Gemini Team 免費試用帳號 |

- **手機系統需求**：Android 14 以上，或 iOS 26 / iPadOS 26 以上。
- **更新桌機 CLI**：若版本過舊，請先執行 `agy update`。
- **傳輸與安全**：透過加密通道（WebRTC）連線，不需設定路由器 Port Forwarding；手機端預設受裝置螢幕鎖（Face ID／Touch ID／指紋或密碼）保護。

---

<a id="sec-2"></a>
## 二、桌機端設定：`agy` CLI（3 種啟動方式擇一）

<a id="sec-2-a"></a>
### 方式 A：背景常駐服務（開機自動啟動，推薦）
適合希望隨時能從手機連線桌機的使用者。

```powershell
# 啟動並註冊為開機自動執行的背景服務（Windows 會註冊為系統背景排程/服務）
agy remote-control start

# 若想自訂顯示在手機上的桌機名稱（未指定會自動產生名稱）
agy remote-control start --name "我的桌機"
```

- 啟動後，即使關閉終端機視窗或重新開機，背景服務仍會自動待命；在本機開啟的 `agy` CLI 工作階段也會自動整合。
- **Windows 非系統管理員提醒**：若未以「系統管理員身分」執行，終端機會顯示 Warning 並退回寫入使用者登入啟動登錄檔（Registry Run key），雖然當下會啟動成功（看到 `Remote-control daemon started.`），但**重開機後較容易失效或顯示 `not registered`**。若要穩定開機自啟，建議改以**系統管理員身分**執行（詳見 [第九節排錯](#sec-9)）。

<a id="sec-2-b"></a>
### 方式 B：僅限本次登入期間的背景服務
適合「今天暫時想用，不想設成開機自啟」的情境。

```powershell
agy remote-control start --session
```

- 可搭配 `--name "名稱"` 使用。
- 關閉終端機或鎖定螢幕（`Win + L`）時仍會運作；一旦**登出 Windows、關機或重新開機**即自動停止，下次開機不會自動啟動。

<a id="sec-2-c"></a>
### 方式 C：單次工作階段連線（不啟用背景常駐）
適合只針對「目前這一個 CLI 對話」開啟遠端操控。

- **啟動 CLI 時直接開啟**：
  ```powershell
  agy --remote-control
  ```
- **在已開啟的 `agy` 對話中即時開啟**：
  直接於對話輸入：
  ```text
  /remote-control
  ```
  （或 `/remote-control on`）
- 離開該 CLI 工作階段後，連線即自動中斷。

---

<a id="sec-3"></a>
## 三、桌機端設定：Antigravity App（桌面應用程式）

確認桌機版 **Antigravity App** 已更新至支援版本（個人帳號 `2.11.0+`、工作帳號 `2.40.0+`）並登入與手機相同的 Google 帳號：

1. 開啟桌機版 **Antigravity App**。
2. 打開設定：按快捷鍵 **`Ctrl + ,`**（macOS 為 `Cmd + ,`），或點擊左側欄最下方的 **Settings**。
3. 在設定左側的 **System** 區塊中點選 **Environments**。
4. 在 **Remote Control** 區塊將 **Enable Remote Control** 開關打開。
5. （建議）在 **Device name** 輸入自訂裝置名稱（例如 `msidesktop-app`），方便在手機上與 `agy` CLI 的裝置名稱區分。
6. 連線與配對：
   - 個人帳號登入同帳號後會自動出現在手機裝置清單中，也可掃描設定頁旁的 **QR Code** 或複製裝置連結。
   - **快捷入口**：也可以在進行中對話的右上角標題列選單（**`⋮`**）直接開啟 Remote Control。

---

<a id="sec-4"></a>
## 四、桌機版 Antigravity IDE（獨立編輯器版）說明

根據官方支援清單，目前可作為 Remote Control 主機的僅有 **Antigravity App**、**Antigravity CLI (`agy`)** 與 **Googlebook**，**獨立版 Antigravity IDE 本身沒有內建 Remote Control 功能**。

<a id="sec-4-workaround"></a>
### 實用替代做法
- 由於專案檔案都在同一台桌機硬碟上，可以在 **Antigravity IDE** 開著專案寫程式，同時讓桌機的 **Antigravity App** 或 **已連上的 `agy` CLI** 指向**同一個專案資料夾**。
- 透過手機下指令進行程式修改或測試時，結果會直接寫回本機檔案，回到 Antigravity IDE 即可即時看到更新。

---

<a id="sec-5"></a>
## 五、手機端連線步驟

1. 在手機開啟 **Antigravity App**，登入與桌機**相同的 Google 帳號**。
2. **個人帳號**：登入後會自動同步裝置清單，直接點選桌機名稱即可連線。
3. **企業／Workspace 帳號（Business）**：
   - 在桌機終端機執行：
     ```powershell
     agy remote-control pair
     ```
     （若終端機不方便顯示 QR Code，可改執行 `agy remote-control pair --no-qr` 只輸出配對碼與連結）
   - 使用手機 Antigravity App 內建的 QR Code 掃描器掃描配對。
4. 連線成功後，可在手機 App 的 **`Settings > Connected machines`** 管理已連線的桌機與安全性設定。

> **網頁端備用入口**：除了手機 App，也可以在任何瀏覽器開啟 [antigravity.google](https://antigravity.google) 登入同帳號進行遠端操控。

---

<a id="sec-6"></a>
## 六、常用管理與維護指令（`agy` CLI）

| 目的 | 指令 | 說明 |
| :--- | :--- | :--- |
| **檢查狀態** | `agy remote-control status` | 查看背景服務是否運行、裝置名稱，以及（企業帳號）已配對裝置的編號 |
| **停止服務** | `agy remote-control stop` | 停止背景常駐服務並取消開機註冊 |
| **產生配對碼** | `agy remote-control pair` | 產生一次性配對 QR Code 與連結（企業／Business 帳號用；可加 `--no-qr`） |
| **解除裝置配對** | `agy remote-control unpair <編號>` | 依 `status` 顯示的編號移除已配對裝置（企業／Business 帳號用） |

<a id="sec-6-rename"></a>
### 如何修改裝置名稱（Rename）

- **`agy` CLI**：目前沒有單獨的 `rename` 子指令，請先停止再以新名稱重新啟動：
  ```powershell
  agy remote-control stop
  agy remote-control start --name "你的新名稱"
  ```
  - 若原本使用 `--session`，重新啟動時請一併加上 `--session`（`agy remote-control start --session --name "你的新名稱"`）。
  - 變更後可執行 `agy remote-control status` 確認新名稱已生效。
- **桌機版 Antigravity App**：直接於 **Settings > System > Environments > Remote Control** 修改 **Device name** 即可。

---

<a id="sec-7"></a>
## 七、資源與儲存空間須知

- **桌機端**：背景服務待機時幾乎不佔用 CPU，僅佔少量記憶體；實際資源消耗只發生於 Agent 執行編譯、測試或工具指令時。
- **手機端**：所有專案檔案與運算皆留在桌機端，手機僅接收對話文字、程式碼差異（diff）、Artifacts 預覽與系統原生推播通知，不會同步下載整個專案，也不會造成 App 資料暴增。

---

<a id="sec-8"></a>
## 八、手機遠端操控能力與使用限制

<a id="sec-8-can"></a>
### 可做到的事
- **雙向即時同步對話**：在手機輸入的指令會直接送到桌機既有的 session，桌機上 Agent 的思考、工具執行與輸出也會即時串流回手機。
- **權限審核與推播通知**：當 Agent 需要執行指令、改檔或聯網確認時，手機會收到系統原生推播通知，可直接點選允許／拒絕或回覆提問。
- **檢視程式碼差異（Diff）與 Git 狀態**：可逐行查看檔案變更（Review Changes）與目前 Git 分支／worktree 狀態。
- **查看計畫與 Artifacts**：可檢視實作計畫（Plan）、報告文件與截圖預覽。
- **切換設定**：可直接在手機切換 AI 模型、思考強度（effort），或針對該遠端對話調整權限模式。
- **完整沿用桌機環境**：所有運算都在桌機執行，直接使用桌機原本的檔案、環境變數、憑證、建置工具與 MCP 工具。

<a id="sec-8-limits"></a>
### 使用限制與注意事項
- **不是遠端桌面，無法操作 Windows GUI 視窗**：無法像 TeamViewer / AnyDesk 一樣點擊桌機上的其他軟體；若觸發 Windows UAC 系統管理員彈窗、本機瀏覽器 OAuth 登入視窗或 CAPTCHA 驗證，手機端無法協助點擊。
- **無法直接操控 IDE 介面**：不能控制獨立版 Antigravity IDE、VS Code 或 JetBrains 的編輯器介面（如分頁、游標、內建除錯器 UI），僅能透過本機檔案與指令間接協作。
- **依賴桌機開機與連線狀態**：桌機關機、休眠、斷網，或 `agy remote-control` 背景服務中止時即會離線，無法在手機端離線續跑。
- **桌機 `localhost` 無法直接於手機開啟**：若 Agent 在桌機啟動本機網頁伺服器（如 `http://localhost:3000`），手機瀏覽器無法直接連線，需另開對外 tunnel 或請 Agent 截圖／檢查回報。
- **操作定位偏向「指揮與審核」**：受限於手機螢幕，適合下達任務、追蹤長任務進度、審核 Plan／Diff 與點選權限確認，不適合在手機上手動逐行大改程式碼。

---

<a id="sec-9"></a>
## 九、簡易排錯

1. **手機看不到桌機**：
   - 在桌機執行 `agy remote-control status` 確認服務為運行中。
   - 確認桌機（`agy login`）與手機登入的是**同一個 Google 帳號**。
   - 執行 `agy update` 確認 CLI 已達最低版本需求。
2. **企業帳號無法連線**：
   - 確認管理員已在 Gemini Admin Console 開啟 Remote Control。
   - 確認已執行 `agy remote-control pair` 完成裝置配對。
3. **重開機進入 Windows 後，手機仍顯示 offline（且 `status` 顯示 `Daemon status: not registered`）**：
   - **常見原因**：先前是在**非系統管理員**終端機執行 `agy remote-control start`，導致程式退回寫入「登入登錄檔（Registry Run key）」而非正式的 Windows 排程／系統服務。這種模式只會在登入當下觸發一次，若當時網路尚未就緒或背景程序因自動更新／異常中止，不會自動重啟，且 `agy remote-control status` 會顯示 `not registered`。
   - **一勞永逸解法（推薦）**：改用**「以系統管理員身分執行（Run as administrator）」**開啟 PowerShell 或 CMD，執行：
     ```powershell
     agy remote-control stop
     agy remote-control start --name "你的桌機名稱"
     ```
     完成後再執行 `agy remote-control status`，確認不再出現權限警告且服務為運行中。
   - **臨時恢復連線**：若當下不想開系統管理員視窗，可先直接執行 `agy remote-control start --name "你的桌機名稱"` 立即恢復 online。
