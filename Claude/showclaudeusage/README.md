# Claude 用量浮動視窗（showclaudeusage）

在 Windows 桌面顯示一個置頂、半透明的小視窗，隨時顯示 Claude Code 目前使用的模型，以及 5 小時、每週的用量。

```
模型：Opus 5.5 (default)
5 小時：43% / 57% (15:10)
每週：8% / 92% (12/6 07:00)
更新：14:05
```

- **模型**：目前 Claude Code 的預設模型。
- **5 小時 / 每週**：`已用量 / 剩餘量`，括號內是重置時間。5 小時只顯示時間，每週會加上日期（月/日）。
- **更新**：最後一次查詢的時間。

## 功能

- 視窗永遠置頂、半透明（75%），沒有標題列，也不會出現在工作列。
- 不接受鍵盤輸入，也不會搶走焦點，不會打斷你正在打字的視窗。
- 滑鼠**只能用左鍵拖曳移動**，可以放在桌面任何位置。放開後會記住位置，下次開啟時回到同一個地方。
- 每個整數分鐘（hh:mm:00）在背景自動查詢一次，不會跳出主控台視窗。

## 需求

- Windows（用到 Windows API 設定「不搶焦點」）。
- Python 3（含內建的 tkinter，不需要另外安裝套件）。
- 已安裝並登入 Claude Code，在命令列能執行 `claude`。
- 使用 Claude 訂閱方案登入；`/usage` 顯示的是訂閱的 5 小時 / 每週用量。

## 使用方式

| 動作 | 方法 |
|---|---|
| 啟動 | 雙擊 `start.bat` |
| 關閉 | 雙擊 `stop.bat` |
| 移動 | 用滑鼠左鍵拖曳視窗 |
| 開機自動啟動 | 按 `Win + R` 輸入 `shell:startup`，把 `start.bat` 的捷徑放進開啟的資料夾 |

視窗沒有關閉按鈕，也不接受輸入，所以要用 `stop.bat` 關閉，或在工作管理員結束 `pythonw.exe`。

## 運作原理

每個整數分鐘執行下面兩個指令，再從輸出取出需要的數字：

```
claude -p --no-session-persistence "/usage"
claude -p --no-session-persistence "/model"
```

- `/usage` 和 `/model` 是 Claude Code 的內建指令，會在本機處理，**不會把訊息送給模型**。
- `--no-session-persistence` 讓這些查詢不會被存成對話紀錄檔。

## 資源與用量

實測數據：

| 項目 | 數據 |
|---|---|
| 視窗常駐 | 約 40 MB 記憶體，閒置時幾乎不吃 CPU |
| 每次查詢 | 短暫啟動 `claude`，尖峰約 150 MB 記憶體，約 1.5～2.5 秒結束 |
| 每分鐘合計 | 約 3～4 秒的短暫負載 |
| Claude 額度 | 不消耗（查詢紀錄裡沒有任何模型回覆或 token 用量） |

## 檔案說明

| 檔案 | 說明 |
|---|---|
| `claude_usage_overlay.py` | 主程式 |
| `start.bat` | 用 `pythonw` 在背景啟動（不會出現主控台視窗） |
| `stop.bat` | 關閉視窗程式 |
| `overlay_pos.json` | 自動產生，記錄視窗位置；刪掉後會回到螢幕右上角 |

## 可調整的設定

在 `claude_usage_overlay.py` 開頭：

| 設定 | 預設值 | 說明 |
|---|---|---|
| `INTERVAL_SEC` | `60` | 查詢間隔（秒）；查詢時間會對齊這個間隔的整數倍 |
| `ALPHA` | `0.75` | 透明度，0～1，越小越透明 |

改完要先執行 `stop.bat` 再執行 `start.bat`，才會生效。

## 注意事項

- **「模型」是預設模型**：顯示的是 `claude /model` 回報的預設模型。如果你在某個 session 裡用 `/model` 臨時切換，視窗不會反映那個 session 的變化。
- **一定要直接呼叫 `claude`，不要經過 Git Bash**：Git Bash 會把開頭的 `/usage` 轉成 `C:/Program Files/Git/usage`，`claude` 會把它當成一般提問送給模型，這樣就會消耗額度。本程式是直接呼叫，沒有這個問題；如果你自己手動測試，請在 PowerShell 或 cmd 裡執行。
- **輸出格式依賴 Claude Code 的英文文字**：程式用 `Current session:`、`Current week (all models):`、`resets ...`、`Current model:` 這些字串取數字。Claude Code 改版後如果文字變了，該欄會顯示 `N/A`、少了重置時間，或模型顯示 `?`，需要調整程式裡的正規表示式。
- **百分比是 Claude 回報的整數**，所以「剩餘量」是 `100 - 已用量`，不是精確的 token 數量。
- **5 小時的重置時間只顯示時間**，如果跨過午夜，請自行判斷是隔天。
- **查詢失敗**（例如沒網路、`claude` 未登入、找不到 `claude` 指令）時，視窗會顯示錯誤訊息，下一分鐘會自動重試。
- 這個程式不會修改任何 Claude Code 設定（`~/.claude/settings.json`、`CLAUDE.md` 等都不會動），也不影響其他 Claude Code session。
