package com.calendaralarm.app.ui

import android.app.Application
import android.net.Uri
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.calendaralarm.app.CalendarAlarmApplication
import com.calendaralarm.app.ai.GeminiAlarmAssistant
import com.calendaralarm.app.ai.GeminiModelFetcher
import com.calendaralarm.app.ai.GeminiModelInfo
import com.calendaralarm.app.ai.ImageHelper
import com.calendaralarm.app.data.CalendarAlarmEntity
import com.calendaralarm.app.data.ChatMessageEntity
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File

class MainViewModel(application: Application) : AndroidViewModel(application) {

    private val app = application as CalendarAlarmApplication
    private val alarmDao = app.database.alarmDao()
    private val chatDao = app.database.chatDao()
    private val alarmScheduler = app.alarmScheduler
    val settingsStore = app.settingsStore

    private val geminiAssistant = GeminiAlarmAssistant(
        alarmDao = alarmDao,
        alarmScheduler = alarmScheduler,
        settingsStore = settingsStore
    )

    val alarms: StateFlow<List<CalendarAlarmEntity>> = alarmDao.observeAllAlarms()
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    val chatMessages: StateFlow<List<ChatMessageEntity>> = chatDao.observeMessages()
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    private val _isChatLoading = MutableStateFlow(false)
    val isChatLoading: StateFlow<Boolean> = _isChatLoading.asStateFlow()

    private val _pendingImagePath = MutableStateFlow<String?>(null)
    val pendingImagePath: StateFlow<String?> = _pendingImagePath.asStateFlow()

    private val _pendingInputText = MutableStateFlow("")
    val pendingInputText: StateFlow<String> = _pendingInputText.asStateFlow()

    private val _statusBanner = MutableStateFlow<String?>(null)
    val statusBanner: StateFlow<String?> = _statusBanner.asStateFlow()

    private val _currentModel = MutableStateFlow(settingsStore.geminiModel)
    val currentModel: StateFlow<String> = _currentModel.asStateFlow()

    private val _availableModels = MutableStateFlow(settingsStore.cachedModels)
    val availableModels: StateFlow<List<GeminiModelInfo>> = _availableModels.asStateFlow()

    private val _isCheckingModels = MutableStateFlow(false)
    val isCheckingModels: StateFlow<Boolean> = _isCheckingModels.asStateFlow()

    init {
        val sevenDaysMs = 7L * 24 * 60 * 60 * 1000
        val shouldAutoCheck = settingsStore.geminiApiKey.isNotBlank() &&
            settingsStore.autoUpgradeModel &&
            (System.currentTimeMillis() - settingsStore.lastModelCheckMillis > sevenDaysMs)
        if (shouldAutoCheck) {
            checkLatestModels(silent = true)
        }
    }

    fun selectModel(modelId: String) {
        val cleaned = modelId.trim()
        if (cleaned.isEmpty()) return
        settingsStore.geminiModel = cleaned
        _currentModel.value = cleaned
        _statusBanner.value = "已切換模型：$cleaned"
    }

    fun checkLatestModels(apiKeyOverride: String? = null, silent: Boolean = false) {
        if (_isCheckingModels.value) return
        val key = (apiKeyOverride ?: settingsStore.geminiApiKey).trim()
        if (key.isBlank()) {
            if (!silent) _statusBanner.value = "請先填入 Gemini API Key 再檢查最新模型"
            return
        }

        viewModelScope.launch {
            _isCheckingModels.value = true
            val result = GeminiModelFetcher.fetchAvailableModels(key)
            _isCheckingModels.value = false

            result.onSuccess { models ->
                if (models.isEmpty()) {
                    if (!silent) _statusBanner.value = "未查詢到可用的 Gemini 對話模型"
                    return@onSuccess
                }
                settingsStore.cachedModels = models
                settingsStore.lastModelCheckMillis = System.currentTimeMillis()
                _availableModels.value = models

                val best = models.first()
                val current = settingsStore.geminiModel
                if (settingsStore.autoUpgradeModel && best.id != current) {
                    settingsStore.geminiModel = best.id
                    _currentModel.value = best.id
                    _statusBanner.value = "偵測到更適合的新模型，已自動切換為 ${best.id}"
                } else if (!silent) {
                    _statusBanner.value = if (best.id == current) {
                        "已更新清單（共 ${models.size} 個模型），目前使用的 ${best.id} 已是最新推薦！"
                    } else {
                        "已更新清單（共 ${models.size} 個模型），推薦模型為 ${best.id}"
                    }
                }
            }.onFailure { err ->
                if (!silent) {
                    _statusBanner.value = "檢查模型失敗：${err.message ?: "請檢查網路或 API Key"}"
                }
            }
        }
    }

    fun updatePendingInputText(text: String) {
        _pendingInputText.value = text
    }

