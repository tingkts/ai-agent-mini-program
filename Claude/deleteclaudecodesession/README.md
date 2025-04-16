# Claude Code session 刪除工具

把一個 Claude Code session 在本機的所有殘留**永久刪除**，可在 **Windows** 與 **Ubuntu** 上獨立執行，不需要開 Claude Code。

只用 Python 標準函式庫，不必安裝任何套件（需要 Python 3.8 以上；Ubuntu 22.04/24.04 內建的 python3 就能用）。

## 檔案

| 檔案 | 用途 |
|---|---|
| `delete_claude_session.py` | 主程式（跨平台） |
| `delete-claude-session.bat` | Windows 啟動檔（雙擊即可） |
| `delete-claude-session.sh` | Ubuntu / Linux 啟動檔 |

## 使用方式

**Windows**：雙擊 `delete-claude-session.bat`，或在命令列執行：

```bat
delete-claude-session.bat
delete-claude-session.bat list
```

**Ubuntu**：

```bash
chmod +x delete-claude-session.sh      # 第一次
./delete-claude-session.sh
./delete-claude-session.sh list
```

也可以直接用 Python 執行：Windows 用 `python delete_claude_session.py`，Ubuntu 用 `python3 delete_claude_session.py`。

### 互動選單（不加參數，全程不用打字）

```
Claude Code session 刪除工具
↑↓ 移動　Enter／空白鍵 勾選或取消　選好後移到最下面「完成選擇」按 Enter　Esc／q 離開

> [x] 修 bug 的那次對話
      fc020cdc-0e66-4bb8-…　2026-11-30 14:02:11　852.7 KB　C:\work\proj
  [ ] 寫文件
      3a1b…
  [ ] 目前開著的 session（使用中，不能刪）

  [ 完成選擇，下一步 → ]　已勾選 1 個
```

1. 列出所有 session（新到舊，顯示名稱、ID、最後寫入時間、大小、工作目錄）
2. **↑↓** 移動，**Enter**（或空白鍵）勾選／取消勾選，可一次勾多個；PgUp／PgDn／Home／End 快速移動
3. 移到最下面「完成選擇」按 **Enter**，列出每個勾選的 session 會刪除／修改哪些東西
4. 最後問「全部確認過了嗎？」，用 **←→** 選「是，開始刪除／否，回到清單／離開」，按 Enter
5. 選「是」才開始刪除，刪完逐一驗證並列出結果

正在使用中（2 分鐘內有寫入）的 session 會標示「使用中，不能刪」，勾不起來。

互動選單需要在終端機視窗裡執行（Windows 的命令提示字元／PowerShell／Windows Terminal，或 Ubuntu 的終端機）。

### 命令列模式

```bash
delete_claude_session.py list                        # 列出所有 session
delete_claude_session.py find <ID 開頭或名稱關鍵字>   # 搜尋
delete_claude_session.py delete <完整 ID>            # 預演：只列出會刪什麼，不刪
delete_claude_session.py delete <完整 ID> --yes      # 真的刪除（永久，無法復原）
delete_claude_session.py delete <完整 ID> --yes --force   # 略過「10 分鐘內有寫入」的保護
```

結束代碼：`0` 成功、`1` 找不到、`2` 參數錯誤、`3` session 可能正在使用、`4` 刪完仍有殘留、`5` ID 出現在全域資料、`6` 不是 session、`7` 安全檢查中止、`8` 保護檢查失敗（刪到不該刪的東西）、`9` 刪除期間有其他程式移除了檔案、`130` 使用者取消。

## 保護檢查（每次刪除後自動執行）

刪除前先把 `~/.claude` 裡所有檔案與資料夾、回收筒裡原本在 `~/.claude` 的項目、共用 memory 的內容記下來，刪除後逐一比對：

```
保護檢查（刪除前後比對）：
  ✔ 同專案資料夾內的其他 session（3 個 session）：41 個，全部都還在
  ✔ 其他專案的 session（9 個 session）：212 個，全部都還在
  ✔ 全域資料與其他檔案（設定、skills、plugins、共用 memory…）：1408 個，全部都還在
  ✔ 資源回收筒裡其他原本在 ~/.claude 的項目：0 個，全部都還在
  ✔ 共用 memory 裡其他 session 的內容：都還在
```

- **同專案資料夾內的其他 session**：依 session ID 判斷，包含它們放在 `file-history/`、`session-env/` 等處的資料。預演時也會先列出這些 session。
- **哪些可以不見**：不是沿用刪除流程算出的清單，而是用允許清單規則**獨立重新判斷**。這樣就算刪除流程本身有 bug，也抓得到。
- **共用 memory**：`conversation-export-skips.md`、`MEMORY.md` 裡其他 session 的 ID 必須都還在；`MEMORY.md` 裡不屬於這個 session 的索引行（例如指向其他筆記的）也必須一行不少。
- **分辨是誰刪的**：工具會記下自己刪了哪些路徑。不見的檔案如果是本工具刪的，標 ✖（代碼 8）；如果不是（例如其他正開著的 Claude Code 剛好清掉自己的暫存檔），標 ⚠（代碼 9）並列出路徑。

## 會刪什麼

都在 `~/.claude`（Windows 是 `C:\Users\<你>\.claude`）底下，而且路徑要能精確對應到這個 session ID：

- `projects/<專案>/<ID>.jsonl`（對話紀錄）與 `projects/<專案>/<ID>/`
- `projects/<專案>/memory/export-history-<ID>.md`
- `file-history/<ID>/`、`session-env/<ID>/`、`tasks/<ID>/`、`todos/<ID>…`、`debug/<ID>…`
- 共用 memory 裡**確定只屬於這個 session** 的段落（`conversation-export-skips.md`、`MEMORY.md` 的索引行）
- 刪完後變空的 memory 資料夾與專案紀錄資料夾（只用 rmdir）
- 回收區裡原本是上述檔案的項目：
  - Windows：資源回收筒（`$Recycle.Bin`）
  - Ubuntu：垃圾桶（`~/.local/share/Trash`，以及 `~/.claude` 所在磁碟的 `.Trash-<uid>`）

## 不會動的東西

專案工作目錄（你的程式碼）、其他 session、`CLAUDE.md`、`settings.json`、skills、plugins、`history.jsonl`、`~/.claude.json`。

## 安全設計

- **允許清單**：只刪上面列的精確路徑；名稱含 ID 但不在清單內的只列出來，不刪。
- **全域衝突就中止**：ID 若出現在 skills、plugins、cache 或全域設定檔中，代表它不是 session ID，整個中止。
- **必須是真的 session**：`projects/` 底下找不到它的紀錄就中止。
- **正在使用的不刪**：2 分鐘內有寫入一律不刪（所以刪不掉目前正在用的 session）；10 分鐘內有寫入要另外確認（`--force` 或互動模式回答 yes）。
- **共用 memory 不確定就不改**：同一段落混有其他 session 的內容就整檔不改，只提醒你。寫入前會確認檔案沒被其他 session 改過。
- 所有刪除路徑都確認真實位置在 `~/.claude` 內；捷徑／symlink 只移除捷徑本身。
- 有設定 `CLAUDE_CONFIG_DIR` 環境變數時，以它取代 `~/.claude`。

> 刪除前請先關掉要刪的那個 session 的 Claude Code 視窗。刪除是永久的，無法復原。
