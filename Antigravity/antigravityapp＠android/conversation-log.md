# 對話記錄：Antigravity 手機 App 連線桌機 `agy` CLI

- **日期**：2026-12-23
- **工作目錄**：`C:\Users\tingsung\Desktop\trash\ai-agent-mini-program\Antigravity\antigravityapp＠android`

---

## 提問標題清單

1. [如何讓手機的 Antigravity App 連結桌機上的 `agy` CLI？](#q1)
2. [背景常駐服務會很消耗電腦資源嗎？手機 App 會吃資源或資料暴增嗎？](#q2)
3. [`agy remote-control start --session` 是什麼意思？什麼是「本次登入」？](#q3)
4. [Double check 指令與指南的可靠性，並整理成操作手冊](#q4)
5. [把操作手冊匯出為文檔](#q5)
6. [執行 `agy remote-control start --name "msidesktopwindows11"` 出現 Warning，確認是否有成功？](#q6)
7. [如何讓手機 Antigravity App 連接桌機的 Antigravity App 與 Antigravity IDE？](#q7)
8. [再次核實 Antigravity App／IDE 資訊與指南的正確性，並提供官方證據](#q8)
9. [`agy remote-control start --name "我的桌機"` 命名後，如何修改裝置名稱（Rename）？](#q9)

---

## 完整對話內容

<a id="q1"></a>
### 1. 如何讓手機的 Antigravity App 連結桌機上的 `agy` CLI？

**提問：**
> 請問怎麼讓手機的 Antigravity app 連結我桌機上的 agy cli ?

**回覆摘要：**
可透過 `agy` 內建的 **Remote Control（遠端控制）** 功能安全連線（不需手動設定 Port Forwarding）：

1. **桌機端啟用 Remote Control**：
   - **方式 A（推薦，背景常駐服務）**：執行 `agy remote-control start`（可加 `--name "名稱"` 自訂裝置名稱，或加 `--session` 僅限本次登入期間）。
   - **方式 B（單次工作階段）**：啟動時執行 `agy --remote-control`。
2. **手機端連線**：
   - 開啟手機 Antigravity App 並登入與桌機**相同的 Google 帳號**，即可在裝置清單選擇桌機連線。
   - 若為 Google Workspace / 企業帳號（Business），需先由管理員於 Gemini Admin Console 啟用，並在桌機執行 `agy remote-control pair` 產生一次性 QR Code 掃描配對。
3. **常用指令**：`agy remote-control status`、`agy remote-control stop`、`agy remote-control unpair`；亦可透過瀏覽器開啟 [antigravity.google](https://antigravity.google) 遠端操控。

---

<a id="q2"></a>
### 2. 背景常駐服務會很消耗電腦資源嗎？手機 App 會吃資源或資料暴增嗎？

**提問：**
> 方式 A：啟動背景常駐服務（推薦）
> 請問這樣會很消耗電腦資源嗎？
> 手機上的 antigravity app 會不會也很吃資源，或是app的data暴增？

**回覆摘要：**
**兩邊都不會很吃資源，手機 App 的資料也不會暴增。**

- **桌機端**：背景常駐服務（daemon）待機時僅維持輕量加密連線，CPU 幾乎為 0%，僅佔少量記憶體；真正的資源消耗只來自 Agent 實際執行編譯、測試或指令時（與直接在桌機執行 `agy` 相同）。
- **手機端**：所有程式碼、檔案與運算都留在桌機端，手機 App 僅為遠端操控與檢視介面，通知透過系統原生推播發送；不會同步下載整個專案或依賴套件，只傳輸與快取對話文字、diff 與點開檢視的 Artifacts。

---

<a id="q3"></a>
### 3. `agy remote-control start --session` 是什麼意思？什麼是「本次登入」？

**提問：**
> • 預設會註冊為常駐服務；如果只想在本次登入期間執行（登出就停止），可以加上 --session：
> agy remote-control start --session 這是什麼意思？什麼是本次登入？

**回覆摘要：**
「本次登入」指的是**這一次登入 Windows 的期間**（從登入桌面開始，到登出 Windows、關機或重新開機為止）。

| 指令 | 行為差別 | 適合情況 |
| :--- | :--- | :--- |
| `agy remote-control start`（預設） | 註冊為**開機自動啟動**，重開機後仍自動在背景執行，直到手動執行 `stop`。 | 希望隨時可從手機連線，不想每次開機重打指令。 |
| `agy remote-control start --session` | **不設開機自啟**，僅在本次登入期間有效；登出 Windows、關機或重開機即停止。 | 僅想暫時使用，不想長期開機常駐。 |

（補充：加上 `--session` 後，關閉終端機或鎖定螢幕 `Win + L` 仍會持續運作，直到真正登出或關機／重開機才會停止。）

---

<a id="q4"></a>
### 4. Double check 指令與指南的可靠性，並整理成操作手冊

**提問：**
> 你再 double check 你上面給出的指令與 guide 都是經過驗證(去官方查詢過)的可靠訊息，然後整理成操作手冊。

**回覆摘要：**
已透過本機 `agy` CLI（`--help`）與官方文件（`antigravity.google`）雙重驗證並整理為完整操作手冊，涵蓋：
- **版本與帳號需求**：個人帳號需 CLI 1.1.18+（App 2.11.0+）；Google Workspace / Gemini Team 需 CLI 1.5.28+（App 2.40.0+）且管理員啟用；Gemini Enterprise 目前不支援；手機需 Android 14+ 或 iOS 26 / iPadOS 26+。
- **桌機端 3 種啟動方式**：背景常駐（`agy remote-control start`）、本次登入（`--session`）、單次工作階段（`agy --remote-control` 或對話內輸入 `/remote-control`）。
- **手機端連線與配對**：個人帳號自動同步；企業帳號使用 `agy remote-control pair`（可加 `--no-qr`）掃碼配對，並於 `Settings > Connected machines` 管理。
- **常用管理指令、資源須知與簡易排錯**。

---

<a id="q5"></a>
### 5. 把操作手冊匯出為文檔

**提問：**
> 把操作手冊匯出文檔好嗎？

**回覆摘要：**
已將驗證後的操作手冊匯出為 Markdown 文檔 `antigravity-remote-control-guide.md`。

---

<a id="q6"></a>
### 6. 執行 `agy remote-control start --name "msidesktopwindows11"` 出現 Warning，確認是否有成功？

**提問：**
> ```text
> C:\Users\tingsung>agy remote-control start --name "msidesktopwindows11"
> Instance name set to "msidesktopwindows11".
> Warning: not running as Administrator, so the daemon cannot be registered to start at boot.
> It will start when you log in instead. For start-at-boot, re-run `remote-control start` from an elevated (Run as administrator) prompt.
> Warning: failed to create logon task, falling back to a registry Run key: exit status 1 (output: ~: sQڡC)
> Remote-control daemon started.
> Signed in as: ting.skt.e@gmail.com
> Open https://antigravity.google.com and look for "msidesktopwindows11".
> ```
> 這樣子有成功嗎？

**回覆摘要：**
**有成功！** 最後三行顯示背景服務已啟動（`Remote-control daemon started.`）並已綁定帳號，現在即可於手機 Antigravity App 或瀏覽器 [antigravity.google.com](https://antigravity.google.com) 找到 `msidesktopwindows11` 連線。

- 中間兩行 Warning 是因為未以「系統管理員身分」開啟終端機，無法建立開機工作排程，因此 `agy` 自動改用備案寫入使用者登入啟動登錄檔（Registry Run key），代表改為「登入 Windows 後自動啟動」，功能不受影響。
- 可執行 `agy remote-control status` 再次確認即時狀態。

---

<a id="q7"></a>
### 7. 如何讓手機 Antigravity App 連接桌機的 Antigravity App 與 Antigravity IDE？

**提問：**
> `agy remote-control start --name "msidesktopwindows11"`
> 我已經用這個 command 讓我的手機的 antigravity app 可以連到我桌機的 agy cli 了。
> 接下來我也想讓手機 antigravity app 可以連接到桌機的 Antigravity 跟 Antigravity IDE，請問要怎麼做？

**回覆摘要：**
1. **桌機版 Antigravity App（支援，個人帳號需 2.11.0+）**：
   - 打開桌機版 Antigravity App 並登入同一個 Google 帳號。
   - 按 `Ctrl + ,`（或點左下角 **Settings**）→ **System** → **Environments** → **Remote Control** → 開啟 **Enable Remote Control**。
   - 建議在 **Device name** 取一個與 CLI 區分的名稱，接著用手機登入同帳號或掃描 QR Code 配對（亦可從進行中對話標題列選單 `⋮` 直接開啟）。
2. **桌機版 Antigravity IDE（獨立編輯器版，目前不直接支援 Remote Control 主機）**：
   - 替代做法：在 Antigravity IDE 開著專案，同時讓桌機的 Antigravity App 或已連上的 `agy` CLI 指向**同一個本機專案資料夾**，手機下指令修改的程式碼會直接寫回硬碟並即時反映在 IDE 中。

---

<a id="q8"></a>
### 8. 再次核實 Antigravity App／IDE 資訊與指南的正確性，並提供官方證據

**提問：**
> 以上一樣再次核實你給出的資訊跟guide 是正確的(官方查詢)，並給出證據

**回覆摘要：**
已透過官方文件（`antigravity.google`）、`agy` 內建官方參考文件（`references/ide.md` 與 `references/app.md`）以及本機 `agy --help` 實測完成核實：
- **Antigravity App 啟用路徑**：官方明確記載為 `Settings`（`Ctrl + ,` / `Cmd + ,`）→ `System` → `Environments` → `Remote Control` → `Enable Remote Control`，並支援 QR Code、裝置連結與對話標題列選單（`⋮`）。
- **主機端支援清單與版本**：官方僅列出 Antigravity Desktop App（`2.11.0+`；工作帳號 `2.40.0+`）、Antigravity CLI（`1.1.18+`；工作帳號 `1.5.28+`）與 Googlebook（`2026.11.30+`），未列入獨立版 Antigravity IDE。
- **帳號與行動端需求**：個人 Free / Plus / Pro / Ultra 皆支援；工作帳號限符合資格且管理員啟用的 Gemini Team 與 Workspace PAYG（不含 Gemini Enterprise 與獨立 Team 免費試用）；手機需 Android 14+ 或 iOS 26 / iPadOS 26+。

---

<a id="q9"></a>
### 9. `agy remote-control start --name "我的桌機"` 命名後，如何修改裝置名稱（Rename）？

**提問：**
> 我用以下 command 命名後
> `agy remote-control start --name "我的桌機"`
> 現在想改名子，請問怎麼 rename ？

**回覆摘要：**
`agy remote-control` 目前沒有單獨的 `rename` 子指令，需先停止再以新名稱重新啟動：
```powershell
agy remote-control stop
agy remote-control start --name "你的新名稱"
```
- 若原本使用 `--session`，重新啟動時請一併加上 `--session`。
- 改完後可執行 `agy remote-control status` 確認新名稱已生效；若是桌機版 Antigravity App，則可直接至 **Settings > System > Environments > Remote Control** 修改 **Device name**。
