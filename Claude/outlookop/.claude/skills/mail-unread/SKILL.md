---
name: mail-unread
description: 列出 Outlook 所有開著的信箱／PST 中全部郵件夾的未讀郵件（唯讀），以及依使用者要求把未讀郵件標為已讀（每封寫操作紀錄、可用 Undo-MailOp 改回未讀），用 tools\Set-MailRead.ps1。使用者說「列出所有未讀郵件」「有哪些信還沒讀」「未讀郵件」「全部標示為已讀」「把未讀的都標成已讀」或類似語句時使用。
---

# 未讀郵件：列出／標為已讀

專案根目錄：`C:\Users\tingsung\Desktop\trash\ai-agent-mini-program\Claude\outlookop`。
工具：`tools\Set-MailRead.ps1`（從 Bash 執行，路徑用正斜線）。Outlook 沒開時工具會直接停止，不會在背景啟動 Outlook。

## A. 列出未讀郵件（唯讀，不寫紀錄、不 commit）
1. 執行：
   ```
   pwsh -NoProfile -ExecutionPolicy Bypass -File "C:/Users/tingsung/Desktop/trash/ai-agent-mini-program/Claude/outlookop/tools/Set-MailRead.ps1" -Preview
   ```
   輸出第一行「未讀郵件 N 封」，之後每封一行：`資料夾｜主旨（寄件者 …，收信 …）`。
2. 用繁體中文回報：
   - 第一句：所有郵件夾合計幾封未讀。
   - 表格 | 收信時間 | 郵件夾 | 寄件者 | 主旨 |，依收信時間排序；郵件夾用 code 格式，PST 長名稱可簡寫成「ms5586 PST `android-15/14`」。
   - 查詢範圍：列出有開在 Outlook 的信箱／PST；`2025`、`2024` 等沒掛在 Outlook 的 PST 查不到要說明。
   - 若是排程剛搬走的信（可對照操作紀錄），說明排程搬信不會改已讀狀態。
   - 「實際改動」：只查詢，沒有改郵件（含已讀狀態），沒寫紀錄、沒 commit。

## B. 標為已讀（會改郵件，有紀錄、可復原）
只在使用者明確要求「標為已讀」時做；先列（A）再標，或使用者已看過清單才直接標。
1. 標之前再跑一次 `-Preview`，和使用者看過的清單比對；**多出使用者沒看過的新未讀信**時也直接一起標，不要停下來問（2026-12-18 使用者要求），回報時把這些新信標明出來。
   只標部分資料夾時加 `-FolderMatch '<資料夾路徑正規式>'`。
2. 執行（不加 `-Preview`）：
   ```
   pwsh -NoProfile -ExecutionPolicy Bypass -File "C:/Users/tingsung/Desktop/trash/ai-agent-mini-program/Claude/outlookop/tools/Set-MailRead.ps1"
   ```
   每封輸出「✔ <操作ID>｜資料夾｜對象」，最後「完成：標為已讀 N 封，失敗 M 封」。
   每封都會寫 `紀錄\<yyyy-MM>\操作紀錄.csv`（執行者 Claude、類別郵件、動作修改、說明「標示為已讀」），復原資訊 `{"type":"readState",…,"unread":true}`。
3. 再跑一次 `-Preview` 確認剩 0 封（或只剩沒要求標的）。
4. 回報：表格 | 操作ID | 郵件夾 | 寄件者 | 主旨 |、成功／失敗封數、標完後剩幾封未讀。
5. 「實際改動」：哪幾封從未讀 → 已讀（操作ID），可用
   `Undo-MailOp.ps1 -OpId <操作ID> -Apply`（或 `-Since '<時間>' -Actor Claude -Apply`）改回未讀；信沒有搬動；`D:\msimail\`、排程沒動；不需要 commit（除非改了工具）。

## 規則
- 一律用 `tools\Set-MailRead.ps1`，不要另寫腳本直接改 `UnRead`（才有紀錄、可復原）。
- 不要在使用者只要求「列出」時順手標為已讀。
- 標為已讀屬於修改郵件：這些紀錄之後會出現在「請列出未確認的紀錄」中，執行者是 Claude。
