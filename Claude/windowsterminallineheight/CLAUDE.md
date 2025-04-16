# windowsterminallineheight

本機 Windows Terminal 行高、字型大小調整的備份與紀錄。這裡沒有程式碼，只有備份檔和對話紀錄。

## 相關位置

- Windows Terminal 設定檔：`%LOCALAPPDATA%\Packages\Microsoft.WindowsTerminal_8wekyb3d8bbwe\LocalState\settings.json`
- 行高設定在 `profiles.defaults.font.cellHeight`（要放在 `defaults` 裡面，直接放在 `profiles` 底下無效）
- 字型大小設定在 `profiles.defaults.font.size`（單位 pt；沒設定時是內建預設 12）
- 新視窗的預設大小在最上層的 `initialCols` / `initialRows`（單位是字元，依字型大小換算像素；9 pt＋行高 1.5 時每格約 7×18 像素，視窗邊框約 33×57 像素）。目前沒有設定，用內建的 120×30
- 系統的預設終端機是「讓 Windows 決定」＝ Windows Terminal，所以開 cmd／PowerShell 都套用這裡的設定

## 這個資料夾的檔案

| 檔案 | 內容 |
|---|---|
| `settings.json.bak-20261207-original` | 原本的預設值：`"defaults": {}`，沒有任何 font 設定。「恢復原狀」用這份 |
| `conversation-export-2026-12-07-15-10-22.md` | 最早討論行距的對話紀錄 |

Windows Terminal 的 `LocalState` 資料夾裡也有一份相同的 `settings.json.bak-20261207-original`。

中間版本（行高 1.8、字型大小 10、預設視窗 224×46／176×46 等）的備份已於 2026-12-24 刪除：它們跟 `-original` 只差在上面那幾個數值，需要時直接改數值即可，歷史數值記在 Claude 的 memory。

## 修改或還原時的規則

- 改 `settings.json` 前，先把目前的檔案複製成 `LocalState\settings.json.bak-previous`（覆蓋同一份，只保留上一版），出錯時用它復原。不要再為每個中間版本另存備份。
- 「還原成原本預設值」：先看目前的 `settings.json`。如果使用者之後改過其他設定，只拿掉 `defaults.font`（`cellHeight`、`size`）和最上層的 `initialCols`／`initialRows`，不要用 `-original` 整份覆蓋。
- 改完確認 JSON 能解析，並提醒使用者若沒生效就重開 Windows Terminal（縮放過的視窗按 `Ctrl + 0` 回到設定的字型大小）。
- 回答一律用繁體中文。
