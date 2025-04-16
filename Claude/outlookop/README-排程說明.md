# 排程說明（可疑郵件檢查、郵件分類）

Windows「工作排程器」裡有兩個排程，都是每 5 分鐘自動跑一次，**先檢查可疑郵件、再做分類**：

| 排程名稱 | 做什麼 | 控制檔 |
|---|---|---|
| `Outlook 可疑郵件檢查` | 找出收件匣裡的可疑信，搬到「可疑郵件待審」 | `suspicious-mail\Control-MailCheck.cmd` |
| `Outlook 郵件分類` | 依 `rules.json` 把收件匣的信搬到對應資料夾 | `mail-classifier\Control-MailClassify.cmd` |

兩個排程各自獨立，可以只開其中一個。

---

## 一、兩個排程各自在做什麼

### 1. Outlook 可疑郵件檢查（`suspicious-mail\Check-SuspiciousMail.ps1`）

1. 讀取收件匣裡上次檢查之後新收到、還沒檢查過的信。
2. 依寄件驗證（DMARC/SPF）、仿冒網域、危險附件、可疑連結、釣魚字眼、來路不明的行銷信等項目打分數。
3. **5 分以上**判為可疑：加上「可疑郵件」類別，搬到 `可疑郵件待審` 資料夾。信件保持未讀，**不會刪除**。
4. 公司內部信和白名單網域一律不處理。
5. 寫紀錄：
   - `紀錄\<月份>\可疑信件紀錄.csv`：記錄判斷結果。
   - `紀錄\<月份>\操作紀錄.csv`：記錄實際搬移，附復原資訊。
   - `suspicious-mail\run.log`：記錄每次執行的摘要。

詳細判斷規則請看 `suspicious-mail\README.md`。

### 2. Outlook 郵件分類（`mail-classifier\Classify-Inbox.ps1`）

1. 只處理可疑郵件檢查**已經看過**、而且還留在收件匣的信，避免可疑信先被分類搬走。
2. 依 `mail-classifier\rules.json` 的規則搬信，例如：
   - 公告搬到 `broadcast`
   - redmine 通知搬到 `acs sw`
   - AI 工具相關信搬到 `acs sw ai agent codex cluade`
   - 專案信搬到專案 PST
3. 沒有符合任何規則的信會留在收件匣。
4. 寫紀錄：
   - `紀錄\<月份>\分類紀錄.csv`：每封檢查過的信都會記錄。
   - `紀錄\<月份>\操作紀錄.csv`：記錄實際搬移，附復原資訊。
   - `mail-classifier\run.log`：記錄每次執行的摘要。

詳細規則請看 `mail-classifier\README.md`。

> 兩個排程搬過的信，都可以用 `Undo-MailOp.ps1` 復原。

---

## 二、自動啟動與結束的時間點

| 項目 | 可疑郵件檢查 | 郵件分類 |
|---|---|---|
| 執行頻率 | 每 5 分鐘 | 每 5 分鐘 |
| 執行時間點 | 每小時的 :02、:07、:12 …（每 5 分鐘） | 每小時的 :03、:08、:13 …（比可疑檢查晚 1 分鐘） |
| 開機登入後 | 登入 Windows 時立刻跑一次，之後每 5 分鐘一次 | 同左 |
| 每次跑多久 | 一般幾秒鐘就結束。每 24 小時會重建一次「已知寄件者」統計，那次大約多 15 秒 | 一般幾秒鐘就結束 |
| 強制結束 | 超過 **4 分鐘**還沒跑完會被系統強制結束，避免卡住 | 同左 |
| 重疊時 | 上一次還沒跑完，新的這次就略過，不會同時跑兩個 | 同左 |
| 錯過時間 | 電腦睡眠或關機錯過的時間點，醒來後會補跑一次 | 同左 |
| 用電池時 | 照常執行 | 同左 |

**不會執行的情況：**

- **Outlook 沒開**：程式啟動後發現 Outlook 沒開，會立刻結束、什麼都不做。它不會在背景偷開 Outlook。
- **Windows 沒登入**：排程只在你登入時才會跑。
- **排程被停用**：見下一節。

**資源用量：** 平常每 5 分鐘只跑幾秒、只讀新信，幾乎不佔資源。執行時不會跳出任何視窗。

---

## 三、手動啟動與停止

### 方法 1：控制選單（建議）

雙擊控制檔，會出現狀態和選單：

- 可疑郵件檢查：`suspicious-mail\Control-MailCheck.cmd`
- 郵件分類：`mail-classifier\Control-MailClassify.cmd`

```
排程狀態：執行中（已啟用，每 5 分鐘檢查）
上次執行：…（結果 成功）
下次執行：…
Outlook：開著
模式：正式（…）
最近紀錄：…

1. 開始    2. 停止    3. 立刻檢查一次    4. 重新整理狀態    0. 離開
```

| 選項 | 效果 |
|---|---|
| 1. 開始 | 啟用排程，恢復每 5 分鐘自動執行 |
| 2. 停止 | 停用排程；如果正在執行，會一併中止。設定和紀錄都保留，隨時可以再開始 |
| 3. 立刻檢查一次 | 馬上執行一次，不用等 5 分鐘。排程是停止狀態時不能用，要先選 1 |
| 4. 重新整理狀態 | 重新顯示目前狀態 |
| 0. 離開 | 關閉選單，不影響排程 |

### 方法 2：直接帶參數（不跳選單）

```powershell
# 可疑郵件檢查
.\suspicious-mail\Control-MailCheck.ps1 -Action Start     # 開始
.\suspicious-mail\Control-MailCheck.ps1 -Action Stop      # 停止
.\suspicious-mail\Control-MailCheck.ps1 -Action Status    # 看狀態
.\suspicious-mail\Control-MailCheck.ps1 -Action RunNow    # 立刻跑一次

# 郵件分類
.\mail-classifier\Control-MailClassify.ps1 -Action Start
.\mail-classifier\Control-MailClassify.ps1 -Action Stop
.\mail-classifier\Control-MailClassify.ps1 -Action Status
.\mail-classifier\Control-MailClassify.ps1 -Action RunNow
```

`.cmd` 檔也可以帶同樣的參數，例如 `Control-MailCheck.cmd Stop`。

### 方法 3：Windows 工作排程器

開始功能表搜尋「工作排程器」，在「工作排程器程式庫」中找到 `Outlook 可疑郵件檢查` 或 `Outlook 郵件分類`。按右鍵可以：

- 停用、啟用
- 執行（立刻跑一次）
- 結束（中止正在跑的那一次）

### 常用情境

| 想做的事 | 做法 |
|---|---|
| 暫停全部自動處理 | 兩個控制檔各選「2. 停止」 |
| 只保留可疑檢查、不要自動分類 | 只停止「郵件分類」 |
| 現在就處理收件匣 | 先在可疑郵件檢查選「3」，再在郵件分類選「3」（順序不要反） |
| 告訴 Claude「立刻執行」 | Claude 會依同樣的順序，各跑一次 |
| 確認有沒有在跑 | 控制選單看「排程狀態」和「上次執行」 |

> 停止、開始和手動執行，都會記在各模組的 `run.log`，標示為 `[控制]`。
