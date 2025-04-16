# tools — 手動操作與檢查用的小工具

都用 `pwsh -NoProfile -ExecutionPolicy Bypass -File tools\<腳本> ...` 執行（Outlook 要開著）。
會改動郵件的工具都會寫 `紀錄\<yyyy-MM>\操作紀錄.csv` 並附復原資訊，可用 `Undo-MailOp.ps1` 復原。

| 腳本 | 用途 | 會改動？ |
|---|---|---|
| `Invoke-RunNow.ps1` | 「立刻執行」：先跑排程「Outlook 可疑郵件檢查」，跑完再跑「Outlook 郵件分類」，列出收件匣與三種紀錄的前後差異 | 由排程搬信（照常寫 log） |
| `Invoke-Reclassify.ps1 -SubjectMatch <正規表示式>` | 讓收件匣裡主旨符合的信重新分類（改完 rules.json 後用）：從 `mail-classifier\state.json` 的 Seen 移除再觸發分類排程 | 改 state.json；搬信由排程做 |
| `Move-MailWithLog.ps1 -SubjectMatch … [-SenderMatch …] -Dest '\\<PST>\<資料夾>' -Note …` | 手動把收件匣的一封信搬到指定資料夾，寫操作紀錄＋復原資訊。只在剛好符合 1 封時才搬；`-Preview` 只列出符合的信 | 會搬信（有 log、可復原） |
| `Show-InboxHistory.ps1 [-StoreMatch …]` | 列出收件匣每封信，以及寄件者過去的信被歸到哪些資料夾、分類程式的判斷 | 唯讀 |
| `Get-DepartmentMailStats.ps1 -Department <部門> [-ExpectFolder broadcast]` | 某部門寄來的信過去放在哪些資料夾，列出不在預期資料夾的信（評估「部門規則」用） | 唯讀 |
| `Test-RulesBacktest.ps1 [-Targets 'PST|資料夾',…] [-Highlight …]` | 一次對多個資料夾回測 rules.json，列出摘要與會被分到別處的信 | 唯讀 |
| `Show-UnconfirmedLogs.ps1 [-LogRoot …]` | 列出所有月份三種紀錄中還沒確認的列（確認鍵算法同 Review-Logs） | 唯讀 |
| `Get-CategoryUsage.ps1` | Outlook 類別清單與每個類別的使用量、最後使用日、所在資料夾 | 唯讀 |
