# windowsterminallineheight

本機 Windows Terminal 行高（`cellHeight`）調整的備份與紀錄。這裡沒有程式碼，只有備份檔和對話紀錄。

## 相關位置

- Windows Terminal 設定檔：`%LOCALAPPDATA%\Packages\Microsoft.WindowsTerminal_8wekyb3d8bbwe\LocalState\settings.json`
- 行高設定在 `profiles.defaults.font.cellHeight`（要放在 `defaults` 裡面，直接放在 `profiles` 底下無效）

## 這個資料夾的檔案

| 檔案 | 內容 | 能否用來還原 |
|---|---|---|
| `settings.json.bak-20261207-original` | 沒有行高設定（`"defaults": {}`），原本的預設值 | 可以，「恢復原狀」用這份 |
| `settings.json.bak-20261207-cellHeight1.8` | 行高 1.8 的版本 | 可以 |
| `settings.json.bak-20261207` | 使用者手改出錯的版本，JSON 格式無效 | **不可以** |
| `conversation-export-2026-12-07-15-10-22.md` | 最早討論行距的對話紀錄 | — |

Windows Terminal 的 `LocalState` 資料夾裡也有同名的三份備份，內容相同。

## 修改或還原時的規則

- 改 `settings.json` 前先備份目前的檔案。
- 還原前先看目前的 `settings.json`：如果使用者之後改過其他設定，只拿掉 `defaults.font.cellHeight`，不要用舊備份整份覆蓋。
- 改完確認 JSON 能解析，並提醒使用者若沒生效就重開 Windows Terminal。
- 回答一律用繁體中文。
