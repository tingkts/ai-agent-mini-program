---
name: session-op
description: Claude Code session 操作工具箱（Windows 本機、WSL wsl -u ting、遠端 thor / ironman）。目前功能：list — 列出所有 session 的名稱（claude -r 顯示的名稱）、最後使用時間、專案路徑與完整 Session ID，並匯出框線表格 txt 到 C:\Users\tingsung\Desktop\workspace（範圍 windows / wsl / thor / ironman 可多選，預設 all = 全部）；rename — 指定 Session ID 改名，在四個環境中尋找，同一個 ID 出現在多處時列出讓使用者選；enter — 指定 Session ID 開一個新的 console 視窗（Windows Terminal）進入該 session（WSL 用 wsl -u ting、thor / ironman 用 ssh），同一個 ID 出現在多處時列出讓使用者選；delete — 指定 Session ID 刪除 session（移到 ~/.claude/session-trash 可還原），同一個 ID 出現在多處時列出讓使用者選；delete trash 清空各環境的 session-trash（可只清 N 天前的）。使用者說「列出所有 session」「有哪些 session」「匯出 session 清單」「session 改名」「rename session」「進入 session」「打開 session」「enter session」「刪除 session」「delete session」「清空 session-trash」「清垃圾桶」「session op」或輸入 /session-op 時使用。
---

# Claude Code session 操作（session-op）

用法：`/session-op <功能> [參數]`。

| 功能 | 說明 |
|---|---|
| `list [windows] [wsl] [thor] [ironman] [all]` | 列出所有 session 並匯出 txt（見下方「功能：list」） |
| `rename <Session ID> <新名稱>` | 把指定 session 改名（見下方「功能：rename」） |
| `enter <Session ID>` | 開新 console 視窗進入指定 session（見下方「功能：enter」） |
| `delete <Session ID>` | 刪除指定 session，移到垃圾桶可還原（見下方「功能：delete」） |
| `delete trash [環境...] [天數]` | 永久清空 session-trash（見下方「功能：delete → 清空 session-trash」） |

