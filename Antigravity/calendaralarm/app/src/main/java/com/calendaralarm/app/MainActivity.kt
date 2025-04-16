package com.calendaralarm.app

import android.Manifest
import android.content.ClipboardManager
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.FormatListBulleted
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.CalendarMonth
import androidx.compose.material.icons.filled.EditNote
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.calendaralarm.app.data.CalendarAlarmEntity
import com.calendaralarm.app.ui.MainViewModel
import com.calendaralarm.app.ui.screens.AlarmEditorDialog
import com.calendaralarm.app.ui.screens.AlarmListScreen
import com.calendaralarm.app.ui.screens.BatchImportScreen
import com.calendaralarm.app.ui.screens.CalendarScreen
import com.calendaralarm.app.ui.screens.GeminiChatScreen
import com.calendaralarm.app.ui.screens.SettingsScreen
import java.time.LocalDate

class MainActivity : ComponentActivity() {

    private val viewModel: MainViewModel by viewModels()
    private val selectedTabState = mutableIntStateOf(0)
    private val detectedClipboardKey = mutableStateOf<String?>(null)
    private var lastDismissedClipboardKey: String? = null

    private val geminiKeyRegex = Regex("""(AIza[0-9A-Za-z_\-]{30,60}|AQ\.[0-9A-Za-z_\-]{30,120})""")

    private val requestNotificationPermission =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS)
                != PackageManager.PERMISSION_GRANTED
            ) {
                requestNotificationPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
            }
        }

        handleShareIntent(intent)

        setContent {
            MaterialTheme {
                CalendarAlarmRoot(
                    viewModel = viewModel,
                    selectedTab = selectedTabState.intValue,
                    onSelectTab = { selectedTabState.intValue = it }
                )

                val clipKey = detectedClipboardKey.value
                if (clipKey != null) {
                    val masked = if (clipKey.length > 10) {
                        "${clipKey.take(6)}••••••${clipKey.takeLast(4)}"
                    } else clipKey

                    val keyType = if (clipKey.startsWith("AQ.")) "Vertex AI Express Mode" else "Google AI Studio"
                    AlertDialog(
                        onDismissRequest = {
                            lastDismissedClipboardKey = clipKey
                            detectedClipboardKey.value = null
                        },
                        title = { Text("偵測到 Gemini API Key") },
                        text = {
                            Text("在剪貼簿中偵測到 $keyType 金鑰（$masked），要立即一鍵套用並自動切換對應端點嗎？")
                        },
                        confirmButton = {
                            TextButton(
                                onClick = {
                                    viewModel.settingsStore.geminiApiKey = clipKey
                                    detectedClipboardKey.value = null
                                    viewModel.showBanner("已自動套用 Gemini API Key，正在檢查最新模型...")
                                    viewModel.checkLatestModels(apiKeyOverride = clipKey)
                                    selectedTabState.intValue = 2
                                }
                            ) {
                                Text("一鍵套用")
                            }
                        },
                        dismissButton = {
                            TextButton(
                                onClick = {
                                    lastDismissedClipboardKey = clipKey
                                    detectedClipboardKey.value = null
                                }
                            ) {
                                Text("略過")
                            }
                        }
                    )
                }
            }
        }
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) {
            checkClipboardForGeminiKey()
        }
    }

    private fun checkClipboardForGeminiKey() {
        try {
            val cm = getSystemService(ClipboardManager::class.java) ?: return
            val clip = cm.primaryClip ?: return
            if (clip.itemCount == 0) return
            val text = clip.getItemAt(0)?.coerceToText(this)?.toString()?.trim() ?: return
            val match = geminiKeyRegex.find(text)?.value ?: return
            val currentSaved = viewModel.settingsStore.geminiApiKey
            if (match != currentSaved && match != lastDismissedClipboardKey) {
                detectedClipboardKey.value = match
            }
        } catch (_: Exception) {
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handleShareIntent(intent)
    }

    private fun handleShareIntent(intent: Intent?) {
        if (intent?.action != Intent.ACTION_SEND) return
        val mime = intent.type ?: return

        if (mime.startsWith("image/")) {
            val uri: Uri? = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                intent.getParcelableExtra(Intent.EXTRA_STREAM, Uri::class.java)
            } else {
                @Suppress("DEPRECATION")
                intent.getParcelableExtra(Intent.EXTRA_STREAM)
            }
            if (uri != null) {
                viewModel.attachImageUri(uri)
                selectedTabState.intValue = 2
            }
        } else if (mime == "text/plain") {
            val sharedText = intent.getStringExtra(Intent.EXTRA_TEXT)
            if (!sharedText.isNullOrBlank()) {
                viewModel.updatePendingInputText(sharedText)
                selectedTabState.intValue = 2
            }
        }
    }
}

