package com.calendaralarm.app.ui.screens

import android.Manifest
import android.app.AlarmManager
import android.content.ClipboardManager
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.PowerManager
import android.provider.Settings
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.ContentPaste
import androidx.compose.material.icons.filled.NotificationsActive
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Visibility
import androidx.compose.material.icons.filled.VisibilityOff
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import com.calendaralarm.app.ai.GeminiModelInfo
import com.calendaralarm.app.alarm.AlarmRingingService
import com.calendaralarm.app.alarm.AlarmScheduler
import com.calendaralarm.app.data.SettingsStore

@Composable
fun SettingsScreen(
    settingsStore: SettingsStore,
    currentModel: String,
    availableModels: List<GeminiModelInfo>,
    isCheckingModels: Boolean,
    onSelectModel: (String) -> Unit,
    onCheckLatestModels: (String) -> Unit,
    onSavedMessage: (String) -> Unit
) {
    val context = LocalContext.current
    var apiKey by remember(settingsStore.geminiApiKey) { mutableStateOf(settingsStore.geminiApiKey) }
    var showKey by remember { mutableStateOf(false) }
    var customModelInput by remember(currentModel) { mutableStateOf(currentModel) }
    var autoUpgrade by remember { mutableStateOf(settingsStore.autoUpgradeModel) }
    var defaultSnooze by remember { mutableIntStateOf(settingsStore.defaultSnoozeMinutes) }
    var defaultVibrate by remember { mutableStateOf(settingsStore.defaultVibrate) }

    val alarmManager = context.getSystemService(AlarmManager::class.java)
    val canExactAlarm = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        alarmManager?.canScheduleExactAlarms() == true
    } else true

    val hasNotificationPermission = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
        ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) ==
            PackageManager.PERMISSION_GRANTED
    } else true

    val powerManager = context.getSystemService(PowerManager::class.java)
    val ignoringBatteryOpt = powerManager?.isIgnoringBatteryOptimizations(context.packageName) == true

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Text(
            text = "設定",
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.Bold
        )

        // Gemini API & Dynamic Model Discovery
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text("Gemini AI 與模型管理", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)

                OutlinedTextField(
                    value = apiKey,
                    onValueChange = { apiKey = it },
                    modifier = Modifier.fillMaxWidth(),
                    label = { Text("Gemini API Key（支援 AIza... 與 AQ....）") },
                    placeholder = { Text("AIza... 或 AQ....") },
                    supportingText = {
                        val modeLabel = when {
                            apiKey.trim().startsWith("AQ.") -> "已辨識金鑰格式（自動支援 AI Studio / Vertex Express）"
                            apiKey.trim().startsWith("AIza") -> "已辨識 Google AI Studio 金鑰"
                            apiKey.isBlank() -> "貼上金鑰後會自動判斷端點並檢查最新模型"
                            else -> "將自動嘗試 Google AI Studio 端點"
                        }
                        Text(modeLabel)
                    },
                    singleLine = true,
                    visualTransformation = if (showKey) VisualTransformation.None else PasswordVisualTransformation(),
                    trailingIcon = {
                        IconButton(onClick = { showKey = !showKey }) {
                            Icon(
                                if (showKey) Icons.Default.VisibilityOff else Icons.Default.Visibility,
                                contentDescription = "顯示/隱藏"
                            )
                        }
                    }
                )

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Button(
                        onClick = {
                            settingsStore.geminiApiKey = apiKey
                            onSavedMessage("已儲存 API Key，正在檢查可用模型...")
                            onCheckLatestModels(apiKey)
                        },
                        modifier = Modifier.weight(1f)
                    ) {
                        Text("儲存並檢查模型")
                    }
                    OutlinedButton(
                        onClick = {
                            val cm = context.getSystemService(ClipboardManager::class.java)
                            val clipText = cm?.primaryClip?.getItemAt(0)?.coerceToText(context)?.toString()?.trim().orEmpty()
                            if (clipText.isNotBlank()) {
                                apiKey = clipText
                                settingsStore.geminiApiKey = clipText
                                onSavedMessage("已從剪貼簿套用 API Key，正在檢查可用模型...")
                                onCheckLatestModels(clipText)
                            } else {
                                onSavedMessage("剪貼簿目前是空的")
                            }
                        }
                    ) {
                        Icon(Icons.Default.ContentPaste, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(modifier = Modifier.width(4.dp))
                        Text("一鍵貼上")
                    }
                }

                OutlinedButton(
                    onClick = {
                        val intent = Intent(Intent.ACTION_VIEW, Uri.parse("https://aistudio.google.com/apikey"))
                        context.startActivity(intent)
                    },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("前往 Google AI Studio 取得免費 API Key（複製後切回 App 自動套用）")
                }

                HorizontalDivider()

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text("自動升級最新推薦免費模型", style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium)
                        Text(
                            text = "定期檢查 Google 新模型，若舊模型退役也會自動無縫切換",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                    Switch(
                        checked = autoUpgrade,
                        onCheckedChange = {
                            autoUpgrade = it
                            settingsStore.autoUpgradeModel = it
                        }
                    )
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Column {
                        Text("目前使用模型", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text(currentModel, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                    }
                    OutlinedButton(
                        onClick = {
                            settingsStore.geminiApiKey = apiKey
                            onCheckLatestModels(apiKey)
                        },
                        enabled = !isCheckingModels
                    ) {
                        if (isCheckingModels) {
                            CircularProgressIndicator(modifier = Modifier.size(16.dp), strokeWidth = 2.dp)
                            Spacer(modifier = Modifier.width(6.dp))
                            Text("檢查中...")
                        } else {
                            Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("檢查最新模型")
                        }
                    }
                }

                if (availableModels.isNotEmpty()) {
                    Text(
                        text = "從 Google 即時取得的可用模型（點選即可切換）：",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        availableModels.take(8).forEach { modelInfo ->
                            val isSelected = modelInfo.id == currentModel
                            Surface(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(12.dp))
                                    .clickable {
                                        onSelectModel(modelInfo.id)
                                    },
                                shape = RoundedCornerShape(12.dp),
                                color = if (isSelected) {
                                    MaterialTheme.colorScheme.primaryContainer
                                } else {
                                    MaterialTheme.colorScheme.surfaceContainerLow
                                }
                            ) {
                                Row(
                                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Column(modifier = Modifier.weight(1f)) {
                                        Row(
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(6.dp)
                                        ) {
                                            Text(
                                                text = modelInfo.id,
                                                style = MaterialTheme.typography.bodyMedium,
                                                fontWeight = FontWeight.SemiBold,
                                                color = if (isSelected) {
                                                    MaterialTheme.colorScheme.onPrimaryContainer
                                                } else {
                                                    MaterialTheme.colorScheme.onSurface
                                                }
                                            )
                                            if (modelInfo.badge.isNotBlank()) {
                                                Box(
                                                    modifier = Modifier
                                                        .clip(RoundedCornerShape(6.dp))
                                                        .background(
                                                            if (modelInfo.isRecommended) {
                                                                MaterialTheme.colorScheme.primary
                                                            } else {
                                                                MaterialTheme.colorScheme.surfaceContainerHighest
                                                            }
                                                        )
                                                        .padding(horizontal = 6.dp, vertical = 2.dp)
                                                ) {
                                                    Text(
                                                        text = modelInfo.badge,
                                                        fontSize = 10.sp,
                                                        color = if (modelInfo.isRecommended) {
                                                            MaterialTheme.colorScheme.onPrimary
                                                        } else {
                                                            MaterialTheme.colorScheme.onSurfaceVariant
                                                        }
                                                    )
                                                }
                                            }
                                        }
                                        if (modelInfo.displayName.isNotBlank() && modelInfo.displayName != modelInfo.id) {
                                            Text(
                                                text = modelInfo.displayName,
                                                style = MaterialTheme.typography.bodySmall,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                        }
                                    }
                                    if (isSelected) {
                                        Icon(
                                            imageVector = Icons.Default.CheckCircle,
                                            contentDescription = "使用中",
                                            tint = MaterialTheme.colorScheme.primary
                                        )
                                    }
                                }
                            }
                        }
                    }
                }

                // Manual custom model ID override (future-proof)
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    OutlinedTextField(
                        value = customModelInput,
                        onValueChange = { customModelInput = it },
                        modifier = Modifier.weight(1f),
                        label = { Text("自訂模型 ID（不綁死版本）") },
                        singleLine = true
                    )
                    OutlinedButton(
                        onClick = { onSelectModel(customModelInput) },
                        enabled = customModelInput.isNotBlank() && customModelInput != currentModel
                    ) {
                        Text("套用")
                    }
                }
            }
        }

        // Default Alarm Preferences
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text("預設鬧鐘偏好", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text("預設開啟震動")
                    Switch(
                        checked = defaultVibrate,
                        onCheckedChange = {
                            defaultVibrate = it
                            settingsStore.defaultVibrate = it
                        }
                    )
                }

                Text("預設貪睡時間（分鐘）", style = MaterialTheme.typography.labelLarge)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf(5, 10, 15, 30).forEach { mins ->
                        FilterChip(
                            selected = defaultSnooze == mins,
                            onClick = {
                                defaultSnooze = mins
                                settingsStore.defaultSnoozeMinutes = mins
                            },
                            label = { Text("${mins}分") }
                        )
                    }
                }
            }
        }

        // Permissions & Reliability
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                Text("準時響鈴權限檢查", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)

                PermissionRow(
                    title = "精確鬧鐘權限",
                    granted = canExactAlarm,
                    onClick = {
                        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                            context.startActivity(
                                Intent(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM).apply {
                                    data = Uri.parse("package:${context.packageName}")
                                }
                            )
                        }
                    }
                )

                PermissionRow(
                    title = "通知與全螢幕顯示權限",
                    granted = hasNotificationPermission,
                    onClick = {
                        context.startActivity(
                            Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).apply {
                                putExtra(Settings.EXTRA_APP_PACKAGE, context.packageName)
                            }
                        )
                    }
                )

                PermissionRow(
                    title = "電池最佳化不受限制（建議開啟）",
                    granted = ignoringBatteryOpt,
                    onClick = {
                        val intent = Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS).apply {
                            data = Uri.parse("package:${context.packageName}")
                        }
                        try {
                            context.startActivity(intent)
                        } catch (_: Exception) {
                            context.startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS))
                        }
                    }
                )

                Spacer(modifier = Modifier.height(4.dp))

                OutlinedButton(
                    onClick = {
                        val testIntent = Intent(context, AlarmRingingService::class.java).apply {
                            putExtra(AlarmScheduler.EXTRA_ALARM_ID, -999L)
                            putExtra(AlarmScheduler.EXTRA_TITLE, "測試日曆鬧鐘響鈴")
                            putExtra(AlarmScheduler.EXTRA_NOTES, "這是實際的鬧鐘鈴聲、震動與全螢幕通知測試！")
                            putExtra(AlarmScheduler.EXTRA_VIBRATE, defaultVibrate)
                            putExtra(AlarmScheduler.EXTRA_SNOOZE_MINUTES, defaultSnooze)
                        }
                        ContextCompat.startForegroundService(context, testIntent)
                    },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Icon(Icons.Default.NotificationsActive, contentDescription = null)
                    Text("  立即測試響鈴與全螢幕通知")
                }
            }
        }

        Spacer(modifier = Modifier.height(24.dp))
    }
}

@Composable
private fun PermissionRow(
    title: String,
    granted: Boolean,
    onClick: () -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.bodyMedium)
            Text(
                text = if (granted) "已開啟" else "尚未開啟",
                style = MaterialTheme.typography.bodySmall,
                color = if (granted) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.error
            )
        }
        OutlinedButton(onClick = onClick) {
            Text(if (granted) "檢查" else "前往開啟")
        }
    }
}
