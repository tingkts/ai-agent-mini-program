# Claude 手機 App 連線桌機操作手冊（`claude` CLI／Claude 桌面 App／VS Code 說明）

> 依據 Claude Code 官方文件，以及本機 `claude` CLI 2.1.357 的 `--help` 輸出整理（2026-12-23）。
> 尚未實際用手機連線測試。官方文件沒有寫明的項目，文中會標示「官方未載明」。

---

## 目錄（Outline）

- [一、事前確認（方案與帳號需求）](#sec-1)
- [二、桌機端設定：`claude` CLI（3 種啟動方式擇一）](#sec-2)
  - [方式 A：伺服器模式（可從手機開新 session，推薦）](#sec-2-a)
  - [方式 B：單次對話連線](#sec-2-b)
  - [方式 C：每次開 `claude` 都自動連線](#sec-2-c)
- [三、桌機端設定：Claude 桌面 App](#sec-3)
- [四、桌機端設定：VS Code 擴充功能](#sec-4)
- [五、手機端連線步驟](#sec-5)
- [六、常用管理與維護](#sec-6)
  - [如何修改名稱（Rename）](#sec-6-rename)
  - [手機推播通知](#sec-6-push)
- [七、資源、資料與安全須知](#sec-7)
- [八、簡易排錯](#sec-8)
- [九、與 Antigravity Remote Control 的差異](#sec-9)
- [官方資料來源](#sources)

---

<a id="sec-1"></a>
## 一、事前確認（方案與帳號需求）

| 項目 | 個人方案（Pro / Max / Ultra） | Team / Enterprise 方案 |
| :--- | :--- | :--- |
| **能否使用** | 可以 | 可以，但**預設關閉** |
| **管理員設定** | 不需要 | Owner 需到 `claude.ai/admin-settings/claude-code` 開啟 **Remote Control** |
| **額外權限** | — | Enterprise 若使用自訂角色，還需要 cloud sessions 與 Claude Code remote control 兩項權限 |

- **登入方式**：必須以 claude.ai 帳號登入（`claude auth login`），不支援 API key。
- **不支援**：Amazon Bedrock、Google Cloud Agent Platform、Microsoft Foundry、自訂 `ANTHROPIC_BASE_URL`，以及啟用 Zero Data Retention 的組織。
- **CLI 版本**：Remote Control 本身的最低版本官方未載明；`--continue` 與 `--session-id` 需要 2.1.200 以上。版本過舊時執行 `claude update`。
- **手機 App**：Android 版為 Google Play 上的 `com.anthropic.claude`，也有 iOS 版。最低 Android 版本請以 Google Play 頁面為準（本手冊未能查證）。

檢查目前的登入方式與方案：

```powershell
claude auth status
```

---

<a id="sec-2"></a>
## 二、桌機端設定：`claude` CLI（3 種啟動方式擇一）

> **共通限制**：桌機必須開機、不睡眠、連網，且 `claude` 程序要持續執行。**關閉終端機就會離線。**

<a id="sec-2-a"></a>
### 方式 A：伺服器模式（可從手機開新 session，推薦）

適合希望人不在電腦前，也能從手機開新工作的情境。

```powershell
# 先切換到要讓手機操作的專案資料夾
cd C:\path\to\project

# 啟動（claude rc 是相同指令的縮寫）
claude remote-control

# 自訂 session 名稱
claude remote-control --name "我的專案"
```

- 首次執行會詢問 `Enable Remote Control? (y/n)`，輸入 `y`。
- 若資料夾尚未信任，也會先詢問是否信任。
- 執行中按**空白鍵**顯示 QR Code，按 **`w`** 切換 `same-dir`／`worktree` 模式，按 **`Ctrl + C`** 停止。
- 手機能操作的是**執行指令時所在的資料夾**。

常用選項：

| 選項 | 說明 |
| :--- | :--- |
| `--spawn same-dir` | 所有 session 共用目前資料夾（預設） |
| `--spawn worktree` | 每個新 session 使用獨立的 git worktree，避免互相覆寫（需為 git 專案） |
| `--spawn session` | 只服務一個 session，該 session 結束後程式就結束 |
| `--capacity <N>` | 同時執行的 session 上限（預設 32） |
| `--permission-mode <mode>` | 新 session 的權限模式，例如 `default`、`plan`、`acceptEdits` |
| `-c`、`--continue` | 接回此資料夾上次的 session（約 4 小時內有效） |

<a id="sec-2-b"></a>
### 方式 B：單次對話連線

適合只想讓「目前這一個對話」能用手機接手的情境。

- **啟動時直接開啟**：
  ```powershell
  claude --remote-control "我的對話"
  ```
- **在進行中的對話開啟**（會保留目前的對話內容）：
  ```text
  /remote-control 我的對話
  ```
  （縮寫為 `/rc`，名稱可省略）

桌機與手機可以操作同一個對話。

<a id="sec-2-c"></a>
### 方式 C：每次開 `claude` 都自動連線

在 `claude` 對話中輸入 `/config`，把 **Enable Remote Control for all sessions** 設為 `on`。

也可以在**使用者設定檔** `~/.claude/settings.json` 加入以下項目（寫在專案設定檔中的 `true` 會被忽略）：

```json
{
  "remoteControlAtStartup": true
}
```

> 這項設定只會讓已開啟的 `claude` 自動連線，**不會**在開機後自動啟動 `claude`。

---

<a id="sec-3"></a>
## 三、桌機端設定：Claude 桌面 App

**單一 session**：在 **Code** 分頁的本機 session 中輸入 `/remote-control`（或 `/rc`）。

**所有 session**：

1. 開啟 **Settings > Code**（部分版本為 **Settings > Claude Code**）。
2. 找到 **Use Remote Control from your phone and other devices** 下拉選單。
3. 選擇其中一項：

| 選項 | 說明 |
| :--- | :--- |
| **Off** | 關閉 |
| **Only continue existing sessions** | 只能從手機接續既有 session |
| **Only start new sessions** | 只能從手機開新 session |
| **Continue and start new sessions** | 兩者皆可 |

若看到的是 **Connect new sessions to Remote Control** 開關，則用它決定新 session 是否自動連線。

> 結束桌面 App 後，在其中執行的 session 就會離線。

---

<a id="sec-4"></a>
## 四、桌機端設定：VS Code 擴充功能

1. 在 Claude Code 擴充功能的輸入框輸入 `/remote-control`（或 `/rc`）。
2. 連線後，輸入框下方會顯示 **Remote Control** 標示。
3. 再輸入一次 `/remote-control` 即可中斷連線。

與 CLI 不同，這裡不能指定名稱，也不會顯示 QR Code。關閉 VS Code 後 session 就會離線。

---

<a id="sec-5"></a>
## 五、手機端連線步驟

1. 安裝 **Claude** App（在桌機的 `claude` 中輸入 `/mobile`，可顯示下載用的 QR Code）。
2. 登入與桌機**相同的帳號與組織**。
3. 開啟 **Code** 分頁：
   - **接續既有 session**：在 session 清單中依名稱選取，或掃描桌機顯示的 QR Code。
   - **開新 session**：在 **Devices** 清單點選桌機，再選資料夾（桌機需先以方式 A 執行）。

> **網頁端備用入口**：用瀏覽器開啟 [claude.ai/code](https://claude.ai/code)，登入同一帳號也能操控。

---

<a id="sec-6"></a>
## 六、常用管理與維護

| 目的 | 做法 |
| :--- | :--- |
| **查看狀態或中斷連線（CLI 對話）** | 再輸入一次 `/remote-control`，從面板操作；中斷後本機對話仍會繼續 |
| **停止伺服器模式** | 在該終端機按 `Ctrl + C` |
| **停止後接回** | 在同一資料夾執行 `claude remote-control --continue`（約 4 小時內） |
| **完全停用此功能** | 在 `~/.claude/settings.json` 設定 `"disableRemoteControl": true` |
| **診斷問題** | `claude doctor` |

<a id="sec-6-rename"></a>
### 如何修改名稱（Rename）

- **進行中的對話**：輸入 `/rename 新名稱`，或從手機 App／claude.ai 改名（本機 `claude --resume` 顯示的名稱會同步更新）。如果啟動時已用 `--name` 等方式指定名稱，以指定的名稱優先，建議直接從手機 App 或 claude.ai 改名。
- **自動產生的名稱**：預設以電腦主機名稱開頭，可用 `--remote-control-session-name-prefix <前綴>` 更改。

> `--name` 設定的是 **session 名稱**。如何更改 Devices 清單中的桌機名稱，官方未載明。

<a id="sec-6-push"></a>
### 手機推播通知

1. 在手機 App 登入，並允許系統通知。
2. 在桌機的 `claude` 輸入 `/config`，依需要開啟：
   - **Push when Claude decides**：由 Claude 判斷何時通知。
   - **Push when actions required**：需要你核准或回答時通知。
3. Android 請將 Claude App 排除在電池最佳化之外，否則通知可能延遲。

若顯示 **No mobile registered**，開啟一次手機 App 即可重新登錄。

---

<a id="sec-7"></a>
## 七、資源、資料與安全須知

- **執行位置**：Claude 執行的指令與檔案存取都在桌機上，手機只是操作介面。
- **網路**：桌機只對外發出 HTTPS 連線，不開放任何連入的 port，不需設定 Port Forwarding。
- **資料儲存**：連線期間的對話紀錄（訊息、回覆、工具活動）**會存放在 Anthropic 伺服器**。用於公司專案前，請先確認符合公司規定。
- **裝置驗證**：可啟用 **Trusted Devices**，要求以已登錄的裝置並重新驗證身分後才能操控；Team／Enterprise 的 Owner 可強制要求。

---

<a id="sec-8"></a>
## 八、簡易排錯

| 狀況或訊息 | 處理方式 |
| :--- | :--- |
| 手機看不到 session | 確認桌機的 `claude` 仍在執行，且兩邊的帳號與**組織**都相同 |
| `disabled by your organization's policy` | 請 Owner 開啟 Remote Control；並檢查本機是否設了 `disableRemoteControl` |
| `requires a claude.ai subscription` | 執行 `claude auth login`；若訊息提到 `ANTHROPIC_API_KEY` 等項目，將其移除 |
| `requires a full-scope login token` | 移除 `CLAUDE_CODE_OAUTH_TOKEN`，執行 `claude auth login` 後重新啟動 |
| `isn't enabled for this account` | `claude auth logout` 後重新登入，並執行 `claude update` |
| `only available when using Claude via api.anthropic.com` | 移除訊息中指出的環境變數，例如 `ANTHROPIC_BASE_URL` |
| `Remote credentials fetch failed` | 檢查 VPN、Proxy、防火牆是否擋住 443 port |
| 斷線後沒有恢復 | 對話模式重新輸入 `/remote-control`；伺服器模式斷網約 10 分鐘會結束，需重新啟動並加上 `--continue` |

---

<a id="sec-9"></a>
## 九、與 Antigravity Remote Control 的差異

| 項目 | Antigravity（`agy`） | Claude Code（`claude`） |
| :--- | :--- | :--- |
| **背景常駐** | `agy remote-control start` | 官方 Remote Control 文件未提供，需保持 `claude` 執行 |
| **開機／登入自動啟動** | 內建 | 官方 Remote Control 文件未提供 |
| **關閉終端機後** | 背景服務繼續運作 | 離線 |
| **單次對話連線** | `agy --remote-control`、`/remote-control` | `claude --remote-control`、`/remote-control` |
| **桌面 App** | 支援 | 支援 |
| **編輯器** | 獨立版 IDE 不支援 | VS Code 擴充功能支援 |
| **工作帳號** | 管理員啟用後，用 `pair` 配對 | Owner 啟用後，登入同一帳號與組織 |
| **網頁入口** | antigravity.google | claude.ai/code |

> `claude --bg` 的背景 session 在關閉終端機後仍會執行，但官方文件沒有說明能否搭配 Remote Control 從手機操控，因此不列為建議做法。

---

<a id="sources"></a>
## 官方資料來源

- [Remote Control](https://code.claude.com/docs/en/remote-control)
- [Claude Code Desktop](https://code.claude.com/docs/en/desktop)
- [Claude Code on mobile](https://code.claude.com/docs/en/mobile)
- [Agent view（背景 session）](https://code.claude.com/docs/en/agent-view)
- 本機指令：`claude --help`、`claude remote-control --help`（2.1.357）

Antigravity 欄位的資料取自本 repo 的 `Antigravity/antigravityapp＠android/antigravity-remote-control-guide.md`。
