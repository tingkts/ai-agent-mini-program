---
name: suspicious-miss-fix
description: 可疑郵件（垃圾信、釣魚、陌生求職信、來路不明行銷信）沒被可疑郵件檢查攔到、留在收件匣或被分類器分走時，查出原因、評估是否真的可疑、改善判斷規則、回測誤判並依使用者決定補處理。使用者說「這封是可疑郵件但沒被攔到」「收件夾有可疑郵件沒攔截」「為什麼沒攔到」「能否改善可疑郵件檢查」或類似語句時使用。一般信沒被分類請用 mail-unclassified-fix。
---

# 可疑郵件漏攔：查原因、改善、補處理

專案根目錄：`C:\Users\tingsung\Desktop\trash\ai-agent-mini-program\Claude\outlookop`。腳本從 Bash 用 `pwsh -NoProfile -ExecutionPolicy Bypass -File …` 執行。遵守 `CLAUDE.md`（紀錄、可復原、「實際改動」）。模組說明在 `suspicious-mail\README.md`，設定在 `suspicious-mail\config.json`，門檻 5 分。

## 1. 算分數、找原因（唯讀）
- 信在收件匣：`suspicious-mail\Check-SuspiciousMail.ps1 -TestDefaultFolder 6 -ShowAll` → 看每封分數與理由。
- 信已被分類器搬走：從 `紀錄\<yyyy-MM>\操作紀錄.csv` 找復原資訊裡的 entryId/storeId，用 `GetItemFromID` 讀。
- 寫一次性腳本到 scratchpad 讀：標頭（`PropertyAccessor` 0x007D001E）裡的 Authentication-Results（以 **DMARC** 為準；公司 IMSVA 第一關 dkim=fail 是假的）、Reply-To、List-Unsubscribe／X-Mailer、To/CC（是否密件副本）、附件檔名、內文開頭、連結主機。
- 也看 `state.json` 的 LastCheck：信收到前排程是否已看過（排程只檢查 LastCheck−10 分鐘後收到、不在 Seen 的信）。

## 2. 先判斷是不是真的可疑
- DMARC pass 且是信任網域（`TrustedDomains`：anthropic、claude、linear…）寄的行銷電子報 → **不算可疑**（2026-12-14 使用者確認 Linear 電子報照 R5 歸 AI 資料夾是對的）。直接告訴使用者查證結果。
- 驗證都通過的陌生寄件者，也可能是正常的新廠商信；說明依據，讓使用者決定。
- 範圍有取捨時（例如新訊號會連帶攔到別的正常信）用 AskUserQuestion 問，選項附「會多攔到哪些信」。

## 3. 改善判斷
- 優先加「通用訊號」而不是只加這封的字眼；可調的字眼、正規表示式放 `config.json`（加 `…Note` 說明日期與起因），計分程式在 `Get-Suspicion`（`Check-SuspiciousMail.ps1`，UTF-8 含 BOM，改完做語法檢查）。
- 現有訊號（加新的前先看有沒有能調的）：DMARC/SPF/DKIM、Trend Micro／SCL、危險／網頁／巨集／壓縮附件、仿冒網域、冒充名稱、免費信箱 +2、回信地址不同 +2、IP／縮網址／網址不符連結、釣魚字眼 +3、垃圾字眼 +3、陌生求職信 +3、密件副本群發 +2、第一次出現網域 +2、群發標頭 +2、隱藏字元 +3、連結全不指向寄件者 +2、連結帶不相干品牌 +3、廣告字眼 +2。
- 在自我測試 `$cases` 加這封的模擬案例（預期可疑），以及一個容易誤判的正常案例（預期正常）。

## 4. 驗證
1. `Check-SuspiciousMail.ps1 -SelfTest` 全部通過。
2. `Check-SuspiciousMail.ps1 -TestDefaultFolder 6 -ShowAll`：漏掉的信現在達門檻。
3. `tools\Test-SuspiciousBacktest.ps1`：正常信 0 誤判（沒開在 Outlook 的 PST 會略過，回報時說明沒測到哪些）。有誤判就調整或問使用者。

## 5. 補處理已經漏掉的信（先問使用者要不要搬）
- 信在收件匣：`tools\Invoke-SuspiciousRecheck.ps1 -SubjectMatch '<主旨正規表示式>'`（先加 `-Preview` 看分數）。它會備份 state 到 `封存\state-backup\`、把信移出 Seen、LastCheck 調到收信前，再跑 `tools\Invoke-RunNow.ps1`；搬信、加「可疑郵件」類別、寫紀錄都由排程做，可復原。
- 信已被分類器搬到別的資料夾：先用 `Undo-MailOp.ps1 -OpId <操作ID>` 搬回收件匣（先不加 `-Apply` 預覽），再用上一行。
- 使用者說不用處理就不要動。

## 6. 收尾與回報
- 更新 `suspicious-mail\README.md`（計分表、案例表、設定表）與 `CLAUDE.md`（可疑郵件檢查模組：新增訊號、回測封數、使用者的決定）；直接 commit、不 push。
- 回報（繁體中文）：漏攔原因（原本幾分、差在哪）、是否真的可疑（附驗證結果）、新增／調整的訊號與分數、改後分數、自我測試與回測結果（封數、誤判）、補處理結果。
- 「實際改動」：郵件（從哪到哪、操作ID、可復原）、檔案、state（備份位置）、commit 編號；沒動的寫明。
