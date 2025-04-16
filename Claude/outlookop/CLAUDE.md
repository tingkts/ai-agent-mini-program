# outlookop 專案規則（給 Claude Code）

Outlook 自動化：可疑郵件檢查（`suspicious-mail\`）與郵件分類（`mail-classifier\`）兩個獨立模組，各有排程；共用工具在本資料夾根目錄與 `tools\`。

## 記憶與對話原文（重要）
- **本專案不使用 Claude Code 的 memory**（`~\.claude\projects\...\memory\`）。外層 `ai-agent-mini-program` 的 memory 是公用的，其他專案的 session 也會讀到，使用者不要本專案的內容寫在那裡。**要記住的事一律寫進本檔**（`CLAUDE.md`），寫完照 Git 規則 commit。
- **對話原文**（不複製到本目錄）：
  - 建立本專案的 session `de5180b1-631b-45bc-9b8d-2142326d44d2`（2026-12-07 起）：`C:\Users\tingsung\.claude\projects\C--Users-tingsung-Desktop-workspace-outlook--\de5180b1-631b-45bc-9b8d-2142326d44d2.jsonl`。session 是在已不存在的舊資料夾 `C:\Users\tingsung\Desktop\workspace\outlook操作` 開始的，所以存在這個舊 key 下；resume 時會接續寫這個檔。`claude -r` 在本目錄可能列不出來，可用 `claude -r de5180b1-631b-45bc-9b8d-2142326d44d2`。檔案很大，用 Grep 搜關鍵字再讀附近段落。
  - 已匯出的對話：`conversation-export-2026-12-09-12-58-20.md`（本目錄）。

## 語言
- 一律用繁體中文回覆（程式碼、路徑、專有名詞除外）。

## 郵件與 D:\msimail\ 操作（最重要）
- 對任何郵件夾的郵件新增、刪除、修改、移動，資料夾、PST、Outlook 規則、Outlook 類別的變更，以及 `D:\msimail\` 下任何檔案操作，**每一筆都要**用 `Write-OpLog.ps1` 寫入 `紀錄\<yyyy-MM>\操作紀錄.csv`，在做的當下就寫（`-Actor Claude -Category <郵件|郵件資料夾|PST|Outlook規則|Outlook類別|檔案> -Action <新增|刪除|修改|移動|複製|改名> -Target … -From … -To … -Note …`）。
- 會改動郵件（或規則、類別）的動作一定要附 `-UndoInfo`，讓 `Undo-MailOp.ps1` 能復原（支援 type：`move`〔entryId/storeId＝搬後位置、origFolderId/origStoreId〕、`ruleEnabled`、`categoryDelete`）。使用者要求：**每次分類都有 log、每個改動郵件的動作都能復原**。
- `D:\msimail\` 只放 Outlook 標準郵件檔（.pst）；自己產生的檔案（紀錄、備份、JSON、腳本、說明）一律放本專案資料夾或 scratchpad，絕不寫到 `D:\msimail\`。
- 每次回覆都要列出「實際改動」：改了什麼、從哪到哪、前後封數；沒有改動也要明說。唯讀查詢不用寫 log。
- 紀錄檢視：`Review-Logs.cmd`（三種紀錄逐月放 `紀錄\<yyyy-MM>\`；確認狀態存同月份 `已確認.json`，不要改 CSV）。

## 指令
- 使用者說「**立刻執行**」：不要問，直接執行 `tools\Invoke-RunNow.ps1`（先「Outlook 可疑郵件檢查」→ 跑完再「Outlook 郵件分類」），並回報前後變化。
- 使用者說「**紀錄已確認**」「紀錄我看過了」等（或對此回答同意）：執行專案 skill `logs-confirm-all`（`.claude\skills\logs-confirm-all\`）。**不要自己寫 `已確認.json`**（2026-12-11 自己寫過，使用者覺得 UI 怪而要求還原）；跑完看比對結果（只能新增）與截圖再回報。測試時用 `-LogRoot` 指向複本，不要標到使用者還沒看的新紀錄。
- 使用者說「**請列出未確認的紀錄**」等：執行專案 skill `logs-list-unconfirmed`（`.claude\skills\logs-list-unconfirmed\`，用 `tools\Show-UnconfirmedLogs.ps1`，唯讀），照 skill 的表格格式回報。
- 使用者要分類收件匣：照下方「收件匣分類計畫」。
- 只要求評估或計畫時，不要動手實作。
- 匯出對話：照全域 skill `export-conversation`。這是唯一的例外：略過清單（`conversation-export-skips.md`）和匯出歷史（`export-history-<session-id>.md`）照 skill 的做法放在**該 session 自己的 memory**，也就是 session 原文旁邊的 `memory\`。session `de5180b1…` 的位置是 `C:\Users\tingsung\.claude\projects\C--Users-tingsung-Desktop-workspace-outlook--\memory\`，不在公用 memory，不用搬進本檔。

## 專案位置與歷史
- 2026-12-10 從 `C:\Users\tingsung\Desktop\workspace\outlook操作` 搬到 `C:\Users\tingsung\Desktop\trash\ai-agent-mini-program\Claude\outlookop`，不再有自己的 git，由外層 `ai-agent-mini-program` repo 管理（GitHub remote，main）。兩個排程的動作路徑、`suspicious-mail\config.json` 的 LogDir 都已指向新位置。
- PST 在 `D:\msimail\`，每年一個（`2026.pst` 顯示名稱「2026」）；2026-12-07 建了 `2027.pst`（資料夾仿 2026：acs sw、broadcast、acs sw ai agent codex cluade〔cluade 拼法照原名〕）。ms5586 專案 PST：`2025-10：ms5586-barco-god-mtk-g520-mt8371-android15-mdep`，郵件資料夾只有 `android-15/14`。
- Outlook 原本 14 條規則：2026-12-09 11:53 全部**停用（未刪除）**，改由郵件分類模組取代；停用前內容在 `Outlook規則備份-停用前-2026-12-09.json`。要回到舊規則：`Undo-MailOp.ps1 -Since '2026-12-09 11:53' -Actor Claude -Apply`（先不加 -Apply 預覽）並停止分類排程。使用者有意 2027 年把目的地改到 `\\2027\`，尚未要求執行。

## 可疑郵件檢查模組（suspicious-mail\）
- 排程「Outlook 可疑郵件檢查」每 5 分鐘（只在登入時、conhost --headless + Windows PowerShell 5.1）；2026-12-09 10:51 起 **Live**：可疑信搬到信箱根目錄「可疑郵件待審」並加「可疑郵件」類別，每步寫操作紀錄。本機計分、門檻 5、不送外部服務。
- 2026-12-09 新增「來路不明行銷信」6 項訊號（第一次出現網域 +2、大量寄送標頭 +2、隱藏填充字元≥20 +3、連結全不指向寄件者 +2、連結帶不相干品牌 +3、廣告字眼 +2），起因是 Hong Seh Motors 的 Mailchimp 廣告得 0 分。已知網域快取 `known-senders.json`。白名單加 getgitguardian.com；釣魚字眼加「帳戶安全」等。回測 2,591 封正常信 0 誤判，自我測試 10/10。
- 誤判時加 `TrustedDomains` 或調關鍵字（`config.json`）。坑：公司 Trend Micro IMSVA 改寫信件，第一關 dkim=fail 是假的 → 以 DMARC 為準。
- 手動控制：`suspicious-mail\Control-MailCheck.cmd`（Start/Stop/Status/RunNow）。每次約 0.6 秒、峰值約 92 MB。

## 郵件分類模組（mail-classifier\）
- 排程「Outlook 郵件分類」每 5 分鐘、排在可疑檢查後 1 分鐘，只處理可疑檢查已看過的信；2026-12-09 11:53 起 **Live**。規則在 `rules.json`，`{year}` 依收信年份。
- 規則：
  - R1 ms5586 專案 → ms5586 PST `android-15/14`：主旨「MS5586 commit code」、github 通知＋主旨 ms5586、「MTK Genio Platform(SAC)」＋內文 G520 標記、主旨「Jira ticket」＋內文「CGO-」（12-10）、寄件者在群組 `ms5586-barco-god-membergroup`（rules.json `Groups`，依「1216 Release Test」信的寄件者／收件者／副本 7 人）且主旨或內文含 ms5586（含 MS-5586 等）或 god（12-11）。
  - R2 丟棄 → 刪除的郵件（可復原）：社團名、`【〇〇社】`類主旨（括號【】[]［］，12-11 擴充）、MSI IT Daily News。
  - R3 broadcast：12 個公告帳號＋寄件者部門（GAL）為「行政服務部」「行銷處」（12-11）。
  - R4 broadcast：公告關鍵字（醫務室、【福委會、【伙委會、【提醒】等）。R5 AI 工具 → `acs sw ai agent codex cluade`。R6 Redmine/GitLab → acs sw。
- 比對條件：SubjectContains、SubjectRegex、BodyContains、BodyOrSubjectContains、SenderIn、SenderDomain、SenderDepartment（查 GAL，只查內部寄件者）、SenderInGroup。
- 學習建議：統計今年／去年 PST 寄件者→資料夾，≥5 封且 ≥90% 才建議，只寫紀錄不搬。
- 已知問題：
  - broadcast 回測固定有 3 封 MSIHR「2026 年度團體保險／海外旅遊平安險」會被分到 `\\2025\broadcast`（2025 年收信），非新規則造成，未處理。
  - R1 的「god」是不分大小寫的子字串比對；acs sw 有 3 封內文提到專案的信回測會被歸到專案，使用者同意維持主旨＋內文都比對。
  - `Undo-MailOp.ps1` 的 categoryDelete 復原尚未實際執行過。2026-12-11 刪除 6 個沒在用的類別（?、pcie設置、快充 PD、5G module、repo URL、my tasks），操作 ID 在 2026-12 操作紀錄。
- 坑：state.json 偶爾被別的程序佔用 → 寫入已加重試。
- 坑：舊式 Exchange 地址 `/cn=<32 位十六進位>-<帳號>` 的帳號可能含「-」（如 `appliedai-service`）。原本切在最後一個「-」只剩 `service` 而比對不到；2026-12-11 改成只去掉 32 位編號。

## 收件匣分類計畫（使用者請我手動分類收件匣時）
- 目的地在當年度 PST（2026 年 `\\2026\...`，2027-01-01 起 `\\2027\...`）：
  - 公司公告／行政通知 → `broadcast`（行政服務部、福委會、伙委會、MSIHR、人資發展部、globalflow、醫務室、智慧財產權週報、BAN運籌一課、AppliedAI、Corporate Marketing 等）。
  - AI 工具通知（anthropic.com、claude.com、linear.app，含一次性登入連結，使用者要保存）→ `acs sw ai agent codex cluade`。
  - 部門／同事工作信、Redmine、gitlab → `acs sw` 或對應專案 PST；但**直接寄給使用者、需要回覆處理的信留在收件匣**（收件匣當待辦）。
  - ms5586 / G520 / BARCO / MTK Genio → ms5586 PST `android-15/14`。
  - 垃圾信 → 垃圾郵件資料夾；可疑釣魚信建議轉 IT，不自行刪。
- 流程：先列每封信（時間、寄件者、主旨）與建議分類表，等使用者確認再搬（除非使用者明說直接做）；保留已讀狀態；不刪除、不封鎖、不改規則，除非使用者要求；搬完回報。可先用 `tools\Show-InboxHistory.ps1` 看寄件者過去歸檔。

## 分類規則調整
- 改規則前後都要回測（`Classify-Inbox.ps1 -Backtest -StorePath <pst> -Folder <資料夾>`，或 `tools\Test-RulesBacktest.ps1` 一次多個資料夾），回報分對數變化與會被分錯的信。評估部門規則用 `tools\Get-DepartmentMailStats.ps1`。
- 要讓某封信重新分類：`tools\Invoke-Reclassify.ps1 -SubjectMatch <主旨>`。手動搬信用 `tools\Move-MailWithLog.ps1`（自動寫 log＋復原資訊）。
- 其他工具見 `tools\README.md`；需要新工具時先看那裡，寫好後也放進 `tools\`。

## Git
- 有需要納入 git 的修改（程式、規則、README、skill、本檔等）就**直接 `git commit`，不用先問**；只加相關檔案，訊息用繁體中文。回報時寫出 commit 編號。
- **不可 push**，推送由使用者自己決定（repo 內容含同事姓名與郵件主旨）。使用者常把我的 commit squash 進他自己的 commit 再推，所以本機和 GitHub 出現分岔是正常的，不要自行處理。
- `紀錄\`、`state.json`、`run.log` 等 gitignore 的檔案不 commit；外層 repo 裡不是自己建立的檔案（例如 `Antigravity\calendaralarm\`）不要碰。

## 環境注意
- `.ps1` 存成 UTF-8 **含 BOM**（Windows PowerShell 5.1 才讀得懂中文）；`.cmd` 裡不要寫中文。
- **之後還會用到的東西不要放 TEMP／scratchpad**（會被系統清掉）：可重複用的腳本放 `tools\`；備份、截圖、資料放本專案（紀錄相關放 `紀錄\`，其他放 `封存\`，兩者都 gitignore）。scratchpad 只放用完即丟的東西；做完一件事前檢查有沒有該留的還在 scratchpad。2026-12-11 已把 session `de5180b1` 的 scratchpad 與背景工作輸出整份搬到 `封存\`（說明見 `封存\README.md`），`logs-confirm-all` 的備份與截圖改放 `紀錄\確認備份\`。
- Claude Code 的 PowerShell 工具不穩時，把腳本寫到 scratchpad，用 Bash 執行 `pwsh -NoProfile -ExecutionPolicy Bypass -File <腳本>`，腳本開頭設 `[Console]::OutputEncoding=[Text.Encoding]::UTF8`。
- Outlook COM：`MailItem.Move` 會回傳新物件，搬移前先記下需要的欄位；Exchange 寄件者常拿不到 `GetExchangeUser()`，舊式地址是 `/cn=<編號>-<帳號>` 或 `/cn=<帳號>`。