@Composable
private fun CalendarAlarmRoot(
    viewModel: MainViewModel,
    selectedTab: Int,
    onSelectTab: (Int) -> Unit
) {
    val alarms by viewModel.alarms.collectAsStateWithLifecycle()
    val chatMessages by viewModel.chatMessages.collectAsStateWithLifecycle()
    val isChatLoading by viewModel.isChatLoading.collectAsStateWithLifecycle()
    val pendingInputText by viewModel.pendingInputText.collectAsStateWithLifecycle()
    val pendingImagePath by viewModel.pendingImagePath.collectAsStateWithLifecycle()
    val statusBanner by viewModel.statusBanner.collectAsStateWithLifecycle()
    val currentModel by viewModel.currentModel.collectAsStateWithLifecycle()
    val availableModels by viewModel.availableModels.collectAsStateWithLifecycle()
    val isCheckingModels by viewModel.isCheckingModels.collectAsStateWithLifecycle()

    var selectedDate by remember { mutableStateOf(LocalDate.now()) }
    var showEditor by remember { mutableStateOf(false) }
    var editingAlarm by remember { mutableStateOf<CalendarAlarmEntity?>(null) }

    val snackbarHostState = remember { SnackbarHostState() }

    LaunchedEffect(statusBanner) {
        statusBanner?.let { msg ->
            snackbarHostState.showSnackbar(msg)
            viewModel.clearBanner()
        }
    }

    Scaffold(
        snackbarHost = { SnackbarHost(snackbarHostState) },
        bottomBar = {
            NavigationBar {
                NavigationBarItem(
                    selected = selectedTab == 0,
                    onClick = { onSelectTab(0) },
                    icon = { Icon(Icons.Default.CalendarMonth, contentDescription = "日曆") },
                    label = { Text("日曆") }
                )
                NavigationBarItem(
                    selected = selectedTab == 1,
                    onClick = { onSelectTab(1) },
                    icon = { Icon(Icons.AutoMirrored.Filled.FormatListBulleted, contentDescription = "清單") },
                    label = { Text("清單") }
                )
                NavigationBarItem(
                    selected = selectedTab == 2,
                    onClick = { onSelectTab(2) },
                    icon = { Icon(Icons.Default.AutoAwesome, contentDescription = "Gemini") },
                    label = { Text("Gemini") }
                )
                NavigationBarItem(
                    selected = selectedTab == 3,
                    onClick = { onSelectTab(3) },
                    icon = { Icon(Icons.Default.EditNote, contentDescription = "匯入") },
                    label = { Text("匯入") }
                )
                NavigationBarItem(
                    selected = selectedTab == 4,
                    onClick = { onSelectTab(4) },
                    icon = { Icon(Icons.Default.Settings, contentDescription = "設定") },
                    label = { Text("設定") }
                )
            }
        },
        floatingActionButton = {
            if (selectedTab == 0 || selectedTab == 1) {
                FloatingActionButton(
                    onClick = {
                        editingAlarm = null
                        showEditor = true
                    }
                ) {
                    Icon(Icons.Default.Add, contentDescription = "新增鬧鐘")
                }
            }
        }
    ) { innerPadding ->
        Box(modifier = Modifier.padding(innerPadding)) {
            when (selectedTab) {
                0 -> CalendarScreen(
                    alarms = alarms,
                    selectedDate = selectedDate,
                    onSelectDate = { selectedDate = it },
                    onAddAlarmForDate = { date ->
                        selectedDate = date
                        editingAlarm = null
                        showEditor = true
                    },
                    onEditAlarm = { alarm ->
                        editingAlarm = alarm
                        showEditor = true
                    },
                    onToggleAlarm = { alarm, enabled -> viewModel.toggleAlarm(alarm, enabled) },
                    onDeleteAlarm = { alarm -> viewModel.deleteAlarm(alarm) }
                )

                1 -> AlarmListScreen(
                    alarms = alarms,
                    onEditAlarm = { alarm ->
                        editingAlarm = alarm
                        showEditor = true
                    },
                    onToggleAlarm = { alarm, enabled -> viewModel.toggleAlarm(alarm, enabled) },
                    onDeleteAlarm = { alarm -> viewModel.deleteAlarm(alarm) }
                )

                2 -> GeminiChatScreen(
                    messages = chatMessages,
                    isLoading = isChatLoading,
                    hasApiKey = viewModel.settingsStore.geminiApiKey.isNotBlank(),
                    modelName = currentModel,
                    inputText = pendingInputText,
                    pendingImagePath = pendingImagePath,
                    onInputTextChange = { viewModel.updatePendingInputText(it) },
                    onPickImageUri = { viewModel.attachImageUri(it) },
                    onClearPendingImage = { viewModel.clearPendingImage() },
                    onSendMessage = { viewModel.sendChatMessage(it) },
                    onClearChat = { viewModel.clearChatHistory() },
                    onGoToSettings = { onSelectTab(4) },
                    onCopiedNotice = { msg -> viewModel.showBanner(msg) }
                )

                3 -> BatchImportScreen(
                    existingAlarms = alarms,
                    defaultVibrate = viewModel.settingsStore.defaultVibrate,
                    defaultSnooze = viewModel.settingsStore.defaultSnoozeMinutes,
                    onImportAlarms = { batch -> viewModel.saveAlarmsBatch(batch) },
                    onMessage = { msg -> viewModel.showBanner(msg) }
                )

                4 -> SettingsScreen(
                    settingsStore = viewModel.settingsStore,
                    currentModel = currentModel,
                    availableModels = availableModels,
                    isCheckingModels = isCheckingModels,
                    onSelectModel = { viewModel.selectModel(it) },
                    onCheckLatestModels = { key -> viewModel.checkLatestModels(apiKeyOverride = key) },
                    onSavedMessage = { msg -> viewModel.showBanner(msg) }
                )
            }
        }
    }

    if (showEditor) {
        AlarmEditorDialog(
            initialAlarm = editingAlarm,
            initialDate = selectedDate,
            defaultVibrate = viewModel.settingsStore.defaultVibrate,
            defaultSnooze = viewModel.settingsStore.defaultSnoozeMinutes,
            onDismiss = { showEditor = false },
            onSave = { entity ->
                viewModel.saveAlarm(entity)
                showEditor = false
            }
        )
    }
}
