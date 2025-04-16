# Outlook 郵件分類（背景排程）

依 `rules.json` 的規則，自動把收件匣的新信分到對應資料夾。目標是取代原本比較死板的 Outlook 規則。

- 由 **Windows 工作排程器**每 5 分鐘執行一次，不需要開著 Claude Code。
- 與 `suspicious-mail`（可疑郵件檢查）是**獨立模組**，各自開關。
- 判斷**全部在本機進行**，信件內容不會傳到任何外部服務。
- **每封檢查過的信都有分類紀錄**；**每次搬信都可以復原**。

目前狀態：**正式啟用（Live，2026-12-09 11:53 起）**。原本 14 條 Outlook 規則已**停用（未刪除）**，由本模組取代。

---

## 導入階段

| 階段 | 內容 | 狀態 |
|---|---|---|
| 1. 回測 | 用 2026.pst 歷史信驗證規則 | ✅ 完成（結果見下方） |
| 2. 試跑 | Outlook 規則照常啟用；本模組只記錄「會怎麼分」 | ✅ 2026-12-09 |
| 3. 切換 | 停用 Outlook 規則（只停用、不刪除）；`rules.json` 的 `Mode` 改 `Live` | ✅ **2026-12-09 11:53 完成** |

> 試跑期間 Outlook 規則會先把信分走，所以本模組只看得到 Outlook 規則**沒分走**的信，
> 正好用來觀察新規則**多分走了哪些**。

---

## 運作流程

```
每 5 分鐘（工作排程器，排在可疑郵件檢查後 1 分鐘）
  │
  ├─ Outlook 沒開？ ──→ 結束
  │
  ├─ 只看「可疑郵件檢查已經看過」的新信（避免搶先把可疑信分走）
  │     可疑郵件檢查停掉時 → 改成只看 10 分鐘前收到的信
  │
  ├─ 略過：已有「可疑郵件」類別、已標旗標
  │
  ├─ 依 rules.json 由上到下比對，第一條符合的規則決定去向
  │     符合 → 搬到該資料夾（試跑時只記錄）
  │     都不符合 → 留在收件匣，並附上「學習建議」
  │
  └─ 每封都寫 ..\紀錄\<月份>\分類紀錄.csv；實際搬信另寫同月份的 操作紀錄.csv（含復原資訊）
```

---

## 檔案說明

