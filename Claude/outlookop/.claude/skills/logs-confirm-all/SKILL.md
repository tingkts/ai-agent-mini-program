---
name: logs-confirm-all
description: 把紀錄檢視工具（Review-Logs）裡操作紀錄、分類紀錄、可疑信件紀錄所有月份的未確認列，全部標記為已確認，並自我檢查 UI。使用者說「紀錄已確認」「紀錄都確認了」「紀錄我看過了」「把未確認的紀錄標成已確認」「紀錄全部確認」或對此類詢問回答同意時使用。
---

# 紀錄全部標記已確認

使用者已經看過紀錄，要把目前所有「未確認」的紀錄標為已確認。只動 `紀錄\<yyyy-MM>\已確認.json`，不改 CSV、不動郵件。

## 步驟

1. 執行（從 Bash）：
   ```
   pwsh -NoProfile -ExecutionPolicy Bypass -File "C:\Users\tingsung\Desktop\trash\ai-agent-mini-program\Claude\outlookop\.claude\skills\logs-confirm-all\Confirm-AllLogs.ps1"
   ```
   它會：備份每月的 `已確認.json` → 呼叫 `Review-Logs.ps1 -ConfirmAll`（和 UI「全部標記已確認」按鈕同一段程式）→ 比對備份（只能新增）→ 截圖。
2. 看輸出：每種紀錄「標記後」要是「未確認 0 筆」；比對要顯示「檢查通過」。有「!!」就停下來，告訴使用者並用輸出的備份路徑還原。
3. 用 Read 看截圖資料夾裡的 `預設畫面.png` 和各 `*-全部.png`，確認：
   - 預設畫面「只顯示未確認」已勾選；全部確認時清單是空的、下拉顯示「全部已確認」，這是正常的。
   - 全部列畫面每列反灰、打勾，欄位對齊、沒有亂碼。
4. 用繁體中文回報：各紀錄總筆數／這次標記筆數／現在未確認筆數（表格）、檢查結果、截圖與備份的完整路徑。
   備份與截圖在 `紀錄\確認備份\<yyyyMMdd-HHmmss>\`（不放 TEMP）。

## 規則
- 不要自己寫 JSON：一定透過這個腳本（Review-Logs 的程式寫檔），格式才會跟 UI 一致。
- 不要用 Write-OpLog 記錄（這不是郵件操作）；回報「實際改動」時寫明只改了哪個月份的 `已確認.json`，郵件、資料夾、排程、`D:\msimail\` 都沒動。
- `紀錄/` 不在 git 裡，不需要 commit。