- 沒給功能、或只給 `windows` / `wsl` / `thor` / `ironman` / `all` → 當作 `list`。
- 使用者要的功能不在上表 → 告訴他目前只有哪些功能，不要自己猜著做。
- 所有功能共用一支腳本 `~/.claude/skills/session-op/session_op.py`，在 Windows 的 PowerShell 執行；WSL 用 `wsl -u ting`、thor / ironman 用 `ssh` 進去操作（腳本經 stdin 送過去，遠端只需要 python3）。
- 執行前都先設定 UTF-8：`$env:PYTHONIOENCODING = "utf-8"; [Console]::OutputEncoding = [Text.Encoding]::UTF8`
- 共用設定：WSL 使用者預設 `ting`；thor = `ssh tingsung@172.16.127.109`、ironman = `ssh tingsung@172.16.127.108`（金鑰登入，定義在腳本的 `REMOTES`）；匯出檔固定存在 `C:\Users\tingsung\Desktop\workspace`。
- 新增功能時：在上表加一列，並在下面加一個「功能：<名稱>」章節；腳本放在本資料夾。
- **備份同步（使用者要求，必做）**：本資料夾的檔案（`SKILL.md`、`session_op.py`、`操作手冊.md`，不含 `__pycache__`）**只要有修改，改完就複製一份到**
  `C:\Users\tingsung\Desktop\trash\ai-agent-mini-program\Claude\claudesessionop\session-op\`（覆蓋舊檔），並用雜湊確認一致後告訴使用者。
  `session-list.txt` 由腳本在 list 匯出時自動同步到該資料夾的根目錄（印 `MIRROR` 列）。memory 不要同步。

---

## 功能：list

### 參數

| 參數 | 範圍 |
|---|---|
| `windows` | 只列 Windows 本機（`C:\Users\<user>\.claude\projects`） |
| `wsl` | 只列 WSL 使用者 `ting`（`/home/ting/.claude/projects`） |
| `thor` | 遠端 thor（`ssh tingsung@172.16.127.109`，`~/.claude/projects`） |
| `ironman` | 遠端 ironman（`ssh tingsung@172.16.127.108`，`~/.claude/projects`） |
| `all`（或沒給參數） | 全部：Windows + WSL + thor + ironman |

可以多選，例如 `list thor ironman`；表格固定依 Windows → WSL → thor → ironman 的順序。

使用者另外指定 WSL 使用者時加 `--wsl-user <名稱>`；指定輸出位置時加 `--out <目錄>`。

**排序（使用者要求）：每個環境內預設「分群 + 群內依時間」**（`--sort group`，可省略）：
- 群名 = 名稱最後一個「 > 」之前的部分（例如 `yocto > ms5629 renew202612 > mtk g520 rity-scarthgap bsp > emulator` 的群是 `yocto > ms5629 renew202612 > mtk g520 rity-scarthgap bsp`）；名稱沒有「 > 」的自成一群。
- 群與群之間依群名 A→Z（不分大小寫，中文開頭排在英文後）；同一群內依最後使用新→舊，同時間再依名稱。
- 使用者要求時才改用 `--sort name`（名稱 A→Z）或 `--sort time`（最後使用新→舊）。
- 對話裡的表格也照同一個順序呈現。

### 做法

腳本：`~/.claude/skills/session-op/session_op.py`（list 只讀 session 紀錄，不改任何 session）。
名稱取法比照 `claude -r`：自訂名稱（`/rename`，紀錄裡的 `custom-title`）> AI 標題（`ai-title`）> 最後一句提示（`last-prompt`）。

1. **找出目前 session 的 ID**（用來在清單標註）：目前工作目錄對應的 `~/.claude/projects/<專案>/` 裡最新修改的 `.jsonl`，檔名就是 ID。找不到就省略 `--current`。
2. **一個指令完成列出 + 匯出**（在 Windows 的 PowerShell 執行；腳本會自己用 `wsl -u ting` 掃 WSL、用 `ssh`（BatchMode，連線逾時 8 秒）掃 thor / ironman，遠端只需要 python3，不用事先放腳本）：

   ```powershell
   $env:PYTHONIOENCODING = "utf-8"; [Console]::OutputEncoding = [Text.Encoding]::UTF8
   python -I "$HOME\.claude\skills\session-op\session_op.py" export all --current <目前 SessionId>
   ```

   - `export` 後面放要列的環境：`windows` / `wsl` / `thor` / `ironman`（可多個）或 `all`；不放 = all。
   - 檔名固定是 `session-list.txt`（UTF-8 含 BOM、CRLF 換行；每個環境一張 console 風格框線表格：# / 最後使用 / Session 名稱 / 專案路徑 / Session ID，預設分群 + 群內依時間排序，中文字算 2 格寬對齊），固定存在 **`C:\Users\tingsung\Desktop\workspace`**（不論目前工作目錄在哪），每次匯出直接覆蓋舊檔（檔案裡的「匯出時間」會更新）。
   - 程式印出：`FILE<Tab>檔案路徑`、`MIRROR<Tab>備份路徑`（同步到 claudesessionop\session-list.txt）、每個環境 `COUNT<Tab>環境<Tab>筆數`、失敗時 `ERROR<Tab>原因`。
3. **讀取產生的 .txt 檔**，依下方格式把清單呈現給使用者。

- 某個環境失敗（WSL 沒開、主機連不上、SSH 要密碼、沒有 python3）時，文件裡會註記哪一邊沒列出與錯誤原因，其他環境照常匯出。回報時照實說明。
- 同一個 Session ID 出現在兩個環境（例如紀錄檔被複製過去），兩邊照列，回報時提醒使用者。
- 若 session 本身跑在 WSL / Linux 裡：只能用 `python3 ~/.claude/skills/session-op/session_op.py scan wsl` 列出 WSL 的 session（TSV），依 export 產生的 .txt 版面自行整理並寫成同名格式的 .txt，並說明看不到 Windows 的 session。

### 呈現方式

用繁體中文回覆，在對話中用表格呈現（文件本身是 .txt 框線表格）：每個環境一個標題（`## Windows（N 個）`、`## WSL ting（N 個）`、`## thor（N 個）`、`## ironman（N 個）`），各一張表：

| 最後使用 | Session 名稱 | 專案路徑 | Session ID |

