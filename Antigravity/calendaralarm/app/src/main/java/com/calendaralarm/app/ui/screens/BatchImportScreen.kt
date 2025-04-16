package com.calendaralarm.app.ui.screens

import android.content.ClipData
import android.content.ClipboardManager
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AlarmAdd
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.ContentPaste
import androidx.compose.material.icons.filled.ErrorOutline
import androidx.compose.material.icons.filled.IosShare
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.calendaralarm.app.data.AlarmTextCodec
import com.calendaralarm.app.data.CalendarAlarmEntity
import com.calendaralarm.app.data.RepeatType

@Composable
fun BatchImportScreen(
    existingAlarms: List<CalendarAlarmEntity>,
    defaultVibrate: Boolean,
    defaultSnooze: Int,
    onImportAlarms: (List<CalendarAlarmEntity>) -> Unit,
    onMessage: (String) -> Unit
) {
    val context = LocalContext.current
    var inputText by remember { mutableStateOf("") }

    val parsedLines = remember(inputText, defaultVibrate, defaultSnooze) {
        AlarmTextCodec.parseLines(inputText, defaultVibrate, defaultSnooze)
    }
    val validAlarms = remember(parsedLines) { parsedLines.mapNotNull { it.alarm } }
    val errorLines = remember(parsedLines) { parsedLines.filter { it.alarm == null } }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .imePadding()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = "文字批次匯入 / 備份",
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.Bold
        )

        // Format guide & 1-tap Gemini prompt copy
        Card(
            modifier = Modifier.fillMaxWidth(),
            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainerLow)
        ) {
            Column(
                modifier = Modifier.padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Text(
                    text = "支援格式（每行一個，24 小時制，免 API Key）",
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold
                )
                Text(
                    text = "年-月-日-時-分 標題 | 備註 | 重複規則\n例：2026-12-25-08-30 搭高鐵 | 台北車站\n例：2027-01-05-09-00 繳房租 | 每月",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    OutlinedButton(
                        onClick = {
                            val cm = context.getSystemService(ClipboardManager::class.java)
                            cm?.setPrimaryClip(
                                ClipData.newPlainText("gemini_alarm_prompt", AlarmTextCodec.GEMINI_PROMPT_TEMPLATE)
                            )
                            onMessage("已複製提示詞！貼給官方 Gemini App 即可產生匯入格式")
                        },
                        modifier = Modifier.weight(1f)
                    ) {
                        Icon(Icons.Default.ContentCopy, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(modifier = Modifier.width(4.dp))
                        Text("複製 Gemini 提示詞")
                    }
                    OutlinedButton(
                        onClick = {
                            if (existingAlarms.isEmpty()) {
                                onMessage("目前沒有鬧鐘可備份")
                            } else {
                                val exported = AlarmTextCodec.exportToText(existingAlarms)
                                val cm = context.getSystemService(ClipboardManager::class.java)
                                cm?.setPrimaryClip(ClipData.newPlainText("calendar_alarms_backup", exported))
                                onMessage("已匯出並複製 ${existingAlarms.size} 個鬧鐘到剪貼簿！")
                            }
                        }
                    ) {
                        Icon(Icons.Default.IosShare, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(modifier = Modifier.width(4.dp))
                        Text("備份全部")
                    }
                }
            }
        }

        // Text box + Paste / Clear
        OutlinedTextField(
            value = inputText,
            onValueChange = { inputText = it },
            modifier = Modifier
                .fillMaxWidth()
                .height(170.dp),
            label = { Text("貼上一行或多行鬧鐘文字") },
            placeholder = { Text("2026-12-25-08-30 聖誕節起床\n2026-12-31-23-50 準備跨年倒數") }
        )

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            OutlinedButton(
                onClick = {
                    val cm = context.getSystemService(ClipboardManager::class.java)
                    val clip = cm?.primaryClip?.getItemAt(0)?.coerceToText(context)?.toString().orEmpty()
                    if (clip.isNotBlank()) {
                        inputText = clip
                    } else {
                        onMessage("剪貼簿是空的")
                    }
                }
            ) {
                Icon(Icons.Default.ContentPaste, contentDescription = null, modifier = Modifier.size(16.dp))
                Spacer(modifier = Modifier.width(4.dp))
                Text("一鍵貼上")
            }

            if (inputText.isNotBlank()) {
                TextButton(onClick = { inputText = "" }) {
                    Text("清空")
                }
            }

            Spacer(modifier = Modifier.weight(1f))

            Button(
                enabled = validAlarms.isNotEmpty(),
                onClick = {
                    onImportAlarms(validAlarms)
                    inputText = ""
                }
            ) {
                Icon(Icons.Default.AlarmAdd, contentDescription = null, modifier = Modifier.size(18.dp))
                Spacer(modifier = Modifier.width(6.dp))
                Text("建立 ${validAlarms.size} 個鬧鐘")
            }
        }

        // Live Parse Preview
        if (parsedLines.isNotEmpty()) {
            Text(
                text = "即時解析預覽（成功 ${validAlarms.size} 筆" +
                    if (errorLines.isNotEmpty()) "，格式錯誤 ${errorLines.size} 筆）" else "）",
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.SemiBold
            )

            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                parsedLines.forEach { item ->
                    val alarm = item.alarm
                    if (alarm != null) {
                        Surface(
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(12.dp),
                            color = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.65f)
                        ) {
                            Row(
                                modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Icon(
                                    Icons.Default.CheckCircle,
                                    contentDescription = null,
                                    tint = MaterialTheme.colorScheme.primary,
                                    modifier = Modifier.size(20.dp)
                                )
                                Spacer(modifier = Modifier.width(10.dp))
                                Column {
                                    Text(
                                        text = "%04d/%02d/%02d %02d:%02d · %s".format(
                                            alarm.year, alarm.month, alarm.dayOfMonth,
                                            alarm.hour, alarm.minute, alarm.title
                                        ),
                                        style = MaterialTheme.typography.bodyMedium,
                                        fontWeight = FontWeight.SemiBold
                                    )
                                    val sub = buildList {
                                        if (alarm.notes.isNotBlank()) add(alarm.notes)
                                        if (alarm.repeatType != RepeatType.NONE) add("重複：${alarm.repeatType.label}")
                                    }.joinToString(" · ")
                                    if (sub.isNotBlank()) {
                                        Text(
                                            text = sub,
                                            style = MaterialTheme.typography.bodySmall,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant
                                        )
                                    }
                                }
                            }
                        }
                    } else {
                        Surface(
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(12.dp),
                            color = MaterialTheme.colorScheme.errorContainer
                        ) {
                            Row(
                                modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Icon(
                                    Icons.Default.ErrorOutline,
                                    contentDescription = null,
                                    tint = MaterialTheme.colorScheme.error,
                                    modifier = Modifier.size(20.dp)
                                )
                                Spacer(modifier = Modifier.width(10.dp))
                                Column {
                                    Text(
                                        text = "第 ${item.lineNumber} 行：${item.rawLine}",
                                        style = MaterialTheme.typography.bodySmall,
                                        fontWeight = FontWeight.SemiBold,
                                        color = MaterialTheme.colorScheme.onErrorContainer
                                    )
                                    Text(
                                        text = item.error ?: "格式錯誤",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onErrorContainer
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }

        Spacer(modifier = Modifier.height(24.dp))
    }
}
