# 日曆鬧鐘（CalendarAlarm）

一款原生 Android **指定日期時間鬧鐘 App**，內建 **Gemini Chat 風格自然語言助理**（支援文字、語音與截圖辨識）以及 **純文字批次匯入／備份** 功能。

> 完全獨立於 Google Calendar / Google Tasks，使用 Android 原生 `AlarmManager.setAlarmClock()` 與前景服務響鈴，確保在鎖定螢幕與休眠狀態下準時響鈴、震動並跳出全螢幕通知。

---

## 核心功能

### 1. 原生指定日期鬧鐘引擎
- **指定精確日期與時間**：可設定未來任意年／月／日／時／分的鬧鐘，支援重複規則（不重複、每天、每週、每月、每年）、備註、震動開關、貪睡時間與自訂鈴聲。
- **真正準時響鈴**：採用 `AlarmManager.setAlarmClock()` 搭配 `ForegroundService`（使用系統 `USAGE_ALARM` 鬧鐘音量通道循環響鈴與震動）及 `Full-Screen Intent`（鎖屏直接跳出全螢幕響鈴介面與通知，支援關閉與貪睡）。
- **重開機自動恢復**：透過 `BootReceiver` 監聽開機、系統時間與時區變更，自動重新排程所有啟用中的鬧鐘。
- **月曆視圖與 D-Day 倒數**：月曆紅點標記、依日期篩選，以及清單頁的 `今天 / 明天 / D-N` 倒數標籤。

### 2. 內建 Gemini Chat 風格 AI 助理
- **自然語言設鬧鐘**：支援相對時間換算（例如「明天早上 8:00」、「下週三下午 3:30 看牙醫」、「每月 5 號早上 9:00 繳房租」），透過 Gemini Function Calling 直接操作本機鬧鐘資料庫（新增、查詢、刪除）。
- **多模態截圖辨識**：支援在聊天室挑選截圖，或從相簿／LINE／瀏覽器直接 **「分享 → 日曆鬧鐘」**，自動辨識車票、預約單、對話截圖中的日期與時間並排程鬧鐘。
- **語音輸入與對話複製**：支援 Android 語音轉文字輸入；每則提問與回覆皆支援長按選取與一鍵複製。

### 3. 動態模型檢查與智慧金鑰管理
- **不寫死模型版本**：即時查詢 Google 官方 `/v1beta/models` 介面，自動推薦最適合本任務的免費高速模型（預設 `gemini-flash-latest`），支援定期自動升級、舊模型退役自動無縫切換，以及手動輸入任意模型 ID。
- **剪貼簿自動偵測 API Key**：在 Google AI Studio 複製金鑰後切回 App，自動彈窗一鍵套用；同時支援 `AIza...`（Google AI Studio）與 `AQ....`（AI Studio / Vertex AI Express Mode）端點自動切換。

### 4. 純文字批次匯入與備份（免 API Key 備援）
- **「匯入」頁籤**支援以純文字格式一次建立多個鬧鐘（24 小時制）：
  ```text
  年-月-日-時-分 標題 | 備註 | 重複規則
  2026-12-25-08-30 搭高鐵 | 台北車站南下
  2027-01-05-09-00 繳房租 | 轉帳給房東 | 每月
  ```
- **一鍵複製 Gemini 提示詞**：當 API Key 達到配額限制時，可將提示詞貼給官方 Gemini App 產生上述格式，再貼回本 App 即時預覽並批次排程。
- **一鍵備份全部鬧鐘**：將現有所有鬧鐘匯出為相同純文字格式並複製到剪貼簿，重裝或換手機時可直接貼回還原。

---

## 技術架構

- **語言與 UI**：Kotlin 2.0、Jetpack Compose、Material 3
- **本機資料儲存**：Room Database（`calendar_alarms`、`chat_messages`）、SharedPreferences（`SettingsStore`）
- **原生鬧鐘核心**：`AlarmManager.setAlarmClock()`、`ForegroundService`（`mediaPlayback`）、`WakeLock`、`MediaPlayer`（`USAGE_ALARM`）、`VibrationEffect`
- **網路與 AI**：OkHttp 4 + Gemini REST API（Multimodal `inlineData` + Function Calling）
- **最低系統版本**：Android 8.0（API 26），目標版本 Android 15（API 35）

