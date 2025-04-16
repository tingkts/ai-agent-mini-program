package com.calendaralarm.app.ai

import com.calendaralarm.app.alarm.AlarmScheduler
import com.calendaralarm.app.data.AlarmDao
import com.calendaralarm.app.data.CalendarAlarmEntity
import com.calendaralarm.app.data.ChatMessageEntity
import com.calendaralarm.app.data.RepeatType
import com.calendaralarm.app.data.SettingsStore
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.util.concurrent.TimeUnit

data class AssistantReply(
    val text: String,
    val createdAlarmId: Long? = null,
    val alarmSummary: String? = null
)

class GeminiAlarmAssistant(
    private val alarmDao: AlarmDao,
    private val alarmScheduler: AlarmScheduler,
    private val settingsStore: SettingsStore
) {
    private val client = OkHttpClient.Builder()
        .connectTimeout(25, TimeUnit.SECONDS)
        .readTimeout(60, TimeUnit.SECONDS)
        .writeTimeout(30, TimeUnit.SECONDS)
        .build()

    suspend fun chat(
        userMessage: String,
        history: List<ChatMessageEntity>,
        imageBase64: String? = null
    ): AssistantReply = withContext(Dispatchers.IO) {
        val apiKey = settingsStore.geminiApiKey
        if (apiKey.isBlank()) {
            return@withContext AssistantReply(
                text = "請先到「設定」分頁填入你的 Gemini API Key，才能使用 AI 自然語言與截圖辨識設定鬧鐘喔！"
            )
        }

        var model = settingsStore.geminiModel.ifBlank { SettingsStore.DEFAULT_MODEL }
        var attemptedFallback = false
        val contents = JSONArray()

        // Include recent text history for multi-turn context
        history.takeLast(8).forEach { msg ->
            val msgText = msg.text.ifBlank { if (msg.imagePath != null) "[使用者傳送了一張圖片]" else "" }
            if (msgText.isNotBlank()) {
                contents.put(
                    JSONObject().apply {
                        put("role", if (msg.isUser) "user" else "model")
                        put("parts", JSONArray().put(JSONObject().put("text", msgText)))
                    }
                )
            }
        }

        // Build current user turn (text + optional multimodal image)
        val userParts = JSONArray()
        if (!imageBase64.isNullOrBlank()) {
            userParts.put(
                JSONObject().put(
                    "inlineData",
                    JSONObject().apply {
                        put("mimeType", "image/jpeg")
                        put("data", imageBase64)
                    }
                )
            )
        }
        val effectivePrompt = userMessage.trim().ifEmpty {
            "請仔細辨識這張截圖或照片中的日期、時間與活動事項，並直接幫我建立對應的日曆鬧鐘。"
        }
        userParts.put(JSONObject().put("text", effectivePrompt))

        contents.put(
            JSONObject().apply {
                put("role", "user")
                put("parts", userParts)
            }
        )

        var lastCreatedAlarmId: Long? = null
        val createdSummaries = mutableListOf<String>()

        repeat(5) {
            var responseJson = callGeminiApi(apiKey, model, contents)
                ?: return@withContext AssistantReply("連線 Gemini 失敗，請確認網路與 API Key 是否正確。")

            if (responseJson.has("error")) {
                val errObj = responseJson.optJSONObject("error")
                val errCode = errObj?.optInt("code", 0) ?: 0
                val errMsg = errObj?.optString("message") ?: "未知錯誤"
                val isModelRetired = errCode == 404 ||
                    errMsg.contains("not found", ignoreCase = true) ||
                    errMsg.contains("deprecated", ignoreCase = true) ||
                    errMsg.contains("no longer available", ignoreCase = true)

                if (isModelRetired && !attemptedFallback) {
                    attemptedFallback = true
                    val fetched = GeminiModelFetcher.fetchAvailableModels(apiKey).getOrNull().orEmpty()
                    val best = fetched.firstOrNull()
                    if (best != null && best.id != model) {
                        model = best.id
                        settingsStore.geminiModel = best.id
                        settingsStore.cachedModels = fetched
                        settingsStore.lastModelCheckMillis = System.currentTimeMillis()
                        responseJson = callGeminiApi(apiKey, model, contents)
                            ?: return@withContext AssistantReply("已自動切換至最新模型 $model，但連線失敗，請再試一次。")
                    }
                }
            }

            if (responseJson.has("error")) {
                val errMsg = responseJson.optJSONObject("error")?.optString("message") ?: "未知錯誤"
                return@withContext AssistantReply("Gemini API 回傳錯誤（模型：$model）：$errMsg")
            }

            val candidates = responseJson.optJSONArray("candidates")
            val content = candidates?.optJSONObject(0)?.optJSONObject("content")
            val parts = content?.optJSONArray("parts")
                ?: return@withContext AssistantReply("沒有收到 Gemini 的回覆，請再試一次。")

            val functionCalls = mutableListOf<JSONObject>()
            val textBuilder = StringBuilder()

            for (i in 0 until parts.length()) {
                val part = parts.getJSONObject(i)
                if (part.has("functionCall")) {
                    functionCalls.add(part.getJSONObject("functionCall"))
                } else if (part.has("text")) {
                    textBuilder.append(part.getString("text"))
                }
            }

            if (functionCalls.isEmpty()) {
                val replyText = textBuilder.toString().trim().ifEmpty { "已完成處理！" }
                return@withContext AssistantReply(
                    text = replyText,
                    createdAlarmId = lastCreatedAlarmId,
                    alarmSummary = createdSummaries.takeIf { it.isNotEmpty() }?.joinToString("\n")
                )
            }

            // Append model's function call turn
            contents.put(
                JSONObject().apply {
                    put("role", "model")
                    put("parts", parts)
                }
            )

            // Execute each function call locally and send tool responses back to Gemini
            val toolResponseParts = JSONArray()
            for (fc in functionCalls) {
                val name = fc.getString("name")
                val args = fc.optJSONObject("args") ?: JSONObject()
                val (resultObj, createdId, summary) = executeTool(name, args)
                if (createdId != null) {
                    lastCreatedAlarmId = createdId
                    if (!summary.isNullOrBlank()) {
                        createdSummaries.add(summary)
                    }
                }
                toolResponseParts.put(
                    JSONObject().apply {
                        put(
                            "functionResponse",
                            JSONObject().apply {
                                put("name", name)
                                put("response", resultObj)
                            }
                        )
                    }
                )
            }

            contents.put(
                JSONObject().apply {
                    put("role", "user")
                    put("parts", toolResponseParts)
                }
            )
        }

        AssistantReply(
            text = "已完成鬧鐘操作！",
            createdAlarmId = lastCreatedAlarmId,
            alarmSummary = createdSummaries.takeIf { it.isNotEmpty() }?.joinToString("\n")
        )
    }

    private suspend fun executeTool(
        name: String,
        args: JSONObject
    ): Triple<JSONObject, Long?, String?> {
        return when (name) {
            "create_alarm" -> {
                try {
                    val title = args.optString("title", "日曆鬧鐘").ifBlank { "日曆鬧鐘" }
                    val dateStr = args.getString("date") // YYYY-MM-DD
                    val timeStr = args.getString("time") // HH:mm
                    val notes = args.optString("notes", "")
                    val repeat = RepeatType.fromString(args.optString("repeat_type", "NONE"))

                    val date = LocalDate.parse(dateStr)
                    val time = LocalTime.parse(timeStr)

                    val entity = CalendarAlarmEntity(
                        title = title,
                        notes = notes,
                        year = date.year,
                        month = date.monthValue,
                        dayOfMonth = date.dayOfMonth,
                        hour = time.hour,
                        minute = time.minute,
                        isEnabled = true,
                        repeatType = repeat,
                        vibrate = settingsStore.defaultVibrate,
                        snoozeMinutes = settingsStore.defaultSnoozeMinutes
                    )
                    val insertedId = alarmDao.insert(entity)
                    val saved = entity.copy(id = insertedId)
                    val scheduled = alarmScheduler.schedule(saved)

                    val summary = "${date.format(DateTimeFormatter.ofPattern("yyyy/MM/dd"))} ${
                        time.format(DateTimeFormatter.ofPattern("HH:mm"))
                    } · $title"

                    val result = JSONObject().apply {
                        put("status", "success")
                        put("alarm_id", insertedId)
                        put("scheduled_in_alarm_manager", scheduled)
                        put("date", dateStr)
                        put("time", timeStr)
                        put("title", title)
                        put("repeat_type", repeat.name)
                        if (!scheduled) {
                            put("warning", "此時間已經過去，鬧鐘已儲存但不會響鈴。")
                        }
                    }
                    Triple(result, insertedId, summary)
                } catch (e: Exception) {
                    Triple(
                        JSONObject().put("status", "error").put("message", e.message ?: "日期或時間格式錯誤"),
                        null,
                        null
                    )
                }
            }

            "list_alarms" -> {
                val dateFilter = args.optString("date_filter", "").trim()
                val all = alarmDao.getAllAlarms()
                val filtered = if (dateFilter.isNotEmpty()) {
                    all.filter { it.toLocalDate().toString() == dateFilter }
                } else {
                    all
                }
                val arr = JSONArray()
                filtered.forEach { a ->
                    arr.put(
                        JSONObject().apply {
                            put("id", a.id)
                            put("title", a.title)
                            put("date", a.toLocalDate().toString())
                            put("time", a.toLocalTime().format(DateTimeFormatter.ofPattern("HH:mm")))
                            put("enabled", a.isEnabled)
                            put("repeat_type", a.repeatType.name)
                            put("notes", a.notes)
                        }
                    )
                }
                Triple(JSONObject().put("alarms", arr).put("count", filtered.size), null, null)
            }

            "delete_alarm" -> {
                val alarmId = args.optLong("alarm_id", -1L)
                if (alarmId > 0L) {
                    alarmScheduler.cancel(alarmId)
                    alarmDao.deleteById(alarmId)
                    Triple(JSONObject().put("status", "deleted").put("alarm_id", alarmId), null, null)
                } else {
                    Triple(JSONObject().put("status", "error").put("message", "無效的 alarm_id"), null, null)
                }
            }

            else -> {
                Triple(JSONObject().put("status", "error").put("message", "未知的工具: $name"), null, null)
            }
        }
    }

    private fun callGeminiApi(
        apiKey: String,
        model: String,
        contents: JSONArray
    ): JSONObject? {
        val now = ZonedDateTime.now(ZoneId.systemDefault())
        val nowFormatted = now.format(DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm (EEEE, z)"))

        val systemInstructionText = """
            你是「日曆鬧鐘」Android App 的內建 Gemini 助理，請一律使用繁體中文回覆，風格自然親切、像 Gemini Chat 一樣清楚有條理。
            目前手機本地時間：$nowFormatted。
            
            你的能力：
            - 看懂使用者傳送的截圖或照片（例如：高鐵/台鐵車票、機票、LINE 對話紀錄、診所預約單、活動海報、搶票資訊、行事曆截圖等）。
            - 透過自然語言或圖片辨識，呼叫工具建立、查詢或取消「指定日期與時間的 Android 原生鬧鐘」。
            
            重要規則：
            1. 收到圖片時，先精確讀出圖片中的所有日期、時間、地點與事件重點：
               - 若有明確日期與時間，直接呼叫 create_alarm 建立鬧鐘（若圖片有多個明確行程，可連續呼叫多次 create_alarm），並把地點或重要細節寫進 notes。
               - 若圖片中只有日期但沒有明確時間（例如只有「12/25 聖誕派對」），請先告訴使用者你辨識到的內容，並禮貌詢問要設幾點響鈴。
               - 若使用者有額外補充指示（例如「幫我提前 30 分鐘叫我」），請依指示換算實際響鈴時間。
            2. 相對時間（例如「明天早上8點」、「下週三下午3點半」、「15分鐘後」、「明年2/14早上9點」）請根據目前本地時間精確換算出 YYYY-MM-DD 與 24小時制 HH:mm。
            3. 當使用者想取消或刪除某個鬧鐘時，先呼叫 list_alarms 找出對應的 alarm_id，再呼叫 delete_alarm。
            4. 工具執行成功後，簡潔確認已排程好的日期、時間、標題與備註。
        """.trimIndent()

        val bodyJson = JSONObject().apply {
            put(
                "systemInstruction",
                JSONObject().put("parts", JSONArray().put(JSONObject().put("text", systemInstructionText)))
            )
            put("contents", contents)
            put("tools", buildToolDeclarations())
        }

        val aiStudioUrl = "https://generativelanguage.googleapis.com/v1beta/models/$model:generateContent?key=$apiKey"
        val jsonBody = bodyJson.toString()

        val primaryResult = executePostJson(aiStudioUrl, jsonBody)
        if (primaryResult != null && !shouldFallbackToVertex(apiKey, primaryResult)) {
            return primaryResult
        }

        if (apiKey.startsWith("AQ.")) {
            val vertexUrl = "https://aiplatform.googleapis.com/v1/publishers/google/models/$model:generateContent?key=$apiKey"
            return executePostJson(vertexUrl, jsonBody) ?: primaryResult
        }

        return primaryResult
    }

    private fun shouldFallbackToVertex(apiKey: String, json: JSONObject): Boolean {
        if (!apiKey.startsWith("AQ.") || !json.has("error")) return false
        val code = json.optJSONObject("error")?.optInt("code", 0) ?: 0
        return code == 401 || code == 403
    }

    private fun executePostJson(url: String, jsonBody: String): JSONObject? {
        val request = Request.Builder()
            .url(url)
            .post(jsonBody.toRequestBody("application/json; charset=utf-8".toMediaType()))
            .build()

        return try {
            client.newCall(request).execute().use { response ->
                val respStr = response.body?.string() ?: return null
                JSONObject(respStr)
            }
        } catch (_: Exception) {
            null
        }
    }

    private fun buildToolDeclarations(): JSONArray {
        val createAlarmDecl = JSONObject().apply {
            put("name", "create_alarm")
            put("description", "建立並排程一個指定日期與時間的 Android 原生鬧鐘（會準時響鈴與跳全螢幕通知）")
            put(
                "parameters",
                JSONObject().apply {
                    put("type", "OBJECT")
                    put(
                        "properties",
                        JSONObject().apply {
                            put("title", JSONObject().put("type", "STRING").put("description", "鬧鐘標題，例如「繳房租」、「搭高鐵」、「看牙醫」"))
                            put("date", JSONObject().put("type", "STRING").put("description", "觸發日期，格式 YYYY-MM-DD"))
                            put("time", JSONObject().put("type", "STRING").put("description", "觸發時間，24 小時制 HH:mm"))
                            put("notes", JSONObject().put("type", "STRING").put("description", "選填的備註內容（例如地點、車次、注意事項）"))
                            put(
                                "repeat_type",
                                JSONObject()
                                    .put("type", "STRING")
                                    .put("description", "重複規則：NONE, DAILY, WEEKLY, MONTHLY, YEARLY")
                            )
                        }
                    )
                    put("required", JSONArray().put("title").put("date").put("time"))
                }
            )
        }

        val listAlarmsDecl = JSONObject().apply {
            put("name", "list_alarms")
            put("description", "列出目前已建立的日曆鬧鐘清單，可選擇性用日期篩選")
            put(
                "parameters",
                JSONObject().apply {
                    put("type", "OBJECT")
                    put(
                        "properties",
                        JSONObject().apply {
                            put("date_filter", JSONObject().put("type", "STRING").put("description", "選填，格式 YYYY-MM-DD"))
                        }
                    )
                }
            )
        }

        val deleteAlarmDecl = JSONObject().apply {
            put("name", "delete_alarm")
            put("description", "根據 alarm_id 取消並刪除指定的日曆鬧鐘")
            put(
                "parameters",
                JSONObject().apply {
                    put("type", "OBJECT")
                    put(
                        "properties",
                        JSONObject().apply {
                            put("alarm_id", JSONObject().put("type", "INTEGER").put("description", "要刪除的鬧鐘 ID"))
                        }
                    )
                    put("required", JSONArray().put("alarm_id"))
                }
            )
        }

        val declarations = JSONArray()
            .put(createAlarmDecl)
            .put(listAlarmsDecl)
            .put(deleteAlarmDecl)

        return JSONArray().put(JSONObject().put("functionDeclarations", declarations))
    }
}