- 名稱完整列出，不截斷；非自訂名稱後加註（AI 標題）或（最後提示）。
- 目前這個 session 加註。
- **Session ID 一律顯示完整 36 碼**（例如 `9127bfcb-f607-4c02-8921-f688b87886f5`），用反引號包起來，**絕對不可以截斷或寫成 `9127bfcb-…`**，就算表格很寬也一樣。
- 專案路徑取自 session 紀錄裡的實際工作目錄（`cwd`，優先選與專案資料夾名稱對得上的那個）；紀錄裡完全沒有 `cwd` 時才由資料夾名稱推測，這種情況要提醒可能不準。
- 最後列出**匯出文件的完整絕對路徑**，並提醒接續 session 的方式：在它所屬的環境 `cd` 到專案路徑，執行 `claude -r <Session ID>`。

---

## 功能：rename

`/session-op rename <Session ID> <新名稱>`。Session ID 可以給完整 36 碼，或開頭至少 8 碼。
沒給 ID 或新名稱 → 先問使用者，不要自己猜。

改名的原理：在該 session 紀錄檔（`~/.claude/projects/<專案>/<ID>.jsonl`）尾端加一筆
`{"type":"custom-title","customTitle":"<新名稱>","sessionId":"<ID>"}`，和在 session 裡打 `/rename` 寫入的格式相同。
只會「加一行」，不會改動或刪除原有內容；要改回來就再 rename 一次。

### 做法

1. **找出 session 在哪裡**（四個環境都找）：

   ```powershell
   python -I "$HOME\.claude\skills\session-op\session_op.py" find <Session ID>
   ```

   - 印出一張表（# / 環境 / 最後使用 / 目前名稱 / 專案路徑 / Session ID），接著 `FOUND<Tab>筆數`，
     每筆 `MATCH<Tab>序號<Tab>環境<Tab>最後使用<Tab>名稱來源<Tab>目前名稱<Tab>SessionId<Tab>專案路徑<Tab>紀錄檔路徑<Tab>距上次寫入秒數`，
     某環境連不上時有 `ERROR<Tab>原因`（照實告訴使用者那一邊沒搜到）。
   - 使用者指定了環境（例如「thor 上的」）就在 ID 後面加環境名稱，只找那幾個。
2. **依找到的筆數處理**：
   - **0 筆**：告訴使用者四個環境都找不到（列出哪些環境有搜、哪些失敗），不做任何修改。
   - **1 筆**：直接進行第 3 步。
   - **2 筆以上**（同一個 ID 出現在多個環境，或開頭碼對到多個 session）：**用 AskUserQuestion 列出讓使用者選**，
     `multiSelect: true`，每個選項的 label 是「環境」、description 是「目前名稱 / 最後使用 / 專案路徑 / 完整 Session ID」。
     使用者選了哪幾筆就改哪幾筆；一筆都沒選就不改。
3. **改名前的檢查**：
   - 要改的是**目前這個 session**（同環境、同 ID）→ 不要用腳本改，請使用者直接在這裡打 `/rename <新名稱>`（執行中的 session 會把自己的名稱寫回去，用腳本改會被蓋掉）。
   - 距上次寫入少於 600 秒 → 那個 session 可能正開著。先問使用者它是否還開著；開著的話建議先關掉（關掉時它可能把舊名稱寫回去），使用者確認後再改。
4. **執行改名**（每一筆各執行一次，路徑用 MATCH 列的「紀錄檔路徑」，原封不動帶入）：

   ```powershell
   python -I "$HOME\.claude\skills\session-op\session_op.py" rename <環境> "<紀錄檔路徑>" "<新名稱>"
   ```

   - 成功印 `OK<Tab>自訂<Tab><新名稱>`（腳本改完會重新讀回確認）；失敗印 `ERROR<Tab>原因`，照實回報。
   - 腳本只接受 `~/.claude/projects` 底下、檔名是 UUID 的 `.jsonl`，其他路徑一律拒絕。
5. **回報**：用表格列出每一筆「環境 / 舊名稱 → 新名稱 / 完整 Session ID」，並提醒：在那個環境執行 `claude -r` 就會看到新名稱。
   改完後若使用者想更新清單，再跑一次 list。
---

## 功能：enter