    fun attachImageUri(uri: Uri) {
        viewModelScope.launch {
            val savedFile = withContext(Dispatchers.IO) {
                ImageHelper.saveCompressedImage(app, uri)
            }
            if (savedFile != null) {
                _pendingImagePath.value = savedFile.absolutePath
            } else {
                _statusBanner.value = "無法讀取這張圖片，請再試一次"
            }
        }
    }

    fun clearPendingImage() {
        _pendingImagePath.value = null
    }

    fun saveAlarm(alarm: CalendarAlarmEntity) {
        viewModelScope.launch {
            val savedId = if (alarm.id == 0L) {
                alarmDao.insert(alarm)
            } else {
                alarmDao.update(alarm)
                alarm.id
            }
            val savedAlarm = alarm.copy(id = savedId)
            if (savedAlarm.isEnabled) {
                val ok = alarmScheduler.schedule(savedAlarm)
                _statusBanner.value = if (ok) {
                    "已排程鬧鐘：${savedAlarm.year}/${savedAlarm.month}/${savedAlarm.dayOfMonth} %02d:%02d".format(
                        savedAlarm.hour,
                        savedAlarm.minute
                    )
                } else {
                    "已儲存，但此時間已過去，不會響鈴"
                }
            } else {
                alarmScheduler.cancel(savedAlarm.id)
            }
        }
    }

    fun saveAlarmsBatch(batch: List<CalendarAlarmEntity>) {
        if (batch.isEmpty()) return
        viewModelScope.launch {
            var scheduledCount = 0
            var pastCount = 0
            batch.forEach { alarm ->
                val savedId = alarmDao.insert(alarm)
                val savedAlarm = alarm.copy(id = savedId)
                if (savedAlarm.isEnabled) {
                    if (alarmScheduler.schedule(savedAlarm)) {
                        scheduledCount++
                    } else {
                        pastCount++
                    }
                }
            }
            _statusBanner.value = if (pastCount > 0) {
                "已匯入 ${batch.size} 個鬧鐘（成功排程 $scheduledCount 個，$pastCount 個為過去時間）"
            } else {
                "已成功建立並排程 $scheduledCount 個日曆鬧鐘！"
            }
        }
    }

    fun toggleAlarm(alarm: CalendarAlarmEntity, enabled: Boolean) {
        viewModelScope.launch {
            val updated = alarm.copy(isEnabled = enabled)
            alarmDao.update(updated)
            if (enabled) {
                val ok = alarmScheduler.schedule(updated)
                if (!ok) {
                    _statusBanner.value = "此鬧鐘時間已過去，請編輯為未來時間"
                }
            } else {
                alarmScheduler.cancel(updated.id)
            }
        }
    }

    fun deleteAlarm(alarm: CalendarAlarmEntity) {
        viewModelScope.launch {
            alarmScheduler.cancel(alarm.id)
            alarmDao.delete(alarm)
            _statusBanner.value = "已刪除鬧鐘：${alarm.title}"
        }
    }

    fun sendChatMessage(textOverride: String? = null) {
        if (_isChatLoading.value) return
        val rawText = (textOverride ?: _pendingInputText.value).trim()
        val imagePath = if (textOverride == null) _pendingImagePath.value else null

        if (rawText.isEmpty() && imagePath == null) return

        if (textOverride == null) {
            _pendingInputText.value = ""
            _pendingImagePath.value = null
        }

        viewModelScope.launch {
            _isChatLoading.value = true
            val recentHistory = chatDao.getRecentMessages(10).reversed()
            val displayUserText = rawText.ifEmpty { "幫我辨識這張圖片並設定鬧鐘" }
            chatDao.insert(
                ChatMessageEntity(
                    isUser = true,
                    text = displayUserText,
                    imagePath = imagePath
                )
            )

            val imageBase64 = if (imagePath != null) {
                withContext(Dispatchers.IO) {
                    ImageHelper.fileToBase64(File(imagePath))
                }
            } else null

            val reply = geminiAssistant.chat(
                userMessage = rawText,
                history = recentHistory,
                imageBase64 = imageBase64
            )
            _currentModel.value = settingsStore.geminiModel
            if (settingsStore.cachedModels.isNotEmpty()) {
                _availableModels.value = settingsStore.cachedModels
            }

            chatDao.insert(
                ChatMessageEntity(
                    isUser = false,
                    text = reply.text,
                    createdAlarmId = reply.createdAlarmId,
                    alarmSummary = reply.alarmSummary
                )
            )
            _isChatLoading.value = false
        }
    }

    fun clearChatHistory() {
        viewModelScope.launch {
            chatDao.clearAll()
        }
    }

    fun showBanner(message: String) {
        _statusBanner.value = message
    }

    fun clearBanner() {
        _statusBanner.value = null
    }
}
