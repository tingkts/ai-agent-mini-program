# Outlook 可疑郵件檢查（背景排程）

自動檢查 Outlook 收件匣的新信，把判定為**垃圾、惡意或來路不明**的信搬到「可疑郵件待審」資料夾。

- 由 **Windows 工作排程器**每 5 分鐘執行一次，不需要開著 Claude Code。
- 判斷**全部在本機進行**，信件內容不會傳到任何外部服務。
- 只處理**收件匣**，只搬移、不刪信，每個動作都留紀錄。

目前狀態：**正式啟用**（2026-12-09 10:51 起）。

---

## 目錄

1. [運作流程](#運作流程)
2. [檔案說明](#檔案說明)
3. [開始／停止排程](#開始停止排程)
4. [判斷方式](#判斷方式)
5. [被判可疑的信會怎樣](#被判可疑的信會怎樣)
6. [紀錄檔](#紀錄檔)
7. [誤判怎麼辦](#誤判怎麼辦)
8. [設定檔 config.json](#設定檔-configjson)
9. [測試](#測試)
10. [資源用量](#資源用量)
11. [排程設定細節](#排程設定細節)
12. [疑難排解](#疑難排解)
13. [完全移除](#完全移除)

---

## 運作流程

```
每 5 分鐘（工作排程器）
  │
  ├─ Outlook 沒開？ ──→ 直接結束（不會在背景啟動 Outlook）
  │
  ├─ 讀取收件匣「上次檢查之後」收到的新信（已檢查過的不重複處理）
  │
  ├─ 每封信在本機計分（驗證結果、寄件者、附件、連結、內容）
  │
  ├─ 分數 < 5 ──→ 不動
  │
  └─ 分數 ≥ 5 ──→ 加上「可疑郵件」類別
                 → 搬到「可疑郵件待審」
                 → 寫 ..\紀錄\<月份>\可疑信件紀錄.csv、操作紀錄.csv、run.log
                 → 右下角跳 Windows 通知
```

---

## 檔案說明

本資料夾：`C:\Users\tingsung\Desktop\trash\ai-agent-mini-program\Claude\outlookop\suspicious-mail\`

| 檔案 | 用途 |
|---|---|
| `Check-SuspiciousMail.ps1` | 主程式（排程呼叫它） |
| `config.json` | 設定：模式、門檻、目的地、白名單、關鍵字 |
| `Control-MailCheck.cmd` | **雙擊**開啟控制選單（開始／停止／立刻檢查／狀態） |
| `Control-MailCheck.ps1` | 控制選單的實際程式 |
| `run.log` | 執行紀錄、錯誤、開始／停止紀錄（超過 1 MB 自動換成 `run.log.old`） |
| `state.json` | 上次檢查時間、已檢查過的信（避免重複處理），**不要手動改** |
| `known-senders.json` | 已知寄件者網域（你過去歸檔過、寄過信去的外部網域），判斷「第一次出現」用；程式自動產生，每 24 小時重建（約 13 秒） |
| `README.md` | 本說明 |

上一層（工作目錄 `C:\Users\tingsung\Desktop\trash\ai-agent-mini-program\Claude\outlookop\`）：

| 檔案 | 用途 |
|---|---|
| `..\紀錄\<月份>\可疑信件紀錄.csv` | 每封被判可疑的信：時間、寄件者、主旨、分數、原因、處理動作 |
| `..\紀錄\<月份>\操作紀錄.csv` | 所有對郵件／資料夾的實際改動（建資料夾、加類別、搬信） |
| `Write-OpLog.ps1` | 寫操作紀錄的共用工具 |

> 兩個 CSV 都是含 BOM 的 UTF-8，用 Excel 直接開中文不會亂碼。

---

## 開始／停止排程

### 方法一：雙擊（建議）

雙擊 `Control-MailCheck.cmd`，會出現：

```
排程狀態：執行中（已啟用，每 5 分鐘檢查）
上次執行：2026/12/9 上午 11:03:06（結果 成功）
下次執行：2026/12/9 上午 11:07:34
Outlook：開著
模式：正式（可疑信搬到「可疑郵件待審」）

最近紀錄：
  ...

1. 開始    2. 停止    3. 立刻檢查一次    4. 重新整理狀態    0. 離開
請選擇:
```

| 選項 | 作用 |
|---|---|
| 1 開始 | 啟用排程，恢復每 5 分鐘檢查 |
| 2 停止 | 停用排程（正在跑的那次也會中止）。**設定與紀錄都保留**，隨時可再開始 |
| 3 立刻檢查一次 | 不等 5 分鐘，馬上檢查（排程須為開始狀態） |
| 4 重新整理狀態 | 重新顯示狀態 |

### 方法二：命令列

```bat
Control-MailCheck.cmd Status    :: 查看狀態
Control-MailCheck.cmd Stop      :: 停止
Control-MailCheck.cmd Start     :: 開始
Control-MailCheck.cmd RunNow    :: 立刻檢查一次
```

每次開始／停止／立刻檢查，都會在 `run.log` 記一行 `[控制]`。

---

## 判斷方式

每封信計分，**滿 5 分**就判定為可疑。

### 加分項目

| 類型 | 檢查項目 | 分數 |
|---|---|---|
| 寄件者驗證 | DMARC 驗證失敗 | +5 |
| | SPF 驗證失敗（DMARC 沒有通過時才看） | +3 |
| | SPF softfail | +1 |
| | DKIM 驗證失敗（DMARC 沒有通過、且沒有任何一關 DKIM pass 時才看） | +2 |
| 公司閘道判定 | Trend Micro 判定為垃圾信（`X-TM-AS-Result: Yes`） | +5 |
| | Exchange 垃圾分數 SCL ≥ 5 | +5 |
| 冒充 | 網域仿冒 MSI／Microsoft（例如 `rnsi.com`、`msi-com.net`） | +5 |
| | 外部寄件者名稱像公司或系統（MSI、微星、IT Support、HR、人資、Admin、Microsoft、Outlook、信箱…） | +4 |
| | 回信地址（Reply-To）網域跟寄件者不同 | +2 |
| | 免費信箱（gmail、yahoo、hotmail、qq、163…） | +2 |
| 附件 | 危險執行檔（`.exe` `.scr` `.js` `.vbs` `.bat` `.ps1` `.lnk` `.iso` `.img` `.one`…） | +6 |
| | 網頁型附件（`.html` `.htm` `.svg`） | +5 |
| | 含巨集的 Office 檔（`.docm` `.xlsm` `.pptm`…） | +5 |
| | 壓縮檔（`.zip` `.rar` `.7z`…） | +2 |
| 連結 | 連結直接用 IP 位址 | +3 |
| | 連結顯示的網址跟實際網址不同 | +3 |
| | 縮網址（bit.ly、reurl.cc、ppt.cc…） | +2 |
| 內容 | 釣魚常見字眼（驗證帳號、帳號將停用、密碼到期、信箱已滿、匯款、發票逾期、禮品卡…） | +3 |
| | 垃圾信常見字眼（求職、履歷、my resume、中獎、貸款、SEO 服務…） | +3 |
| **來路不明的行銷信**<br>（2026-12-09 新增） | 第一次出現的外部寄件者網域（你過去的歸檔、寄件備份裡都沒有） | +2 |
| | 大量寄送／行銷平台特徵（List-Unsubscribe、List-Id、Mailchimp、SendGrid…） | +2 |
| | 內文有大量隱藏填充字元（≥ 20 個，規避過濾器的手法） | +3 |
| | 3 個以上連結、而且全部不指向寄件者自己的網域 | +2 |
| | 連結主機帶有不相干的知名品牌（例如車商的信，連結卻是 `facebook.us18.list-manage.com`） | +3 |
| | 廣告字眼（rebate、discount、limited time、don't miss、優惠、限時、折扣…） | +2 |
| **陌生求職信**<br>（2026-12-14 新增） | 主旨或內文像求職信（application for the … position、applying for … engineer、dear hiring manager、attached is my resume…），或附件檔名含 resume／cv／履歷；2026-12-21 加人力仲介推銷（recruitment agency、provide … workers、manpower resource、worker's resume） | +3 |
| | 收件者和副本都沒有公司內的人（寄給別人、你是密件副本，群發的特徵） | +2 |
| | 沒有收件者也沒有副本（全部用密件副本群發；2026-12-21 新增，外部寄件者才算） | +2 |

### 白名單（不會被誤搬）

- **公司內部寄件者**（Exchange 內部帳號、`msi.com`、`msi.com.tw`）。
- **信任網域** `TrustedDomains`：anthropic.com、claude.com、linear.app、github.com、mattermost.com、microsoft.com、google.com。

白名單寄件者**只檢查危險執行檔附件**，其他項目一律不扣分。
但如果驗證失敗（例如有人偽造 `@msi.com` 寄件者），就不算白名單。

### 範例

| 信件 | 分數 | 原因 |
|---|---|---|
| gmail 寄來的求職信 | 5 | 免費信箱 +2、垃圾字眼「my resume」+3 |
| 「MSI IT Support」from `rnsi-com.net`，要你驗證帳號 | 23 | DMARC 失敗、仿冒網域、冒充名稱、IP 連結、網址不符、釣魚字眼 |
| 附件 `Invoice.pdf.exe` | 6 | 危險附件 |
| Hong Seh Motors 新加坡車商廣告（Mailchimp 寄送，驗證全部通過） | 14 | 第一次出現、Mailchimp、1242 個隱藏字元、連結全是追蹤網域、連結帶 facebook、廣告字眼 rebate |
| 「IBKR Support」from 亂碼網域，主旨〈請完成您的帳戶安全設定〉 | 5 | 釣魚字眼「帳戶安全」、第一次出現的網域 |
| gmail 求職信 2 封（2026-12-14，原本各 4 分漏掉） | 7、9 | 免費信箱、第一次出現、陌生求職信；其中一封寄給 candidel@singnet.com.sg、你是密件副本 |
| gmail 人力仲介信「Candidate Recommendation」（2026-12-21，原本 4 分漏掉，附 16 份履歷 PDF） | 9 | 免費信箱、第一次出現、陌生求職信（recruitment agency）、沒有收件者（密件副本群發） |
| Anthropic 登入連結、GitHub 通知 | 0 | 信任網域 |

### 為什麼以 DMARC 為準

公司的 Trend Micro 郵件閘道（IMSVA）會改寫信件，所以**第一關的 DKIM 幾乎都顯示 fail**，連正常信也一樣；後面公司主機的檢查才是 pass。
因此程式以 DMARC 結果為準，只要有任一關 DKIM pass，就不算 DKIM 失敗。

---

## 被判可疑的信會怎樣

1. 加上 Outlook 類別「**可疑郵件**」。
2. 搬到信箱根目錄的「**可疑郵件待審**」資料夾（第一次搬信時自動建立）。
3. 保留原本的已讀／未讀狀態。
4. 右下角跳出通知（寄件者、主旨、分數、原因）。

**不會**做的事：永久刪除、封鎖寄件者、點連結、開附件、回信。

> 為什麼不直接放「刪除的郵件」？公司 Exchange 可能會自動清空「刪除的郵件」，萬一誤判就救不回來。
> 如果還是想放那裡，把 `config.json` 的 `Destination` 改成 `"DeletedItems"`。

---

## 紀錄檔

### `可疑信件紀錄.csv`：每封被判可疑的信

| 欄位 | 範例 |
|---|---|
| 檢查時間 | 2026-12-09 10:57:23 |
| 模式 | Live |
| 收信時間 | 2026-12-09 09:59:11 |
| 寄件者／寄件地址 | st.sithu.st88@gmail.com |
| 主旨 | Resume for Site /Project Engineer Roles - available immediately |
| 分數 | 5 |
| 判斷原因 | 免費信箱 gmail.com；垃圾信常見字眼「my resume」 |
| 動作 | 已搬到 \\tingsung@msi.com\可疑郵件待審 |

### `操作紀錄.csv`：每一個實際改動

執行者寫「背景程式」，記錄三種動作：

| 動作 | 內容 |
|---|---|
| 郵件資料夾／新增 | 第一次自動建立「可疑郵件待審」 |
| 郵件／修改 | 加上「可疑郵件」類別 |
| 郵件／移動 | 從收件匣搬到「可疑郵件待審」，附分數與原因 |

### `run.log`：執行紀錄

只有在「有新信」「有可疑信」「出錯」「手動開始／停止」時才會多一行，所以沒新信時不會變動。
要確認排程有沒有在跑，看 `state.json` 的 `LastCheck`，或雙擊 `Control-MailCheck.cmd` 看「上次執行」。

---

## 誤判怎麼辦

**正常信被搬走：**
1. 用工作目錄的復原工具搬回收件匣（會一併移除「可疑郵件」類別，並寫操作紀錄）：
   ```powershell
   .\Undo-MailOp.ps1 -Actor 背景程式            # 列出可復原的操作，找到那封的操作ID
   .\Undo-MailOp.ps1 -OpId <操作ID> -Apply
   ```
   也可以手動從「可疑郵件待審」拖回收件匣。
2. 把寄件者網域加進 `config.json` 的 `TrustedDomains`，例如：
   ```json
   "TrustedDomains": ["anthropic.com", "claude.com", "...", "nxp.com"],
   ```
3. 存檔即可，下次檢查就會套用，不用重開排程。

**可疑信沒被抓到：**
- 把它特有的字眼加進 `PhishKeywords` 或 `SpamKeywords`，或調低 `Threshold`（不建議低於 4）。

---

## 設定檔 config.json

| 欄位 | 說明 | 目前值 |
|---|---|---|
| `Mode` | `Live` 正式搬信／`DryRun` 只記錄不搬 | `Live` |
| `Threshold` | 判定可疑的分數門檻 | `5` |
| `Destination` | 搬去的資料夾名稱（信箱根目錄下）；`DeletedItems` 表示「刪除的郵件」 | `可疑郵件待審` |
| `Category` | 加上的 Outlook 類別 | `可疑郵件` |
| `LogDir` | 紀錄根資料夾（底下逐月建資料夾） | 工作目錄 `紀錄` |
| `FirstRunLookbackHours` | 沒有 `state.json` 時，往回檢查幾小時 | `24` |
| `Notify` | 是否跳 Windows 通知 | `true` |
| `InternalDomains` | 公司網域 | msi.com、msi.com.tw |
| `TrustedDomains` | 信任網域（白名單） | 見上方 |
| `FreeMailDomains` | 免費信箱網域 | gmail.com、yahoo.com… |
| `ImpersonationNames` | 冒充用的名稱關鍵字 | MSI、微星、IT Support… |
| `DangerousExt` / `HtmlExt` / `MacroExt` / `ArchiveExt` | 附件副檔名分類 | |
| `LinkRewriterHosts` | 連結改寫服務（不當作網址不符） | safelinks、trendmicro… |
| `Shorteners` | 縮網址服務 | bit.ly、reurl.cc… |
| `PhishKeywords` / `SpamKeywords` | 釣魚／垃圾信字眼（不分大小寫） | |
| `JobApplyPatterns` / `JobAttachmentPattern` | 陌生求職信的正規表示式（主旨＋內文，已轉小寫）／附件檔名 | |

> 改完存檔即可生效。請保持合法 JSON 格式（逗號、引號）；格式錯誤時程式會在 `run.log` 記錯誤並略過該次檢查。

**暫時改回只記錄不搬信：** 把 `Mode` 改成 `"DryRun"`。

---

## 測試

都是**唯讀**的，不會寫紀錄也不會搬信。在本資料夾開 PowerShell 執行：

```powershell
# 自我測試：7 封模擬信（4 封可疑、3 封正常），只在記憶體中，不會建立郵件
powershell -ExecutionPolicy Bypass -File .\Check-SuspiciousMail.ps1 -SelfTest

# 用現有資料夾測誤判：列出會被判可疑的信
powershell -ExecutionPolicy Bypass -File .\Check-SuspiciousMail.ps1 -TestStorePath 'D:\msimail\2026.pst' -TestFolder 'broadcast'

# 測 Outlook 預設資料夾（6 = 收件匣、23 = 垃圾郵件、3 = 刪除的郵件），-ShowAll 連低分的也列出
powershell -ExecutionPolicy Bypass -File .\Check-SuspiciousMail.ps1 -TestDefaultFolder 6 -ShowAll
```

2026-12-09 的驗證結果：

| 測試 | 結果 |
|---|---|
| 2026.pst 的 broadcast、acs sw、acs sw ai agent codex cluade，共 946 封正常信 | 0 封誤判 |
| 自我測試 7 封模擬信 | 7 / 7 正確 |
| 實際收到的 gmail 求職信 | 正確判定並搬到「可疑郵件待審」 |

---

## 資源用量

2026-12-09 實測：

| 項目 | 每次檢查 | 平均負擔 |
|---|---|---|
| 執行時間 | 約 0.6 秒 | 每 5 分鐘只跑 0.6 秒 |
| CPU | 約 0.4 秒 | 約佔單一核心 0.1% |
| 記憶體 | 峰值約 92 MB，跑完立刻釋放 | 平常不佔用 |

有新信時會逐封分析，時間略長，一般仍在幾秒內。

---

## 排程設定細節

| 項目 | 設定 |
|---|---|
| 工作名稱 | `Outlook 可疑郵件檢查`（可在「工作排程器」程式庫根目錄看到） |
| 觸發 | 每 5 分鐘重複；登入 Windows 時也啟動並每 5 分鐘重複 |
| 執行身分 | 目前使用者，**只在登入時執行**，一般權限（不需系統管理員） |
| 執行方式 | `conhost.exe --headless` + Windows PowerShell 5.1（不會跳出黑色視窗） |
| 重疊執行 | 上一次還沒跑完就略過這次 |
| 逾時 | 單次最多 4 分鐘 |
| 電池 | 用電池時也執行 |

因為是 Windows 在跑：
- 關掉 Claude Code 也會照常檢查。
- 重開機後，登入時自動恢復。
- 電腦關機或睡眠時不檢查；醒來後第一次檢查會補查上次之後收到的信。
- Outlook 沒開時自動跳過。

---

## 疑難排解

| 狀況 | 處理 |
|---|---|
| 好像沒在檢查 | 雙擊 `Control-MailCheck.cmd` 看狀態是否為「已停止」，是的話選 1 開始；確認 Outlook 有開 |
| 「上次執行」結果不是「成功」 | 看 `run.log` 最後幾行的錯誤訊息 |
| `run.log` 出現「判斷失敗」 | 通常是某封特殊格式的信讀不到欄位，該封會略過，其他信照常處理 |
| 第一次搬信時 Outlook 跳出安全性提示 | 允許即可（程式透過 Outlook 介面操作郵件） |
| 想重新檢查某封已檢查過的信 | 請 Claude 處理（需要調整 `state.json`），不建議手動改 |
| 修改 `.ps1` 後中文變亂碼或出錯 | `.ps1` 必須存成 **UTF-8 含 BOM**（Windows PowerShell 5.1 才讀得懂中文） |
| 修改 `.cmd` 後出錯 | `.cmd` 裡不要寫中文（cmd 會誤解析） |

---

## 完全移除

```powershell
Unregister-ScheduledTask -TaskName 'Outlook 可疑郵件檢查' -Confirm:$false
```

之後可以刪掉本資料夾。「可疑郵件待審」資料夾和裡面的信不會被自動刪除，請自行處理。
