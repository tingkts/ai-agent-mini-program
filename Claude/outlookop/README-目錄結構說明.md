# outlook操作：目錄結構說明

本工作目錄 `C:\Users\tingsung\Desktop\trash\ai-agent-mini-program\Claude\outlookop\` 放 Outlook 自動化相關的程式、設定與紀錄。

- `D:\msimail\` **只放 Outlook 郵件檔（.pst）**，本目錄的任何檔案都不會寫到那裡。
- 兩個功能各自獨立成一個資料夾，可以分開開啟或停止。

```
outlookop\
│
├─ README-目錄結構說明.md        ← 本文件：目錄結構
├─ README-紀錄檢視工具說明.md    Review-Logs（標記已確認）的使用說明
├─ README-排程說明.md            兩個排程各做什麼、何時自動執行、怎麼手動開始／停止
│
├─ 【共用工具】
│   ├─ Review-Logs.cmd / .ps1    紀錄檢視與確認工具：雙擊開啟，單選／多選／全選標記「已確認」（已確認反灰、未確認粗體）
│   ├─ Write-OpLog.ps1           寫一筆操作紀錄到 紀錄\<月份>\操作紀錄.csv（各模組與 Claude 共用）
│   └─ Undo-MailOp.ps1           復原工具：依各月份的 操作紀錄.csv 把搬過的信搬回、把停用的 Outlook 規則改回（預設只預覽，加 -Apply 才執行）
│
├─ Outlook規則備份-停用前-2026-12-09.json   原本 14 條 Outlook 規則的內容備份（停用前匯出，人讀用）
│
├─ 紀錄\                        【紀錄檔】逐月一個資料夾（CSV 為 UTF-8 含 BOM，Excel 可直接開）
│   └─ 2026-12\                 每個月一個，新月份第一筆紀錄寫入時自動建立
│       ├─ 操作紀錄.csv          所有實際改動郵件／資料夾的動作，附操作ID與復原資訊
│       ├─ 可疑信件紀錄.csv      可疑郵件檢查判定為可疑的每一封信（分數、原因、處理動作）
│       ├─ 分類紀錄.csv          郵件分類檢查過的每一封信（符合規則、判斷依據、動作、學習建議）
│       └─ 已確認.json           Review-Logs 的確認狀態（哪幾列已確認、何時確認）；CSV 本身不會被改動
│
├─ suspicious-mail\              【模組一】可疑郵件檢查（正式啟用）
│   ├─ README.md                 本模組的完整說明
│   ├─ Check-SuspiciousMail.ps1  主程式：每 5 分鐘檢查收件匣新信，可疑的搬到「可疑郵件待審」
│   ├─ config.json               設定：模式、門檻、白名單、關鍵字
│   ├─ Control-MailCheck.cmd     雙擊開控制選單（開始／停止／立刻檢查／狀態）
│   ├─ Control-MailCheck.ps1     控制選單的程式
│   ├─ run.log                   執行紀錄與錯誤（程式自動產生）
│   └─ state.json                上次檢查時間、已檢查的信（程式自動產生，勿手動改）
│
└─ mail-classifier\              【模組二】郵件分類（正式啟用，已取代 Outlook 規則）
    ├─ README.md                 本模組的完整說明（規則寫法、導入階段、復原方式）
    ├─ Classify-Inbox.ps1        主程式：每 5 分鐘依 rules.json 分類收件匣新信
    ├─ rules.json                分類規則與設定（可直接編輯，存檔後下次執行生效）
    ├─ Control-MailClassify.cmd  雙擊開控制選單（開始／停止／立刻分類／狀態）
    ├─ Control-MailClassify.ps1  控制選單的程式
    ├─ learn-cache.json          學習建議的統計快取（程式自動產生，每 24 小時重建）
    ├─ run.log                   執行紀錄與錯誤（程式自動產生）
    └─ state.json                已處理的信、上次執行時間（程式自動產生，勿手動改）
```

## 對應的 Windows 排程

| 排程名稱 | 執行的程式 | 頻率 |
|---|---|---|
| `Outlook 可疑郵件檢查` | `suspicious-mail\Check-SuspiciousMail.ps1` | 每 5 分鐘 |
| `Outlook 郵件分類` | `mail-classifier\Classify-Inbox.ps1` | 每 5 分鐘（排在可疑檢查後 1 分鐘） |

## 檔案類型速查

| 想做的事 | 看哪個檔案 |
|---|---|
| 了解某個模組怎麼運作 | 該資料夾的 `README.md` |
| 開始／停止某個模組 | 雙擊該資料夾的 `Control-*.cmd` |
| 調整判斷條件或規則 | `suspicious-mail\config.json`、`mail-classifier\rules.json` |
| 看紀錄、標記已確認 | 雙擊 `Review-Logs.cmd` |
| 查某封信被怎麼處理 | `紀錄\<月份>\可疑信件紀錄.csv`、`分類紀錄.csv` |
| 查改動過哪些郵件、要復原 | `紀錄\<月份>\操作紀錄.csv` → `Undo-MailOp.ps1`（會讀所有月份） |
| 程式有沒有出錯 | 該資料夾的 `run.log` |
