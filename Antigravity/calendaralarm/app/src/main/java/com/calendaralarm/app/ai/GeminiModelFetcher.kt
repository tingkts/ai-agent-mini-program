package com.calendaralarm.app.ai

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.TimeUnit

data class GeminiModelInfo(
    val id: String,
    val displayName: String,
    val description: String,
    val badge: String,
    val isRecommended: Boolean,
    val score: Int
)

object GeminiModelFetcher {

    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(20, TimeUnit.SECONDS)
        .build()

    private val EXCLUDED_KEYWORDS = listOf(
        "embedding", "imagen", "image", "veo", "aqa", "tts", "audio",
        "robotics", "computer-use", "deep-research", "bisheng",
        "vision-only", "learnlm", "gemma", "customtools"
    )

    suspend fun fetchAvailableModels(apiKey: String): Result<List<GeminiModelInfo>> = withContext(Dispatchers.IO) {
        if (apiKey.isBlank()) {
            return@withContext Result.failure(IllegalArgumentException("請先填入 Gemini API Key"))
        }

        val url = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=100&key=$apiKey"
        val request = Request.Builder().url(url).get().build()

        try {
            client.newCall(request).execute().use { response ->
                val body = response.body?.string().orEmpty()
                val json = JSONObject(body)
                if (json.has("error")) {
                    val msg = json.optJSONObject("error")?.optString("message") ?: "API 錯誤"
                    return@withContext Result.failure(RuntimeException(msg))
                }

                val arr = json.optJSONArray("models") ?: JSONArray()
                val parsed = mutableListOf<GeminiModelInfo>()

                for (i in 0 until arr.length()) {
                    val obj = arr.getJSONObject(i)
                    val rawName = obj.optString("name", "")
                    val id = rawName.removePrefix("models/")
                    if (!id.startsWith("gemini-")) continue
                    if (EXCLUDED_KEYWORDS.any { id.contains(it, ignoreCase = true) }) continue

                    val methods = obj.optJSONArray("supportedGenerationMethods")
                    var supportsGenerate = false
                    if (methods != null) {
                        for (m in 0 until methods.length()) {
                            if (methods.optString(m) == "generateContent") {
                                supportsGenerate = true
                                break
                            }
                        }
                    }
                    if (!supportsGenerate) continue

                    val displayName = obj.optString("displayName", id)
                    val description = obj.optString("description", "")
                    val score = scoreModelForAlarmTask(id)
                    val badge = badgeForModel(id)

                    parsed.add(
                        GeminiModelInfo(
                            id = id,
                            displayName = displayName,
                            description = description,
                            badge = badge,
                            isRecommended = false,
                            score = score
                        )
                    )
                }

                val sorted = parsed
                    .distinctBy { it.id }
                    .sortedByDescending { it.score }
                    .mapIndexed { idx, item ->
                        if (idx == 0) item.copy(isRecommended = true, badge = "推薦・最適合本任務") else item
                    }

                Result.success(sorted)
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    /**
     * Scores Gemini models for our specific task:
     * fast multimodal (screenshot + text) + function calling + free-tier friendly.
     */
    private fun scoreModelForAlarmTask(id: String): Int {
        val lower = id.lowercase()
        var score = 0

        // Boost Google's official rolling latest Flash alias
        if (lower == "gemini-flash-latest") return 9500
        if (lower == "gemini-flash-lite-latest") return 9200

        // Parse major.minor version dynamically (e.g. gemini-3.1-flash-lite, gemini-3-flash, gemini-4.0-flash)
        val versionRegex = Regex("""gemini-(\d+)(?:\.(\d+))?""")
        val match = versionRegex.find(lower)
        val major = match?.groupValues?.getOrNull(1)?.toIntOrNull() ?: 1
        val minor = match?.groupValues?.getOrNull(2)?.toIntOrNull() ?: 0
        score += major * 1000 + minor * 100

        // Prefer Flash (best balance of free tier quota, speed, multimodal & tool calling)
        when {
            lower.contains("flash") && !lower.contains("lite") && !lower.contains("8b") -> score += 500
            lower.contains("flash-lite") || lower.contains("flash-8b") -> score += 350
            lower.contains("pro") -> score += 250
            else -> score += 100
        }

        // Prefer stable or -latest alias over old dated/experimental snapshots
        when {
            lower.endsWith("-latest") -> score += 60
            lower.contains("preview") -> score -= 20
            lower.contains("exp") -> score -= 40
            Regex("""-\d{3,4}$""").containsMatchIn(lower) -> score -= 35
            else -> score += 45 // clean stable release name like gemini-2.5-flash or gemini-3.0-flash
        }

        return score
    }

    private fun badgeForModel(id: String): String {
        val lower = id.lowercase()
        return when {
            lower.contains("flash-lite") -> "輕量高速・省額度"
            lower.contains("flash") && lower.contains("preview") -> "新版預覽・高速"
            lower.contains("flash") -> "免費友善・高速多模態"
            lower.contains("pro") -> "高階推理"
            else -> "通用模型"
        }
    }

    fun toJson(list: List<GeminiModelInfo>): String {
        val arr = JSONArray()
        list.forEach { m ->
            arr.put(
                JSONObject().apply {
                    put("id", m.id)
                    put("displayName", m.displayName)
                    put("description", m.description)
                    put("badge", m.badge)
                    put("isRecommended", m.isRecommended)
                    put("score", m.score)
                }
            )
        }
        return arr.toString()
    }

    fun fromJson(raw: String?): List<GeminiModelInfo> {
        if (raw.isNullOrBlank()) return emptyList()
        return try {
            val arr = JSONArray(raw)
            (0 until arr.length()).map { i ->
                val o = arr.getJSONObject(i)
                GeminiModelInfo(
                    id = o.getString("id"),
                    displayName = o.optString("displayName", o.getString("id")),
                    description = o.optString("description", ""),
                    badge = o.optString("badge", ""),
                    isRecommended = o.optBoolean("isRecommended", false),
                    score = o.optInt("score", 0)
                )
            }
        } catch (_: Exception) {
            emptyList()
        }
    }
}
