---
name: mail-unclassified-fix
description: 收件匣有信沒被郵件分類器分類（或分錯資料夾）時，查出原因、修規則或程式、回測、讓信重新分類並回報；也用於「把某類信以後都歸到某資料夾」這種新增／調整分類規則的要求。使用者說「收件夾有信沒被分類」「這封又沒分類到」「社團信沒被分類」「把○○的信歸類到 broadcast」「新郵件分類錯了」或類似語句時使用。可疑郵件沒被攔到請用 suspicious-miss-fix。
---

# 收件匣未分類／分錯：查原因、修正、重新分類

專案根目錄：`C:\Users\tingsung\Desktop\trash\ai-agent-mini-program\Claude\outlookop`（以下相對路徑都從這裡算）。
腳本一律從 Bash 用 `pwsh -NoProfile -ExecutionPolicy Bypass -File <腳本>` 執行。遵守 `CLAUDE.md`：每個改動郵件的動作都要有紀錄、可復原；回覆最後列「實際改動」。

## 1. 看現況（唯讀）
- `tools\Show-InboxHistory.ps1`：收件匣每封信、寄件者過去歸檔到哪、分類器的判斷。
- `紀錄\<yyyy-MM>\分類紀錄.csv` 最後幾列：每封信的「規則／判斷依據／動作／學習建議」。
- 信如果已被搬走（分錯資料夾），從 `操作紀錄.csv` 找操作ID與復原資訊。
- 要看標頭、旗標、類別、收件人：寫一次性腳本到 scratchpad 讀（`PropertyAccessor` 0x007D001F、`FlagStatus`、`Categories`、`Recipients`）。

## 2. 判斷原因（對照清單）
| 分類紀錄顯示 | 常見原因 | 修法 |
|---|---|---|
| 沒有符合的規則（有學習建議） | 規則沒涵蓋這個寄件者／主旨 | 加規則條件（`rules.json`） |
| 沒有符合的規則，但寄件者明明在清單 | 寄件地址解析錯（舊式 `/cn=<32碼>-<帳號>`、帳號含「-」）、GAL 查不到部門 | 修 `Classify-Inbox.ps1` 的 `Get-SenderInfo`／`Get-SenderDepartment` |
| 社團信沒被丟棄 | 主旨括號寫法不同（【】[]［］）、新社團名 | 擴充 R2 的 SubjectRegex／社團名 |
| 略過：已標旗標 | 使用者自己標的會略過；寄件者設的（標頭 `X-Message-Flag`）照常分類 | 確認是哪一種；必要時修判斷 |
| 略過：已有類別「可疑郵件」 | 可疑檢查和分類器同時在跑 | 通常不用處理，信最後在「可疑郵件待審」 |
| 分到錯的資料夾 | 規則太寬（例如 god 子字串、部門規則） | 加排除條件或改順序 |
| 學習建議指向某資料夾、但使用者要別的 | 使用者偏好 | 照使用者說的 |

先跟使用者確認「這封該去哪」：使用者已明說目的地就照做；沒說就照 `CLAUDE.md`「收件匣分類計畫」提出建議再做。只要求評估時不動手。

## 3. 修改前後回測
- 修改前先回測目標資料夾與可能受影響的資料夾，記下「分到同一資料夾」的封數：
  `tools\Test-RulesBacktest.ps1 -Targets '2026|broadcast','2026|acs sw'`（或 `mail-classifier\Classify-Inbox.ps1 -Backtest -StorePath <pst> -Folder <資料夾>`）。
- 部門規則先用 `tools\Get-DepartmentMailStats.ps1 -Department <部門> -ExpectFolder <資料夾>` 看歷史分布。
- 修改：`mail-classifier\rules.json`（新規則寫 `From` 說明日期與起因）或 `Classify-Inbox.ps1`（存 UTF-8 含 BOM、改完做語法檢查）。
- 修改後再回測同樣的資料夾，回報：分對封數的變化、新增會被分到別處的信（逐封列出）。有新的誤分要先問使用者能不能接受。

## 4. 讓信重新分類
- 信還在收件匣：`tools\Invoke-Reclassify.ps1 -SubjectMatch '<主旨正規表示式>'`（由排程搬信、寫紀錄、可復原）。
- 信已被分錯搬走：用 `Undo-MailOp.ps1 -OpId <操作ID>` 搬回收件匣（先不加 `-Apply` 預覽），再照上一行重新分類；或用 `tools\Move-MailWithLog.ps1`（只處理收件匣）。
- 確認分類紀錄出現新的一列、收件匣封數變化。

## 5. 收尾
- 更新 `mail-classifier\README.md`（規則表／比對條件表）與 `CLAUDE.md`（郵件分類模組的規則摘要、已知問題或坑）。
- 照 Git 規則直接 commit（只加相關檔案、繁體中文訊息、不 push）。
- 用到的一次性腳本留在 scratchpad 即可；會重複用的放 `tools\` 並更新 `tools\README.md`。

## 6. 回報（繁體中文）
1. 原因（一兩句，講清楚是哪個環節）。
2. 修正內容與回測結果（前後封數、誤分清單）。
3. 重新分類結果（主旨 → 目的地）。
4. 「實際改動」：郵件（從哪到哪、操作ID、可復原）、檔案、state.json（不進 git）、commit 編號（未 push）；沒動的寫明（排程、`D:\msimail\`）。