---

## 專案目錄結構

```text
app/src/main/java/com/calendaralarm/app/
├── CalendarAlarmApplication.kt   # Application 初始化與高優先鬧鐘通知頻道
├── MainActivity.kt               # 主畫面導覽、系統分享接收、剪貼簿 API Key 偵測
├── ai/
│   ├── GeminiAlarmAssistant.kt   # Gemini 對話、截圖多模態與工具呼叫引擎
│   ├── GeminiModelFetcher.kt     # 動態查詢與評分推薦可用 Gemini 模型
│   └── ImageHelper.kt            # 截圖壓縮快取與 Base64 編碼
├── alarm/
│   ├── AlarmScheduler.kt         # AlarmManager.setAlarmClock() 排程與貪睡管理
│   ├── AlarmReceiver.kt          # 鬧鐘觸發接收器與重複鬧鐘重排
│   ├── AlarmRingingService.kt    # 前景響鈴服務（鈴聲、震動、全螢幕通知）
│   ├── AlarmRingingActivity.kt   # 鎖定螢幕全螢幕響鈴介面
│   ├── AlarmActionReceiver.kt    # 通知欄關閉／貪睡動作接收器
│   └── BootReceiver.kt           # 開機與時間變更自動恢復排程
├── data/
│   ├── AppDatabase.kt            # Room 資料庫
│   ├── CalendarAlarmEntity.kt    # 鬧鐘資料表與 D-Day / 重複計算
│   ├── ChatMessageEntity.kt      # 聊天紀錄資料表
│   ├── AlarmTextCodec.kt         # 純文字批次匯入解析器與備份匯出器
│   └── SettingsStore.kt          # API Key、模型與預設偏好儲存
└── ui/
    ├── MainViewModel.kt          # 狀態管理與業務邏輯
    └── screens/
        ├── CalendarScreen.kt     # 月曆視圖與當日鬧鐘
        ├── AlarmListScreen.kt    # 所有鬧鐘清單
        ├── AlarmEditorDialog.kt  # 新增／編輯鬧鐘對話框
        ├── GeminiChatScreen.kt   # Gemini Chat 風格對話介面
        ├── BatchImportScreen.kt  # 純文字批次匯入與備份頁籤
        └── SettingsScreen.kt     # API Key、動態模型檢查、權限檢查與測試響鈴
```

---

## 編譯與安裝

### 環境需求
- JDK 17 或以上（或 Android Studio 內建 JBR）
- Android SDK（Platform 35）

### 指令編譯 Debug APK（Windows PowerShell）

```powershell
# 確認 local.properties 已指向本機 Android SDK 路徑，例如：
# sdk.dir=D\:\\IDE\\androidide\\android-sdk

$env:JAVA_HOME = "<你的 JDK 17+ 路徑>"
$env:ANDROID_HOME = "<你的 Android SDK 路徑>"
.\gradlew.bat assembleDebug --no-daemon
```

編譯完成後的 APK 位於：
`app/build/outputs/apk/debug/app-debug.apk`

---

## 手機首次使用建議設定

1. 開啟 App → 前往 **「設定」** 分頁：
   - 確認 **「精確鬧鐘權限」** 與 **「通知與全螢幕顯示權限」** 皆已開啟。
   - 強烈建議開啟 **「電池最佳化不受限制」**，避免省電機制延遲鬧鐘響鈴。
   - 點擊 **「立即測試響鈴與全螢幕通知」** 確認鈴聲與鎖屏顯示正常。
2. 點擊 **「前往 Google AI Studio 取得免費 API Key」**，複製金鑰後切回 App 即可自動偵測並一鍵套用。
3. 切換到 **「Gemini」** 分頁開始自然語言對話或上傳截圖，或在 **「匯入」** 分頁使用純文字格式批次建立／備份鬧鐘。