本資料夾：`C:\Users\tingsung\Desktop\trash\ai-agent-mini-program\Claude\outlookop\mail-classifier\`

| 檔案 | 用途 |
|---|---|
| `Classify-Inbox.ps1` | 主程式（排程呼叫它） |
| `rules.json` | **規則與設定**，可以直接編輯，存檔後下次執行生效 |
| `Control-MailClassify.cmd` | **雙擊**開啟控制選單（開始／停止／立刻分類／狀態） |
| `Control-MailClassify.ps1` | 控制選單的實際程式 |
| `learn-cache.json` | 學習統計的快取（每 24 小時重建） |
| `run.log` | 執行紀錄與錯誤 |
| `state.json` | 已處理過的信、上次執行時間，**不要手動改** |

上一層（工作目錄）共用：

| 檔案 | 用途 |
|---|---|
| `..\紀錄\<月份>\分類紀錄.csv` | **每封**檢查過的信：寄件者、主旨、符合的規則、判斷依據、動作、操作ID、學習建議 |
| `..\紀錄\<月份>\操作紀錄.csv` | 所有實際改動郵件的動作（含可疑郵件檢查），附復原資訊 |
| `Undo-MailOp.ps1` | **復原工具**（見下方） |
| `Write-OpLog.ps1` | 寫操作紀錄的共用工具 |

---

## 目前的規則（rules.json）

由上到下比對，第一條符合就決定去向。`{year}` 會換成**信件的收信年份**，2027-01-01 起自動放到 `\\2027\...`。

| # | 規則 | 條件（任一組成立） | 去向 | 來源 |
|---|---|---|---|---|
| R1 | ms5586 專案 | 主旨含「MS5586 commit code」／github 通知且主旨含 ms5586／主旨含「MTK Genio Platform(SAC)」且內文含 G520 標記／主旨含「Jira ticket」且內文含「CGO-」（2026-12-10 新增）／寄件者在 `ms5586-barco-god-membergroup` 群組且主旨或內文含 ms5586（含 MS-5586 等寫法）或 god，不分大小寫（2026-12-11 新增）／Mattermost 通知（acs-mattermost@msi.com）主旨或內文含 ms5586、G520、MT8371、barco、genio（2026-12-23 新增，不含 god） | ms5586 專案 PST `android-15/14` | 原 Outlook 規則 3、7、13 |
| R2 | 丟棄 | 主旨或內文含 8 個社團名稱（12-17 加保齡球社；12-22 起排除 R3 公告帳號寄的信，12-23 再排除 acs-mattermost）／主旨有「招收／招募／招生／徵求＋社員」（12-17）／主旨有【〇〇社】／[〇〇社]／［〇〇社］或【〇〇社-…】格式，「社」後可接活動／公告／通知／課程／招募／報名／講座／快訊（2026-12-10 新增，12-11 擴充括號，12-16 加後綴）／「MSI IT Daily News」 | **刪除的郵件**（可復原） | 原規則 11、12（原本永久刪除） |
| R3 | 公告帳號 | 寄件者是 12 個公告帳號：行政服務部、福委會、伙委會、MSIHR、人資發展部、globalflow、Corporate Marketing、AppliedAI、永續辦公室、MSI Store、產品合規、資訊中心 ESS；或寄件者在通訊錄的部門是「行政服務部」或「行銷處」（12-11 加） | `\\{year}\broadcast` | 新增 |
| R4 | 公告關鍵字 | 主旨含：微星數位圖書館、研發創新激勵活動、公開測驗場次開始報名、茶水間冰箱整理清潔、智慧財產權週報、Family Day、醫務室、【福委會、【伙委會、【提醒】／irislai 寄的「MSIT公告字號」／內文含 BAN運籌一課（繁簡） | `\\{year}\broadcast` | 原規則 1、2、4、5、6、8、9、10、14（放寬） |
| R5 | AI 工具通知 | 寄件網域 anthropic.com、claude.com、linear.app／Mattermost 通知主旨或內文含 claude、cluade、codex、anthropic、ai agent（2026-12-23） | `\\{year}\acs sw ai agent codex cluade` | 新增 |
| R6 | Redmine／GitLab | redmine@msi.com、acs-ultron@msi.com、acs-mattermost@msi.com（Mattermost 通知，沒對到 R1／R5 關鍵字的，2026-12-23） | `\\{year}\acs sw` | 新增 |
| — | 其他 | 同事直接寄給你、需要處理的信 | **留在收件匣** | |

### 規則寫法

```json
{
  "Id": "R7",
  "Name": "範例",
  "Enabled": true,
  "Match": [
    { "SubjectContains": ["關鍵字A", "關鍵字B"] },
    { "SenderIn": ["someone@msi.com"], "BodyContains": ["XXX"] }
  ],
  "Folder": "\\\\{year}\\broadcast"
}
```

- `Match` 裡的**每一組是「或」**；同一組裡的**多個條件是「且」**；同一個條件裡的**多個字是「或」**。
- 比對字串**不分大小寫**、只要「包含」就算。

| 條件 | 意思 |
|---|---|
| `SubjectContains` | 主旨包含 |
| `BodyContains` | 內文包含 |
| `BodyOrSubjectContains` | 主旨或內文包含 |
| `SenderIn` | 寄件者是（填 email，或公司帳號 alias，例如 `gpadminservice`） |
| `SenderNotIn` | 寄件者**不是**清單裡的人（和其他條件一起用，當排除條件；2026-12-22 新增，R2 社團名比對排除公告帳號） |
| `SenderDomain` | 寄件者網域是（含子網域） |
| `SenderDepartment` | 寄件者在公司通訊錄（GAL）登記的部門是，或寄件者顯示名稱就是該部門（例如 `行政服務部`）；只查公司內部寄件者，依帳號快取 |
| `SenderInGroup` | 寄件者在 `rules.json` 的 `Groups` 所定義的群組裡（群組成員填 email）。要增減成員，直接改 `Groups` 裡的名單 |
| `SubjectRegex` | 主旨符合正規表示式（例：`[【\[［][^】\]］\s]{1,12}社(活動|公告|通知|課程|招募|報名|講座|快訊)?[】\]］\-－]` 抓【舞蹈社】、[吉他社]、［攝影社］、【攝影社-…】、【遊戲社活動】） |

| Folder 寫法 | 意思 |
|---|---|
| `\\\\{year}\\broadcast` | 收信年份那個 PST 的 broadcast（JSON 裡的 `\` 要寫兩次） |
| `\\\\2025-10：…\\android-15%2F14` | 固定的 PST 資料夾（資料夾名稱裡的 `/` 寫成 `%2F`） |
| `DeletedItems` | 刪除的郵件 |

> 目的地資料夾不存在時（例如 2027 年還沒建 PST），信會**留在收件匣**並在 `run.log` 記錄。

---

## 學習建議

從你**過去的歸檔習慣**學：統計今年與去年 PST 中，每個寄件者的信大多被你放在哪個資料夾。
某封信沒有符合任何規則、但該寄件者過去 **≥ 5 封且 ≥ 90%** 都在同一資料夾時，
在 `分類紀錄.csv` 的「學習建議」欄寫出建議。**只建議、不搬信。**

看到合理的建議，把寄件者加進 `rules.json`（例如 R3 的 `SenderIn`）就會自動分類。

查看目前學到的內容（只讀信，會重建 `learn-cache.json`）：
```powershell
powershell -ExecutionPolicy Bypass -File .\Classify-Inbox.ps1 -ShowLearn
```
2026-12-09 學到 108 個寄件者，其中 27 個符合建議門檻
（例如 justinhychen、olihuang、wesleysung 的信都在 broadcast）。

---

## 復原

每次搬信都會在 `..\操作紀錄.csv` 記下**信的新位置與原位置**，可以用工作目錄的 `Undo-MailOp.ps1` 搬回去。
**預設只預覽，加 `-Apply` 才會真的復原**；復原本身也會寫進操作紀錄；同一筆不會重複復原。

在工作目錄開 PowerShell：

```powershell
.\Undo-MailOp.ps1                                       # 列出最近 20 筆可復原的操作
.\Undo-MailOp.ps1 -OpId 20261209113720-1607             # 預覽復原這一筆
.\Undo-MailOp.ps1 -OpId 20261209113720-1607 -Apply      # 真的復原
.\Undo-MailOp.ps1 -Last 3 -Apply                        # 復原最近 3 筆
.\Undo-MailOp.ps1 -Since '2026-12-10 09:00' -Apply      # 復原這個時間之後的全部
.\Undo-MailOp.ps1 -Last 10 -Actor 背景程式 -Apply       # 只復原背景程式做的最近 10 筆
```

- 操作ID 可以在 `分類紀錄.csv` 的「操作ID」欄，或 `操作紀錄.csv` 找到。
- 可疑郵件檢查搬的信也能用同一個工具復原（會一併移除「可疑郵件」類別）。
- 無法復原的情況：信之後被你手動搬走、刪除，或「刪除的郵件」已被清空。

2026-12-09 已實測：把一封信復原回收件匣 → 重複復原被擋下 → 分類程式正確判斷它屬於 R5。

---

## 開始／停止排程

雙擊 `Control-MailClassify.cmd`：

```
1. 開始    2. 停止    3. 立刻分類一次    4. 重新整理狀態    0. 離開
```

或命令列：`Control-MailClassify.cmd Start | Stop | Status | RunNow`

停止＝停用排程，設定與紀錄都保留。

---

## 設定（rules.json 開頭）

| 欄位 | 說明 | 目前值 |
|---|---|---|
| `Mode` | `DryRun` 只記錄／`Live` 真的搬信 | `Live` |
| `ClassifyLogCsv` | 分類紀錄位置 | `..\分類紀錄.csv` |
| `FirstRunLookbackHours` | 第一次啟用時往回處理幾小時內的信 | `24` |
| `ScanDays` | 每次最多往回看幾天 | `7` |
| `WaitForSuspiciousCheck` | 是否等可疑郵件檢查先看過 | `true` |
| `FallbackDelayMinutes` | 可疑郵件檢查沒在跑時，延遲幾分鐘才分類 | `10` |
| `SkipCategories` | 有這些類別的信不分類 | `可疑郵件` |
| `SkipFlagged` | 你自己標旗標的信不分類（寄件者寄信時設的旗標〔標頭 X-Message-Flag〕不算，照常分類） | `true` |
| `Learn` | 學習建議的設定（PST、門檻、快取時間） | 見檔案 |

---

## 回測結果（2026-12-09）

| 資料夾 | 共 | 分到同一資料夾 | 分到別的資料夾 | 留在收件匣 |
|---|---|---|---|---|
| 2026\broadcast | 683 | **556（81%）** | 3（2025 年 12 月收到的信，依年份歸 2025） | 124 |
| 2026\acs sw | 224 | 8 | 5（同事轉寄的醫務室通知、行政服務部【提醒】等灰色地帶） | 211 |
| 2026\acs sw ai agent codex cluade | 39 | **37** | 0 | 2 |
| ms5586 專案 PST | 1644 | **1267** | 4 | 373 |

對照：原本的 Outlook 規則只能分走 broadcast 的 **162 封（24%）**。

回測指令（唯讀）：
```powershell
powershell -ExecutionPolicy Bypass -File .\Classify-Inbox.ps1 -Backtest -StorePath 'D:\msimail\2026.pst' -Folder 'broadcast' -ShowDiff
```

---

## 切換到正式（階段 3）— 2026-12-09 11:53 已完成

實際做法：規則內容先備份到工作目錄 `Outlook規則備份-停用前-2026-12-09.json`；
14 條 Outlook 規則逐條停用（未刪除），每條都寫入 `操作紀錄.csv` 並附復原資訊；`rules.json` 的 `Mode` 改成 `Live`。

### 想回到原本的 Outlook 規則

```powershell
# 在工作目錄：把 14 條 Outlook 規則改回啟用（先不加 -Apply 預覽清單）
.\Undo-MailOp.ps1 -Since '2026-12-09 11:53' -Actor Claude
.\Undo-MailOp.ps1 -Since '2026-12-09 11:53' -Actor Claude -Apply
```
然後雙擊 `Control-MailClassify.cmd` 選 2 停止，或把 `rules.json` 的 `Mode` 改回 `DryRun`。
> 注意：`-Since` 會包含這個時間之後 Claude 做的**所有**可復原操作，執行前先看預覽清單；
> 只想復原規則，可改用 `-OpId` 逐筆指定（操作ID 見 `操作紀錄.csv`，類別為「Outlook規則」）。

### 原本規劃的步驟（參考）

1. 在 Outlook「檔案 → 管理規則及通知 → 選項 → 匯出規則」，把 `.rwz` 備份存到工作目錄。
2. 在「管理規則及通知」**取消勾選**原本的 14 條規則（停用，不刪除）。
3. `rules.json` 的 `"Mode": "DryRun"` 改成 `"Live"`。
4. 有問題時：`Undo-MailOp.ps1` 把信搬回；`Mode` 改回 `DryRun`；重新勾選 Outlook 規則。

---

## 資源用量

與可疑郵件檢查同等級：每次不到 1 秒；學習統計每 24 小時重建一次，約 2 秒。

## 疑難排解

| 狀況 | 處理 |
|---|---|
| 某封信沒被分類 | 看 `分類紀錄.csv` 那封的「規則」「判斷依據」欄；沒有那封＝還沒輪到（要等可疑郵件檢查看過） |
| 分錯了 | `Undo-MailOp.ps1 -OpId <操作ID> -Apply` 搬回，再調整 `rules.json` |
| `run.log` 出現「目的地不存在」 | 對應年份的 PST 或資料夾還沒建立 |
| 修改 `.ps1` 後出錯 | `.ps1` 必須存成 **UTF-8 含 BOM**；`.cmd` 裡不要寫中文 |

## 完全移除

```powershell
Unregister-ScheduledTask -TaskName 'Outlook 郵件分類' -Confirm:$false
```
之後可刪掉本資料夾。已搬的信不會自動搬回，需要時先用 `Undo-MailOp.ps1`。
