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
| `Set-MailRead.ps1 [-Preview] [-FolderMatch …] [-Actor Claude\|使用者]` | 列出所有開著的信箱／PST 中未讀郵件（`-Preview`）；不加 `-Preview` 就全部標為已讀，每封寫操作紀錄＋復原資訊（`readState`，可用 `Undo-MailOp.ps1` 改回未讀）。Outlook 沒開就不做 | `-Preview` 唯讀；否則改已讀狀態（有 log、可復原） |
| `New-CalendarEntry.ps1 -Subject … -From <日期> [-To <日期>] [-SkipWeekend\|-SkipHoliday] [-Body …]`／`-CompanyHolidays -Year 2026,2027 [-Busy Free\|Tentative\|Busy\|OutOfOffice] [-Preview]` | 在預設行事曆新增整天約會（每天一筆、不寄邀請、無提醒，預設顯示為「有空」），`-SkipHoliday` 依 `tools\holidays.json`（MSI 年度行事曆）略過週末與國定假日／調休；`-CompanyHolidays` 把 holidays.json 的公司休假日建成「公司休假：<名稱>」；同一天已有同主旨就略過；每筆寫操作紀錄（類別「行事曆」）＋復原資訊（`itemCreate`，可用 `Undo-MailOp.ps1` 刪除） | `-Preview` 唯讀；否則新增約會（有 log、可復原） |
| `Clear-TrashFolders.ps1 [-Preview]` | 永久刪除 `tingsung@msi.com` 的「刪除的郵件」（含子資料夾）與「可疑郵件待審」裡的所有項目，不經確認（使用者要求，skill `mail-purge-trash`）。每個項目寫操作紀錄（新位置「永久刪除」），**沒有復原資訊**。Outlook 沒開就不做 | `-Preview` 唯讀；否則永久刪除（有 log、**不可復原**） |
| `Invoke-SuspiciousRecheck.ps1 -SubjectMatch … [-Preview]` | 讓收件匣裡已做過可疑檢查的信重新檢查（改完判斷規則後用）：備份 state 到 `封存\state-backup\`、移出 Seen、LastCheck 調到收信前，再跑 `Invoke-RunNow.ps1`；`-Preview` 只看分數 | 改 state.json；搬信由排程做 |
| `Test-SuspiciousBacktest.ps1 [-Pst …] [-ShowAll]` | 對 Outlook 開著的年度 PST、ms5586 PST 逐資料夾計分，列出會被誤判為可疑的正常信 | 唯讀 |
| `Squash-ToFirstCommit.ps1 [-DryRun] [-Yes] [-Message …] [-RepoPath …]` | 把目前分支第一筆 commit 之後的所有 commit 合併進第一筆（沿用第一筆的訊息、作者、時間），先建備份分支 `backup/squash-<時間>`；不 push，更新 GitHub 要自己 `git push --force-with-lease origin main` | 改本機 git 歷史 |
| `Get-CategoryUsage.ps1` | Outlook 類別清單與每個類別的使用量、最後使用日、所在資料夾 | 唯讀 |