`/session-op enter <Session ID>`（使用者打舊名稱 `entersession` 也當作 `enter`）。Session ID 可以給完整 36 碼，或開頭至少 8 碼。沒給 ID → 先問使用者。

Claude 這邊的工具沒有互動式終端機，不能在對話裡直接進入 session，所以做法是**開一個新的 console 視窗**（Windows Terminal，`wt -w new`，不是在現有視窗加分頁）跑 `claude -r <ID>`：

| 環境 | 新視窗裡執行的東西 |
|---|---|
| windows | `cmd /k claude -r <ID>`，起始目錄 = 專案路徑 |
| wsl | `wsl -u ting --cd <專案路徑> -e bash -lic "claude -r <ID> ..."` |
| thor / ironman | `ssh -t tingsung@<IP> "bash -lic 'cd <專案路徑> && claude -r <ID> ...'"` |

- 一定要先 cd 到 session 的專案路徑，`claude -r <ID>` 才找得到它。
- Linux 端用 `bash -lic` 才會載入 `~/.local/bin`（claude 裝在那裡）。
- claude 結束後視窗會留在那個環境的 shell，不會直接關掉。
- 視窗標題是「環境 + ID 前 8 碼」。

### 做法

1. **找 session**：和 rename 相同，`python -I "$HOME\.claude\skills\session-op\session_op.py" find <Session ID> [環境...]`，看 `FOUND` / `MATCH` / `ERROR`。
2. **依筆數處理**：
   - **0 筆**：告訴使用者找不到（哪些環境有搜、哪些失敗），不開任何東西。
   - **1 筆**：直接進行第 3 步。
   - **2 筆以上**：**用 AskUserQuestion 列出讓使用者選一個**（`multiSelect: false`），label 是「環境」，description 是「目前名稱 / 最後使用 / 專案路徑 / 完整 Session ID」。
3. **檢查**：
   - 要進的是**目前這個 session**（同環境、同 ID）→ 不要開，告訴使用者已經在這個 session 裡了（同一個 session 開兩份會互相寫亂紀錄）。
   - 距上次寫入少於 600 秒 → 可能正開在別的視窗，先問使用者；開著的話請他直接切過去用，或先關掉再開。
4. **開新視窗**（路徑用 MATCH 列的「專案路徑」欄，ID 用完整 36 碼）：

   ```powershell
   python -I "$HOME\.claude\skills\session-op\session_op.py" enter <環境> "<專案路徑>" <完整 Session ID>
   ```

   - 印 `CMD<Tab>實際執行的指令`、`LAUNCHED<Tab>環境<Tab>起始目錄`；專案路徑已不存在會先印 `WARN`（改從家目錄開，claude 可能找不到 session，要轉告使用者）；連不上印 `ERROR`。
   - 加 `--dry-run` 只印指令不開視窗（使用者只想要指令時用）。
5. **回報**：說明已開了哪個環境的新 console 視窗、進入哪個 session（名稱 + 完整 ID）。
   同時附上 CMD 那行指令，方便使用者之後自己複製貼上執行。
   視窗沒出現（例如 Windows Terminal 沒裝）時，把手動指令給使用者：
   Windows `cd /d <路徑> && claude -r <ID>`；WSL `wsl -u ting --cd <路徑>` 後 `claude -r <ID>`；thor / ironman `ssh tingsung@<IP>`、`cd <路徑>`、`claude -r <ID>`。
---

## 功能：delete

`/session-op delete <Session ID>`。Session ID 可以給完整 36 碼，或開頭至少 8 碼。沒給 ID → 先問使用者。

刪除的範圍：該環境 `~/.claude` 底下**名稱含這個 Session ID** 的檔案與資料夾，通常有：
對話紀錄 `projects/<專案>/<ID>.jsonl`、同名附屬資料夾（subagents 等）、`file-history/<ID>`、`session-env/<ID>`、`statusline-state/<ID>.json`。

- **不是直接刪掉**，而是保留相對路徑**移到該環境的 `~/.claude/session-trash/<時間>-<ID>/`**，刪錯可以搬回來。
- `memory/` 裡的檔案（例如 `export-history-<ID>.md`）**不動**，會列為 KEEP 告訴使用者。
- `~/.claude/history.jsonl`（所有專案共用的輸入歷史）不動。

### 做法

1. **找 session**：和 rename 相同，`python -I "$HOME\.claude\skills\session-op\session_op.py" find <Session ID> [環境...]`。
2. **依筆數處理**：
   - **0 筆**：告訴使用者找不到（哪些環境有搜、哪些失敗），不刪任何東西。
   - **1 筆**：進行第 3 步。
   - **2 筆以上**：**用 AskUserQuestion 列出讓使用者選**（`multiSelect: true`），label 是「環境」，description 是「目前名稱 / 最後使用 / 專案路徑 / 完整 Session ID」。選了哪幾筆就刪哪幾筆；都沒選就不刪。
3. **檢查**：
   - 要刪的是**目前這個 session**（同環境、同 ID）→ 拒絕，不要刪。
   - 距上次寫入少於 600 秒 → 可能正開著，先問使用者；開著的話請他先關掉再刪。
4. **先預覽**（每一筆各跑一次，ID 用完整 36 碼）：

   ```powershell
   python -I "$HOME\.claude\skills\session-op\session_op.py" delete <環境> <完整 Session ID> --dry-run
   ```

   印出 `ITEM<Tab>dir|file<Tab>位元組<Tab>路徑`、`KEEP<Tab>路徑`、`DRYRUN<Tab>將來的垃圾桶路徑`；找不到紀錄檔印 `ERROR`。
5. **確認**：把預覽整理成表格（環境 / 名稱 / 會移走的項目與大小 / 保留的項目），**用 AskUserQuestion 問使用者是否確定刪除**。
   使用者沒有明確確認就不刪。
6. **執行**（拿掉 `--dry-run`）：

   ```powershell
   python -I "$HOME\.claude\skills\session-op\session_op.py" delete <環境> <完整 Session ID>
   ```

   成功印 `TRASHED<Tab>垃圾桶路徑`；有東西沒搬走印 `ERROR`，照實回報。
7. **回報**：每一筆的環境、名稱、完整 ID、垃圾桶路徑；說明 `claude -r` 和 list 都不會再看到它。
   還原方式：把垃圾桶資料夾裡的東西依相對路徑搬回該環境的 `~/.claude/`。
   要永久刪除：刪掉該環境的 `~/.claude/session-trash/<時間>-<ID>/`（使用者要求時才做，做之前再確認一次）。
### 清空 session-trash（`delete trash`）

`/session-op delete trash [windows] [wsl] [thor] [ironman] [all] [N]`
- 環境可多選，不給 = all（四個環境都清）。
- 給一個數字 N（或使用者說「N 天前的」）→ 只清**放進垃圾桶超過 N 天**的項目；不給 = 全部。
- 這是**永久刪除，無法還原**。只會刪 delete 放進去的資料夾（名稱是 `<時間>-<SessionId>`），垃圾桶裡其他東西不碰。

做法：

1. **先預覽**：

   ```powershell
   python -I "$HOME\.claude\skills\session-op\session_op.py" empty-trash [環境...] [--older-than N] --dry-run
   ```

   每筆 `TRASH<Tab>環境<Tab>刪除時間<Tab>SessionId<Tab>名稱<Tab>位元組<Tab>路徑`，每個環境一行 `SUMMARY<Tab>環境<Tab>筆數<Tab>位元組`，連不上印 `ERROR`。
2. **全部環境都是 0 筆** → 告訴使用者垃圾桶是空的，結束。
3. **確認**：把預覽整理成表格（環境 / 刪除時間 / 名稱 / 完整 Session ID / 大小），加上每個環境的筆數與總大小，
   **用 AskUserQuestion 問使用者是否永久刪除**（選項：全部清空 / 只清 N 天前的 / 取消；使用者已指定天數時就只問確定或取消）。
   沒有明確確認就不刪。
4. **執行**（拿掉 `--dry-run`，環境與天數和預覽時相同）：

   ```powershell
   python -I "$HOME\.claude\skills\session-op\session_op.py" empty-trash [環境...] [--older-than N]
   ```

   每個環境印 `PURGED<Tab>環境<Tab>筆數<Tab>位元組`；有刪不掉的印 `ERROR`，照實回報。
5. **回報**：每個環境清掉幾筆、釋放多少空間（換算成 KB / MB）。